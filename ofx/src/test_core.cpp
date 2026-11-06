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
            p.grainDensity = 1.0f;
            p.layerSpeed[0] = p.layerSpeed[1] = p.layerSpeed[2] = 0.0f;
            p.layerGamma[0] = p.layerGamma[1] = p.layerGamma[2] = 1.0f;
            p.layerDmax[0] = p.layerDmax[1] = p.layerDmax[2] = 1.0f;
            p.halationWeights[0] = 1.0f;
            p.halationWeights[1] = 0.55f;
            p.halationWeights[2] = 0.25f;
            p.printerPoints[0] = p.printerPoints[1] = p.printerPoints[2] = 25.0f;
            p.printerCal[0] = p.printerCal[1] = p.printerCal[2] = 25.0f;
            p.screenBase = 0.0f;
            p.inputRange = 0.0f;
            p.targetRange = 0.0f;
            p.conditionPivot = 0.18f;
            p.mtfAcutance = 0.0f;
            p.mtfSoftness = 0.0f;
            p.mtfRadius = 1.2f;
            p.processingMode = 0;
            p.antiHalation = 0.0f;
            p.grainColour = 0.35f;
            p.highlightSoftness = 0.35f;
            p.bleachBias[0] = p.bleachBias[1] = p.bleachBias[2] = 1.0f;
            p.midtoneExpansion = 0.0f;
            p.chromaExpansion = 0.0f;
            p.filmFilter[0] = p.filmFilter[1] = p.filmFilter[2] = 1.0f;
            p.projectorPower = 1.0f;
            p.projectorLight[0] = p.projectorLight[1] = p.projectorLight[2] = 1.0f;
            p.devFog = scenarios[si][4];
            p.layerGamma[0] = scenarios[si][5];
            p.layerDmax[2] = scenarios[si][6];
            p.printDensityTrim = scenarios[si][7];
            p.seed = 0;
            p.wb[0] = p.wb[1] = p.wb[2] = 1.0f;
            p.printBalance[0] = p.printBalance[1] = p.printBalance[2] = 0.0f;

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
