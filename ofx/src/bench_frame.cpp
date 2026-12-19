// clang++ -std=c++17 -O2 -Iofx/src ofx/src/bench_frame.cpp -o build/bench_frame
// Synthetic linear RGB core workload. Excludes host transfers and display I/O.
#include <filmlab_core.h>
#include "filmlab_rows.h"
#include <chrono>
#include <cstdio>
#include <ctime>

int main() {
    constexpr int w = 1920, h = 1080;
    const auto &stock = kStocks[0];
    auto p = filmlab::defaultParams();
    const auto cal = filmlab::calibrate(stock, p.contrast, p.push);
    std::vector<float> src(w * h * 3);
    for (size_t i = 0; i < src.size(); ++i) src[i] = (i * 37 % 1021) / 800.f;
    for (bool texture : {false, true}) {
        p.diffusionAmount = texture ? .15f : 0.f;
        p.diffusionRadius = 16.f;
        double wall[5], cpu[5];
        std::vector<float> reference;
        for (int i = -1; i < 5; ++i) {
            auto frame = src;
            auto start = std::chrono::steady_clock::now();
            auto ticks = std::clock();
            if (texture) filmlab::halation(frame, h, w, .2f, .7f, 8.f, stock.monochrome);
            auto pass = [&](int begin, int end) {
                for (int y = begin; y < end; ++y)
                    for (int x = 0; x < w; ++x) {
                        float *v = &frame[(y * w + x) * 3];
                        filmlab::renderPixel(stock, cal, p, v[0], v[1], v[2], x, y, v);
                    }
            };
            if (i < 0) pass(0, h);
            else filmlab::runRows(w, h, pass);
            filmlab::finishFrame(frame, h, w, p, stock, nullptr, true);
            if (i < 0) {
                reference = frame;
                continue;
            }
            cpu[i] = 1000. * (std::clock() - ticks) / CLOCKS_PER_SEC;
            wall[i] = std::chrono::duration<double, std::milli>(
                std::chrono::steady_clock::now() - start).count();
            if (frame != reference) return 1;
        }
        std::sort(wall, wall + 5);
        std::sort(cpu, cpu + 5);
        double sum = 0;
        for (float x : reference) sum += x;
        std::printf("%s median %.2f ms wall, %.2f ms CPU, max %.2f ms wall, sum %.15g\n",
                    texture ? "texture" : "base", wall[2], cpu[2], wall[4], sum);
    }
}
