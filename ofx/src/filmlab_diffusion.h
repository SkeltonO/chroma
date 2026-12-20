#pragma once

#include <array>
#include <cstddef>

// Included by filmlab_ofx.cpp after the common OFX utilities and filmlab_lens.h.
//
// FilmLab Diffusion: an approximate optical diffusion filter. A highlight-
// weighted, multi-scale blur is mixed over the source: emphasis keeps shadows
// clean, fine softness tightens the glow, veil adds a low-contrast mist, and
// tint/saturation trim the diffused light only. Filter names identify the kind
// of filter a preset approximates; values are original, not measured copies,
// and imply no affiliation or endorsement.
namespace filmlab_diffusion {

using Pixel = filmlab_lens::Pixel;
using Frame = filmlab_lens::Frame;

constexpr char kSource[] = kOfxImageEffectSimpleSourceClipName;

struct Settings {
    bool srgb = false;
    float mix = 1.0f;
    float amount = 0.0f, radius = 40.0f;
    float emphasis = 0.5f, threshold = 0.5f;
    float veil = 0.0f, fine = 0.0f;
    float tint = 0.0f, saturation = 0.0f;

    bool identity() const {
        return mix == 0.0f || (amount == 0.0f && veil == 0.0f);
    }
};

struct Control {
    const char *name;
    const char *label;
    float Settings::*member;
    float initial, minimum, maximum, increment;
};

constexpr Control kControls[] = {
    {"diffusionMix", "Diffusion blend", &Settings::mix, 1, 0, 1, .01f},
    {"diffusionAmount", "Diffusion amount", &Settings::amount, 0, 0, 1, .01f},
    {"diffusionRadius", "Diffusion radius (px)", &Settings::radius, 40, 1, 200, 1},
    {"diffusionEmphasis", "Highlight emphasis", &Settings::emphasis, .5f, 0, 1, .01f},
    {"diffusionThreshold", "Highlight threshold (linear)", &Settings::threshold, .5f, 0, 4, .01f},
    {"diffusionVeil", "Mist veil", &Settings::veil, 0, 0, 1, .01f},
    {"diffusionFine", "Fine softness", &Settings::fine, 0, 0, 1, .01f},
    {"diffusionTint", "Warm / cool tint", &Settings::tint, 0, -1, 1, .01f},
    {"diffusionSaturation", "Diffusion saturation", &Settings::saturation, 0, -1, 1, .01f},
};

static const std::vector<StagePreset> kPresets = {
    {"Pro Mist 1/8", {{"diffusionAmount", .12}, {"diffusionRadius", 28},
        {"diffusionEmphasis", .45}, {"diffusionThreshold", .6}, {"diffusionVeil", .04},
        {"diffusionFine", .05}, {"diffusionTint", .08}, {"diffusionSaturation", .05}}},
    {"Pro Mist 1/4", {{"diffusionAmount", .22}, {"diffusionRadius", 36},
        {"diffusionEmphasis", .5}, {"diffusionThreshold", .55}, {"diffusionVeil", .08},
        {"diffusionFine", .08}, {"diffusionTint", .12}, {"diffusionSaturation", .08}}},
    {"Black Pro Mist 1/8", {{"diffusionAmount", .1}, {"diffusionRadius", 30},
        {"diffusionEmphasis", .6}, {"diffusionThreshold", .65}, {"diffusionVeil", .02},
        {"diffusionFine", .06}, {"diffusionTint", .05}}},
    {"Black Pro Mist 1/4", {{"diffusionAmount", .19}, {"diffusionRadius", 40},
        {"diffusionEmphasis", .65}, {"diffusionThreshold", .6}, {"diffusionVeil", .04},
        {"diffusionFine", .1}, {"diffusionTint", .08}}},
    {"Hollywood Black Magic 1/8", {{"diffusionAmount", .15}, {"diffusionRadius", 42},
        {"diffusionEmphasis", .55}, {"diffusionThreshold", .5}, {"diffusionVeil", .09},
        {"diffusionFine", .18}, {"diffusionTint", .12}, {"diffusionSaturation", .1}}},
    {"Hollywood Black Magic 1/4", {{"diffusionAmount", .27}, {"diffusionRadius", 52},
        {"diffusionEmphasis", .55}, {"diffusionThreshold", .45}, {"diffusionVeil", .16},
        {"diffusionFine", .3}, {"diffusionTint", .18}, {"diffusionSaturation", .15}}},
    {"Glimmer Glass 1/8", {{"diffusionAmount", .1}, {"diffusionRadius", 24},
        {"diffusionEmphasis", .9}, {"diffusionThreshold", .9}, {"diffusionVeil", .01},
        {"diffusionFine", .22}, {"diffusionTint", .03}, {"diffusionSaturation", .15}}},
    {"Glimmer Glass 1/4", {{"diffusionAmount", .18}, {"diffusionRadius", 30},
        {"diffusionEmphasis", .92}, {"diffusionThreshold", .8}, {"diffusionVeil", .02},
        {"diffusionFine", .35}, {"diffusionTint", .05}, {"diffusionSaturation", .25}}},
    {"Soft FX 1/2", {{"diffusionAmount", .18}, {"diffusionRadius", 34},
        {"diffusionEmphasis", .35}, {"diffusionThreshold", .7}, {"diffusionVeil", .05},
        {"diffusionFine", .35}, {"diffusionTint", .04}}},
    {"Soft FX 1", {{"diffusionAmount", .32}, {"diffusionRadius", 46},
        {"diffusionEmphasis", .35}, {"diffusionThreshold", .65}, {"diffusionVeil", .1},
        {"diffusionFine", .6}, {"diffusionTint", .08}, {"diffusionSaturation", .05}}},
    {"Classic Soft 1/4", {{"diffusionAmount", .14}, {"diffusionRadius", 30},
        {"diffusionEmphasis", .4}, {"diffusionThreshold", .7}, {"diffusionVeil", .04},
        {"diffusionFine", .25}, {"diffusionTint", .06}}},
    {"Classic Soft 1/2", {{"diffusionAmount", .25}, {"diffusionRadius", 42},
        {"diffusionEmphasis", .4}, {"diffusionThreshold", .65}, {"diffusionVeil", .08},
        {"diffusionFine", .45}, {"diffusionTint", .1}, {"diffusionSaturation", .05}}},
    {"Fog 1/4", {{"diffusionAmount", .2}, {"diffusionRadius", 55},
        {"diffusionEmphasis", .25}, {"diffusionThreshold", .8}, {"diffusionVeil", .3},
        {"diffusionFine", .1}, {"diffusionTint", .05}, {"diffusionSaturation", -.15}}},
    {"Fog 1/2", {{"diffusionAmount", .34}, {"diffusionRadius", 78},
        {"diffusionEmphasis", .2}, {"diffusionThreshold", .9}, {"diffusionVeil", .5},
        {"diffusionFine", .15}, {"diffusionTint", .08}, {"diffusionSaturation", -.15}}},
    {"Pearlescent 1/4", {{"diffusionAmount", .16}, {"diffusionRadius", 34},
        {"diffusionEmphasis", .6}, {"diffusionThreshold", .6}, {"diffusionVeil", .06},
        {"diffusionFine", .2}, {"diffusionTint", .1}, {"diffusionSaturation", .2}}},
    {"Satin 1/2", {{"diffusionAmount", .18}, {"diffusionRadius", 38},
        {"diffusionEmphasis", .5}, {"diffusionThreshold", .6}, {"diffusionVeil", .06},
        {"diffusionFine", .15}, {"diffusionTint", .04}, {"diffusionSaturation", .05}}},
    {"Smoque 1/2", {{"diffusionAmount", .24}, {"diffusionRadius", 62},
        {"diffusionEmphasis", .45}, {"diffusionThreshold", .6}, {"diffusionVeil", .18},
        {"diffusionFine", .08}, {"diffusionTint", .14}, {"diffusionSaturation", -.05}}},
    {"Radiant Soft 1/4", {{"diffusionAmount", .16}, {"diffusionRadius", 40},
        {"diffusionEmphasis", .7}, {"diffusionThreshold", .55}, {"diffusionVeil", .08},
        {"diffusionFine", .2}, {"diffusionTint", .1}, {"diffusionSaturation", .1}}},
    {"Radiant Soft 1/2", {{"diffusionAmount", .28}, {"diffusionRadius", 56},
        {"diffusionEmphasis", .7}, {"diffusionThreshold", .5}, {"diffusionVeil", .14},
        {"diffusionFine", .32}, {"diffusionTint", .14}, {"diffusionSaturation", .15}}},
    {"LoCon 1/4", {{"diffusionAmount", .18}, {"diffusionRadius", 58},
        {"diffusionEmphasis", .35}, {"diffusionThreshold", .65}, {"diffusionVeil", .14},
        {"diffusionFine", .08}, {"diffusionTint", .04}, {"diffusionSaturation", -.05}}},
    {"Black Frost 1/4", {{"diffusionAmount", .17}, {"diffusionRadius", 32},
        {"diffusionEmphasis", .75}, {"diffusionThreshold", .65}, {"diffusionVeil", .03},
        {"diffusionFine", .18}, {"diffusionTint", .03}}},
    {"Black Diffusion FX 1/4", {{"diffusionAmount", .16}, {"diffusionRadius", 36},
        {"diffusionEmphasis", .8}, {"diffusionThreshold", .7}, {"diffusionVeil", .03},
        {"diffusionFine", .12}, {"diffusionTint", .02}}},
    {"Mitchell Diff B", {{"diffusionAmount", .26}, {"diffusionRadius", 48},
        {"diffusionEmphasis", .5}, {"diffusionThreshold", .55}, {"diffusionVeil", .1},
        {"diffusionFine", .12}, {"diffusionTint", .06}}},
    {"Optical Linear", {{"diffusionAmount", .28}, {"diffusionRadius", 46},
        {"diffusionEmphasis", .72}, {"diffusionThreshold", .35}, {"diffusionVeil", .08},
        {"diffusionFine", .05}}},
    {"Optical Exponential", {{"diffusionAmount", .38}, {"diffusionRadius", 78},
        {"diffusionEmphasis", .86}, {"diffusionThreshold", .28}, {"diffusionVeil", .05},
        {"diffusionFine", .02}}},
};

static void applyPreset(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    const int selected = selectedStagePreset(set, in, "diffusionPreset", kPresets.size());
    if (!selected) return;
    for (const auto &control : kControls) setIfExists(set, control.name, control.initial);
    if (selected > 1)
        for (const auto &[name, value] : kPresets[selected - 2].values)
            setIfExists(set, name, value);
}

static Settings readSettings(OfxImageEffectHandle instance, OfxTime time) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    Settings settings;
    int encoding = 0;
    if (auto handle = getParam(set, "diffusionEncoding"))
        gParam->paramGetValueAtTime(handle, time, &encoding);
    settings.srgb = encoding == 1;
    for (const auto &control : kControls) {
        double value = control.initial;
        if (auto handle = getParam(set, control.name))
            gParam->paramGetValueAtTime(handle, time, &value);
        if (std::isfinite(value))
            settings.*(control.member) = std::clamp((float)value, control.minimum, control.maximum);
    }
    return settings;
}

