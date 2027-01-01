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
#include "filmlab_lookdev.h"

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
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 21 ACES AP1
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 22 DaVinci Wide Gamut
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 23 ARRI Wide Gamut 3
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 24 Sony S-Gamut3.Cine
    {1.0f, 0.0f, 0.0f, 1.0f, 0.0f, 1.0f, 1.0f, 0.0f},   // 25 REDWideGamutRGB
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

static bool splitMatchesFullChain(const FilmStock &stock, bool syncTextures, bool spectral, bool natural = false) {
    constexpr int width = 7, height = 5;
    filmlab::Params full = filmlab::defaultParams();
    full.naturalV1 = natural;
    if (spectral) {
        full.spectral = 1;
        full.dyeSeparation = .7f;
        full.printPush = .7f;
        full.negMix[0] = -.6f;
        full.printMix[1] = .5f;
        full.printSpread[2] = .7f;
        full.negInteraction[2] = -.2f;
        full.printInteraction[0] = .4f;
    }
    full.contrast = 1.15f;
    full.exposure = 0.35f;
    full.push = 0.5f;
    full.bleach = 0.2f;
    full.grain = 0.35f;
    full.textureSync = syncTextures;
    full.prtGrain = 0.25f;
    full.prtHalationAmount = 0.15f;
    full.prtHalationThreshold = 0.1f;
    full.prtHalationRadius = 2.0f;
    full.prtMtfAcutance = 0.3f;
    full.prtMtfRadius = 2.0f;
    full.diffusionAmount = 0.1f;
    full.diffusionRadius = 2.0f;

    const auto cal = filmlab::calibrate(
        stock, full.contrast, full.push, full.devFog, full.printDensityTrimGlobal,
        full.layerGamma, full.layerDmax, full.layerSpeed, full.developerCompetition,
        full.negToeScale, full.negShoulderScale, full.negDminOffset,
        full.prtToeScale, full.prtShoulderScale, full.prtDminOffset);
    auto negative = full;
    negative.processingMode = filmlab::kModeDevelopedDensity;
    auto print = full;
    print.processingMode = filmlab::kModePrintDevelopedDensity;

    std::vector<float> direct(width * height * 3), developed(direct.size()), split(direct.size());
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t i = (y * width + x) * 3;
            float rgb[3] = {exp2f(x - 4.0f), exp2f(y - 5.0f), (x + y) * 0.08f};
            filmlab::foldMono(stock, rgb);
            filmlab::renderPixel(stock, cal, full, rgb[0], rgb[1], rgb[2], x, y, &direct[i]);
            filmlab::renderPixel(stock, cal, negative, rgb[0], rgb[1], rgb[2], x, y, &developed[i]);
        }
    }

    // Simulate the pixel transport between effects while asking for display
    // output. The negative stage must preserve its raw densities.
    // Print has its own hidden negative selector and no knowledge of the
    // preceding node's push, contrast or layer settings.
    const auto printCal = spectral ? filmlab::calibrate(stock, .8f, -1.f) : cal;
    const auto raw = developed;
    filmlab::finishFrame(developed, height, width, negative, stock);
    if (developed != raw) return false;
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t i = (y * width + x) * 3;
            filmlab::renderPixel(stock, printCal, print, developed[i], developed[i+1],
                                 developed[i+2], x, y, &split[i]);
        }
    }

    filmlab::finishFrame(direct, height, width, full, stock);
    filmlab::finishFrame(split, height, width, print, stock);
    return direct == split &&
           std::all_of(split.begin(), split.end(), [](float value) { return std::isfinite(value); });
}

