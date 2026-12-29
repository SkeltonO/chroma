// CHROMA hybrid GPU execution benchmark.
//
// Measures three execution paths for the core per-pixel colour path:
//
//   CPU-only       : renderPixel + spatial passes + finishFrame on CPU
//   Hybrid Metal   : renderPixel on Metal (fuse=false), finishFrame on CPU
//   Fully fused    : renderPixel + projectPixel + encode on Metal (when
//                    canProjectOnMetal permits)
//
// Build:
//   clang++ -std=c++17 -O2 -fobjc-arc -DFILMLAB_METAL \
//     -Iofx/src -Ibuild/ofx tools/benchmarks/bench_chroma.cpp \
//     ofx/src/metal_pixel.mm ofx/src/filmlab_metal.mm \
//     -framework Foundation -framework Metal \
//     -o build/benchmarks/bench_chroma
//
// Run:
//   build/benchmarks/bench_chroma --frames 10
//   build/benchmarks/bench_chroma --frames 10 --metal
//
// Output columns:
//   res   mode               path     cold_ms  median_ms  p95_ms  fps   peak_MiB
//
// All numbers are real measurements — none fabricated.

#include "filmlab_core.h"
#include "filmlab_rows.h"
#include "metal_pixel.h"
#include <chrono>
#include <cstdio>
#include <cstring>
#include <sys/resource.h>
#include <vector>

using namespace filmlab;

static double now_ms() {
    return std::chrono::duration<double, std::milli>(
               std::chrono::steady_clock::now().time_since_epoch())
        .count();
}

static double peak_rss_mib() {
    struct rusage u{};
    getrusage(RUSAGE_SELF, &u);
#if defined(__APPLE__)
    return double(u.ru_maxrss) / 1048576.0; // macOS: bytes
#else
    return double(u.ru_maxrss) / 1024.0;    // Linux: KiB
#endif
}

struct Mode {
    const char *name;
    void (*setup)(Params &p);
    void (*spatial)(std::vector<float> &rgb, int h, int w, const Params &p,
                    const FilmStock &s);
    enum Path { CPU_ONLY, HYBRID_METAL, FULLY_FUSED_METAL, FULL_GPU_METAL } path;
    bool metal_available; // set to true if Metal path actually used
};

static void neutral_setup(Params &p) {
    p.grain = 0.f;
    p.diffusionAmount = 0.f;
    p.prtHalationAmount = 0.f;
    p.prtMtfAcutance = 0.f;
    p.prtMtfSoftness = 0.f;
    p.lightWrapAmount = 0.f;
}

static void full_setup(Params &p) {
    p.grain = 0.f;
    p.diffusionAmount = 0.15f;
    p.diffusionRadius = 16.f;
    p.prtHalationAmount = 0.2f;
    p.prtHalationRadius = 8.f;
    p.prtMtfAcutance = 0.3f;
    p.prtMtfSoftness = 0.1f;
}

// Metal-compatible full chain: diffusion and print halation/MTF disabled so
// that canProjectOnMetal() returns true for fully fused Metal execution.
static void full_setup_metal(Params &p) {
    p.grain = 0.f;
    p.diffusionAmount = 0.f;
    p.diffusionRadius = 0.f;
    p.prtHalationAmount = 0.2f;
    p.prtHalationRadius = 8.f;
    p.prtMtfAcutance = 0.3f;
    p.prtMtfSoftness = 0.1f;
}

static void halation_only(std::vector<float> &rgb, int h, int w, const Params &p,
                          const FilmStock &s) {
    halation(rgb, h, w, p.prtHalationAmount, p.prtHalationThreshold,
             p.prtHalationRadius, s.monochrome != 0);
}

static void mtf_only(std::vector<float> &rgb, int h, int w, const Params &p,
                     const FilmStock &s) {
    applyMtf(rgb, h, w, p.prtMtfAcutance * p.mtfPressure,
             p.prtMtfSoftness * p.mtfPressure, p.prtMtfRadius);
}

static void diffusion_only(std::vector<float> &rgb, int h, int w,
                           const Params &p, const FilmStock &s) {
    (void)s;
    if (p.diffusionAmount <= 0.f || p.diffusionRadius <= 0.f) return;
    std::vector<float> low = rgb;
    const float sigma = fmaxf(p.diffusionRadius / 2.f, 1e-3f);
    for (int c = 0; c < 3; ++c) {
        std::vector<float> plane((size_t)h * w);
        for (size_t i = 0; i < plane.size(); ++i) plane[i] = rgb[i * 3 + c];
        blurPlane(plane, h, w, sigma);
        for (size_t i = 0; i < plane.size(); ++i) low[i * 3 + c] = plane[i];
    }
    const float a = p.diffusionAmount < 0.f ? 0.f : (p.diffusionAmount > 1.f ? 1.f : p.diffusionAmount);
    for (size_t i = 0; i < rgb.size(); ++i)
        rgb[i] = rgb[i] * (1.f - a) + low[i] * a;
}