static OfxStatus describe(OfxImageEffectHandle instance) {
    OfxPropertySetHandle props = nullptr;
    gEffect->getPropertySet(instance, &props);
    static const std::string label = std::string("FilmLab Diffusion ") + kVersion;
    gProp->propSetString(props, kOfxPropLabel, 0, label.c_str());
    gProp->propSetString(props, kOfxImageEffectPluginPropGrouping, 0, "FilmLab");
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 0, kOfxImageEffectContextFilter);
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 1, kOfxImageEffectContextGeneral);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 0, kOfxBitDepthFloat);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 1, kOfxBitDepthShort);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 2, kOfxBitDepthByte);
    gProp->propSetString(props, kOfxImageEffectPluginRenderThreadSafety, 0, kOfxImageEffectRenderFullySafe);
    gProp->propSetInt(props, kOfxImageEffectPropSupportsTiles, 0, 0);
    gProp->propSetInt(props, kOfxImageEffectPluginPropHostFrameThreading, 0, 0);
    return kOfxStatOK;
}

static OfxStatus describeInContext(OfxImageEffectHandle instance) {
    for (const char *name : {kSource, kOfxImageEffectOutputClipName}) {
        OfxPropertySetHandle props = nullptr;
        gEffect->clipDefine(instance, name, &props);
        gProp->propSetString(props, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
        gProp->propSetString(props, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);
        gProp->propSetInt(props, kOfxImageEffectPropSupportsTiles, 0, 0);
    }
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    defineStagePresets(set, "diffusionPreset", kPresets);
    const char *encodings[] = {"Scene-linear", "sRGB"};
    defineChoice(set, "diffusionEncoding", "Input and output encoding", 2, encodings);
    for (const auto &control : kControls)
        defineDouble(set, control.name, control.label, control.initial,
                     control.minimum, control.maximum, control.increment);
    addPage(set, "diffusionPresetPage", "Preset and blend", {"diffusionPreset",
            "diffusionEncoding", "diffusionMix", "diffusionAmount", "diffusionRadius"});
    addPage(set, "diffusionCharacterPage", "Character", {"diffusionEmphasis",
            "diffusionThreshold", "diffusionVeil", "diffusionFine", "diffusionTint",
            "diffusionSaturation"});
    return kOfxStatOK;
}

static inline float luminance(const Pixel &p) {
    return 0.2126f * p[0] + 0.7152f * p[1] + 0.0722f * p[2];
}

// Returns straight RGB of an alpha-weighted blur of the premultiplied plane.
static std::vector<float> blurredPlane(const std::vector<float> &plane,
                                       const std::vector<float> &alpha, int width, int height,
                                       float sigma) {
    int step = 1;
    if (sigma > 16.0f && width >= 128 && height >= 128) step = 4;
    else if (sigma > 4.0f && width >= 64 && height >= 64) step = 2;

    if (step == 1) {
        std::vector<float> p = plane, a = alpha;
        filmlab::blurPlane(p, height, width, sigma);
        filmlab::blurPlane(a, height, width, sigma);
        for (size_t i = 0; i < p.size(); ++i) p[i] = a[i] > 1e-6f ? p[i] / a[i] : 0.0f;
        return p;
    }

    const int dw = (width + step - 1) / step;
    const int dh = (height + step - 1) / step;
    std::vector<float> dp((size_t)dw * dh, 0.0f), da((size_t)dw * dh, 0.0f);
    for (int dy = 0; dy < dh; ++dy) {
        const int y0 = dy * step, y1 = std::min(height, y0 + step);
        for (int dx = 0; dx < dw; ++dx) {
            const int x0 = dx * step, x1 = std::min(width, x0 + step);
            float sp = 0.0f, sa = 0.0f;
            int cnt = 0;
            for (int y = y0; y < y1; ++y)
                for (int x = x0; x < x1; ++x) {
                    const size_t idx = (size_t)y * width + x;
                    sp += plane[idx];
                    sa += alpha[idx];
                    ++cnt;
                }
            const float inv = 1.0f / (float)cnt;
            dp[(size_t)dy * dw + dx] = sp * inv;
            da[(size_t)dy * dw + dx] = sa * inv;
        }
    }
    filmlab::blurPlane(dp, dh, dw, sigma / (float)step);
    filmlab::blurPlane(da, dh, dw, sigma / (float)step);
    for (size_t i = 0; i < dp.size(); ++i) dp[i] = da[i] > 1e-6f ? dp[i] / da[i] : 0.0f;

    std::vector<float> out((size_t)width * height, 0.0f);
    for (int y = 0; y < height; ++y) {
        const float fy = std::clamp(((float)y + 0.5f) / (float)step - 0.5f, 0.0f, (float)(dh - 1));
        const int y0 = (int)fy, y1 = std::min(dh - 1, y0 + 1);
        const float wy = fy - (float)y0;
        for (int x = 0; x < width; ++x) {
            const float fx = std::clamp(((float)x + 0.5f) / (float)step - 0.5f, 0.0f, (float)(dw - 1));
            const int x0 = (int)fx, x1 = std::min(dw - 1, x0 + 1);
            const float wx = fx - (float)x0;
            const float v00 = dp[(size_t)y0 * dw + x0], v10 = dp[(size_t)y0 * dw + x1];
            const float v01 = dp[(size_t)y1 * dw + x0], v11 = dp[(size_t)y1 * dw + x1];
            out[(size_t)y * width + x] =
                (v00 * (1.0f - wx) + v10 * wx) * (1.0f - wy) +
                (v01 * (1.0f - wx) + v11 * wx) * wy;
        }
    }
    return out;
}

static void applyDiffusion(const Frame &source, Frame &out, const Settings &settings) {
    out = source;
    if (settings.identity()) return;
    const int width = source.width, height = source.height;
    const size_t count = source.pixels.size();
    if (width <= 0 || height <= 0) return;

    const float amount = std::clamp(settings.amount, 0.0f, 1.0f);
    const float veil = std::clamp(settings.veil, 0.0f, 1.0f);
    const float emphasis = std::clamp(settings.emphasis, 0.0f, 1.0f);
    const float threshold = std::max(0.0f, settings.threshold);
    const float fine = std::clamp(settings.fine, 0.0f, 1.0f);
    const float tint = std::clamp(settings.tint, -1.0f, 1.0f);
    const float saturation = std::clamp(settings.saturation, -1.0f, 1.0f);
    const float radius = std::clamp(settings.radius, 1.0f, 200.0f);
    const float tintGain[3] = {1.0f + 0.12f * tint, 1.0f + 0.02f * tint, 1.0f - 0.12f * tint};

    std::vector<float> alpha(count);
    for (size_t i = 0; i < count; ++i) alpha[i] = source.pixels[i][3];

    if (amount > 0.0f) {
        const float u = 1.0f - emphasis;
        const float wideSigma = radius;
        const float fineSigma = std::max(0.5f, radius * 0.22f);
        Frame diffused(width, height);
        for (size_t i = 0; i < count; ++i) diffused.pixels[i] = {0, 0, 0, alpha[i]};

        std::vector<float> drive(count), plane(count), wide, tight;
        for (int c = 0; c < 3; ++c) {
            for (size_t i = 0; i < count; ++i) {
                const Pixel &p = source.pixels[i];
                const float lum = luminance(p);
                const float gain = lum > threshold
                    ? std::max(0.0f, lum - threshold) / std::max(lum, 1e-6f) : 0.0f;
                const float emission = p[c] * gain;
                drive[i] = (u * p[c] + (1.0f - u) * emission) * alpha[i];
            }
            wide = blurredPlane(drive, alpha, width, height, wideSigma);
            if (fine > 0.0f) {
                tight = blurredPlane(drive, alpha, width, height, fineSigma);
                for (size_t i = 0; i < count; ++i)
                    diffused.pixels[i][c] = wide[i] * (1.0f - fine) + tight[i] * fine;
            } else {
                for (size_t i = 0; i < count; ++i) diffused.pixels[i][c] = wide[i];
            }
        }
        const float satGain = 1.0f + 0.5f * saturation;
        for (size_t i = 0; i < count; ++i) {
            Pixel &p = diffused.pixels[i];
            const float lum = luminance(p);
            for (int c = 0; c < 3; ++c)
                p[c] = (lum + (p[c] - lum) * satGain) * tintGain[c];
            for (int c = 0; c < 3; ++c)
                out.pixels[i][c] = source.pixels[i][c] * (1.0f - amount * u) + amount * p[c];
        }
    }

    if (veil > 0.0f) {
        const float veilSigma = std::max(1.0f, radius * 1.4f + 8.0f);
        Frame haze(width, height);
        for (size_t i = 0; i < count; ++i) haze.pixels[i] = {0, 0, 0, alpha[i]};
        std::vector<float> plane(count), blended;
        for (int c = 0; c < 3; ++c) {
            for (size_t i = 0; i < count; ++i) plane[i] = source.pixels[i][c] * alpha[i];
            blended = blurredPlane(plane, alpha, width, height, veilSigma);
            for (size_t i = 0; i < count; ++i) haze.pixels[i][c] = blended[i] * tintGain[c];
        }
        for (size_t i = 0; i < count; ++i)
            for (int c = 0; c < 3; ++c)
                out.pixels[i][c] = out.pixels[i][c] * (1.0f - 0.15f * veil) +
                                   0.35f * veil * haze.pixels[i][c] + 0.03f * veil;
    }

    if (settings.mix < 1.0f) {
        const float mix = std::clamp(settings.mix, 0.0f, 1.0f);
        for (size_t i = 0; i < count; ++i)
            for (int c = 0; c < 3; ++c)
                out.pixels[i][c] = source.pixels[i][c] +
                                   (out.pixels[i][c] - source.pixels[i][c]) * mix;
    }
    for (size_t i = 0; i < count; ++i) out.pixels[i][3] = source.pixels[i][3];
}

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle args,
                        OfxTime time, const Settings &settings) {
    OfxImageClipHandle sourceClip = nullptr, outputClip = nullptr;
    gEffect->clipGetHandle(instance, kSource, &sourceClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &outputClip, nullptr);
    filmlab_lens::Image src, dst;
    if (!sourceClip || !outputClip || !src.load(sourceClip, time) || !dst.load(outputClip, time))
        return gEffect->abort(instance) ? kOfxStatOK : kOfxStatFailed;
    OfxRectI window{};
    if (gProp->propGetIntN(args, kOfxImageEffectPropRenderWindow, 4, &window.x1) != kOfxStatOK)
        return kOfxStatFailed;
    window.x1 = std::max(window.x1, dst.bounds.x1);
    window.y1 = std::max(window.y1, dst.bounds.y1);
    window.x2 = std::min(window.x2, dst.bounds.x2);
    window.y2 = std::min(window.y2, dst.bounds.y2);
    if (window.x2 <= window.x1 || window.y2 <= window.y1) return kOfxStatOK;
    const long long windowPixels = (long long)(window.x2 - window.x1) * (long long)(window.y2 - window.y1);
    if (windowPixels > 100000000LL) return kOfxStatErrMemory;

    if (settings.identity() && src.premultiplied == dst.premultiplied) {
        for (int y = window.y1; y < window.y2; ++y) {
            for (int x = window.x1; x < window.x2; ++x) {
                const char *input = src.row(std::clamp(y, src.bounds.y1, src.bounds.y2 - 1));
                const int from = src.index(std::clamp(x, src.bounds.x1, src.bounds.x2 - 1));
                char *output = dst.row(y);
                const int to = dst.index(x);
                for (int c = 0; c < 3; ++c)
                    writeChan(output, to + c, dst.depth, readChan(input, from + c, src.depth));
                if (dst.channels == 4)
                    writeChan(output, to + 3, dst.depth, src.opaque ? 1.0f : readChan(input, from + 3, src.depth));
            }
        }
        return kOfxStatOK;
    }

    const int width = src.bounds.x2 - src.bounds.x1, height = src.bounds.y2 - src.bounds.y1;
    Frame original(width, height), result(width, height);
    for (int y = 0; y < height; ++y) {
        if (gEffect->abort(instance)) return kOfxStatOK;
        const char *row = src.row(y + src.bounds.y1);
        for (int x = 0; x < width; ++x) {
            const int index = x * src.channels;
            Pixel &p = original.at(x, y);
            p[3] = src.opaque ? 1.0f : readChan(row, index + 3, src.depth);
            for (int c = 0; c < 3; ++c)
                p[c] = readChan(row, index + c, src.depth);
            if (src.premultiplied && p[3] > 0.0f)
                for (int c = 0; c < 3; ++c) p[c] /= p[3];
            if (settings.srgb) filmlab::srgbToLinear(p.data(), p.data(), 3);
        }
    }
    applyDiffusion(original, result, settings);
    if (gEffect->abort(instance)) return kOfxStatOK;

    for (int y = window.y1; y < window.y2; ++y) {
        char *row = dst.row(y);
        const int sy = std::clamp(y - src.bounds.y1, 0, height - 1);
        for (int x = window.x1; x < window.x2; ++x) {
            const int sx = std::clamp(x - src.bounds.x1, 0, width - 1);
            Pixel p = result.at(sx, sy);
            if (settings.srgb) filmlab::linearToSrgb(p.data(), p.data(), 3);
            if (dst.premultiplied)
                for (int c = 0; c < 3; ++c) p[c] *= p[3];
            const int to = dst.index(x);
            for (int c = 0; c < 3; ++c) writeChan(row, to + c, dst.depth, p[c]);
            if (dst.channels == 4) writeChan(row, to + 3, dst.depth, p[3]);
        }
    }
    return kOfxStatOK;
}

}  // namespace filmlab_diffusion

