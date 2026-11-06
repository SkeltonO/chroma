// Prints the core's output for a fixed set of probes so the Python engine can
// be compared against it. Built and run by tools/test_ofx_parity.py.
//
// Deliberately has no OFX dependency: this exercises the maths only.
//
// Two sections, because the engines can be compared two ways:
//   stock,scenario,probe,r,g,b   per-sample values, the gate
//   frame,stock,level,sd         grain amplitude, which is stochastic and can
//                                only be compared as a distribution

#include <cmath>
#include <cstdio>
#include <vector>

#include "filmlab_core.h"

// contrast, push, bleach, amount, devFog, layerGammaR, layerDmaxB, printDensityTrim
static const float kScenarios[][8] = {
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
    {1.3f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
    {1.0f, 1.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
    {1.0f, 0.0f, 0.5f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},
    {1.0f, 0.0f, 0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 0.0f},
    {1.0f, 0.0f, 0.0f, 1.0f, 0.08f, 1.0f, 1.0f, 0.0f},
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.25f, 0.9f, 0.1f},
    // --- the per-stage texture model, 3.0
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 7  print halation
    {1.0f, 0.0f, 0.0f, 0.7f, 0.0f, 1.0f, 1.0f, 0.0f},   // 8  display tail order
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 9  midtone expansion
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 10 print grain
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 11 print only
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 12 light wrap
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 13 printer power
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 14 ACEScct input
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 15 printer points
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 16 lamp ceiling
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 17 print bleach
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 18 input condition
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 19 digital look
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 20 stock lab
};

// Scenario-specific controls. Everything else comes from defaultParams(), so a
// new Params field can never be silently zero here.
static void applyExtras(filmlab::Params &p, const FilmStock &st, int si) {
    switch (si) {
        case 7:
            p.textureSync = 0;
            p.prtHalationAmount = 1.2f;
            p.prtHalationRadius = 9.0f;
            p.prtHalationThreshold = 0.25f;
            // the engine's print weights follow the negative's, and a
            // monochrome negative carries one neutral weight
            if (st.monochrome) {
                p.prtHalationWeights[0] = 1.0f;
                p.prtHalationWeights[1] = 1.0f;
                p.prtHalationWeights[2] = 1.0f;
            }
            break;
        case 8:
            p.projectorPower = 1.15f;
            p.projectorLight[0] = 1.05f;
            p.projectorLight[2] = 0.95f;
            p.chromaExpansion = 0.4f;
            p.blueYellow = 0.2f;
            p.outputBlack = 0.03f;
            p.highlightSoftness = 0.5f;
            break;
        case 9:
            p.midtoneExpansion = 0.3f;
            break;
        case 10:
            p.textureSync = 0;
            p.prtGrain = 0.5f;
            p.prtGrainSize = 0.0f;
            p.prtGrainDensity = 1.0f;
            p.prtGrainColour = 0.35f;
            break;
        case 11:
            p.processingMode = 2;
            break;
        case 20:
            p.negToeScale = 1.8f;
            p.negShoulderScale = 1.4f;
            p.negDminOffset = 0.04f;
            p.prtToeScale = 1.3f;
            p.prtShoulderScale = 0.7f;
            p.prtDminOffset = 0.03f;
            break;
        case 19:
            p.processingMode = 3;
            p.digitalContrast = 1.4f;
            p.digitalPivot = 0.18f;
            break;
        case 18:
            // dynamic-range rescale with saturation awareness, the Input
            // Condition group's whole job
            p.inputRange = 16.0f;
            p.targetRange = 5.0f;
            p.conditionPivot = 0.18f;
            p.saturationAware = 0.6f;
            break;
        case 17:
            p.prtBleach = 0.7f;
            break;
        case 16:
            // a hard trim with the lamp pinned: the spill must match the engine
            p.printerPoints[0] = 33.0f;
            p.printerPoints[1] = 25.0f;
            p.printerPoints[2] = 17.0f;
            p.lampCeiling = 32.0f;
            p.ceilingSoftness = 0.4f;
            break;
        case 15:
            // a higher point is more light: the sign the docs promise
            p.printerPoints[0] = 28.0f;
            p.printerPoints[1] = 25.0f;
            p.printerPoints[2] = 22.0f;
            break;
        case 13:
            p.printerPower = 0.8f;
            break;
        case 12:
            // no exposure, filter or conditioning here: the wrap is applied to
            // the buffer before those, so the scenario must not move them
            p.lightWrapAmount = 1.2f;
            p.lightWrapRadius = 20.0f;
            p.lightWrapThreshold = 0.2f;
            p.lightWrapColour[0] = 1.0f;
            p.lightWrapColour[1] = 0.7f;
            p.lightWrapColour[2] = 0.4f;
            break;
        default:
            break;
    }
}

int main() {
    const float probes[][3] = {
        {0.0f, 0.0f, 0.0f}, {0.05f, 0.05f, 0.05f}, {0.18f, 0.18f, 0.18f},
        {0.5f, 0.5f, 0.5f}, {1.0f, 1.0f, 1.0f},    {0.8f, 0.2f, 0.1f},
        {0.1f, 0.3f, 0.7f}, {0.35f, 0.62f, 0.24f}, {0.92f, 0.86f, 0.71f}, {0.4623f, 0.4623f, 0.4623f},
    };
    const int nProbes = (int)(sizeof(probes) / sizeof(probes[0]));
    const int nScenarios = (int)(sizeof(kScenarios) / sizeof(kScenarios[0]));

    std::printf("stock,scenario,probe,r,g,b\n");
    for (int s = 0; s < kStockCount; ++s) {
        const FilmStock &st = kStocks[s];
        for (int si = 0; si < nScenarios; ++si) {
            // start from the neutral set, never from a bare zero-init: a new
            // Params field would otherwise be silently 0 here and the harness
            // would diverge from the engine without failing anything obvious
            filmlab::Params p = filmlab::defaultParams();
            p.contrast = kScenarios[si][0];
            p.push = kScenarios[si][1];
            p.bleach = kScenarios[si][2];
            p.amount = kScenarios[si][3];
            p.devFog = kScenarios[si][4];
            p.layerGamma[0] = kScenarios[si][5];
            p.layerDmax[2] = kScenarios[si][6];
            p.printDensityTrim = kScenarios[si][7];
            applyExtras(p, st, si);

            const filmlab::Calibration cal = filmlab::calibrate(
                st, p.contrast, p.push, p.devFog, p.printDensityTrim,
                p.layerGamma, p.layerDmax, p.layerSpeed, p.developerCompetition,
                p.negToeScale, p.negShoulderScale, p.negDminOffset,
                p.prtToeScale, p.prtShoulderScale, p.prtDminOffset);

            for (int i = 0; i < nProbes; ++i) {
                float lin[3];
                // scenario 14 arrives as ACEScct, the rest as sRGB
                const int transfer = (si == 14) ? filmlab::kTransferAcescct
                                                : filmlab::kTransferSrgb;
                filmlab::decodeTransfer(probes[i], lin, 3, transfer);
                filmlab::foldMono(st, lin);  // before any texture stage
                if (p.lightWrapAmount > 0.0f) {
                    // the wrap runs on the frame buffer, like the negative's own
                    // halation; a probe is a 1x1 frame
                    std::vector<float> plane(lin, lin + 3);
                    filmlab::halation(plane, 1, 1, p.lightWrapAmount, p.lightWrapThreshold,
                                      p.lightWrapRadius, st.monochrome != 0,
                                      p.lightWrapColour);
                    lin[0] = plane[0];
                    lin[1] = plane[1];
                    lin[2] = plane[2];
                }
                float out[3], src[3];
                filmlab::renderPixel(st, cal, p, lin[0], lin[1], lin[2], i, 0, out, src);
                // a probe is a 1x1 frame: the second pass has to run, because
                // the display tail moved there
                std::vector<float> frame(out, out + 3);
                std::vector<float> source(src, src + 3);
                filmlab::finishFrame(frame, 1, 1, p, st, &source, false);
                std::printf("%d,%d,%d,%.8f,%.8f,%.8f\n", s, si, i,
                            frame[0], frame[1], frame[2]);
            }
        }
    }

    // ---- grain amplitude, per stock and per density level
    std::printf("frame,stock,level,sd\n");
    const int n = 64;  // a 32x32 window sits on a low-variance patch of the
                       // hash field and reads 3% low
    const float levels[2] = {0.18f, 0.02f};
    for (int s = 0; s < kStockCount; ++s) {
        const FilmStock &st = kStocks[s];
        for (int li = 0; li < 2; ++li) {
            const float level = levels[li];
            std::vector<float> quiet((size_t)n * n * 3), loud((size_t)n * n * 3);
            for (int variant = 0; variant < 2; ++variant) {
                filmlab::Params p = filmlab::defaultParams();
                p.textureSync = 0;
                p.prtGrain = variant ? 0.5f : 0.0f;
                p.prtGrainSize = 0.0f;
                const filmlab::Calibration cal = filmlab::calibrate(st, p.contrast, p.push);
                std::vector<float> &dst = variant ? loud : quiet;
                for (int y = 0; y < n; ++y)
                    for (int x = 0; x < n; ++x) {
                        float out[3];
                        filmlab::renderPixel(st, cal, p, level, level, level, x, y, out);
                        const size_t o = ((size_t)y * n + x) * 3;
                        dst[o] = out[0];
                        dst[o + 1] = out[1];
                        dst[o + 2] = out[2];
                    }
                filmlab::finishFrame(dst, n, n, p, st, nullptr, false);
            }
            double sum = 0.0, sum2 = 0.0;
            const size_t total = quiet.size() / 3;
            for (size_t i = 0; i < total; ++i) {
                const double d = (double)(loud[i * 3] - quiet[i * 3]);
                sum += d;
                sum2 += d * d;
            }
            const double mean = sum / (double)total;
            const double var = sum2 / (double)total - mean * mean;
            std::printf("frame,%d,%d,%.8f\n", s, li, std::sqrt(var > 0.0 ? var : 0.0));
        }
    }
    // ---- shape: the print's halation must not wrap at the frame edge
    //
    // A bright patch sits against the left edge. With a real (padded) blur it
    // can only reach 3 sigma away, so the right column must be untouched; an
    // unpadded transform would wrap the glow onto it. This is the same bug
    // class the negative's FFT had, and it is checked per engine rather than
    // across them: the two kernel shapes differ, the property does not.
    {
        const FilmStock &st = kStocks[0];
        const int n = 48;
        double far = 0.0, near = 0.0;
        std::vector<float> quiet((size_t)n * n * 3), loud((size_t)n * n * 3);
        for (int variant = 0; variant < 2; ++variant) {
            filmlab::Params p = filmlab::defaultParams();
            p.textureSync = 0;
            p.prtHalationAmount = variant ? 1.5f : 0.0f;
            p.prtHalationRadius = 8.0f;
            p.prtHalationThreshold = 0.05f;
            const filmlab::Calibration cal = filmlab::calibrate(st, p.contrast, p.push);
            std::vector<float> &dst = variant ? loud : quiet;
            for (int y = 0; y < n; ++y)
                for (int x = 0; x < n; ++x) {
                    const bool lit = x >= 2 && x < 5 && y >= n / 2 - 1 && y < n / 2 + 2;
                    const float v = lit ? 0.9f : 0.02f;
                    float out[3];
                    filmlab::renderPixel(st, cal, p, v, v, v, x, y, out);
                    const size_t o = ((size_t)y * n + x) * 3;
                    dst[o] = out[0];
                    dst[o + 1] = out[1];
                    dst[o + 2] = out[2];
                }
            filmlab::finishFrame(dst, n, n, p, st, nullptr, false);
        }
        for (int y = 0; y < n; ++y) {
            const size_t right = ((size_t)y * n + (n - 1)) * 3;
            const size_t beside = ((size_t)y * n + 9) * 3;
            far = std::max(far, (double)std::fabs(loud[right] - quiet[right]));
            near = std::max(near, (double)std::fabs(loud[beside] - quiet[beside]));
        }
        std::printf("edge,0,%.8f,%.8f\n", far, near);
    }

    // ---- shape: the print's MTF is a spatial response too, and a small kernel
    // must not reach across the frame. Same bright patch, same columns.
    {
        const FilmStock &st = kStocks[0];
        const int n = 48;
        double far = 0.0, near = 0.0;
        std::vector<float> quiet((size_t)n * n * 3), loud((size_t)n * n * 3);
        for (int variant = 0; variant < 2; ++variant) {
            filmlab::Params p = filmlab::defaultParams();
            p.textureSync = 0;
            p.prtMtfAcutance = variant ? 1.0f : 0.0f;
            p.prtMtfSoftness = 0.0f;
            p.prtMtfRadius = 2.0f;
            const filmlab::Calibration cal = filmlab::calibrate(st, p.contrast, p.push);
            std::vector<float> &dst = variant ? loud : quiet;
            for (int y = 0; y < n; ++y)
                for (int x = 0; x < n; ++x) {
                    const bool lit = x >= 2 && x < 5 && y >= n / 2 - 1 && y < n / 2 + 2;
                    const float v = lit ? 0.9f : 0.02f;
                    float out[3];
                    filmlab::renderPixel(st, cal, p, v, v, v, x, y, out);
                    const size_t o = ((size_t)y * n + x) * 3;
                    dst[o] = out[0];
                    dst[o + 1] = out[1];
                    dst[o + 2] = out[2];
                }
            filmlab::finishFrame(dst, n, n, p, st, nullptr, false);
        }
        for (int y = 0; y < n; ++y) {
            const size_t right = ((size_t)y * n + (n - 1)) * 3;
            const size_t beside = ((size_t)y * n + 6) * 3;
            far = std::max(far, (double)std::fabs(loud[right] - quiet[right]));
            near = std::max(near, (double)std::fabs(loud[beside] - quiet[beside]));
        }
        std::printf("edge_mtf,0,%.8f,%.8f\n", far, near);
    }

    return 0;
}
