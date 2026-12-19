// Scene-linear Rec.709 grading controls for the FilmLab Look Development node.
#pragma once

#include <algorithm>
#include <cmath>

namespace filmlab {

struct LookDevParams {
    float exposure = 0.0f;   // stops
    float contrast = 1.0f;
    float pivot = 0.18f;     // linear-light reference
    float saturation = 1.0f;
    float density = 0.0f;    // stops of darkening at full saturation
    float hueDensity[6] = {}; // extra density for R, G, B, C, M, Y
    float warmth = 0.0f;     // red / blue gain in stops
    float tint = 0.0f;       // magenta / green gain in stops
    float shadow[3] = {};
    float midtone[3] = {};
    float highlight[3] = {};
};

inline float lookDevSmoothstep(float x) {
    const float t = std::clamp(x, 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

inline float lookDevHueDensity(const float *rgb, float peak, float span, const float *trims) {
    // Hue positions follow the RGB hue wheel from red through yellow to
    // magenta. A periodic smoothstep crossfade joins the six control points.
    constexpr int wheel[] = {0, 5, 1, 3, 2, 4};
    float hue;
    if (peak == rgb[0])
        hue = (rgb[1] - rgb[2]) / span;
    else if (peak == rgb[1])
        hue = 2.0f + (rgb[2] - rgb[0]) / span;
    else
        hue = 4.0f + (rgb[0] - rgb[1]) / span;
    if (hue < 0.0f) hue += 6.0f;
    if (!std::isfinite(hue) || !std::isfinite(span) || span <= 0.0f) return 0.0f;
    const int sector = static_cast<int>(std::clamp(hue, 0.0f, 5.9999f));
    const float blend = lookDevSmoothstep(hue - sector);
    const float a = trims[wheel[sector % 6]];
    const float b = trims[wheel[((sector % 6) + 1) % 6]];
    return a + blend * (b - a);
}

inline void applyLookDev(float *rgb, const LookDevParams &params) {
    // Scale RGB together for the tone curve, preserving chromaticity.
    const float luma = 0.2126f * rgb[0] + 0.7152f * rgb[1] + 0.0722f * rgb[2];
    const float pivot = std::max(params.pivot, 1e-6f);
    const float exposureGain = std::exp2(params.exposure);
    const float exposedLuma = luma * exposureGain;
    const float contrastGain = exposedLuma > 0.0f && params.contrast != 1.0f
        ? std::pow(std::max(exposedLuma / pivot, 1e-6f), params.contrast - 1.0f)
        : 1.0f;
    const float toneGain = exposureGain * contrastGain;
    const float toneLuma = luma * toneGain;

    for (int c = 0; c < 3; ++c) {
        const float value = rgb[c] * toneGain;
        rgb[c] = value + (params.saturation - 1.0f) * (value - toneLuma);
    }

    // Density reduces the brightness of chromatic colours by a common RGB
    // gain. Neutrals receive no density adjustment.
    const float peak = std::max({rgb[0], rgb[1], rgb[2], 0.0f});
    const float floor = std::min({rgb[0], rgb[1], rgb[2]});
    const float span = peak - floor;
    const float chroma = peak > 0.0f ? std::clamp(span / peak, 0.0f, 1.0f) : 0.0f;
    float density = params.density;
    if (chroma > 0.0f && std::any_of(params.hueDensity, params.hueDensity + 6,
                                     [](float trim) { return trim != 0.0f; }))
        density += lookDevHueDensity(rgb, peak, span, params.hueDensity);
    const float densityGain = std::exp2(-density * chroma);

    // The ranges crossfade over three stops on either side of the pivot,
    // with tonal assignment fixed before the density and colour adjustments.
    const float stops = std::log2(std::max(toneLuma / pivot, 1e-6f));
    const float shadows = lookDevSmoothstep(-stops / 3.0f);
    const float highlights = lookDevSmoothstep(stops / 3.0f);
    const float midtones = 1.0f - shadows - highlights;
    const float balance[3] = {params.warmth + params.tint * 0.5f, -params.tint,
                              -params.warmth + params.tint * 0.5f};
    for (int c = 0; c < 3; ++c) {
        const float trim = balance[c] + params.shadow[c] * shadows +
                           params.midtone[c] * midtones + params.highlight[c] * highlights;
        rgb[c] *= densityGain * std::exp2(trim);
    }
}

}  // namespace filmlab