static OfxStatus entryDiffusion(const char *action, const void *handle, OfxPropertySetHandle in,
                                OfxPropertySetHandle out) {
    using namespace filmlab_diffusion;
    auto instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionLoad) == 0 || std::strcmp(action, kOfxActionUnload) == 0 ||
            std::strcmp(action, kOfxActionCreateInstance) == 0 ||
            std::strcmp(action, kOfxActionDestroyInstance) == 0)
            return kOfxStatOK;
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            filmlab_diffusion::applyPreset(instance, in);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDescribe) == 0) return filmlab_diffusion::describe(instance);
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return filmlab_diffusion::describeInContext(instance);
        if (std::strcmp(action, kOfxImageEffectActionGetClipPreferences) == 0) {
            OfxImageClipHandle clip = nullptr;
            OfxPropertySetHandle props = nullptr;
            char *alphaMode = nullptr;
            if (gEffect->clipGetHandle(instance, kSource, &clip, &props) == kOfxStatOK &&
                gProp->propGetString(props, kOfxImageEffectPropPreMultiplication, 0, &alphaMode) == kOfxStatOK &&
                alphaMode) {
                gProp->propSetString(out, kOfxImageEffectPropPreMultiplication, 0, alphaMode);
                return kOfxStatOK;
            }
            return kOfxStatReplyDefault;
        }
        OfxTime time = 0.0;
        if (in) gProp->propGetDouble(in, kOfxPropTime, 0, &time);
        if (std::strcmp(action, kOfxImageEffectActionGetRegionsOfInterest) == 0) {
            OfxImageClipHandle clip = nullptr;
            OfxRectD rod{};
            if (gEffect->clipGetHandle(instance, kSource, &clip, nullptr) == kOfxStatOK &&
                gEffect->clipGetRegionOfDefinition(clip, time, &rod) == kOfxStatOK) {
                gProp->propSetDoubleN(out, "OfxImageClipPropRoI_Source", 4, &rod.x1);
                return kOfxStatOK;
            }
        }
        if (std::strcmp(action, kOfxImageEffectActionIsIdentity) == 0 &&
            readSettings(instance, time).identity()) {
            gProp->propSetString(out, kOfxPropName, 0, kSource);
            gProp->propSetDouble(out, kOfxPropTime, 0, time);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxImageEffectActionRender) == 0)
            return filmlab_diffusion::render(instance, in, time, readSettings(instance, time));
    } catch (...) {
        return kOfxStatFailed;
    }
    return kOfxStatReplyDefault;
}
