// CHROMA core maths — the same formulas as filmlab/pipeline.py.
//
// Header-only and free of OFX, so the test harness can compile it on its own
// and compare against the Python engine. If this file and pipeline.py disagree,
// the plugin is wrong; there is no second implementation to hide behind.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstring>
#include <vector>

#include "stocks_generated.h"
#include "dye_transfer.h"
#include "dye_transfer_filmlab.h"
#ifdef FILMLAB_METAL
#include "filmlab_metal.h"
#include <cstdlib>
#endif

namespace filmlab {

constexpr float kLog2_10 = 3.321928094887362f;
constexpr float kLogFloor = 1e-8f;
constexpr float kMiddleGrey = 0.18f;

// ------------------------------------------------------------------ curve

template <typename T>
inline T logaddT(T a, T b) {
    const T m = a > b ? a : b;
    // The larger argument contributes exp(0). Keep the original addition
    // and log rounding while avoiding one exponential per soft clip.
    const T smaller = a > b ? b : a;
    return m + std::log(T(1) + std::exp(smaller - m));
}

template <typename T>
inline T softminT(T a, T b, T t) {
    if (t <= T(0)) return a < b ? a : b;
    return -t * logaddT(-a / t, -b / t);
}

template <typename T>
inline T softmaxT(T a, T b, T t) {
    if (t <= T(0)) return a > b ? a : b;
    return t * logaddT(a / t, b / t);
}

// Density for log2 exposure x. Monotone by construction: both soft clips are
// softmin/softmax of a rising line against a constant.
// Templated so the per-frame calibration can run in double while the per-pixel
// path stays in float.
template <typename T>
inline T curveT(T x, T speed, T gamma, T dmin, T dmax, T toe, T shoulder) {
    const T straight = gamma * (x - speed);
    return softmaxT(softminT(straight, dmax, shoulder), dmin, toe);
}

inline float curve(float x, float speed, float gamma, float dmin, float dmax,
                   float toe, float shoulder) {
    return curveT(x, speed, gamma, dmin, dmax, toe, shoulder);
}

// ------------------------------------------------------------------ calibration

inline double x_for_density(double target, const FilmStock &s, double speed) {
    double lo = -24.0, hi = 24.0;
    const double g = s.prtGamma, a = s.prtDmin, b = s.prtDmax, toe = s.prtToe, sh = s.prtShoulder;
    const double dLo = curveT(lo, speed, g, a, b, toe, sh);
    const double dHi = curveT(hi, speed, g, a, b, toe, sh);
    if (!(dLo < target && target < dHi)) return 0.0;
    for (int i = 0; i < 80; ++i) {
        const double mid = 0.5 * (lo + hi);
        if (curveT(mid, speed, g, a, b, toe, sh) > target)
            hi = mid;
        else
            lo = mid;
    }
    return 0.5 * (lo + hi);
}

inline double calibrate_speed(double dNeg, const FilmStock &s, double target) {
    const double xPrint = -3.321928094887362 * dNeg;
    double lo = -12.0, hi = 12.0;
    const double g = s.prtGamma, a = s.prtDmin, b = s.prtDmax, toe = s.prtToe, sh = s.prtShoulder;
    for (int i = 0; i < 60; ++i) {
        const double mid = 0.5 * (lo + hi);
        if (curveT(xPrint, mid, g, a, b, toe, sh) > target)
            lo = mid;
        else
            hi = mid;
    }
    return 0.5 * (lo + hi);
}

struct Calibration {
    float speed;
    float gain;
    float balance[3];
    float midDensity[3];
    float printAnchor;
};

// Re-solved every render. This is why the OFX plugin can offer Contrast and the
// DCTL cannot: mid-grey depends on the contrast, and the solve is per frame,
// not per pixel.
// Push or pull development, in stops. First-order model: the straight line
// steepens, the ceiling rises and the base fog lifts.
struct Development {
    float gammaScale, dmaxScale, dminLift;
};

inline Development development(float push) {
    Development d;
    d.gammaScale = 1.0f + 0.15f * push;
    d.dmaxScale = 1.0f + 0.05f * push;
    d.dminLift = 0.02f * push;
    return d;
}

inline void interimage(float m[3][3], float competition) {
    if (competition <= 0.0f) return;
    for (int r = 0; r < 3; ++r) {
        float sum = 0.0f;
        for (int c = 0; c < 3; ++c) {
            const float eye = (r == c) ? 1.0f : 0.0f;
            m[r][c] = eye + (m[r][c] - eye) * (1.0f + competition);
            sum += m[r][c];
        }
        if (sum > 0.0f)
            for (int c = 0; c < 3; ++c) m[r][c] /= sum;
    }
}

inline Calibration calibrate(const FilmStock &s, float contrast, float push = 0.0f,
                             float devFog = 0.0f, float densityTrim = 0.0f,
                             const float layerGamma[3] = nullptr,
                             const float layerDmax[3] = nullptr,
                             const float layerSpeed[3] = nullptr,
                             float competition = 0.0f,
                             float negToeScale = 1.0f, float negShoulderScale = 1.0f,
                             float negDminOffset = 0.0f,
                             float prtToeScale = 1.0f, float prtShoulderScale = 1.0f,
                             float prtDminOffset = 0.0f) {
    Calibration c{};
    const Development dev = development(push);
    // the Stock Lab trims the fitted shape; the print copy keeps the solver and
    // the render agreeing on what the print stock now is
    FilmStock ps = s;
    ps.prtToe = s.prtToe * prtToeScale;
    ps.prtShoulder = s.prtShoulder * prtShoulderScale;
    ps.prtDmin = s.prtDmin + prtDminOffset;

    double dNeg[3];
    for (int i = 0; i < 3; ++i) {
        const double sb = (i == 0 ? s.speedBalance.r : i == 1 ? s.speedBalance.g : s.speedBalance.b);
        const double trimSpeed = layerSpeed ? layerSpeed[i] : 0.0;
        const double trimGamma = layerGamma ? layerGamma[i] : 1.0;
        const double trimDmax = layerDmax ? layerDmax[i] : 1.0;
        const double x = sb + trimSpeed;
        const double g = (i == 0 ? s.negGamma.r : i == 1 ? s.negGamma.g : s.negGamma.b)
                         * contrast * dev.gammaScale * trimGamma;
        const double dmin = (i == 0 ? s.negDmin.r : i == 1 ? s.negDmin.g : s.negDmin.b)
                            + dev.dminLift + devFog + negDminOffset;
        const double dmax = (i == 0 ? s.negDmax.r : i == 1 ? s.negDmax.g : s.negDmax.b)
                            * dev.dmaxScale * trimDmax;
        const double toe = (i == 0 ? s.negToe.r : i == 1 ? s.negToe.g : s.negToe.b) * negToeScale;
        const double sh = (i == 0 ? s.negShoulder.r : i == 1 ? s.negShoulder.g
                                                             : s.negShoulder.b) * negShoulderScale;
        dNeg[i] = curveT(x, (double)s.negSpeed, g, dmin, dmax, toe, sh);
    }

    // dye crosstalk, rows already normalised by the codegen
    float mm[3][3] = {{s.m00, s.m01, s.m02}, {s.m10, s.m11, s.m12}, {s.m20, s.m21, s.m22}};
    interimage(mm, competition);
    double dMid[3];
    dMid[0] = dNeg[0] * mm[0][0] + dNeg[1] * mm[0][1] + dNeg[2] * mm[0][2];
    dMid[1] = dNeg[0] * mm[1][0] + dNeg[1] * mm[1][1] + dNeg[2] * mm[1][2];
    dMid[2] = dNeg[0] * mm[2][0] + dNeg[1] * mm[2][1] + dNeg[2] * mm[2][2];

    const double target = (double)s.printDensity + densityTrim;
    c.speed = (float)calibrate_speed(dMid[1], ps, target);
    const double xTarget = x_for_density(target, ps, c.speed);
    for (int i = 0; i < 3; ++i) c.balance[i] = (float)(xTarget + 3.321928094887362 * dMid[i]);
    // DNS carries density relative to the negative's own grey reference.
    // The print solves for its own target, independent of the camera stock.
    for (int i = 0; i < 3; ++i) c.midDensity[i] = float(dMid[i]);
    c.printAnchor = float(x_for_density(target, ps, 0.0));
    c.gain = (float)(0.18 / std::pow(10.0, -target));
    return c;
}

// ------------------------------------------------------------------ grain

inline float hash2(int x, int y, int s) {
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^
                     (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}

// Interpolate a seeded lattice in image coordinates. Normalize the weights
// so changing the grain scale does not also change its expected variance.
inline float grainSample(int x, int y, int seed, float size, int dx, int dy) {
    if (size <= 0.f || size == .8f) return hash2(x + dx, y + dy, seed) - .5f;
    const float scale = .8f / fmaxf(size, .1f);
    const float u = float(x) * scale, v = float(y) * scale;
    const int ix = int(floor(u)), iy = int(floor(v));
    const float a = u - ix, b = v - iy;
    const float w = 1.f - a, h = 1.f - b;
    const int i = ix + dx, j = iy + dy;
    const float lo = w * (hash2(i,j,seed) - .5f) + a * (hash2(i+1,j,seed) - .5f);
    const float hi = w * (hash2(i,j+1,seed) - .5f) + a * (hash2(i+1,j+1,seed) - .5f);
    return (h * lo + b * hi) / sqrtf((w*w + a*a) * (h*h + b*b));
}

constexpr float kNoiseScale = 3.4641016f;  // uniform sigma 1/sqrt(12) -> 1

// ------------------------------------------------------------------ pixel

// Float RGB handoff between the Negative and Print OFX effects. The channels
// carry developed optical densities directly, in the engine's layer order.
constexpr int kModeDevelopedDensity = 4;
constexpr int kModePrintDevelopedDensity = 5;
constexpr int kModeThreeStrip = 6;
constexpr int kModeTwoStrip = 7;
constexpr int kDyeIII = 8, kDyeIV = 9;
constexpr int kModeTechnicolorDRT = 10;

struct Params {
    int masterCurves;
    int responseMask;
    float response[36]; // negative sensitivity, dye, then print sensitivity, dye
    float knots[54]; // negative then print, nine offsets per RGB layer
    int spectral;
    int naturalV1;
    int extendedOutput;
    float dyeSeparation;
    float printPush;
    float negMix[3], printMix[3];   // grain trims, zero is stock response
    float negSpread[3], printSpread[3]; // halation radius offsets in stops
    float negInteraction[3], printInteraction[3];
    float printSaturation;  // linear-light colour around projected luminance
    int preserveNegatives;  // when 1, negative RGB values survive into the film chain
    float exposure;      // stops
    float contrast;
    float push;          // development, in stops
    float bleach;        // 0..1, retained silver
    float amount;        // 0..1 blend of the look over the source
    float printer[3];
    float printerPower;  // the whole print light, added to every channel
    float saturation;
    // negative grain group
    float grain;
    float grainSize;
    float grainDensity;  // how much grain follows density
    int seed;
    float wb[3];
    float printBalance[3];
    float devFog;
    float printDensityTrimGlobal;  // global print aim trim (stops), used by calibrate()
    float silverTone;
    float layerSpeed[3];
    float layerGamma[3];
    float layerDmax[3];
    float halationWeights[3];   // negative halation weights
    float printerPoints[3];   // 25 = neutral, 1 point = 1/12 stop
    float printerCal[3];
    float lampCeiling;       // how far one printer valve opens, in points
    float ceilingSoftness;
    float screenBase;         // print base density floor
    float inputRange, targetRange, conditionPivot;
    float saturationAware;    // 0 rescales per layer, 1 rescales luminance
    float mtfAcutance, mtfSoftness, mtfRadius;
    float mtfPressure;        // master strength for both MTF stages
    float negToeScale;        // Stock Lab: shape trims against the datasheet fit
    float negShoulderScale;
    float negDminOffset;
    float prtToeScale;
    float prtShoulderScale;
    float prtDminOffset;
    float diffusionAmount;    // optical diffusion: a wide neutral blur mixed in
    float diffusionRadius;
    float digitalContrast;    // the digital path's own contrast
    float digitalPivot;
    int processingMode;   // 0 full, 1 negative preview, 2 legacy print, 3 digital, 4/5 split
    float antiHalation;
    float grainColour;
    float highlightSoftness;
    float naturalShoulder;
    float skinBalance;
    float shadowDetail;
    float filmFilter[3];    // gains applied in front of the film
    float projectorPower;
    float projectorLight[3];
    float outputBlack;
    float blueYellow;
    float developerCompetition;
    float bleachBias[3];
    float midtoneExpansion;
    float chromaExpansion;

    // ---- advanced photochemical controls
    // Negative response: per-layer sensitivity gain around the stock curve.
    float negResponse[3];         // 1.0 = stock, >1 increases, <1 decreases
    // Print response: per-layer sensitivity gain around the print curve.
    float prtResponse[3];         // 1.0 = stock
    // Colour compression: rolls saturated highlights toward luminance in print density.
    float colourCompression;      // 0..1, 0 = off
    // Exposure-dependent saturation: saturation that varies with exposure level.
    float expDepSaturation;       // 0..1, 0 = off
    // Colour crossover: characteristic hue shifts in highlights and shadows.
    float highlightCrossover[3];  // RGB offsets in highlights (stops of density)
    float shadowCrossover[3];     // RGB offsets in shadows (stops of density)
    // Photochemical highlight response: highlight rolloff shape beyond natural shoulder.
    float highlightResponse;      // 0..1, additional highlight roll-off
    // Photochemical shadow response: shadow lift shape in the toe.
    float shadowResponse;         // 0..1, additional shadow lift
    // Tonal shaping: master contrast pivot for the negative curve.
    float tonalPivot;             // log2 exposure pivot for tonal contrast
    float tonalContrast;          // contrast scale around pivot, 1.0 = neutral

    // ---- print texture group. The negative's set is the block above, under the
    // names it has always had; the print gets its own, and `textureSync` (the
    // default) means one texture set, applied in the negative.
    float prtBleach;              // retained silver in the print
    float prtGrain;               // in print density
    float prtGrainSize;
    float prtGrainDensity;
    float prtGrainColour;
    int prtSeed;
    float prtHalationAmount;      // on print transmittance, in finishFrame
    float prtHalationRadius;
    float prtHalationThreshold;
    float prtHalationWeights[3];
    // light wrap: a second, wider, tinted glow on scene light (Genesis's Light
    // Wrap Halation). Applied by the caller with halation(), like the negative's
    // own bleed, because it is the same maths with a colour instead of weights.
    float lightWrapAmount;
    float lightWrapRadius;
    float lightWrapThreshold;
    float lightWrapColour[3];
    float prtMtfAcutance;         // the print's own modulation response
    float prtMtfSoftness;
    float prtMtfRadius;
    float lightResponse;         // optional scene response, zero preserves v1
    int splitTransferMode;       // 0 ordinary stock, 8 or 9 matrix densities
    float recordTrim[3];         // exposure of each captured record in stops
    float transferDensity;       // neutral log10 density adjustment
    float transferChroma = 1.f;        // scale channel differences in optical density
    // --- Advanced dye transfer controls (Process III/IV only) ---
    float recordSeparation = 0.0f;          // 0..1: blend capture matrix toward diagonal
    float recordContrast[3] = {1.0f, 1.0f, 1.0f}; // per-record contrast/gamma (3-strip: R,G,B)
    float dyePurity = 0.0f;                 // 0..1: reduce crossover in print absorption
    float densitySaturation = 0.0f;         // 0..1: density-dependent saturation modulation
    float shadowSeparation = 0.0f;          // 0..1: expand colour separation in shadows
    float highlightCompression = 0.0f;      // 0..1: compress colour separation in highlights
    float neutralLock = 0.0f;               // 0..1: force neutral axis through development
    float printDensityTrim[3] = {0.0f, 0.0f, 0.0f}; // per-channel print density trim (stops)
    float gamutContain = 0.0f;              // 0..1: soft clip out-of-gamut densities
    // Two-strip advanced controls
    float dyeStrength = 1.0f;               // 0..2: overall dye separation strength (two-strip)
    float crossBleed = 0.0f;                // 0..1: inter-dye contamination (two-strip)
    float recordBalance = 0.0f;             // stops: red-orange vs blue-green balance (two-strip)
    float recordContrastBG = 1.0f;          // two-strip: blue-green record contrast
    int textureSync;              // 1 = mirror the negative, i.e. one stage
};

// A neutral parameter set. Zero-initialising Params is wrong: `amount` would be
// 0, which makes the chain a passthrough, and printerPoints of 0 is +2 stops.
inline Params defaultParams() {
    Params p{};
    p.transferChroma = 1.f;
    p.printSaturation = 1.0f;
    p.contrast = 1.0f;
    p.amount = 1.0f;
    p.saturation = 1.0f;
    p.preserveNegatives = 0;
    p.printerPower = 0.0f;
    p.grainSize = 0.8f;
    p.grainDensity = 1.0f;
    p.grainColour = 0.35f;
    p.wb[0] = p.wb[1] = p.wb[2] = 1.0f;
    p.printerPoints[0] = p.printerPoints[1] = p.printerPoints[2] = 25.0f;
    p.printerCal[0] = p.printerCal[1] = p.printerCal[2] = 25.0f;
    p.lampCeiling = 50.0f;
    p.ceilingSoftness = 0.5f;
    p.conditionPivot = 0.18f;
    p.saturationAware = 1.0f;
    p.mtfRadius = 1.2f;
    p.mtfPressure = 1.0f;
    p.negToeScale = 1.0f;
    p.negShoulderScale = 1.0f;
    p.negDminOffset = 0.0f;
    p.prtToeScale = 1.0f;
    p.prtShoulderScale = 1.0f;
    p.prtDminOffset = 0.0f;
    p.diffusionAmount = 0.0f;
    p.diffusionRadius = 40.0f;
    p.digitalContrast = 1.0f;
    p.digitalPivot = 0.18f;
    p.highlightSoftness = 0.35f;
    p.layerGamma[0] = p.layerGamma[1] = p.layerGamma[2] = 1.0f;
    p.layerDmax[0] = p.layerDmax[1] = p.layerDmax[2] = 1.0f;
    p.halationWeights[0] = 1.0f;
    p.halationWeights[1] = 0.55f;
    p.halationWeights[2] = 0.25f;
    p.filmFilter[0] = p.filmFilter[1] = p.filmFilter[2] = 1.0f;
    p.projectorPower = 1.0f;
    p.projectorLight[0] = p.projectorLight[1] = p.projectorLight[2] = 1.0f;
    p.developerCompetition = 0.0f;
    p.bleachBias[0] = p.bleachBias[1] = p.bleachBias[2] = 1.0f;
    p.midtoneExpansion = 0.0f;
    p.chromaExpansion = 0.0f;
    p.printDensityTrimGlobal = 0.0f;
    // advanced photochemical controls
    p.negResponse[0] = p.negResponse[1] = p.negResponse[2] = 1.0f;
    p.prtResponse[0] = p.prtResponse[1] = p.prtResponse[2] = 1.0f;
    p.colourCompression = 0.0f;
    p.expDepSaturation = 0.0f;
    p.highlightCrossover[0] = p.highlightCrossover[1] = p.highlightCrossover[2] = 0.0f;
    p.shadowCrossover[0] = p.shadowCrossover[1] = p.shadowCrossover[2] = 0.0f;
    p.highlightResponse = 0.0f;
    p.shadowResponse = 0.0f;
    p.tonalPivot = 0.0f;  // log2(0.18) = -2.47, but 0 means "use mid-grey"
    p.tonalContrast = 1.0f;
    // print texture off until asked for, so a caller that ignores the new fields
    // renders exactly what it rendered before 3.0
    p.prtBleach = 0.0f;
    p.prtGrain = 0.0f;
    p.prtGrainSize = 0.8f;
    p.prtGrainDensity = 1.0f;
    p.prtGrainColour = 0.35f;
    p.prtSeed = 1;
    p.prtHalationAmount = 0.0f;
    p.prtHalationRadius = 9.0f;
    p.prtHalationThreshold = 0.55f;
    p.prtHalationWeights[0] = 1.0f;
    p.prtHalationWeights[1] = 0.55f;
    p.prtHalationWeights[2] = 0.25f;
    p.lightWrapAmount = 0.0f;
    p.lightWrapRadius = 28.0f;
    p.lightWrapThreshold = 0.55f;
    p.lightWrapColour[0] = 1.0f;
    p.lightWrapColour[1] = 0.85f;
    p.lightWrapColour[2] = 0.65f;
    p.prtMtfAcutance = 0.0f;
    p.prtMtfSoftness = 0.0f;
    p.prtMtfRadius = 1.2f;
    p.textureSync = 1;
    // Advanced dye transfer defaults (zero = identity/no-op)
    p.recordSeparation = 0.0f;
    p.recordContrast[0] = p.recordContrast[1] = p.recordContrast[2] = 1.0f;
    p.dyePurity = 0.0f;
    p.densitySaturation = 0.0f;
    p.shadowSeparation = 0.0f;
    p.highlightCompression = 0.0f;
    p.neutralLock = 0.0f;
    p.printDensityTrim[0] = p.printDensityTrim[1] = p.printDensityTrim[2] = 0.0f;
    p.gamutContain = 0.0f;
    // Two-strip advanced controls
    p.dyeStrength = 1.0f;
    p.crossBleed = 0.0f;
    p.recordBalance = 0.0f;
    p.recordContrastBG = 1.0f;
    return p;
}

inline void srgbToLinear(const float *in, float *out, int n) {
    for (int i = 0; i < n; ++i) {
        const float v = in[i];
        out[i] = v <= 0.04045f ? v / 12.92f : powf((fmaxf(v + 0.055f, 0.0f)) / 1.055f, 2.4f);
    }
}

// Input transfers. The chain wants scene light; a host may hand over any of
// these. DaVinci Intermediate constants are Blackmagic's published pair, ACEScct
// is ACES S-2016-001, so both are reproducible from their specifications rather
// than fitted.
constexpr int kTransferSrgb = 0;
constexpr int kTransferLinear = 1;
constexpr int kTransferAcescct = 2;
constexpr int kTransferDavinciIntermediate = 3;

inline float acescctToLinear(float v) {
    if (v <= 0.155251141552511f) return (v - 0.0729055341958355f) / 10.5402377416545f;
    return powf(2.0f, v * 17.52f - 9.72f);
}

inline float davinciIntermediateToLinear(float v) {
    if (v > 0.02740668f) return powf(2.0f, v / 0.07329248f - 7.0f) - 0.0075f;
    return v / 10.44426855f;
}

// Camera-space choices follow the four legacy transfer-only choices.
constexpr int kFirstCameraSpace = 4;
constexpr int kCameraSpaceCount = 10;

inline void decodeCameraSpace(const float *in, float *out, int transfer, bool signedInput = false) {
    // Matrices derived from the published primaries in filmlab/spaces.py.
    constexpr float matrices[kCameraSpaceCount][3][3] = {
        {{1.705050000f, -0.621790000f, -0.083260000f},
         {-0.130260000f, 1.140800000f, -0.010550000f},
         {-0.024000000f, -0.128970000f, 1.152970000f}},
        {{1.940685653f, -0.653172027f, -0.287513627f},
         {-0.172692464f, 1.226885779f, -0.054193315f},
         {-0.124232305f, -0.259488005f, 1.383720310f}},
        {{1.712076571f, -0.403636250f, -0.308440321f},
         {-0.074698105f, 1.002627256f, 0.072070850f},
         {-0.022335240f, -0.170498961f, 1.192834202f}},
        {{1.750903332f, -0.395321158f, -0.355582174f},
         {-0.192116493f, 1.037774588f, 0.154341905f},
         {-0.047821670f, -0.143391560f, 1.191213230f}},
        {{1.981976018f, -0.900431837f, -0.081544181f},
         {-0.178143182f, 1.500468358f, -0.322325176f},
         {-0.101795966f, -0.535263459f, 1.637059425f}},
        // V-Log, F-Log, F-Log2, D-Log, Apple Log (Rec.2020 -> Rec.709 / identity fallback)
        {{1.66049100f, -0.58764114f, -0.07284986f},
         {-0.12455047f, 1.13289990f, -0.00834942f},
         {-0.01815076f, -0.10057890f, 1.11872966f}},
        {{1.66049100f, -0.58764114f, -0.07284986f},
         {-0.12455047f, 1.13289990f, -0.00834942f},
         {-0.01815076f, -0.10057890f, 1.11872966f}},
        {{1.66049100f, -0.58764114f, -0.07284986f},
         {-0.12455047f, 1.13289990f, -0.00834942f},
         {-0.01815076f, -0.10057890f, 1.11872966f}},
        {{1.66049100f, -0.58764114f, -0.07284986f},
         {-0.12455047f, 1.13289990f, -0.00834942f},
         {-0.01815076f, -0.10057890f, 1.11872966f}},
        {{1.66049100f, -0.58764114f, -0.07284986f},
         {-0.12455047f, 1.13289990f, -0.00834942f},
         {-0.01815076f, -0.10057890f, 1.11872966f}}
    };
    float linear[3];
    for (int c = 0; c < 3; ++c) {
        const float v = signedInput ? in[c] : std::max(0.0f, in[c]);
        float decoded;
        switch (transfer - kFirstCameraSpace) {
        case 0:
            decoded = acescctToLinear(v);
            break;
        case 1:
            decoded = davinciIntermediateToLinear(v);
            break;
        case 2:
            decoded = v > 0.149657834105f
                ? (powf(10.0f, (v - 0.385537f) / 0.247190f) - 0.052272f) / 5.555556f
                : (v - 0.092809f) / 5.367655f;
            break;
        case 3: {
            const float code = v * 1023.0f;
            decoded = code >= 171.2102946929f
                ? powf(10.0f, (code - 420.0f) / 261.5f) * 0.19f - 0.01f
                : (code - 95.0f) * (0.01125f / (171.2102946929f - 95.0f));
            break;
        }
        case 4:
            decoded = expm1f(v * (2.302585093f / 0.224282f)) / 155.975327f - 0.01f;
            break;
        case 5:
            decoded = v < 0.181f ? (v - 0.125f) / 5.6f : powf(10.0f, (v - 0.598206f) / 0.241514f) - 0.00873f;
            break;
        case 6:
            decoded = v < 0.100537775f ? (v - 0.092864f) / 8.735631f : powf(10.0f, (v - 0.790453f) / 0.344676f) / 0.555556f - 0.009468f / 0.555556f;
            break;
        case 7:
            decoded = v < 0.100686685f ? (v - 0.092864f) / 8.799461f : powf(10.0f, (v - 0.384316f) / 0.245281f) / 5.555556f - 0.064829f / 5.555556f;
            break;
        case 8:
            decoded = v <= 0.14f ? (v - 0.0929f) / 6.025f : (powf(10.0f, 3.89616f * v - 2.27752f) - 0.0108f) / 0.9892f;
            break;
        default: {
            const float pt = 47.28711236f * (0.01f + 0.05641088f) * (0.01f + 0.05641088f);
            decoded = v >= pt ? powf(2.0f, (v - 0.69336945f) / 0.08550479f) - 0.00964052f
                : (v >= 0.0f ? sqrtf(v / 47.28711236f) - 0.05641088f : -0.05641088f);
            break;
        }
        }
        linear[c] = signedInput ? decoded : std::max(0.0f, decoded);
    }
    const auto &matrix = matrices[transfer - kFirstCameraSpace];
    for (int c = 0; c < 3; ++c) {
        const float v = matrix[c][0]*linear[0] + matrix[c][1]*linear[1] + matrix[c][2]*linear[2];
        out[c] = signedInput ? v : std::max(0.0f, v);
    }
}

// outputEncoding indices 0..2 retain the original OFX contract.
// Inverse matrices of decodeCameraSpace, applied before log encoding.
inline void encodeTimeline(const float *rgb, float *out, int output) {
    if (output == 3) {
        for (int c = 0; c < 3; ++c)
            out[c] = powf(std::max(0.f, rgb[c]), 1.f / 2.4f);
        return;
    }
    if (output == 7) {
        // Rec.2100 PQ (ST 2084): Rec.709 linear (1.0 = 100 nits) -> Rec.2020 -> ST 2084
        constexpr float rec709To2020[3][3] = {
            {0.62740391f, 0.32928304f, 0.04331307f},
            {0.06909729f, 0.91954040f, 0.01136232f},
            {0.01639144f, 0.08801331f, 0.89559525f}
        };
        const float m1 = 2610.f / 16384.f, m2 = 2523.f / 32.f;
        const float c1 = 3424.f / 4096.f, c2 = 2413.f / 4096.f * 32.f, c3 = 2392.f / 4096.f * 32.f;
        for (int c = 0; c < 3; ++c) {
            const float v = std::max(0.f, rec709To2020[c][0]*rgb[0] + rec709To2020[c][1]*rgb[1] + rec709To2020[c][2]*rgb[2]);
            const float y = powf((v * 100.f) / 10000.f, m1);
            out[c] = powf((c1 + c2 * y) / (1.f + c3 * y), m2);
        }
        return;
    }
    if (output == 8) {
        // ARRI LogC4: Rec.709 linear -> AWG4 -> LogC4
        constexpr float rec709ToAwg4[3][3] = {
            {0.562070f, 0.312572f, 0.125358f},
            {0.065995f, 0.880684f, 0.053321f},
            {0.015615f, 0.106655f, 0.877730f}
        };
        const float a = 2231.8263090676883f, b = 0.9071358748778103f, c = 0.09286412512218964f;
        const float s = 0.1135972086105891f, t = -0.01805699611991131f;
        for (int i = 0; i < 3; ++i) {
            const float v = rec709ToAwg4[i][0]*rgb[0] + rec709ToAwg4[i][1]*rgb[1] + rec709ToAwg4[i][2]*rgb[2];
            out[i] = v >= t ? (log2f(std::max(a * v + 64.f, kLogFloor)) - 6.f) / 14.f * b + c : (v - t) / s;
        }
        return;
    }
    constexpr float matrices[2][3][3] = {
        {{0.55197209f, 0.32077436f, 0.12725355f},
         {0.08055003f, 0.86869082f, 0.05075915f},
         {0.06466230f, 0.19170448f, 0.74363322f}},
        {{0.61309848f, 0.33952419f, 0.04738073f},
         {0.07019608f, 0.91635904f, 0.01345405f},
         {0.02061420f, 0.10957042f, 0.86981648f}}
    };
    const auto &matrix = matrices[output == 5];
    for (int c = 0; c < 3; ++c) {
        const auto &row = matrix[c];
        const float v = row[0]*rgb[0] + row[1]*rgb[1] + row[2]*rgb[2];
        if (output == 4)
            out[c] = v <= 0.00262409f ? v * 10.44426855f
                : (log2f(v + 0.0075f) + 7.f) * 0.07329248f;
        else
            out[c] = v <= 0.0078125f ? 10.54023774f*v + 0.072905534f
                : (log2f(v) + 9.72f) / 17.52f;
    }
}

// Shared in-place timeline transforms for optics, look development and film.
// AP0 -> AP1 from ACES chromaticities, then the same D60 adaptation used above.
// Keep signed components and headroom up to the physical exposure boundary.
inline void convertAP0(float *rgb, bool inverse) {
    constexpr float transforms[2][3][3] = {
        {{2.52168457f,-1.13412825f,-.38755632f},
         {-.27648753f,1.37272810f,-.09624057f},
         {-.01537313f,-.15297732f,1.16835045f}},
        {{.43963383f,.38298642f,.17737974f},
         {.08977838f,.81343584f,.09678578f},
         {.01753978f,.11154610f,.87091412f}}
    };
    const float r = rgb[0], g = rgb[1], b = rgb[2];
    for (int i = 0; i < 3; ++i) {
        const auto &row = transforms[inverse][i];
        rgb[i] = row[0]*r + row[1]*g + row[2]*b;
    }
}

inline void decodeWorking(float *rgb, int mode) {
    if (mode == 7) convertAP0(rgb, false);
    else if (mode == 5 || mode == 6) decodeCameraSpace(rgb, rgb, mode - 1, true);
}

inline void encodeWorking(float *rgb, int mode) {
    if (mode == 7) convertAP0(rgb, true);
    else if (mode == 5 || mode == 6) {
        const float input[3] = {rgb[0], rgb[1], rgb[2]};
        encodeTimeline(input, rgb, mode == 5 ? 5 : 4);
    }
}

inline void decodeTransfer(const float *in, float *out, int n, int transfer) {
    if (n == 3 && transfer >= kFirstCameraSpace &&
        transfer < kFirstCameraSpace + kCameraSpaceCount) {
        decodeCameraSpace(in, out, transfer);
    } else if (transfer == kTransferLinear) {
        for (int i = 0; i < n; ++i) out[i] = in[i];
    } else if (transfer == kTransferAcescct) {
        for (int i = 0; i < n; ++i) out[i] = acescctToLinear(in[i]);
    } else if (transfer == kTransferDavinciIntermediate) {
        for (int i = 0; i < n; ++i) out[i] = davinciIntermediateToLinear(in[i]);
    } else {
        srgbToLinear(in, out, n);
    }
}

inline void linearToSrgb(const float *in, float *out, int n) {
    for (int i = 0; i < n; ++i) {
        float v = in[i];
        if (v < 0.0f) v = 0.0f;
        out[i] = v <= 0.0031308f ? v * 12.92f : 1.055f * powf(v, 1.0f / 2.4f) - 0.055f;
    }
}

// Roll saturated highlights toward luminance instead of clipping them. A hard
// clip shifts hue: the highest channel stays while the others are cut, so reds
// drift orange and skin goes pink.
inline void softHighlight(float *rgb, float softness) {
    if (softness <= 0.0f) {
        for (int i = 0; i < 3; ++i) rgb[i] = rgb[i] < 0.0f ? 0.0f : (rgb[i] > 1.0f ? 1.0f : rgb[i]);
        return;
    }
    const float y = 0.2126f * rgb[0] + 0.7152f * rgb[1] + 0.0722f * rgb[2];
    const float start = 1.0f - 0.5f * softness;
    const float m = fmaxf(rgb[0], fmaxf(rgb[1], rgb[2]));
    float over = (m - start) / fmaxf(1.0f - start, 1e-6f);
    over = over < 0.0f ? 0.0f : (over > 1.0f ? 1.0f : over);
    const float k = over * softness;
    for (int i = 0; i < 3; ++i) {
        rgb[i] += (y - rgb[i]) * k;
        rgb[i] = rgb[i] < 0.0f ? 0.0f : (rgb[i] > 1.0f ? 1.0f : rgb[i]);
    }
}

// Natural v1 maps only display-bound light. Preserve the Rec.709
// luminance axis, then shorten the chroma vector until it fits the RGB cube.
inline void naturalDisplay(float *q, float shoulder, float skin, float shadows) {
    const float y = .2126f*q[0] + .7152f*q[1] + .0722f*q[2];
    if (!(y > 0.f)) {
        q[0] = q[1] = q[2] = 0.f;
        return;
    }
    const float t = y - .18f;
    // Keep the original slope at middle grey. Only lower the display ceiling.
    const float span = .82f - .32f * shoulder;
    const float mapped = t > 0.f ? .18f + span*t/(span+t) : y;
    // A bounded toe lift with a fixed black point. Fade well before middle grey.
    float target = mapped;
    if (shadows > 0.f && y < .18f) {
        const float fade = 1.f - y/.18f;
        target += shadows * .018f * y/(.006f+y) * fade*fade;
    }
    // A broad, continuous warm-colour weight, not a face detector. Correct
    // red/pink bias in proportion to chroma while preserving luminance.
    const float rb = q[0]-q[2];
    if (skin > 0.f && rb > 0.f) {
        const float axis = (q[1]-q[2]) / rb;
        const float hue = (axis-.14f) / .46f;
        const float sat = rb/y;
        if (hue > -1.f && hue < 1.f && sat < 2.8f) {
            const float h = 1.f-hue*hue;
            const float c = sat/2.8f;
            const float w = skin*h*h*(1.f-c*c)*(1.f-c*c);
            const float delta = w * (.27f-axis) * rb * .72f;
            q[0] -= .7152f*delta;
            q[1] += .2848f*delta;
            q[2] -= .7152f*delta;
        }
    }
    const float gain = target/y;
    float fit = 1.f;
    for (int i=0; i<3; ++i) {
        q[i] *= gain;
        if (q[i] < 0.f) {
            const float limit = target/(target-q[i]);
            if (limit < fit) fit = limit;
        } else if (q[i] > 1.f) {
            const float limit = (1.f-target)/(q[i]-target);
            if (limit < fit) fit = limit;
        }
    }
    if (fit < 1.f) {
        for (int i=0; i<3; ++i) {
            const float v = target + fit*(q[i]-target);
            q[i] = v < 0.f ? 0.f : (v > 1.f ? 1.f : v);
        }
    }
}

// ---------------------------------------------------------------- bit depth
// OFX hands over the host's native depth. Declaring Float/Short/Byte support
// means all three must be read correctly: a float-only reader turns 8-bit
// footage into noise, which is most clips on a real timeline.

constexpr int kDepthByte = 1;
constexpr int kDepthShort = 2;
constexpr int kDepthFloat = 4;

inline float unpackChan(const char *row, int i, int depth) {
    if (depth == kDepthByte) return ((const unsigned char *)row)[i] * (1.0f / 255.0f);
    if (depth == kDepthShort) return ((const unsigned short *)row)[i] * (1.0f / 65535.0f);
    return ((const float *)row)[i];
}

inline void packChan(char *row, int i, int depth, float v) {
    if (depth == kDepthByte) {
        v = v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
        ((unsigned char *)row)[i] = (unsigned char)(v * 255.0f + 0.5f);
    } else if (depth == kDepthShort) {
        v = v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
        ((unsigned short *)row)[i] = (unsigned short)(v * 65535.0f + 0.5f);
    } else {
        ((float *)row)[i] = v;
    }
}

// Lab printer points -> stops of print exposure. A higher point is more light,
// which prints denser and darker: the direction the README and the guide state.
#include "dns_tables.h"

// Beer-Lambert transmission through three overlapping dye layers. The first
// pass exposes print layers. The second observes the developed print under D65.
// A common density adds a neutral attenuation at every wavelength.
// Apply print timing only after separation so a two-record image cannot
// recover a third component from the original scene. Preserve legacy bits.
inline void timeTransfer(float *v, const Params &p) {
    if (p.transferDensity==0.f && p.transferChroma==1.f) return;
    float d[3];
    for(int c=0;c<3;++c)d[c]=-log2f(fmaxf(v[c], kLogFloor));
    const float mean=.2126f*d[0]+.7152f*d[1]+.0722f*d[2];
    for(int c=0;c<3;++c){
        const float adjusted=mean+p.transferChroma*(d[c]-mean)+p.transferDensity*kLog2_10;
        v[c]=exp2f(-fmaxf(0.f,adjusted));
    }
}

inline void transmitBands(const float *density, float *result, int offset) {
    // Both illuminants are normalised. Equal densities have one exact
    // transmittance, including grey calibration and monochrome pixels.
    if (density[0] == density[1] && density[1] == density[2]) {
        result[0] = result[1] = result[2] = exp2f(-kLog2_10 * density[0]);
        return;
    }
    // Metal evaluates four wavelengths per vector. The CPU widens the
    // integration to FP64 to preserve weak channels under cancellation.
#ifdef __METAL_VERSION__
    float4 r(0.f), g(0.f), b(0.f);
    for (int j = 0; j < 80; j += 4) {
        float4 d, wr, wg, wb;
        for (int i = 0; i < 4; ++i) {
            d[i] = density[0]*kBands[j+i][offset] + density[1]*kBands[j+i][offset+1]
                 + density[2]*kBands[j+i][offset+2];
            wr[i] = kBands[j+i][offset+3];
            wg[i] = kBands[j+i][offset+4];
            wb[i] = kBands[j+i][offset+5];
        }
        const float4 t = precise::exp2(-kLog2_10 * d);
        r += t*wr; g += t*wg; b += t*wb;
    }
    const float last = exp2f(-kLog2_10 * (density[0]*kBands[80][offset]
                     + density[1]*kBands[80][offset+1] + density[2]*kBands[80][offset+2]));
    result[0] = (r.x+r.y) + (r.z+r.w) + last*kBands[80][offset+3];
    result[1] = (g.x+g.y) + (g.z+g.w) + last*kBands[80][offset+4];
    result[2] = (b.x+b.y) + (b.z+b.w) + last*kBands[80][offset+5];
#else
    double r = 0., g = 0., b = 0.;
    for (int j = 0; j < 81; ++j) {
        const float d = density[0]*kBands[j][offset] + density[1]*kBands[j][offset+1]
                      + density[2]*kBands[j][offset+2];
        const double t = exp2f(-kLog2_10 * d);
        r += t*kBands[j][offset+3];
        g += t*kBands[j][offset+4];
        b += t*kBands[j][offset+5];
    }
    result[0] = float(r); result[1] = float(g); result[2] = float(b);
#endif
}

inline void stockResponse(const Params &p, int index, float *rgb) {
    const float r=rgb[0], g=rgb[1], b=rgb[2];
    for (int c=0;c<3;++c) {
        const int k=index*9+c*3;
        rgb[c]=fmaxf(kLogFloor,rgb[c]+r*p.response[k]+g*p.response[k+1]+b*p.response[k+2]);
    }
}

// Same shape-preserving cubic as curve.adjust_density. Read constant
// parameter memory directly so the generated Metal kernel needs no copies.
inline float masterDensity(const Params &p, int base, float x, float extent, float density) {
    float raw = (x + extent) * (4.f / extent);
    float u = raw > 0.f ? (raw < 8.f ? raw : 8.f) : 0.f;
    int i = u >= 8.f ? 7 : int(u);
    int j = base + i;
    float t = u - float(i);
    float d = p.knots[j+1] - p.knots[j];
    float left = i ? p.knots[j] - p.knots[j-1] : 0.f;
    float right = i < 7 ? p.knots[j+2] - p.knots[j+1] : 0.f;
    float m = left*d > 0.f ? 2.f*left*d / (left+d) : 0.f;
    float n = right*d > 0.f ? 2.f*right*d / (right+d) : 0.f;
    float a = m+n-2.f*d;
    float delta = p.knots[j] + t*(m + t*(d-m-a + t*a));
    return fmaxf(0.f, density + delta);
}

inline float printerStops(float points) { return (points - 25.0f) / 12.0f; }

// Map the scene's stops into the stock's window before exposure.
inline float conditionExposure(float v, float inputRange, float targetRange, float pivot) {
    if (inputRange <= 0.0f || targetRange <= 0.0f) return v;
    const float scale = targetRange / inputRange;
    const float x = log2f(fmaxf(v, kLogFloor) / pivot) * scale;
    return pivot * exp2f(x);
}

// A monochrome stock has one emulsion: fold the input to its luminance. This
// belongs to the caller, not to renderPixel, because the texture passes run
// between the fold and the curve and must see the folded value (a tinted light
// wrap on a B&W frame would otherwise be folded away again).
inline void foldMono(const FilmStock &s, float *rgb) {
    if (!s.monochrome) return;
    const float y = rgb[0] * 0.2126f + rgb[1] * 0.7152f + rgb[2] * 0.0722f;
    rgb[0] = rgb[1] = rgb[2] = y;
}

inline void printDevelopedDensity(const FilmStock &s, const Calibration &c,
                                  const Params &p, const float *dm,
                                  int px, int py, float *out) {
    // one white lamp split into three valves: excess past the ceiling spills
    // into the other two channels, so a pinched light rolls toward white
    float lights3[3];
    const float ceilingStops = (p.lampCeiling - 25.0f) / 12.0f;
    const float soft = p.ceilingSoftness < 0.0f ? 0.0f : (p.ceilingSoftness > 0.9f ? 0.9f : p.ceilingSoftness);
    float spill = 0.0f;
    for (int i = 0; i < 3; ++i) {
        const float raw = p.printer[i] + p.printerPower
                          + printerStops(p.printerPoints[i]) + printerStops(p.printerCal[i]);
        const float clipped = soft <= 0.0f
            ? (raw < ceilingStops ? raw : ceilingStops)
            : -soft * logaddT(-raw / soft, -ceilingStops / soft);
        lights3[i] = clipped;
        spill += raw - clipped;
    }
    spill /= 3.0f;

    float transmitted[3];
    if (p.spectral) transmitBands(dm, transmitted, 0);
    float dp[3], exposure[3];
    for (int i = 0; i < 3; ++i) {
        const float lights = lights3[i] + spill;
        exposure[i] = (p.spectral ? log2f(fmaxf(transmitted[i], kLogFloor)) + c.printAnchor + lights
                                     : -kLog2_10 * dm[i] + lights + c.balance[i]) + p.printBalance[i];
    }
    if (p.responseMask & 4) {
        for (int i=0;i<3;++i) exposure[i]=exp2f(exposure[i]);
        stockResponse(p,2,exposure);
        for (int i=0;i<3;++i) exposure[i]=log2f(exposure[i]);
    }
    for (int i=0;i<3;++i) {
        const float xp=exposure[i];
        const float dminEff = s.prtDmin + p.screenBase + p.prtDminOffset;
        dp[i] = curve(xp, p.spectral ? 0.f : c.speed, s.prtGamma, dminEff, s.prtDmax,
                      s.prtToe * p.prtToeScale, s.prtShoulder * p.prtShoulderScale);
        if (p.masterCurves) dp[i] = masterDensity(p, 27+9*i, xp, 3.f, dp[i]);
    }

    // Print response: per-layer sensitivity gain around the print curve
    for (int i = 0; i < 3; ++i) {
        if (p.prtResponse[i] != 1.0f) {
            const float span = fmaxf(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            const float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            const float gain = p.prtResponse[i];
            dp[i] += (gain - 1.0f) * span * 0.3f * (1.0f - t * t);
        }
    }

    // Photochemical shadow response: additional toe lift
    if (p.shadowResponse > 0.0f) {
        for (int i = 0; i < 3; ++i) {
            const float span = fmaxf(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            // Stronger in shadows (low t)
            const float weight = (1.0f - t) * (1.0f - t);
            dp[i] += p.shadowResponse * 0.15f * weight;
        }
    }

    // Photochemical highlight response: additional shoulder roll-off
    if (p.highlightResponse > 0.0f) {
        for (int i = 0; i < 3; ++i) {
            const float span = fmaxf(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            // Stronger in highlights (high t)
            const float weight = t * t;
            dp[i] += p.highlightResponse * 0.15f * weight;
        }
    }

    // Colour compression: roll saturated highlights toward luminance in print density
    if (p.colourCompression > 0.0f) {
        const float meanP = (dp[0] + dp[1] + dp[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            const float span = fmaxf(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            // Only compress in highlights
            const float weight = t * t * t;
            dp[i] = meanP + (dp[i] - meanP) * (1.0f - p.colourCompression * weight);
        }
    }

    if (p.responseMask & 8) stockResponse(p,3,dp);
    const float meanPrint = (dp[0] + dp[1] + dp[2]) / 3.f;
    for (int i = 0; i < 3; ++i) {
        dp[i] += p.printInteraction[i] * (dp[i] - meanPrint);
        dp[i] += p.printPush * (.15f * (dp[i] - s.printDensity) + .03f);
    }

    // retained silver in the print, before grain: it replaces dye with a
    // broadband density, so it greys and firms the print
    if (p.prtBleach > 0.0f) {
        const float lumaP = (dp[0] + dp[1] + dp[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            float per = p.prtBleach;
            per = per < 0.0f ? 0.0f : (per > 1.0f ? 1.0f : per);
            dp[i] = lumaP + (dp[i] - lumaP) * (1.0f - per);
        }
    }

    // Print grain, in the print's own density, from its own seed. It belongs in
    // this function because this is the only place that has the density; the
    // second pass is for what needs neighbours, and grain does not. Sync means
    // one texture set -- the negative's -- so the print stage stays off.
    if (!p.textureSync && p.prtGrain > 0.0f) {
        const float pc = p.prtGrainColour < 0.0f ? 0.0f
                         : (p.prtGrainColour > 1.0f ? 1.0f : p.prtGrainColour);
        const float pNorm = 1.0f / sqrtf((1.0f - pc) * (1.0f - pc) + pc * pc);
        const float m0 = grainSample(px, py, p.prtSeed, p.prtGrainSize, 104729, 7919) * kNoiseScale;
        const float m1 = grainSample(px, py, p.prtSeed, p.prtGrainSize, 32452843, 15485863) * kNoiseScale;
        const float m2 = grainSample(px, py, p.prtSeed, p.prtGrainSize, 67867967, 49979687) * kNoiseScale;
        const float mc = grainSample(px, py, p.prtSeed, p.prtGrainSize, -1323752223, 433494437u) * kNoiseScale;
        const float mm2[3] = {m0, m1, m2};
        const float dminP = s.prtDmin + p.screenBase;
        const float spanP = fmaxf(s.prtDmax - dminP, 1e-6f);
        for (int i = 0; i < 3; ++i) {
            float tp = (dp[i] - dminP) / spanP;
            tp = tp < 0.0f ? 0.0f : (tp > 1.0f ? 1.0f : tp);
            const float env = (1.0f - p.prtGrainDensity) + p.prtGrainDensity * 4.0f * tp * (1.0f - tp);
            dp[i] += p.prtGrain * (0.06f * env) * ((1.0f - pc) * mc + pc * mm2[i]) * pNorm * (1.f + p.printMix[i]);
        }
    }

    if (p.spectral) {
        transmitBands(dp, out, 6);
        if (p.dyeSeparation > 0.f && !s.monochrome) {
            // Correct only the shared model's overlap. Keep signed output for
            // wide-gamut timelines and preserve neutral transmittance.
            const float r = out[0], g = out[1], b = out[2];
            for (int i = 0; i < 3; ++i) {
                const float isolated = kSeparation[i][0]*r + kSeparation[i][1]*g + kSeparation[i][2]*b;
                out[i] += p.dyeSeparation * (isolated - out[i]);
            }
        }
        for (int i = 0; i < 3; ++i) out[i] *= c.gain;
    } else {
        for (int i = 0; i < 3; ++i) out[i] = powf(10.0f, -dp[i]) * c.gain;
    }
}

// One pixel through negative -> crosstalk -> grain -> print.
//
// `out` is the finished *print linear*: transmittance after the print density,
// before the lamp and before the second, spatial texture pass. `finishFrame()`
// picks it up from there. Pass `sourceOut` (3 floats) to receive the blend
// source, which the caller needs when `amount < 1`.
inline void renderPixel(const FilmStock &s, const Calibration &c, const Params &p,
                        float linR, float linG, float linB, int px, int py,
                        float *out, float *sourceOut = nullptr) {
    // a mono stock's input is folded by the caller, with foldMono(), so that
    // the texture passes see the folded value
    float lin[3] = {linR, linG, linB};
    if (p.processingMode == kModePrintDevelopedDensity) {
        if (p.splitTransferMode==kDyeIII || p.splitTransferMode==kDyeIV) {
            chroma::printRecords(lin,p.splitTransferMode==kDyeIII);
            timeTransfer(lin,p);
            for(int c=0;c<3;++c)out[c]=lin[c];
            return;
        }
        printDevelopedDensity(s, c, p, lin, px, py, out);
        return;
    }

    const float k = exp2f(p.exposure);
    for (int i = 0; i < 3; ++i) lin[i] *= p.filmFilter[i];
    if (p.inputRange > 0.0f && p.targetRange > 0.0f) {
        const bool signedInput = p.naturalV1 || p.preserveNegatives;
        float pc[3];
        for (int i = 0; i < 3; ++i) {
            const float v = lin[i];
            if (signedInput && v <= 0.f)
                pc[i] = v == 0.f ? 0.f : -conditionExposure(-v, p.inputRange, p.targetRange, p.conditionPivot);
            else
                pc[i] = conditionExposure(v, p.inputRange, p.targetRange, p.conditionPivot);
        }
        const float aware = p.saturationAware < 0.0f ? 0.0f
                          : (p.saturationAware > 1.0f ? 1.0f : p.saturationAware);
        if (aware > 0.0f) {
            // rescale luminance and let every channel keep its ratio to it,
            // instead of stretching each layer by its own factor
            const float y = 0.2126f * lin[0] + 0.7152f * lin[1] + 0.0722f * lin[2];
            const float magnitude = signedInput && y < 0.f ? -y : y;
            const float ys = conditionExposure(magnitude, p.inputRange, p.targetRange, p.conditionPivot);
            const float ratio = signedInput && magnitude <= 1e-8f ? 1.f : ys / fmaxf(magnitude, kLogFloor);
            for (int i = 0; i < 3; ++i)
                pc[i] = pc[i] * (1.0f - aware) + lin[i] * ratio * aware;
        }
        for (int i = 0; i < 3; ++i) lin[i] = pc[i];
    }
    for (int i = 0; i < 3; ++i) {
        lin[i] *= p.wb[i] * k;
        if (!p.spectral && !p.naturalV1 && !p.preserveNegatives) lin[i] = fmaxf(lin[i], kLogFloor);
    }

    // the source the look is blended against: after white balance and exposure,
    // which is what the Python engine uses too
    const float source[3] = {lin[0], lin[1], lin[2]};
    if (sourceOut) {
        for (int i = 0; i < 3; ++i)
            sourceOut[i] = (p.extendedOutput || p.naturalV1) ? source[i] : source[i] < 0.0f ? 0.0f : (source[i] > 1.0f ? 1.0f : source[i]);
    }

    // The approved zero mix still includes the capture optics, filter, WB
    // and exposure. Only bypass development after computing that source.
    if (sourceOut && p.amount == 0.f && p.processingMode == 0) {
        for (int i=0;i<3;++i) out[i]=sourceOut[i];
        return;
    }
    // Grade the exposed scene, leaving the zero-mix source untouched.
    // A single luminance gain retains RGB ratios including signed components.
    // Anchor at 18% grey, open the toe and ease hot highlights before film.
    if (p.lightResponse>0.f) {
        const float y=.2126f*lin[0]+.7152f*lin[1]+.0722f*lin[2];
        if(y>0.f) {
            const float toe=.09f*(.18f-y)/(.18f+y);
            const float hot=fmaxf(y-.18f,0.f);
            const float gain=(1.f+toe)/(1.f+.13f*hot*hot/(hot+.9f));
            for(int i=0;i<3;++i) lin[i]*=1.f+p.lightResponse*(gain-1.f);
        }
    }
    if (p.processingMode==kModeDevelopedDensity &&
        (p.splitTransferMode==kDyeIII || p.splitTransferMode==kDyeIV)) {
        chroma::TransferControls ctrl;
        ctrl.recordSeparation = p.recordSeparation;
        ctrl.recordContrast[0] = p.recordContrast[0];
        ctrl.recordContrast[1] = p.recordContrast[1];
        ctrl.recordContrast[2] = p.recordContrast[2];
        ctrl.dyePurity = p.dyePurity;
        ctrl.densitySaturation = p.densitySaturation;
        ctrl.shadowSeparation = p.shadowSeparation;
        ctrl.highlightCompression = p.highlightCompression;
        ctrl.neutralLock = p.neutralLock;
        ctrl.printDensityTrim[0] = p.printDensityTrim[0];
        ctrl.printDensityTrim[1] = p.printDensityTrim[1];
        ctrl.printDensityTrim[2] = p.printDensityTrim[2];
        ctrl.gamutContain = p.gamutContain;
        chroma::developRecords(lin, p.splitTransferMode==kDyeIII, p.contrast,
                               exp2f(p.recordTrim[0]), exp2f(p.recordTrim[1]), exp2f(p.recordTrim[2]), ctrl);
        for(int c=0;c<3;++c)out[c]=lin[c];
        return;
    }
    if (p.processingMode == kDyeIII || p.processingMode == kDyeIV) {
        chroma::TransferControls ctrl;
        ctrl.recordSeparation = p.recordSeparation;
        ctrl.recordContrast[0] = p.recordContrast[0];
        ctrl.recordContrast[1] = p.recordContrast[1];
        ctrl.recordContrast[2] = p.recordContrast[2];
        ctrl.dyePurity = p.dyePurity;
        ctrl.densitySaturation = p.densitySaturation;
        ctrl.shadowSeparation = p.shadowSeparation;
        ctrl.highlightCompression = p.highlightCompression;
        ctrl.neutralLock = p.neutralLock;
        ctrl.printDensityTrim[0] = p.printDensityTrim[0];
        ctrl.printDensityTrim[1] = p.printDensityTrim[1];
        ctrl.printDensityTrim[2] = p.printDensityTrim[2];
        ctrl.gamutContain = p.gamutContain;
        chroma::dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast,
                            exp2f(p.recordTrim[0]), exp2f(p.recordTrim[1]), exp2f(p.recordTrim[2]), ctrl);
        timeTransfer(lin,p);
        for(int c=0;c<3;++c)out[c]=lin[c];
        return;
    }
    if (p.processingMode == kModeTwoStrip) {
        // Two-strip Technicolor dye transfer via canonical dye_transfer implementation.
        dye_transfer::DyeTransferParams tp;
        tp.recordR[0] = 0.80f; tp.recordR[1] = 0.19f; tp.recordR[2] = 0.01f;
        tp.recordBG[0] = 0.02f; tp.recordBG[1] = 0.62f; tp.recordBG[2] = 0.36f;
        tp.absorbR[0] = 0.94f; tp.absorbR[1] = 0.06f;
        tp.absorbG[0] = 0.30f; tp.absorbG[1] = 0.70f;
        tp.absorbB[0] = 0.12f; tp.absorbB[1] = 0.88f;
        tp.reliefGain = 1.38f;
        tp.reliefComp = 0.015f;
        tp.greyAnchor = kMiddleGrey;
        tp.amount = p.amount;
        tp.preserveNegatives = p.preserveNegatives ? 1 : 0;
        tp.exposureR = p.recordTrim[0];
        tp.exposureBG = p.recordTrim[1];
        // OFX parameter mapping for two-strip advanced controls
        // OFX params default to 0; DyeTransferParams defaults to 1.0 for separationDensity/dyePurity
        tp.recordContrastR = p.recordContrast[0];
        tp.recordContrastBG = p.recordContrast[1];
        tp.separationDensity = (p.dyeSeparation > 0.0f) ? p.dyeSeparation : 1.0f;
        tp.dyePurity = (p.dyePurity > 0.0f) ? p.dyePurity : 1.0f;
        tp.dyeStrength = p.dyeStrength;
        tp.crossBleed = p.crossBleed;
        tp.recordBalance = p.recordBalance;
        auto c = dye_transfer::buildDyeTransferConstants(tp);
        dye_transfer::dyeTransferPixel(lin, out, p.exposure, c);
        timeTransfer(out, p);
        return;
    }

    if (p.processingMode == kModeThreeStrip) {
        // Three-strip Technicolor dye transfer via canonical dye_transfer implementation.
        dye_transfer::ThreeStripParams tp;
        tp.masterExposure = p.exposure;
        tp.masterContrast = p.contrast;
        tp.amount = p.amount;
        tp.preserveNegatives = p.preserveNegatives ? 1 : 0;
        tp.exposureR = p.recordTrim[0];
        tp.exposureG = p.recordTrim[1];
        tp.exposureB = p.recordTrim[2];
        // Zero matrices resolve to kDefault*Matrix (same coefficients as inline).
        dye_transfer::renderThreeStrip(tp, lin[0], lin[1], lin[2], 0, 0, out);
        timeTransfer(out, p);
        return;
    }

    if (p.processingMode == kModeTechnicolorDRT) {
        // Estimated display response. Map linear P3 components, then return
        // to Rec.709 for the shared projector and single amount blend.
        constexpr float toP3[3][3] = {
            {.822462f,.177538f,0.f},{.033194f,.966806f,0.f},{.017083f,.072397f,.910520f}};
        constexpr float to709[3][3] = {
            {1.224940f,-.224940f,0.f},{-.042057f,1.042057f,0.f},{-.019638f,-.078636f,1.098274f}};
        float mapped[3];
        for (int c=0;c<3;++c) {
            const float x=toP3[c][0]*lin[0]+toP3[c][1]*lin[1]+toP3[c][2]*lin[2];
            constexpr float knee=.18f, shoulder=.9f;
            const float t=std::clamp((x-knee)/(shoulder-knee),0.f,1.f);
            mapped[c]=x<=knee ? x : knee+(1.f-knee)*t*t*(3.f-2.f*t);
        }
        for (int c=0;c<3;++c)
            out[c]=to709[c][0]*mapped[0]+to709[c][1]*mapped[1]+to709[c][2]*mapped[2];
        return;
    }

    if (p.processingMode == 3) {
        // fully digital: no negative, no print, no textures. The finishing pass
        // shapes the light directly.
        for (int i = 0; i < 3; ++i)
            out[i] = p.naturalV1 ? lin[i] : lin[i] < 0.0f ? 0.0f : (lin[i] > 1.0f ? 1.0f : lin[i]);
        return;
    }

    if (p.spectral && p.processingMode != 2) {
        // Linear spectral reconstruction and sensitivity integration commute.
        for (int i = 0; i < 3; ++i) {
            const float capture = kCapture[i][0]*source[0] + kCapture[i][1]*source[1]
                                + kCapture[i][2]*source[2];
            lin[i] = p.naturalV1 ? capture : fmaxf(kLogFloor, capture);
        }
    }
    if ((p.responseMask & 1) && p.processingMode!=2) stockResponse(p,0,lin);
    const float sbReal[3] = {s.speedBalance.r, s.speedBalance.g, s.speedBalance.b};
    const float sb[3] = {sbReal[0], sbReal[1], sbReal[2]};
    const float ng[3] = {s.negGamma.r, s.negGamma.g, s.negGamma.b};
    const float ndn[3] = {s.negDmin.r, s.negDmin.g, s.negDmin.b};
    const float ndx[3] = {s.negDmax.r, s.negDmax.g, s.negDmax.b};
    const float nt[3] = {s.negToe.r, s.negToe.g, s.negToe.b};
    const float ns[3] = {s.negShoulder.r, s.negShoulder.g, s.negShoulder.b};

    const float gammaScale = 1.0f + 0.15f * p.push;
    const float dmaxScale = 1.0f + 0.05f * p.push;
    const float dminLift = 0.02f * p.push + p.devFog + p.negDminOffset;

    float d[3];
    for (int i = 0; i < 3; ++i) {
        if (p.processingMode == 2) {
            // input is already a scanned negative, encoded as density / 4
            float v = lin[i];
            v = v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
            d[i] = v * 4.0f;
        } else {
            lin[i] = fmaxf(lin[i], kLogFloor);
            float x = log2f(lin[i] / kMiddleGrey) + sb[i] + p.layerSpeed[i];

            // Tonal shaping: contrast around a pivot in log exposure
            if (p.tonalContrast != 1.0f) {
                const float pivot = p.tonalPivot != 0.0f ? p.tonalPivot : (sb[i] + p.layerSpeed[i]);
                x = pivot + (x - pivot) * p.tonalContrast;
            }

            d[i] = curve(x, s.negSpeed,
                         ng[i] * p.contrast * gammaScale * p.layerGamma[i],
                         ndn[i] + dminLift,
                         ndx[i] * dmaxScale * p.layerDmax[i],
                         nt[i] * p.negToeScale, ns[i] * p.negShoulderScale);
            if (p.masterCurves) d[i] = masterDensity(p, 9*i, x, 6.f, d[i]);
        }
    }

    if (p.responseMask & 2) stockResponse(p,1,d);

    // Negative response: per-layer sensitivity gain around the stock curve
    for (int i = 0; i < 3; ++i) {
        if (p.negResponse[i] != 1.0f) {
            const float span = fmaxf(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (d[i] - (ndn[i] + dminLift)) / span;
            const float gain = p.negResponse[i];
            d[i] += (gain - 1.0f) * span * 0.3f * (1.0f - t * t);
        }
    }

    // Shadow crossover: characteristic hue shifts in the toe
    for (int i = 0; i < 3; ++i) {
        if (p.shadowCrossover[i] != 0.0f) {
            const float span = fmaxf(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (d[i] - (ndn[i] + dminLift)) / span;
            const float weight = (1.0f - t) * (1.0f - t);
            d[i] += p.shadowCrossover[i] * weight;
        }
    }

    const float sat = p.saturation;
    float mm[3][3] = {{s.m00, s.m01, s.m02}, {s.m10, s.m11, s.m12}, {s.m20, s.m21, s.m22}};
    interimage(mm, p.developerCompetition);
    const float i00 = 1.0f + (mm[0][0] - 1.0f) * sat, i01 = mm[0][1] * sat, i02 = mm[0][2] * sat;
    const float i10 = mm[1][0] * sat, i11 = 1.0f + (mm[1][1] - 1.0f) * sat, i12 = mm[1][2] * sat;
    const float i20 = mm[2][0] * sat, i21 = mm[2][1] * sat, i22 = 1.0f + (mm[2][2] - 1.0f) * sat;

    float dm[3];
    dm[0] = d[0] * i00 + d[1] * i01 + d[2] * i02;
    dm[1] = d[0] * i10 + d[1] * i11 + d[2] * i12;
    dm[2] = d[0] * i20 + d[1] * i21 + d[2] * i22;
    for (int i = 0; i < 3; ++i) dm[i] += p.negInteraction[i] * (dm[i] - d[i]);

    // Exposure-dependent saturation: compute modulation for later application
    float satModulation = 1.0f;
    if (p.expDepSaturation > 0.0f) {
        // Use green channel (index 1) as reference for exposure level
        const float spanG = fmaxf(ndx[1] * dmaxScale - (ndn[1] + dminLift), 1e-6f);
        float t = (dm[1] - (ndn[1] + dminLift)) / spanG;
        t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
        // Reduce saturation in deep shadows and bright highlights, peak in midtones
        const float expWeight = 4.0f * t * (1.0f - t);
        satModulation = 1.0f - p.expDepSaturation * (1.0f - expWeight);
    }

    // Apply exposure-dependent saturation modulation
    if (p.expDepSaturation > 0.0f) {
        const float meanDm = (dm[0] + dm[1] + dm[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            dm[i] = meanDm + (dm[i] - meanDm) * satModulation;
        }
    }

    // Highlight crossover: characteristic hue shifts in the shoulder
    for (int i = 0; i < 3; ++i) {
        if (p.highlightCrossover[i] != 0.0f) {
            const float span = fmaxf(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (dm[i] - (ndn[i] + dminLift)) / span;
            const float weight = t * t;
            dm[i] += p.highlightCrossover[i] * weight;
        }
    }

    if (p.bleach > 0.0f) {
        const float luma = (dm[0] + dm[1] + dm[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            float per = p.bleach * p.bleachBias[i];
            per = per < 0.0f ? 0.0f : (per > 1.0f ? 1.0f : per);
            dm[i] = luma + (dm[i] - luma) * (1.0f - per);
        }
        if (p.silverTone != 0.0f) {
            const float tone[3] = {0.05f, 0.0f, -0.05f};
            for (int i = 0; i < 3; ++i) dm[i] += p.silverTone * p.bleach * tone[i];
        }
    }

    // Grain is normalised to unit sigma before the envelope: the shared and the
    // per-channel components are mixed, and their sum is weaker than either
    // alone. The Python engine divides by exactly this factor, so without it the
    // two engines would agree in shape and disagree in strength by ~26%.
    const float gc = p.grainColour < 0.0f ? 0.0f : (p.grainColour > 1.0f ? 1.0f : p.grainColour);
    const float grainNorm = 1.0f / sqrtf((1.0f - gc) * (1.0f - gc) + gc * gc);

    if (p.grain > 0.0f) {
        const float n0 = grainSample(px, py, p.seed, p.grainSize, 0, 0) * kNoiseScale;
        const float n1 = grainSample(px, py, p.seed, p.grainSize, 7919, 104729) * kNoiseScale;
        const float n2 = grainSample(px, py, p.seed, p.grainSize, 15485863, 32452843) * kNoiseScale;
        const float nc = grainSample(px, py, p.seed, p.grainSize, 49979687, 67867967) * kNoiseScale;
        const float nn[3] = {n0, n1, n2};
        for (int i = 0; i < 3; ++i) {
            const float span = fmaxf(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            float t = (dm[i] - (ndn[i] + dminLift)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            const float envelope = (1.0f - p.grainDensity) + p.grainDensity * 4.0f * t * (1.0f - t);
            dm[i] += p.grain * (0.06f * envelope) * ((1.0f - gc) * nc + gc * nn[i]) * grainNorm * (1.f + p.negMix[i]);
        }
    }

    if (p.midtoneExpansion != 0.0f) {
        // applied in density, in the middle of the range only, so the toe and
        // shoulder the stock measured stay put. Before the print, as in the
        // Python engine: it moves negative density, not the printed result.
        for (int i = 0; i < 3; ++i) {
            const float spanM = fmaxf(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            float tM = (dm[i] - (ndn[i] + dminLift)) / spanM;
            tM = tM < 0.0f ? 0.0f : (tM > 1.0f ? 1.0f : tM);
            dm[i] += p.midtoneExpansion * 0.25f * 4.0f * tM * (1.0f - tM);
        }
    }

    if (p.processingMode == 1) {
        // show the developed negative rather than the print
        for (int i = 0; i < 3; ++i) out[i] = powf(10.0f, -dm[i]);
        if (!p.naturalV1) softHighlight(out, p.highlightSoftness);
        else if (!p.extendedOutput) naturalDisplay(out, p.naturalShoulder, p.skinBalance, p.shadowDetail);
        return;
    }

    if (p.spectral) {
        for (int i = 0; i < 3; ++i) dm[i] -= c.midDensity[i];
    }

    if (p.processingMode == kModeDevelopedDensity) {
        for (int i = 0; i < 3; ++i) out[i] = dm[i];
        return;
    }

    printDevelopedDensity(s, c, p, dm, px, py, out);
}

// ------------------------------------------------------------------ halation

// Clamp at the image edges. Only the current source row needs padding.
inline void blurPlane(std::vector<float> &buf, int h, int w, float sigma) {
    if (h <= 0 || w <= 0 || !std::isfinite(sigma) || sigma <= 0.0f) return;
    // Keep the kernel and row padding bounded even if a caller passes a huge
    // or non-finite value through a parameter.
    sigma = std::min(sigma, 128.0f);
    const int r = (int)std::ceil(3.0f * sigma);
    if ((size_t)w > std::numeric_limits<size_t>::max() - (size_t)2 * r) return;
    std::vector<float> k(2 * r + 1);
    float sum = 0.0f;
    for (int i = -r; i <= r; ++i) {
        const float v = expf(-0.5f * (float)(i * i) / (sigma * sigma));
        k[i + r] = v;
        sum += v;
    }
    for (float &v : k) v /= sum;

#ifdef FILMLAB_METAL
    const size_t pixels = size_t(w) * h;
    if (((pixels >= 1280 * 720 && r >= 12) || (pixels >= 3840 * 2160 && r >= 6)) &&
        !std::getenv("FILMLAB_DISABLE_METAL") && metalBlur(buf.data(), h, w, k.data(), r))
        return;
#endif
    // Accumulate contiguous pixels for each tap so Clang can vectorize
    // across columns (NEON on arm64) without reordering the sum per pixel.
    std::vector<float> tmp((size_t)h * w);
    std::vector<float> row(w + 2 * r);
    for (int y = 0; y < h; ++y) {
        const float *src = buf.data() + (size_t)y * w;
        std::fill_n(row.data(), r, src[0]);
        std::copy_n(src, w, row.data() + r);
        std::fill_n(row.data() + r + w, r, src[w - 1]);
        float *out = tmp.data() + (size_t)y * w;
        for (int t = 0; t <= 2 * r; ++t) {
            const float *in = row.data() + t;
            const float weight = k[t];
            for (int x = 0; x < w; ++x) out[x] += in[x] * weight;
        }
    }
    for (int y = 0; y < h; ++y) {
        float *out = buf.data() + (size_t)y * w;
        std::fill_n(out, w, 0.0f);
        for (int t = 0; t <= 2 * r; ++t) {
            const int sy = std::clamp(y + t - r, 0, h - 1);
            const float *in = tmp.data() + (size_t)sy * w;
            const float weight = k[t];
            for (int x = 0; x < w; ++x) out[x] += in[x] * weight;
        }
    }
}

// Adds the red-weighted bloom to an interleaved RGB float image in place.
inline void halation(std::vector<float> &rgb, int h, int w, float amount, float threshold,
                     float radius, bool mono, const float *weights = nullptr,
                     const float *spread = nullptr) {
    if (!std::isfinite(amount) || !std::isfinite(radius) || amount <= 0.0f || radius <= 0.0f)
        return;
    const float sigma = fmaxf(radius / 2.0f, 1e-3f);
    const float defaultW[3] = {1.0f, mono ? 1.0f : 0.55f, mono ? 1.0f : 0.25f};
    const float *weight = weights ? weights : defaultW;

    for (int c = 0; c < 3; ++c) {
        std::vector<float> plane((size_t)h * w);
        bool any = false;
        for (size_t i = 0; i < plane.size(); ++i) {
            const float v = rgb[i * 3 + c] - threshold;
            plane[i] = v > 0.0f ? v : 0.0f;
            if (plane[i] > 0.0f) any = true;
        }
        if (!any) continue;
        const float scale = spread && !mono ? exp2f(spread[c]) : 1.f;
        blurPlane(plane, h, w, sigma * scale);
        for (size_t i = 0; i < plane.size(); ++i) rgb[i * 3 + c] += amount * weight[c] * plane[i];
    }
}

// Film MTF: a soft high-frequency roll-off plus the adjacency overshoot.
// Applied on luminance so it cannot invent colour.
inline void applyMtf(std::vector<float> &rgb, int h, int w, float acutance, float softness,
                     float radius) {
    if ((acutance <= 0.0f && softness <= 0.0f) || radius <= 0.0f) return;

    std::vector<float> luma((size_t)h * w);
    for (size_t i = 0; i < luma.size(); ++i)
        luma[i] = 0.2126f * rgb[i * 3] + 0.7152f * rgb[i * 3 + 1] + 0.0722f * rgb[i * 3 + 2];

    std::vector<float> low = luma;
    blurPlane(low, h, w, fmaxf(radius / 2.0f, 1e-3f));

    for (size_t i = 0; i < luma.size(); ++i) {
        const float detail = luma[i] - low[i];
        const float shaped = luma[i] + acutance * detail - softness * detail;
        float gain = shaped / fmaxf(luma[i], 1e-6f);
        gain = gain < 0.0f ? 0.0f : (gain > 4.0f ? 4.0f : gain);
        rgb[i * 3] *= gain;
        rgb[i * 3 + 1] *= gain;
        rgb[i * 3 + 2] *= gain;
    }
}

// ---------------------------------------------------------------- second pass

// The print stage's spatial work, plus the display tail.
//
// renderPixel() sees one pixel and cannot blur. So it hands over print
// transmittance, and this runs once per frame:
//
//   prt halation (scattering in the print base: it needs neighbours)
//   -> projector -> chroma expansion -> blue vs yellow -> black point
//   -> soft highlight -> blend over the source -> display encode
//
// `source` is the blend source from renderPixel(): pass it whenever
// `amount < 1`, otherwise the blend cannot happen and is skipped. `display`
// false leaves the frame in linear light, which is what the parity harness and
// a scene-linear timeline both want.
//
// Sync means one texture set, applied in the negative, so the print's halation
// is off in that mode. processingMode 1 already returned a negative view per
// pixel, so nothing here applies to it.
inline void projectPixel(float *q, const Params &p) {
    q[0] *= p.projectorPower * p.projectorLight[0];
    q[1] *= p.projectorPower * p.projectorLight[1];
    q[2] *= p.projectorPower * p.projectorLight[2];

    if (p.printSaturation != 1.f) {
        const float y = .2126f * q[0] + .7152f * q[1] + .0722f * q[2];
        for (int i = 0; i < 3; ++i) q[i] = y + (q[i] - y) * p.printSaturation;
    }

    if (p.chromaExpansion != 0.0f) {
        const float yl = 0.2126f * q[0] + 0.7152f * q[1] + 0.0722f * q[2];
        float room = 4.0f;
        for (int c = 0; c < 3; ++c) {
            const float off = q[c] - yl;
            if (off < -1e-9f) {
                const float lim = -yl / off;
                if (lim < room) room = lim;
            }
        }
        float head = room - 1.0f;
        head = head < 0.0f ? 0.0f : (head > 3.0f ? 3.0f : head);
        const float sc = 1.0f + p.chromaExpansion * head;
        for (int c = 0; c < 3; ++c) {
            q[c] = yl + (q[c] - yl) * sc;
            if (!p.extendedOutput && !p.naturalV1) q[c] = q[c] < 0.0f ? 0.0f : (q[c] > 1.0f ? 1.0f : q[c]);
        }
    }

    if (p.blueYellow != 0.0f) {
        const float k = p.blueYellow;
        q[0] *= 1.0f - 0.6f * k;
        q[2] *= 1.0f + 0.6f * k;
    }

    if (p.outputBlack != 0.0f) {
        const float aClamped = p.outputBlack > 0.0f ? fminf(p.outputBlack, 1.0f) : fmaxf(p.outputBlack, -0.99f);
        for (int c = 0; c < 3; ++c)
            q[c] = aClamped > 0.0f ? q[c] * (1.0f - aClamped) + aClamped
                                    : (q[c] + aClamped) / fmaxf(1.0f + aClamped, 1e-4f);
    }

    if (!p.extendedOutput) {
        if (p.naturalV1) naturalDisplay(q, p.naturalShoulder, p.skinBalance, p.shadowDetail);
        else softHighlight(q, p.highlightSoftness);
    }
}

inline void finishFrame(std::vector<float> &rgb, int h, int w, const Params &p,
                        const FilmStock &s,
                        const std::vector<float> *source = nullptr,
                        bool display = true) {
    if (p.processingMode == kModeDevelopedDensity) return;
    if (p.processingMode == 1) {
        // the per-pixel path already left a developed-negative view; only the
        // encode is missing, and the engine returns before this pass too
        if (display)
            for (size_t i = 0; i + 2 < rgb.size(); i += 3) linearToSrgb(&rgb[i], &rgb[i], 3);
        return;
    }
    if (p.processingMode == kModeTechnicolorDRT) {
        // Technicolor DRT per-pixel path already produced Rec.709 with display curve.
        // Only handle blend (transform source to match), skip projector/display transforms.
        const bool blend = p.amount < 1.0f && source && source->size() == rgb.size();
        if (blend) {
            // Transform blend source through same Technicolor DRT pipeline
            constexpr float toP3[3][3] = {
                {.822462f,.177538f,0.f},{.033194f,.966806f,0.f},{.017083f,.072397f,.910520f}};
            constexpr float to709[3][3] = {
                {1.224940f,-.224940f,0.f},{-.042057f,1.042057f,0.f},{-.019638f,-.078636f,1.098274f}};
            constexpr float knee = .18f, shoulder = .9f;
            for (size_t i = 0; i + 2 < rgb.size(); i += 3) {
                float mapped[3];
                for (int c = 0; c < 3; ++c) {
                    const float x = toP3[c][0]*(*source)[i] + toP3[c][1]*(*source)[i+1] + toP3[c][2]*(*source)[i+2];
                    const float t = std::clamp((x - knee) / (shoulder - knee), 0.f, 1.f);
                    mapped[c] = x <= knee ? x : knee + (1.f - knee) * t * t * (3.f - 2.f * t);
                }
                for (int c = 0; c < 3; ++c) {
                    const float tc = to709[c][0]*mapped[0] + to709[c][1]*mapped[1] + to709[c][2]*mapped[2];
                    rgb[i+c] = (*source)[i+c] * (1.0f - p.amount) + tc * p.amount;
                }
            }
        }
        if (display) {
            // Output is already Rec.709 with display curve; apply sRGB OETF for timeline
            for (size_t i = 0; i + 2 < rgb.size(); i += 3) linearToSrgb(&rgb[i], &rgb[i], 3);
        }
        return;
    }

    // the digital path's contrast; inert at 1.0, so the film modes never see it
    if (p.digitalContrast != 1.0f) {
        const float piv = p.digitalPivot > 1e-6f ? p.digitalPivot : 1e-6f;
        for (float &v : rgb) {
            if (p.naturalV1)
                v = std::copysign(piv * powf(std::abs(v) / piv, p.digitalContrast), v);
            else
                v = piv * exp2f(log2f(fmaxf(v, kLogFloor) / piv) * p.digitalContrast);
        }
    }

    // optical diffusion: a wide neutral blur, mixed back in. Optics, not
    // emulsion, so it runs last of the spatial stages and on the digital path too.
    if (p.diffusionAmount > 0.0f && p.diffusionRadius > 0.0f) {
        std::vector<float> low = rgb;
        const float sigma = fmaxf(p.diffusionRadius / 2.0f, 1e-3f);
        for (int c = 0; c < 3; ++c) {
            std::vector<float> plane((size_t)h * w);
            for (size_t i = 0; i < plane.size(); ++i) plane[i] = rgb[i * 3 + c];
            blurPlane(plane, h, w, sigma);
            for (size_t i = 0; i < plane.size(); ++i) low[i * 3 + c] = plane[i];
        }
        const float a = p.diffusionAmount < 0.0f ? 0.0f : (p.diffusionAmount > 1.0f ? 1.0f : p.diffusionAmount);
        for (size_t i = 0; i < rgb.size(); ++i)
            rgb[i] = rgb[i] * (1.0f - a) + low[i] * a;
    }

    if (p.processingMode != 3 && !p.textureSync && p.prtHalationAmount > 0.0f)
        halation(rgb, h, w, p.prtHalationAmount, p.prtHalationThreshold,
                 p.prtHalationRadius, s.monochrome != 0, p.prtHalationWeights, p.printSpread);

    // the print's own modulation response, in the same order the negative uses:
    // bleed first, then the adjacency overshoot and roll-off
    if (p.processingMode != 3 && !p.textureSync)
        applyMtf(rgb, h, w, p.prtMtfAcutance * p.mtfPressure,
                 p.prtMtfSoftness * p.mtfPressure, p.prtMtfRadius);

    const bool blend = p.processingMode != kModePrintDevelopedDensity &&
                       p.amount < 1.0f && source && source->size() == rgb.size();

    for (size_t i = 0; i + 2 < rgb.size(); i += 3) {
        float *q = &rgb[i];

        projectPixel(q, p);

        if (blend) {
            for (int c = 0; c < 3; ++c) {
                q[c] = (*source)[i + c] * (1.0f - p.amount) + q[c] * p.amount;
                if (!p.extendedOutput) q[c] = q[c] < 0.0f ? 0.0f : (q[c] > 1.0f ? 1.0f : q[c]);
            }
        }

        if (display) linearToSrgb(q, q, 3);
    }
}

}  // namespace filmlab
