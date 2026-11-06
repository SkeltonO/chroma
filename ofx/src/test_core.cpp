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

    // contrast, push, bleach, amount
    const float scenarios[][4] = {
        {1.0f, 0.0f, 0.0f, 1.0f},
        {1.3f, 0.0f, 0.0f, 1.0f},
        {1.0f, 1.0f, 0.0f, 1.0f},
        {1.0f, 0.0f, 0.5f, 1.0f},
        {1.0f, 0.0f, 0.0f, 0.5f},
    };
    const int nScenarios = (int)(sizeof(scenarios) / sizeof(scenarios[0]));

    std::printf("stock,scenario,probe,r,g,b\n");
    for (int s = 0; s < kStockCount; ++s) {
        const FilmStock &st = kStocks[s];
        for (int si = 0; si < nScenarios; ++si) {
            filmlab::Params p{};
            p.exposure = 0.0f;
            p.contrast = scenarios[si][0];
            p.push = scenarios[si][1];
            p.bleach = scenarios[si][2];
            p.amount = scenarios[si][3];
            p.printer[0] = p.printer[1] = p.printer[2] = 0.0f;
            p.saturation = 1.0f;
            p.grain = 0.0f;
            p.grainSize = 0.8f;
            p.seed = 0;
            p.wb[0] = p.wb[1] = p.wb[2] = 1.0f;
            p.printBalance[0] = p.printBalance[1] = p.printBalance[2] = 0.0f;

            const filmlab::Calibration cal = filmlab::calibrate(st, p.contrast, p.push);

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
