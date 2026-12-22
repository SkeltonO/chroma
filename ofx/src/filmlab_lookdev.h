// Scene-linear Rec.709 grading controls for the FilmLab Look Development node.
#pragma once

#include <algorithm>
#include <cmath>

namespace filmlab {

struct LookDevParams {
    float preserveColor=1, hueFocus=0, chromaSat[3]={1,1,1};
    float satOn[3]={1,1,1}, densityOn[3]={1,1,1};
    float invert[3]={}, highlightMask[3]={};
    float satAxis[3] = {}, densityAxis[3] = {};
    float satMask = 0, densityMask = 0, hueMask = 0, splitMask = 0;
    float splitInvert = 0, splitHighlight = 0;
    float splitWidth = 3, neutralWidth = 0, splitBias = 0, lowSubtract = 0, highSubtract = 0;
    float splitCurveStart = 0, splitCurveEnd = 1, splitFloorDiverge = 0, splitPeakDiverge = 0;
    float mix = 1.f;
    float toe = 0, shoulder = 0, black = 0, white = 1;
    float rotation = 0, hueShift[6] = {}, hueSat[6] = {};
    float split = 0, shadowHue = 215, highlightHue = 40, splitBalance = 0;
    float lowSat = 1, midSat = 1, highSat = 1, focus = 1;
    float splitSatGain = 1, splitSatPivot = .5f, splitSatLoHi = .5f;
    float toeLength = 3, shoulderLength = 3;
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

// Opponent controls add equal and opposite offsets to complementary hues.
inline void prepareLookDev(LookDevParams &p) {
    for (int i=0; i<3; ++i) {
        p.hueSat[i] += p.satAxis[i]*p.satOn[i];
        p.hueSat[i+3] -= p.satAxis[i]*p.satOn[i];
        p.hueDensity[i] += p.densityAxis[i]*p.densityOn[i];
        p.hueDensity[i+3] -= p.densityAxis[i]*p.densityOn[i];
    }
}

// Zero is unmasked. Negative selects the low end, positive the high end.
inline float lookRange(float amount, float position) {
    return 1.f - std::abs(amount)*(amount < 0 ? position : 1.f-position);
}

inline float lookToneGain(float luma,float pivot,float exposureGain,const LookDevParams &params) {
    const float exposedLuma = luma * exposureGain;
    const float contrastGain = exposedLuma > 0.0f && params.contrast != 1.0f
        ? std::pow(std::max(exposedLuma / pivot, 1e-6f), params.contrast - 1.0f)
        : 1.0f;
    float toneGain = exposureGain * contrastGain;
    if (exposedLuma > 0 && (params.toe || params.shoulder)) {
        // Compress distances in stops, joining the straight line at middle grey.
        const float distance = std::log2(std::max(luma*toneGain/pivot, 1e-8f));
        const float bend = distance < 0 ? params.toe : params.shoulder;
        toneGain *= std::exp2(distance / (1.f + bend*.45f*std::abs(distance)/(distance < 0 ? params.toeLength : params.shoulderLength)) - distance);
    }
    return toneGain;
}

inline void applyLookDev(float *rgb, const LookDevParams &params) {
    if (params.mix <= 0) return;
    const float source[] = {rgb[0], rgb[1], rgb[2]};
    // Scale RGB together for the tone curve, preserving chromaticity.
    float luma = 0.2126f * rgb[0] + 0.7152f * rgb[1] + 0.0722f * rgb[2];
    const float pivot = std::max(params.pivot, 1e-6f);
    const float exposureGain = std::exp2(params.exposure);
    float toneGain = lookToneGain(luma,pivot,exposureGain,params);
    if (params.preserveColor < 1 && (params.contrast!=1 || params.toe || params.shoulder)) {
        for (int c=0;c<3;++c) {
            const float channelGain=lookToneGain(rgb[c],pivot,exposureGain,params);
            rgb[c] *= params.preserveColor*toneGain+(1-params.preserveColor)*channelGain;
        }
        luma=.2126f*rgb[0]+.7152f*rgb[1]+.0722f*rgb[2];
        toneGain=1;
    }
    const float toneLuma = luma * toneGain;

    const float stops = std::log2(std::max(toneLuma / pivot, 1e-6f));
    const float shadows = lookDevSmoothstep(-stops / 3.0f);
    const float highlights = lookDevSmoothstep(stops / 3.0f);
    const float midtones = 1.f - shadows - highlights;
    float sat = params.saturation;
    const float splitStops = stops - (params.splitSatPivot - .5f) * 6.f;
    const float satShadows = lookDevSmoothstep(-splitStops / 3.0f);
    const float satHighlights = lookDevSmoothstep(splitStops / 3.0f);
    const float satMidtones = 1.f - satShadows - satHighlights;
    const float splitSatDelta =
        satShadows*(2.f*params.splitSatLoHi)*(params.lowSat-1.f) +
        satMidtones*(params.midSat-1.f) +
        satHighlights*(2.f*(1.f-params.splitSatLoHi))*(params.highSat-1.f);
    const float splitSat = 1.f + params.splitSatGain * splitSatDelta;
    float degrees = params.rotation;
    const auto nonzero = [](float x) { return x != 0; };
    if (std::any_of(params.hueShift, params.hueShift+6, nonzero) ||
        std::any_of(params.hueSat, params.hueSat+6, nonzero)) {
        const float top = std::max({rgb[0],rgb[1],rgb[2]});
        const float span = top - std::min({rgb[0],rgb[1],rgb[2]});
        if (span > 1e-7f) {
            sat *= 1.f + lookDevHueDensity(rgb, top, span, params.hueSat);
            float shift = lookDevHueDensity(rgb, top, span, params.hueShift);
            if (params.hueFocus>0) {
                // Restrict hue edits to stronger chroma without hard edges.
                const float purity=top>0 ? std::clamp(span/top,0.f,1.f) : 0.f;
                shift *= std::pow(purity,params.hueFocus);
            }
            degrees += shift;
        }
    }
    if (params.chromaSat[0]!=1 || params.chromaSat[1]!=1 || params.chromaSat[2]!=1) {
        const float top=std::max({rgb[0],rgb[1],rgb[2]});
        const float chroma=top>0 ? 1-std::min({rgb[0],rgb[1],rgb[2]})/top : 0;
        const float low=lookDevSmoothstep(1-2*chroma), high=lookDevSmoothstep(2*chroma-1);
        sat *= low*params.chromaSat[0]+(1-low-high)*params.chromaSat[1]+high*params.chromaSat[2];
    }
    const float range = lookDevSmoothstep(.5f + stops/6.f);
    auto mask = [&](int i,float amount) {
        const float weight=lookRange(amount,range);
        return params.invert[i] ? 1-weight : weight;
    };
    if (params.highlightMask[0] || params.highlightMask[1] || params.highlightMask[2] ||
        params.splitHighlight) {
        float weight;
        if (params.highlightMask[0]) weight=mask(0,params.satMask);
        else if (params.highlightMask[1]) weight=mask(1,params.densityMask);
        else if (params.highlightMask[2]) weight=mask(2,params.hueMask);
        else {
            const float peak=std::max({rgb[0],rgb[1],rgb[2],0.f});
            const float floor=std::min({rgb[0],rgb[1],rgb[2]});
            const float chroma=peak>0 ? std::clamp((peak-floor)/peak,0.f,1.f) : 0.f;
            weight=lookRange(params.splitMask,chroma);
            if (params.splitInvert) weight=1.f-weight;
        }
        std::fill_n(rgb,3,weight);
        return;
    }
    sat = std::max(0.f, splitSat) * std::max(0.f, 1.f + (sat-1.f)*mask(0,params.satMask));
    degrees *= mask(2,params.hueMask);
    for (int c = 0; c < 3; ++c) {
        const float value = rgb[c] * toneGain;
        rgb[c] = value + (sat - 1.f) * (value - toneLuma);
    }
    if (degrees != 0.f) {
        // Rotate the two colour differences and reconstruct green at constant luma.
        const float angle = degrees * .01745329252f;
        const float u = (rgb[0]-toneLuma)/1.5748f, v = (rgb[2]-toneLuma)/1.8556f;
        rgb[0] = toneLuma + 1.5748f*(u*std::cos(angle)+v*std::sin(angle));
        rgb[2] = toneLuma + 1.8556f*(v*std::cos(angle)-u*std::sin(angle));
        rgb[1] = (toneLuma-.2126f*rgb[0]-.0722f*rgb[2])/.7152f;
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
    density *= mask(1,params.densityMask);
    const float densityGain = std::exp2(-density * (params.focus == 1 ? chroma : std::pow(chroma, params.focus)));

    const float relative = stops-params.splitBalance;
    const float splitPosition = std::clamp(.5f + relative / 6.f, 0.f, 1.f);
    const float curveEdge = .05f;
    const float curveStart = params.splitFloorDiverge > 0 ? 0.f : params.splitCurveStart;
    const float curveEnd = params.splitPeakDiverge > 0 ? 1.f : params.splitCurveEnd;
    const float curveMask = curveEnd > curveStart
        ? lookDevSmoothstep((splitPosition - curveStart + curveEdge) / curveEdge) *
          lookDevSmoothstep((curveEnd + curveEdge - splitPosition) / curveEdge)
        : 0.f;
    const float lo = lookDevSmoothstep((-relative-params.neutralWidth)/params.splitWidth) * curveMask;
    const float hi = lookDevSmoothstep((relative-params.neutralWidth)/params.splitWidth) * curveMask;
    const float splitMaskWeight = lookRange(params.splitMask,chroma);
    const float strength = params.split *
        (params.splitInvert ? 1.f - splitMaskWeight : splitMaskWeight);
    const float floorDiverge = 1.f + params.splitFloorDiverge;
    const float peakDiverge = 1.f + params.splitPeakDiverge;
    const float balance[3] = {params.warmth + params.tint * 0.5f, -params.tint,
                              -params.warmth + params.tint * 0.5f};
    for (int c = 0; c < 3; ++c) {
        float tint = 0;
        if (params.split != 0) {
            const float low = std::cos((params.shadowHue - 120*c)*.01745329252f);
            const float high = std::cos((params.highlightHue - 120*c)*.01745329252f);
            tint = strength * (lo*(1.f-params.splitBias)*(low-params.lowSubtract)*floorDiverge +
                               hi*(1.f+params.splitBias)*(high-params.highSubtract)*peakDiverge);
        }
        const float trim = tint + balance[c] + params.shadow[c] * shadows +
                           params.midtone[c] * midtones + params.highlight[c] * highlights;
        rgb[c] *= densityGain * std::exp2(trim);
        rgb[c] = params.black + rgb[c]*(params.white-params.black);
        if (params.mix < 1) rgb[c] = source[c] + params.mix*(rgb[c]-source[c]);
    }
}

}  // namespace filmlab
