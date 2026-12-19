// Compile without FILMLAB_METAL so blurPlane is an independent CPU reference.
#ifdef FILMLAB_METAL
#error The Metal parity test needs the CPU-only reference
#endif
#include "filmlab_core.h"
#include "filmlab_metal.h"
#include <chrono>
#include <cstdio>
#include <random>

using Clock = std::chrono::steady_clock;

static bool check(int w, int h, float sigma) {
    const int r = (int)std::ceil(3.f * sigma);
    std::vector<float> kernel(2 * r + 1);
    float sum = 0.f;
    for (int i = -r; i <= r; ++i) {
        kernel[i + r] = expf(-.5f * (float)(i * i) / (sigma * sigma));
        sum += kernel[i + r];
    }
    for (float &x : kernel) x /= sum;

    std::mt19937 rng(42);
    std::uniform_real_distribution<float> random(-.25f, 3.f);
    std::vector<float> src((size_t)w * h);
    for (float &x : src) x = random(rng);
    src.front() = 8.f;
    const int runs = w >= 1280 ? 5 : 1;
    std::vector<double> cpuTimes, gpuTimes;
    float worst = 0.f;
    for (int i = -1; i < runs; ++i) {
        auto cpu = src, gpu = src;
        auto start = Clock::now();
        filmlab::blurPlane(cpu, h, w, sigma);
        auto middle = Clock::now();
        if (!filmlab::metalBlur(gpu.data(), h, w, kernel.data(), r)) {
            std::fprintf(stderr, "Metal failed for %dx%d radius %d\n", w, h, r);
            return false;
        }
        auto end = Clock::now();
        if (i >= 0) {
            cpuTimes.push_back(std::chrono::duration<double, std::milli>(middle - start).count());
            gpuTimes.push_back(std::chrono::duration<double, std::milli>(end - middle).count());
        }
        for (size_t j = 0; j < cpu.size(); ++j) {
            const float err = std::abs(gpu[j] - cpu[j]);
            if (!(err <= 2e-5f)) {
                std::fprintf(stderr, "%dx%d radius %d pixel %zu CPU %g Metal %g\n",
                             w, h, r, j, cpu[j], gpu[j]);
                return false;
            }
            worst = std::max(worst, err);
        }
    }
    std::sort(cpuTimes.begin(), cpuTimes.end());
    std::sort(gpuTimes.begin(), gpuTimes.end());
    std::printf("%dx%d sigma %g max error %.8g median CPU %.3f ms Metal %.3f ms\n",
                w, h, sigma, worst, cpuTimes[runs / 2], gpuTimes[runs / 2]);
    return true;
}

int main() {
    @autoreleasepool {
        float sentinel = 1.f, kernel[] = {.25f, .5f, .25f};
        if (filmlab::metalBlur(&sentinel, 0, 1, kernel, 1) || sentinel != 1.f) return 1;
        if (!check(1, 1, 2) || !check(1, 37, 8) || !check(33, 1, 8) ||
            !check(127, 65, 20)) return 1;
        for (float sigma : {2.f, 8.f, 20.f})
            if (!check(1280, 720, sigma) || !check(1920, 1080, sigma) ||
                !check(3840, 2160, sigma)) return 1;
        return 0;
    }
}
