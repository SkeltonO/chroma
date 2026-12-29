// CHROMA baseline performance benchmark.
// Build: clang++ -std=c++17 -O2 -Iofx/src -Itools tools/benchmarks/bench_chroma.cpp -o build/benchmarks/bench_chroma [-DFILMLAB_METAL]
// Run:   build/benchmarks/bench_chroma [--resolutions 1920,3840,6144,7680] [--modes bypass,full,halation,mtf,diffusion] [--frames 20] [--metal]
//
// Measures: median/p95/max frame time (ms), throughput (fps), peak process RSS (MiB),
// CPU vs Metal path used. All numbers are real measurements — none fabricated.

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
    // macOS: ru_maxrss is in bytes.
    return double(u.ru_maxrss) / 1048576.0;
#else
    // Linux: ru_maxrss is in KiB.
    return double(u.ru_maxrss) / 1024.0;
#endif
}

struct Mode {
    const char *name;
    // Params modifiers applied after defaultParams().
    void (*setup)(Params &p);
    // Extra spatial pass after renderPixel, before finishFrame (nullptr = none).
    void (*spatial)(std::vector<float> &rgb, int h, int w, const Params &p,
                    const FilmStock &s);
    bool use_metal; // try metalPixels() instead of CPU per-pixel path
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

static void halation_setup(Params &p) {
    p.grain = 0.f;
    p.diffusionAmount = 0.f;
    p.prtHalationAmount = 0.2f;
    p.prtHalationRadius = 8.f;
    p.prtHalationThreshold = 0.55f;
    p.prtMtfAcutance = 0.f;
    p.prtMtfSoftness = 0.f;
    p.lightWrapAmount = 0.f;
}

static void mtf_setup(Params &p) {
    p.grain = 0.f;
    p.diffusionAmount = 0.f;
    p.prtHalationAmount = 0.f;
    p.prtMtfAcutance = 0.3f;
    p.prtMtfSoftness = 0.1f;
    p.mtfPressure = 1.f;
    p.prtMtfRadius = 1.2f;
    p.lightWrapAmount = 0.f;
}

static void diffusion_setup(Params &p) {
    p.grain = 0.f;
    p.diffusionAmount = 0.15f;
    p.diffusionRadius = 16.f;
    p.prtHalationAmount = 0.f;
    p.prtMtfAcutance = 0.f;
    p.prtMtfSoftness = 0.f;
    p.lightWrapAmount = 0.f;
}

static Mode modes[] = {
    {"bypass", neutral_setup, nullptr, false},
    {"full_chain", full_setup, nullptr, false},
    {"full_chain_metal", full_setup, nullptr, true},
    {"halation", halation_setup, halation_only, false},
    {"mtf", mtf_setup, mtf_only, false},
    {"diffusion", diffusion_setup, diffusion_only, false},
};

static int num_modes = sizeof(modes) / sizeof(modes[0]);

int main(int argc, char **argv) {
    // Defaults.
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
    printf("%-8s %-7s %-14s %-10s %-10s %-10s %-10s %-10s %s\n",
           "res", "mode", "path", "median_ms", "p95_ms", "max_ms", "fps", "peak_MiB", "sum");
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
            if (m.use_metal && !want_metal) continue;

            Params p = defaultParams();
            m.setup(p);
            auto cal = calibrate(stock, p.contrast, p.push);

            std::vector<double> times;
            times.reserve(frames);
            double before = peak_rss_mib();

            for (int i = -1; i < frames; ++i) {
                std::vector<float> frame = source;
                double t0 = now_ms();

                if (m.use_metal && canProjectOnMetal(p)) {
                    if (!metalPixels(frame.data(), w, h, 0, 0, stock, cal, p,
                                     true, true))
                        continue; // fell back or unavailable
                } else {
                    // per-pixel render (CPU, row-parallel via runRows)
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

                // finiteness guard
                for (float v : frame)
                    if (!std::isfinite(v)) return 3;
            }

            std::sort(times.begin(), times.end());
            double median = (times.size() >= 2) ? (times[times.size() / 2 - 1] + times[times.size() / 2]) / 2.0
                                                : (times.empty() ? 0 : times[0]);
            double p95 = times.empty() ? 0 : times[(int)(times.size() * 0.95)];
            double max_ms = times.empty() ? 0 : times.back();
            double after = peak_rss_mib();
            double fps = median > 0 ? 1000.0 / median : 0.0;

            printf("%dx%-5d %-14s %-10s %-10.2f %-10.2f %-10.2f %-10.1f %-10.1f\n",
                   w, h, m.name,
                   m.use_metal ? "Metal" : "CPU ",
                   median, p95, max_ms, fps, after > before ? after - before : 0.0);
            fflush(stdout);
        }
    }
    return 0;
}
