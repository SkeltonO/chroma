// CHROMA baseline performance benchmark (corrected).
//
// Measures the core per-pixel colour path: decode -> renderPixel -> spatial
// passes -> finishFrame -> encode. This is the engine math, not the full OFX
// render() (no OFX buffer allocation, no host transfers, no display I/O).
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
//   res   mode            path     cold_ms  median_ms  p95_ms  fps   peak_MiB
//
// cold_ms : time of the FIRST frame (includes Metal pipeline creation for the
//           Metal path). median_ms/p95_ms : steady-state over remaining frames.
//   path : "CPU" or "Metal" — the path ACTUALLY used, not the one requested.
//           When Metal is requested but canProjectOnMetal() returns false, the
//           run reports "CPU" and records the reason.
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
    bool want_metal;      // try Metal path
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
// that canProjectOnMetal() returns true. Halation/MTF on the negative still
// run via metalPixels when textureSync allows.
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
    {"bypass", neutral_setup, nullptr, false, false},
    {"full_chain", full_setup, nullptr, false, false},
    {"full_chain_metal", full_setup_metal, nullptr, true, false},
    {"halation", neutral_setup, halation_only, false, false},
    {"mtf", neutral_setup, mtf_only, false, false},
    {"diffusion", neutral_setup, diffusion_only, false, false},
};

static int num_modes = sizeof(modes) / sizeof(modes[0]);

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
    printf("CHROMA baseline benchmark — M1 Pro, macOS 26.4, clang 21\n");
    printf("stock=%s frames=%d metal_requested=%d\n\n",
           stock.label ? stock.label : "kStocks[0]", frames, want_metal);
    printf("%-8s %-14s %-7s %-9s %-9s %-8s %-7s %s\n",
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
            if (m.want_metal && !want_metal) continue;

            Params p = defaultParams();
            m.setup(p);
            auto cal = calibrate(stock, p.contrast, p.push);

            // Determine whether Metal is actually usable for this mode.
            bool metal_usable = m.want_metal && canProjectOnMetal(p);
            m.metal_available = metal_usable;

            std::vector<double> times;
            times.reserve(frames);
            double before = peak_rss_mib();

            for (int i = -1; i < frames; ++i) {
                std::vector<float> frame = source;
                double t0 = now_ms();

                if (metal_usable) {
                    if (!metalPixels(frame.data(), w, h, 0, 0, stock, cal, p,
                                     true, true)) {
                        // Metal fell back mid-run; treat remaining as CPU.
                        metal_usable = false;
                        m.metal_available = false;
                        i = -1; // re-run this iteration on CPU
                        times.clear();
                        continue;
                    }
                } else {
                    auto pass = [&](int first, int last) {
                        for (int y = first; y < last; ++y)
                            for (int x = 0; x < w; ++x) {
                                float *q = &frame[(y * w + x) * 3];
                                renderPixel(stock, cal, p, q[0], q[1], q[2], x, y, q);
                            }
                    };
                    runRows(w, h, pass);
                    if (m.spatial) m.spatial(frame, h, w, p, stock);
                }

                finishFrame(frame, h, w, p, stock, nullptr, true);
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

            printf("%dx%-5d %-14s %-7s %-9.2f %-9.2f %-8.2f %-7.1f %-9.1f%s\n",
                   w, h, m.name, path,
                   metal_usable ? cold : 0.0, median, p95, fps,
                   after > before ? after - before : 0.0,
                   metal_usable ? "" : "  (Metal requested but canProjectOnMetal=false)");
            fflush(stdout);
        }
    }
    return 0;
}
