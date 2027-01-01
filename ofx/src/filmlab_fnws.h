// CHROMA Negative Working Space (FNWS) — shared C++ maths.
//
// The same contract as filmlab/fnws.py:
//   - scene-linear RGB on DaVinci Wide Gamut primaries, D65 white
//   - middle grey 0.18 maps to FNWS 0.0; one unit is one stop
//   - a linear toe below 0.02 scene-linear keeps encode/decode finite at 0
//     and for negative values, matching value and slope at the toe
//   - encode/decode are exact inverses within float32 rounding and never
//     clamp scene-linear values
//
// The colour-space matrices are the published DWG primaries derived in
// filmlab/spaces.py (the same tables already used by filmlab_core.h for
// DaVinci Wide Gamut input/output).

#pragma once

#include <cmath>
#include "filmlab_core.h"

namespace fnws {

inline constexpr double kMiddleGrey = 0.18;
inline constexpr double kToe = 0.02;
inline constexpr double kLn2 = 0.693147180559945309417232121458176568;
// log2(0.02 / 0.18) = -log2(9)
inline constexpr double kToeFnws = -3.169925001442312;
inline constexpr double kToeSlope = 1.0 / (kToe * kLn2);
inline constexpr double kToeOffset = kToeFnws - kToe * kToeSlope;

// Rec.709 linear <-> DaVinci Wide Gamut linear (filmlab/spaces.py).
inline constexpr double kR709ToDwg[3][3] = {
    {0.5519720902291174, 0.3207743586216201, 0.12725355114926268},
    {0.0805500286832707, 0.8686908219315319, 0.05075914938519732},
    {0.06466229531334808, 0.1917044825585434, 0.7436332221281086},
};
inline constexpr double kDwgToR709[3][3] = {
    {1.9406856532695873, -0.6531720266512118, -0.28751362661837576},
    {-0.17269246447578923, 1.226885779109879, -0.05419331463408968},
    {-0.12423230502481485, -0.25948800460089366, 1.3837203096257085},
};

inline void multiply(const float in[3], const double m[3][3], float out[3]) {
    for (int c = 0; c < 3; ++c)
        out[c] = (float)(m[c][0] * (double)in[0] + m[c][1] * (double)in[1] +
                         m[c][2] * (double)in[2]);
}

// Scene-linear DWG -> FNWS code value. Double constants keep the toe
// continuous in value and slope; inputs and outputs stay float32 transport safe.
inline float encode(float x) {
    const double v = (double)x;
    if (v > kToe) return (float)std::log2(v / kMiddleGrey);
    return (float)(kToeOffset + v * kToeSlope);
}

inline float decode(float y) {
    const double v = (double)y;
    if (v > kToeFnws) return (float)(kMiddleGrey * std::exp2(v));
    return (float)((v - kToeOffset) / kToeSlope);
}

// Contrast: slope around FNWS 0 (middle grey).
inline float contrast(float y, float gamma) {
    return (float)((double)y * (double)gamma);
}

// Density: asinh(y*k)/asinh(k), k = 1 + amount, for amount > -1.
// Odd, smooth in y, monotonic and zero-preserving. The exact neutral amount 0
// is the identity so a neutral node is a true passthrough.
// Odd, zero-preserving density shaping around grey. Positive amounts use
// asinh(y*k)/asinh(k); negative amounts (-1 < amount < 0) use the inverse
// sinh(y*asinh(k))/k with k = |amount|, so the curve passes continuously
// through identity at amount == 0. Matches filmlab.fnws.fnws_density.
inline float density(float y, float amount) {
    if (amount == 0.0f || y == 0.0f) return y;
    const double a = (double)amount;
    if (!(a > -1.0)) return y;
    const double k = a > 0.0 ? a : -a;
    if (a > 0.0)
        return (float)(std::asinh((double)y * k) / std::asinh(k));
    return (float)(std::sinh((double)y * std::asinh(k)) / k);
}

inline double luma(const float rgb[3]) {
    return 0.2126 * (double)rgb[0] + 0.7152 * (double)rgb[1] +
           0.0722 * (double)rgb[2];
}

// Rotate the opponent plane around the luminance axis. Neutral values pass
// through exactly; +degrees and -degrees are exact inverses.
inline void hueRotate(float rgb[3], float degrees) {
    if (degrees == 0.0f) return;
    if (rgb[0] == rgb[1] && rgb[1] == rgb[2]) return;
    const double angle = (double)degrees * 3.14159265358979323846 / 180.0;
    const double cs = std::cos(angle), sn = std::sin(angle);
    const double Y = luma(rgb);
    const double Cr = (double)rgb[0] - Y;
    const double Cb = (double)rgb[2] - Y;
    const double Cr2 = Cr * cs - Cb * sn;
    const double Cb2 = Cr * sn + Cb * cs;
    const double R = Y + Cr2;
    const double B = Y + Cb2;
    const double G = (Y - 0.2126 * R - 0.0722 * B) / 0.7152;
    rgb[0] = (float)R;
    rgb[1] = (float)G;
    rgb[2] = (float)B;
}

// Scale chroma around the luminance axis; neutral is preserved exactly.
inline void saturate(float rgb[3], float amount) {
    if (amount == 1.0f) return;
    if (rgb[0] == rgb[1] && rgb[1] == rgb[2]) return;
    const double Y = luma(rgb);
    const double s = (double)amount;
    for (int c = 0; c < 3; ++c)
        rgb[c] = (float)(Y + s * ((double)rgb[c] - Y));
}

// Input choices match the OFX control:
//   0 sRGB (Rec.709 display encoded)
//   1 scene-linear Rec.709
//   2 DaVinci Intermediate / Wide Gamut
//   3 ACEScct / AP1
inline void decodeInput(const float rgb[3], int input, float dwg[3]) {
    switch (input) {
    case 1:
        multiply(rgb, kR709ToDwg, dwg);
        break;
    case 2:
        for (int c = 0; c < 3; ++c)
            dwg[c] = filmlab::davinciIntermediateToLinear(rgb[c]);
        break;
    case 3: {
        float rec709[3];
        filmlab::decodeCameraSpace(rgb, rec709, 4, true);
        multiply(rec709, kR709ToDwg, dwg);
        break;
    }
    default: {
        float linear[3];
        filmlab::srgbToLinear(rgb, linear, 3);
        multiply(linear, kR709ToDwg, dwg);
        break;
    }
    }
}

// Output choices:
//   0 sRGB (Rec.709 display encoded)
//   1 linear Rec.709
//   2 Rec.709 gamma 2.4
inline void encodeOutput(const float dwg[3], int output, float rgb[3]) {
    float linear[3];
    multiply(dwg, kDwgToR709, linear);
    if (output == 1) {
        for (int c = 0; c < 3; ++c) rgb[c] = linear[c];
    } else if (output == 2) {
        filmlab::encodeTimeline(linear, rgb, 3);
    } else {
        filmlab::linearToSrgb(linear, rgb, 3);
    }
}

struct Params {
    int input = 0;
    int output = 0;
    float exposure = 0.0f;          // stops, scene-linear before encode
    float balance[3] = {1.0f, 1.0f, 1.0f};  // scene-linear RGB gains
    float contrast = 1.0f;          // slope around FNWS 0
    float density = 0.0f;           // asinh density, 0 = identity
    float saturation = 1.0f;        // chroma scale around luma in FNWS
    float hueShift = 0.0f;          // degrees in the FNWS opponent plane
    float printerPower = 0.0f;      // global stops subtracted after encoding
    float printerLight[3] = {0.0f, 0.0f, 0.0f};  // additive stops per channel
    int chainPosition = 0;          // 0=Auto, 1=Scene input, 2=After input decode, 3=FNWS working, 4=Between neg/print, 5=After print, 6=Display referred
    int autoContext = 1;            // resolve position from surrounding context
    char contextStatus[64] = "resolving...";
};

inline void transform(float rgb[3], const Params &p) {
    // Chain-position contextual adaptation: apply only the transforms needed
    // for this node's position, suppressing duplicate input/output transforms.
    // position 0=Auto behaves like 1 (scene input). Positions 4-6 reject: pixels
    // are already density or display-referred and must not be re-encoded as FNWS.
    const bool isSceneInput = (p.chainPosition == 0 || p.chainPosition == 1);
    const bool isAfterInputDecode = (p.chainPosition == 2);
    const bool isFnwsWorking = (p.chainPosition == 3);
    const bool reject = (p.chainPosition >= 4 && p.chainPosition <= 6);

    if (reject) return;  // passthrough: do not decode or encode as FNWS

    float y[3];  // FNWS code values
    if (isFnwsWorking) {
        // input already FNWS code values: grade in place
        y[0] = rgb[0]; y[1] = rgb[1]; y[2] = rgb[2];
    } else {
        float dwg[3];
        if (isSceneInput)
            decodeInput(rgb, p.input, dwg);
        else {  // isAfterInputDecode: input already scene-linear DWG
            dwg[0] = rgb[0]; dwg[1] = rgb[1]; dwg[2] = rgb[2];
        }
        const double gain = std::exp2((double)p.exposure);
        for (int c = 0; c < 3; ++c)
            dwg[c] = (float)((double)dwg[c] * (double)p.balance[c] * gain);
        y[0] = encode(dwg[0]); y[1] = encode(dwg[1]); y[2] = encode(dwg[2]);
    }

    if (p.contrast != 1.0f)
        for (float &v : y) v = contrast(v, p.contrast);
    if (p.density != 0.0f)
        for (float &v : y) v = density(v, p.density);
    if (p.saturation != 1.0f) saturate(y, p.saturation);
    if (p.hueShift != 0.0f) hueRotate(y, p.hueShift);
    for (int c = 0; c < 3; ++c)
        y[c] = (float)((double)y[c] + (double)p.printerLight[c] -
                       (double)p.printerPower);

    if (isFnwsWorking) {
        // already FNWS: leave output encoded
        for (int c = 0; c < 3; ++c) rgb[c] = y[c];
    } else {
        float outDwg[3] = {decode(y[0]), decode(y[1]), decode(y[2])};
        encodeOutput(outDwg, p.output, rgb);
    }
}

}  // namespace fnws
