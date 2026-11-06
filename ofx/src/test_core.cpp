// Prints the core's output for a fixed set of probes so the Python engine can
// be compared against it. Built and run by tools/test_ofx_parity.py.
//
// Deliberately has no OFX dependency: this exercises the maths only.

#include <cstdio>
#include <vector>

#include "filmlab_core.h"

int main() {
    const float probes[][3] = {
        {0.0f, 0.0f, 0.0f}, {0.05f, 0.05f, 0.05f}, {0.18f, 0.18f, 0.18f},
        {0.5f, 0.5f, 0.5f}, {1.0f, 1.0f, 1.0f},    {0.8f, 0.2f, 0.1f},
        {0.1f, 0.3f, 0.7f}, {0.35f, 0.62f, 0.24f}, {0.92f, 0.86f, 0.71f}, {0.4623f, 0.4623f, 0.4623f},
    };
    const int nProbes = (int)(sizeof(probes) / sizeof(probes[0]));

    // contrast, push, bleach, amount, devFog, layerGammaR, layerDmaxB, printDensityTrim
    const float scenarios[][8] = {
        {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
        {1.3f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
        {1.0f, 1.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
        {1.0f, 0.0f, 0.5f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
        {1.0f, 0.0f, 0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 0.0f},
        {1.0f, 0.0f, 0.0f, 1.0f, 0.08f, 1.0f, 1.0f, 0.0f},
        {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.25f, 0.9f, 0.1f},
    };
    const int nScenarios = (int)(sizeof(scenarios) / sizeof(scenarios[0]));

    std::printf("stock,scenario,probe,r,g,b\n");
    for (int s = 0; s < kStockCount; ++s) {
        const FilmStock &st = kStocks[s];
        for (int si = 0; si < nScenarios; ++si) {
            // start from the neutral set, never from a bare zero-init: a new
            // Params field would otherwise be silently 0 here and the harness
            // would diverge from the engine without failing anything obvious
            filmlab::Params p = filmlab::defaultParams();
            p.contrast = scenarios[si][0];
            p.push = scenarios[si][1];
            p.bleach = scenarios[si][2];
            p.amount = scenarios[si][3];
            p.devFog = scenarios[si][4];
            p.layerGamma[0] = scenarios[si][5];
            p.layerDmax[2] = scenarios[si][6];
            p.printDensityTrim = scenarios[si][7];

            const filmlab::Calibration cal = filmlab::calibrate(
                st, p.contrast, p.push, p.devFog, p.printDensityTrim,
                p.layerGamma, p.layerDmax, p.layerSpeed);

            for (int i = 0; i < nProbes; ++i) {
                float lin[3];
                filmlab::srgbToLinear(probes[i], lin, 3);
                float out[3];
                filmlab::renderPixel(st, cal, p, lin[0], lin[1], lin[2], i, 0, out);
                std::printf("%d,%d,%d,%.8f,%.8f,%.8f\n", s, si, i, out[0], out[1], out[2]);
            }
        }
    }
    return 0;
}