static bool lookDevelopmentControls() {
    filmlab::LookDevParams params;
    float wide[3] = {4.5f, -0.1f, 0.18f};
    filmlab::applyLookDev(wide, params);
    if (wide[0] != 4.5f || wide[1] != -0.1f || wide[2] != 0.18f) return false;

    const auto near = [](float a, float b) { return std::fabs(a - b) < 1e-6f; };
    params.exposure = 1.0f;
    float patch[3] = {0.1f, 0.2f, 0.3f};
    filmlab::applyLookDev(patch, params);
    if (!near(patch[0], 0.2f) || !near(patch[1], 0.4f) || !near(patch[2], 0.6f)) return false;

    params = {};
    params.contrast = 1.5f;
    float pivot[3] = {0.18f, 0.18f, 0.18f}, bright[3] = {0.36f, 0.36f, 0.36f};
    filmlab::applyLookDev(pivot, params);
    filmlab::applyLookDev(bright, params);
    if (!near(pivot[0], 0.18f) || bright[0] <= 0.36f) return false;

    params = {};
    params.saturation = 0.0f;
    float colour[3] = {0.6f, 0.25f, 0.1f};
    filmlab::applyLookDev(colour, params);
    const float expectedLuma = 0.6f * 0.2126f + 0.25f * 0.7152f + 0.1f * 0.0722f;
    if (!near(colour[0], expectedLuma) || !near(colour[1], expectedLuma) ||
        !near(colour[2], expectedLuma)) return false;

    params = {};
    params.density = 1.0f;
    float red[3] = {0.6f, 0.0f, 0.0f}, grey[3] = {0.6f, 0.6f, 0.6f};
    filmlab::applyLookDev(red, params);
    filmlab::applyLookDev(grey, params);
    if (!near(red[0], 0.3f) || !near(grey[0], 0.6f)) return false;

    params = {};
    params.hueDensity[0] = 1.0f;
    float anchor[3] = {0.8f, 0.0f, 0.0f};
    float between[3] = {0.8f, 0.4f, 0.0f};
    float green[3] = {0.0f, 0.8f, 0.0f};
    filmlab::applyLookDev(anchor, params);
    filmlab::applyLookDev(between, params);
    filmlab::applyLookDev(green, params);
    if (!near(anchor[0], 0.4f) || !near(between[0], 0.8f * std::exp2(-0.5f)) ||
        !near(green[1], 0.8f)) return false;

    params = {};
    params.warmth = 1.0f;
    params.tint = 0.5f;
    float neutral[3] = {0.2f, 0.2f, 0.2f};
    filmlab::applyLookDev(neutral, params);
    if (!(neutral[0] > 0.2f && neutral[1] < 0.2f && neutral[2] < 0.2f)) return false;

    params = {};
    params.shadow[0] = params.midtone[1] = params.highlight[2] = 1.0f;
    float dark[3] = {0.02f, 0.02f, 0.02f};
    float mid[3] = {0.18f, 0.18f, 0.18f};
    float high[3] = {1.8f, 1.8f, 1.8f};
    filmlab::applyLookDev(dark, params);
    filmlab::applyLookDev(mid, params);
    filmlab::applyLookDev(high, params);
    return near(dark[0], 0.04f) && near(dark[1], 0.02f) &&
           near(mid[1], 0.36f) && near(mid[2], 0.18f) &&
           near(high[2], 3.6f) && near(high[0], 1.8f);
}

static bool spectralRamp(const FilmStock &stock) {
    using namespace filmlab;
    auto p = defaultParams();
    p.spectral = 1;
    p.grain = 0.f;
    const auto cal = calibrate(stock, 1.f);
    for (float separation : {0.f, 1.f}) {
        p.dyeSeparation = separation;
        float previous = -1.f;
        for (int step = -16; step <= 16; ++step) {
            const float level = .18f * exp2f(.5f * step);
            float q[3];
            renderPixel(stock, cal, p, level, level, level, 0, 0, q);
            for (float v : q)
                if (!std::isfinite(v) || (step == 0 && fabsf(v-.18f) > 2e-6f)) return false;
            const float y = .2126f*q[0] + .7152f*q[1] + .0722f*q[2];
            if (y + 1e-6f < previous) return false;
            previous = y;
        }
    }
    return true;
}