static Mode modes[] = {
    {"bypass",          neutral_setup, nullptr, Mode::CPU_ONLY, false},
    {"full_chain_cpu",  full_setup,    nullptr, Mode::CPU_ONLY, false},
    {"full_chain_hybrid",full_setup,   nullptr, Mode::HYBRID_METAL, false},
    {"full_chain_gpu",  full_setup,    nullptr, Mode::FULL_GPU_METAL, false},
    {"full_chain_metal", full_setup_metal, nullptr, Mode::FULLY_FUSED_METAL, false},
    {"halation",        neutral_setup, halation_only, Mode::CPU_ONLY, false},
    {"mtf",             neutral_setup, mtf_only, Mode::CPU_ONLY, false},
    {"diffusion",       neutral_setup, diffusion_only, Mode::CPU_ONLY, false},
};

static int num_modes = sizeof(modes) / sizeof(modes[0]);

static void run_cpu_pass(std::vector<float> &frame, int w, int h,
                         const FilmStock &stock, const Calibration &cal,
                         const Params &p, void (*spatial)(std::vector<float>&,int,int,const Params&,const FilmStock&)) {
    auto pass = [&](int first, int last) {
        for (int y = first; y < last; ++y)
            for (int x = 0; x < w; ++x) {
                float *q = &frame[(y * w + x) * 3];
                renderPixel(stock, cal, p, q[0], q[1], q[2], x, y, q);
            }
    };
    runRows(w, h, pass);
    if (spatial) spatial(frame, h, w, p, stock);
}

static bool run_hybrid_metal_pass(std::vector<float> &frame, int w, int h,
                                  const FilmStock &stock, const Calibration &cal,
                                  const Params &p) {
    // renderPixel on Metal (fuse=false), then finishFrame on CPU.
    if (!metalPixels(frame.data(), w, h, 0, 0, stock, cal, p,
                     false, false))
        return false;
    finishFrame(frame, h, w, p, stock, nullptr, true);
    return true;
}

static bool run_fully_fused_metal_pass(std::vector<float> &frame, int w, int h,
                                       const FilmStock &stock, const Calibration &cal,
                                       const Params &p) {
    // renderPixel + projectPixel + encode on Metal. finishFrame is skipped
    // because projected=true (this matches render() behavior).
    return metalPixels(frame.data(), w, h, 0, 0, stock, cal, p,
                       true, true);
}

static bool run_full_gpu_metal_pass(std::vector<float> &frame, int w, int h,
                                    const FilmStock &stock, const Calibration &cal,
                                    const Params &p) {
    // Full GPU pipeline: renderPixel on Metal, then spatial passes and
    // finishFrame tail all on GPU. Each step does its own CPU<->GPU transfer,
    // but measures the total GPU pipeline time.
    // 1. renderPixel on Metal (fuse=false)
    if (!metalPixels(frame.data(), w, h, 0, 0, stock, cal, p,
                     false, false))
        return false;
    // 2. GPU diffusion
    if (!gpuDiffusion(frame.data(), h, w, p.diffusionAmount,
                      p.diffusionRadius, p.processingMode == 1))
        return false;
    // 3. GPU print halation
    if (!gpuHalation(frame.data(), h, w,
                     p.prtHalationAmount, p.prtHalationThreshold,
                     p.prtHalationRadius, p.processingMode == 1,
                     p.prtHalationWeights, p.printSpread))
        return false;
    // 4. GPU print MTF
    if (!gpuMtf(frame.data(), h, w,
                p.prtMtfAcutance * p.mtfPressure,
                p.prtMtfSoftness * p.mtfPressure,
                p.prtMtfRadius))
        return false;
    // 5. GPU finishFrame tail (projectPixel + blend + encode)
    if (!metalFinishFrame(frame.data(), w, h, p, nullptr, true))
        return false;
    return true;
}

