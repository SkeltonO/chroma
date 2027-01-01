#include "filmlab_core.h"
#include "filmlab_rows.h"
#include <cstdio>
#include <cmath>

using namespace filmlab;

int main() {
    // Same test frame as Premiere: 32x16, same input values
    const int w = 32, h = 16;
    std::vector<float> rgb1(w * h * 3);
    std::vector<float> rgb2(w * h * 3);
    
    for (int i = 0; i < w * h; ++i) {
        float r = 0.01f + 0.01f * (i % 33);
        float g = 0.03f + 0.02f * (i % 19);
        float b = 0.04f + 0.05f * (i % 27);
        rgb1[3*i+0] = rgb2[3*i+0] = r;
        rgb1[3*i+1] = rgb2[3*i+1] = g;
        rgb1[3*i+2] = rgb2[3*i+2] = b;
    }
    
    Params p = defaultParams();
    p.processingMode = kModeTwoStrip;  // mode 7
    p.amount = 1.0f;
    p.preserveNegatives = 0;
    p.naturalV1 = 1;
    p.skinBalance = 0.72f;
    p.naturalShoulder = 0.35f;
    p.shadowDetail = 0.65f;
    p.extendedOutput = 1;
    p.grain = 0.2f;
    int stock = kStockPairs[2][0];
    const auto &film = kStocks[stock];
    float layerGamma[3] = {1.0f, 1.0f, 1.0f};
    float layerDmax[3] = {1.0f, 1.0f, 1.0f};
    float layerSpeed[3] = {1.0f, 1.0f, 1.0f};
    auto cal = calibrate(film, 1.0f, 0.0f, 0.0f, 0.0f,
                         layerGamma, layerDmax, layerSpeed, 0.0f);
    
    // Test 1: Record1 = 0.0
    p.recordTrim[0] = 0.0f;
    p.recordTrim[1] = 0.0f;
    p.recordTrim[2] = 0.0f;
    
    auto rows1 = [&](int y0, int y1) {
        for (int y = y0; y < y1; ++y) for (int x = 0; x < w; ++x) {
            auto q = rgb1.data() + 3*(y*w+x);
            renderPixel(film, cal, p, q[0], q[1], q[2], x, y, q, nullptr);
        }
    };
    runRows(w, h, rows1);
    finishFrame(rgb1, h, w, p, film, nullptr, false);
    
    // Test 2: Record1 = +0.15 stops
    p.recordTrim[0] = 0.15f;
    p.recordTrim[1] = 0.0f;
    p.recordTrim[2] = 0.0f;
    
    auto rows2 = [&](int y0, int y1) {
        for (int y = y0; y < y1; ++y) for (int x = 0; x < w; ++x) {
            auto q = rgb2.data() + 3*(y*w+x);
            renderPixel(film, cal, p, q[0], q[1], q[2], x, y, q, nullptr);
        }
    };
    runRows(w, h, rows2);
    finishFrame(rgb2, h, w, p, film, nullptr, false);
    
    // Compare
    float maxDiff = 0.0f;
    int diffCount = 0;
    for (int i = 0; i < w*h*3; ++i) {
        float diff = std::abs(rgb1[i] - rgb2[i]);
        if (diff > 0) ++diffCount;
        maxDiff = std::max(maxDiff, diff);
    }
    
    printf("TwoStrip Record1 sensitivity test:\n");
    printf("  Record1=0.0 vs +0.15 stops\n");
    printf("  Max absolute difference: %.9g\n", maxDiff);
    printf("  Differing elements: %d / %zu\n", diffCount, rgb1.size());
    printf("  First few pixels (r,g,b):\n");
    for (int i = 0; i < 6; ++i) {
        printf("    [%d] r1=%.6f r2=%.6f diff=%.9g\n", i, rgb1[i], rgb2[i], std::abs(rgb1[i]-rgb2[i]));
    }
    
    if (maxDiff > 1e-6f) {
        printf("  RESULT: PASS - Record1 affects output\n");
        return 0;
    } else {
        printf("  RESULT: FAIL - Record1 does NOT affect output\n");
        return 1;
    }
}