static bool negativeSpaceChecks() {
    using namespace filmlab;
    // Check both dye integrations against independent double-precision sums.
    for (int offset : {0, 6}) {
        for (int i = -16; i <= 32; ++i) {
            float d[3] = {i*.1f, i*.1f, i*.1f}, actual[3];
            transmitBands(d, actual, offset);
            if (actual[0] != actual[1] || actual[1] != actual[2]) return false;
            if (std::abs(actual[0] / std::pow(10., -double(d[0])) - 1.) > 1.e-6) return false;
            d[1] = .8f - d[0]*.25f;
            d[2] = .5f + d[0]*.6f;
            transmitBands(d, actual, offset);
            for (int c = 0; c < 3; ++c) {
                double reference = 0., magnitude = 0.;
                for (const auto &band : kBands) {
                    double depth = 0.;
                    for (int k = 0; k < 3; ++k) depth += double(d[k])*band[offset+k];
                    const double term = std::pow(10., -depth)*band[offset+3+c];
                    reference += term;
                    magnitude += std::abs(term);
                }
                if (!(std::abs(actual[c] - reference) <= 1.e-6*magnitude)) return false;
            }
        }
    }
    auto p = defaultParams();
    if (p.spectral || p.printPush != 0.f) return false;
    // Signed camera primaries must survive the input transform in spectral
    // mode. The legacy path keeps its original nonnegative RGB contract.
    float camera[] = {.15f,.7f,.12f}, legacy[3], signedRgb[3];
    decodeCameraSpace(camera, legacy, kFirstCameraSpace);
    decodeCameraSpace(camera, signedRgb, kFirstCameraSpace, true);
    if (legacy[0] != 0.f || signedRgb[0] >= 0.f || legacy[1] != signedRgb[1]) return false;
    for (float density : {0.f,.2f,1.f,3.f}) {
        const float neutral[] = {density,density,density};
        for (int offset : {0,6}) {
            float rgb[3];
            transmitBands(neutral, rgb, offset);
            for (float v : rgb)
                if (!std::isfinite(v) || fabsf(v-powf(10.f,-density)) > 2e-6f) return false;
        }
    }
    const auto &stock = kStocks[0];
    const auto cal = calibrate(stock, 1.f, 0.f);
    float base[3], changed[3];
    renderPixel(stock,cal,p,.8f,.2f,.05f,0,0,base);
    p.spectral = 1;
    renderPixel(stock,cal,p,.8f,.2f,.05f,0,0,changed);
    if (fabsf(base[0]-changed[0]) < 1e-4f) return false;

    // Check the independent layer trims before the print mixes the dyes.
    p.processingMode = kModeDevelopedDensity;
    p.grain = .5f;
    renderPixel(stock,cal,p,.3f,.2f,.1f,7,2,base);
    p.negMix[0] = -1.f;
    renderPixel(stock,cal,p,.3f,.2f,.1f,7,2,changed);
    if (base[0]==changed[0] || base[1]!=changed[1] || base[2]!=changed[2]) return false;

    std::vector<float> spot(15*15*3);
    for (int i=0; i<3; ++i) spot[(7*15+7)*3+i] = 1.f;
    auto reference = spot;
    const float spread[] = {1.f,0.f,0.f};
    halation(reference,15,15,1.f,.1f,3.f,false);
    halation(spot,15,15,1.f,.1f,3.f,false,nullptr,spread);
    if (spot[(7*15+7)*3] >= reference[(7*15+7)*3]) return false;
    for (size_t i=0; i<spot.size(); ++i)
        if (i%3 && spot[i] != reference[i]) return false;
    return true;
}