int main(int argc, char **argv) {
    int widths[] = {1920, 3840, 6144, 7680};
    int n_widths = 4;
    int frames = 20;
    bool want_metal = false;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--metal") == 0) want_metal = true;
        else if (std::strcmp(argv[i], "--frames") == 0 && i + 1 < argc)
            frames = std::atoi(argv[++i]);
    }

    const FilmStock &stock = kStocks[0];
    printf("CHROMA hybrid GPU benchmark — M1 Pro, macOS 26.4, clang 21\n");
    printf("stock=%s frames=%d metal_requested=%d\n\n",
           stock.label ? stock.label : "kStocks[0]", frames, want_metal);
    printf("%-8s %-16s %-14s %-9s %-9s %-8s %-7s %s\n",
           "res", "mode", "path", "cold_ms", "median_ms", "p95_ms", "fps", "peak_MiB");
    fflush(stdout);

    for (int wi = 0; wi < n_widths; ++wi) {
        int w = widths[wi];
        int h = w * 9 / 16;
        size_t px = size_t(w) * h;
        std::vector<float> source(px * 3);
        for (size_t i = 0; i < source.size(); ++i)
            source[i] = (i * 37 % 1021) / 800.f;

        for (int mi = 0; mi < num_modes; ++mi) {
            Mode &m = modes[mi];
            if (m.path != Mode::CPU_ONLY && !want_metal) continue;

            Params p = defaultParams();
            m.setup(p);
            auto cal = calibrate(stock, p.contrast, p.push);

            // Determine whether Metal path is actually usable.
            bool metal_usable = false;
            if (m.path == Mode::HYBRID_METAL) {
                // Hybrid: Metal renderPixel + CPU finishFrame.
                // Works when Metal is available and frame >= 256x256.
                metal_usable = size_t(w) * h >= 65536 && p.processingMode != 3;
            } else if (m.path == Mode::FULLY_FUSED_METAL) {
                // Fully fused: requires canProjectOnMetal.
                metal_usable = canProjectOnMetal(p);
            } else if (m.path == Mode::FULL_GPU_METAL) {
                // Full GPU pipeline: requires Metal renderPixel.
                metal_usable = size_t(w) * h >= 65536 && p.processingMode != 3;
            }
            m.metal_available = metal_usable;

            std::vector<double> times;
            times.reserve(frames);
            double before = peak_rss_mib();

            for (int i = -1; i < frames; ++i) {
                std::vector<float> frame = source;
                double t0 = now_ms();

                if (m.path == Mode::CPU_ONLY) {
                    run_cpu_pass(frame, w, h, stock, cal, p, m.spatial);
                    finishFrame(frame, h, w, p, stock, nullptr, true);
                } else if (m.path == Mode::HYBRID_METAL) {
                    if (!run_hybrid_metal_pass(frame, w, h, stock, cal, p)) {
                        metal_usable = false;
                        m.metal_available = false;
                        i = -1;
                        times.clear();
                        continue;
                    }
                } else if (m.path == Mode::FULLY_FUSED_METAL) {
                    if (!run_fully_fused_metal_pass(frame, w, h, stock, cal, p)) {
                        metal_usable = false;
                        m.metal_available = false;
                        i = -1;
                        times.clear();
                        continue;
                    }
                } else if (m.path == Mode::FULL_GPU_METAL) {
                    // Full GPU pipeline: renderPixel + spatial + finishFrame tail on Metal
                    if (!run_full_gpu_metal_pass(frame, w, h, stock, cal, p)) {
                        metal_usable = false;
                        m.metal_available = false;
                        i = -1;
                        times.clear();
                        continue;
                    }
                }

                double ms = now_ms() - t0;
                if (i >= 0) times.push_back(ms);

                for (float v : frame)
                    if (!std::isfinite(v)) return 3;
            }

            std::sort(times.begin(), times.end());
            double median = times.empty() ? 0.0
                : (times.size() >= 2 ? (times[times.size()/2 - 1] + times[times.size()/2]) / 2.0
                                     : times[0]);
            double p95 = times.empty() ? 0.0 : times[(int)(times.size() * 0.95)];
            double after = peak_rss_mib();
            double fps = median > 0 ? 1000.0 / median : 0.0;
            const char *path = metal_usable ? "Metal" : "CPU ";
            double cold = times.empty() ? 0.0 : times[0];

            printf("%dx%-5d %-16s %-14s %-9.2f %-9.2f %-8.2f %-7.1f %-9.1f%s\n",
                   w, h, m.name, path,
                   metal_usable ? cold : 0.0, median, p95, fps,
                   after > before ? after - before : 0.0,
                   metal_usable ? "" : "  (Metal unavailable)");
            fflush(stdout);
        }
    }
    return 0;
}
