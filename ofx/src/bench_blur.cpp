// clang++ -std=c++17 -O2 ofx/src/bench_blur.cpp -o build/bench_blur
// Median process CPU time for one 1080p channel, excluding the input copy.
#include <algorithm>
#include <cstdio>
#include <ctime>
#include "filmlab_core.h"

int main() {
    constexpr int w = 1920, h = 1080;
    std::vector<float> src(w * h);
    unsigned seed = 42;
    for (float &x : src) {
        seed = seed * 1664525u + 1013904223u;
        x = seed / 4294967296.f;
    }
    for (float sigma : {2.f, 8.f}) {
        double times[5], sum = 0;
        for (int i = -1; i < 5; ++i) {
            auto buf = src;
            const auto start = std::clock();
            filmlab::blurPlane(buf, h, w, sigma);
            const double ms = 1000. * (std::clock() - start) / CLOCKS_PER_SEC;
            if (i >= 0) times[i] = ms;
            for (float x : buf) sum += x * x;
        }
        std::sort(times, times + 5);
        std::printf("sigma %.1f CPU median %.3f ms sum %.12g\n", sigma, times[2], sum);
    }
}