static bool naturalChecks() {
    auto p = filmlab::defaultParams();
    if (p.naturalV1) return false;
    float legacy[] = {2.f, 2.f, 2.f};
    filmlab::projectPixel(legacy, p);
    if (legacy[0] != 1.f) return false;
    p.naturalV1 = 1;
    double previous = -1.;
    for (int i=-120; i<=120; ++i) {
        const float v = .18f*exp2f(i/10.f);
        float q[] = {v,v,v};
        filmlab::projectPixel(q,p);
        const double expected = v <= .18 ? v : 1.-.82*.82/(.64+v);
        if (!(q[0] > previous && q[0] < 1.f)) return false;
        for (float c : q) if (!(std::abs(c-expected) < 3.e-7)) return false;
        previous = q[0];
    }
    float q[] = {2.f,-.1f,.3f};
    filmlab::projectPixel(q,p);
    const double y = .2126*2.-.7152*.1+.0722*.3;
    const double actual = .2126*q[0]+.7152*q[1]+.0722*q[2];
    if (!(std::abs(actual-(1.-.82*.82/(.64+y))) < 3.e-7)) return false;
    for (float c : q) if (!(c >= 0.f && c <= 1.f)) return false;
    if (std::abs((q[0]-q[1])*.4-(q[2]-q[1])*2.1) > 3.e-7) return false;
    float dark[] = {-1.f,.01f,0.f};
    filmlab::projectPixel(dark,p);
    for (float c : dark) if (c != 0.f) return false;
    p.extendedOutput = 1;
    float wide[] = {2.f,-.1f,.3f};
    filmlab::projectPixel(wide,p);
    if (!(wide[0]==2.f && wide[1]==-.1f && wide[2]==.3f)) return false;
    for (int output : {4,5}) {
        const float rgb[] = {-.5f,.1f,2.f};
        float encoded[3], decoded[3];
        filmlab::encodeTimeline(rgb,encoded,output);
        filmlab::decodeCameraSpace(encoded,decoded,9-output,true);
        for (int i=0;i<3;++i) if (!(std::abs(decoded[i]-rgb[i])<5.e-6f)) return false;
    }
    p.inputRange = 16.f;
    p.targetRange = 8.f;
    const auto cal = filmlab::calibrate(kStocks[0],1.f);
    p.processingMode = 3;
    p.saturationAware = 0.f;
    p.digitalContrast = 2.f;
    for (int extended : {0,1}) {
        p.extendedOutput = extended;
        std::vector<float> q(3);
        float source[3];
        filmlab::renderPixel(kStocks[0],cal,p,-.72f,0.f,11.52f,0,0,q.data(),source);
        if (!std::equal(q.begin(),q.end(),source)) return false;
        if (!(std::abs(q[0]+.36f)<1e-6f && q[1]==0.f && std::abs(q[2]-1.44f)<1e-6f)) return false;
        filmlab::finishFrame(q,1,1,p,kStocks[0],nullptr,false);
        if (extended) {
            if (!(std::abs(q[0]+.72f)<1e-6f && q[1]==0.f && std::abs(q[2]-11.52f)<1e-5f)) return false;
        } else for (float c : q) if (!(c>=0.f && c<=1.f)) return false;
    }
    p.processingMode = 0;
    for (int aware : {0,1}) {
        p.saturationAware = float(aware);
        float out[3], source[3];
        filmlab::renderPixel(kStocks[0],cal,p,-.72f,-.72f,-.72f,0,0,out,source);
        for (float c : source) if (!(std::abs(c+.36f) < 1e-6f)) return false;
        for (float c : out) if (!std::isfinite(c)) return false;
    }
    return true;
}

int main() {
    if (!naturalChecks()) {
        std::fprintf(stderr, "Natural v1 display check failed\n");
        return 1;
    }
    if (!negativeSpaceChecks()) {
        std::fprintf(stderr, "Digital Negative Space check failed\n");
        return 1;
    }
    {
        auto settings = filmlab::defaultParams();
        if (settings.printSaturation != 1.f) return 1;
        settings.printSaturation = 0.f;
        float rgb[] = {.5f, .2f, .1f};
        filmlab::projectPixel(rgb, settings);
        for (float v : rgb) if (fabsf(v - .25656f) > 1e-5f) return 1;
    }
    if (!lookDevelopmentControls()) {
        std::fprintf(stderr, "look development control check failed\n");
        return 1;
    }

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
        if (!spectralRamp(st)) {
            std::fprintf(stderr, "Spectral ramp failed for %s\n", st.label);
            return 1;
        }
        if (!splitMatchesFullChain(st, true, false) || !splitMatchesFullChain(st, false, false) ||
            !splitMatchesFullChain(st, true, true) || !splitMatchesFullChain(st, false, true) ||
            !splitMatchesFullChain(st, false, false, true) || !splitMatchesFullChain(st, true, true, true)) {
            std::fprintf(stderr, "developed density handoff differed for stock %d\n", s);
            return 1;
        }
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
            p.printDensityTrimGlobal = kScenarios[si][7];
            applyExtras(p, st, si);

            const filmlab::Calibration cal = filmlab::calibrate(
                st, p.contrast, p.push, p.devFog, p.printDensityTrimGlobal,
                p.layerGamma, p.layerDmax, p.layerSpeed, p.developerCompetition,
                p.negToeScale, p.negShoulderScale, p.negDminOffset,
                p.prtToeScale, p.prtShoulderScale, p.prtDminOffset);

            for (int i = 0; i < nProbes; ++i) {
                float lin[3];
                int transfer = filmlab::kTransferSrgb;
                if (si == 14) transfer = filmlab::kTransferAcescct;
                if (si >= 21) transfer = filmlab::kFirstCameraSpace + si - 21;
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
