#pragma once

#include "filmlab_lookdev.h"

namespace filmlab_lookdev_ofx {

struct Control {
    const char *name;
    const char *label;
    float filmlab::LookDevParams::*member;
    double initial, minimum, maximum;
};

constexpr Control kControls[] = {
    {"lookExposure", "Exposure (stops)", &filmlab::LookDevParams::exposure, 0, -8, 8},
    {"lookContrast", "Contrast", &filmlab::LookDevParams::contrast, 1, .1, 3},
    {"lookPivot", "Contrast pivot", &filmlab::LookDevParams::pivot, .18, .01, 1},
    {"lookSaturation", "Saturation", &filmlab::LookDevParams::saturation, 1, 0, 2},
    {"lookDensity", "Colour density", &filmlab::LookDevParams::density, 0, -1, 1},
    {"lookWarmth", "Warmth", &filmlab::LookDevParams::warmth, 0, -1, 1},
    {"lookTint", "Tint", &filmlab::LookDevParams::tint, 0, -1, 1},
};

struct Triplet {
    const char *page;
    const char *label;
    const char *names[3];
    float (filmlab::LookDevParams::*member)[3];
};

constexpr Triplet kTones[] = {
    {"lookShadows", "Shadows", {"lookShadowR", "lookShadowG", "lookShadowB"},
     &filmlab::LookDevParams::shadow},
    {"lookMidtones", "Midtones", {"lookMidtoneR", "lookMidtoneG", "lookMidtoneB"},
     &filmlab::LookDevParams::midtone},
    {"lookHighlights", "Highlights", {"lookHighlightR", "lookHighlightG", "lookHighlightB"},
     &filmlab::LookDevParams::highlight},
};

constexpr const char *kHueNames[] = {
    "lookHueRed", "lookHueGreen", "lookHueBlue",
    "lookHueCyan", "lookHueMagenta", "lookHueYellow",
};
constexpr const char *kHueLabels[] = {"Red", "Green", "Blue", "Cyan", "Magenta", "Yellow"};

static const std::vector<StagePreset> kPresets = {
    {"Contour - Selective Density", {{"lookHueRed", .17}, {"lookHueGreen", .24},
        {"lookHueBlue", .18}, {"lookSaturation", .95}}},
    {"Contour - Cool Shadows Warm Highlights", {{"lookShadowB", .13},
        {"lookShadowR", -.05}, {"lookHighlightR", .09}, {"lookHighlightB", -.06}}},
    {"Compass - Gentle Colour Timing", {{"lookContrast", 1.08}, {"lookWarmth", .07},
        {"lookSaturation", .95}}},
    {"Resolve Film Look Creator - Soft Neutral", {{"lookContrast", .92},
        {"lookSaturation", .88}, {"lookDensity", .12}}},
};

static void applyPreset(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    const int selected = selectedStagePreset(set, in, "lookPreset", kPresets.size());
    if (!selected) return;
    for (const auto &control : kControls) setIfExists(set, control.name, control.initial);
    for (const auto &tone : kTones)
        for (const auto *name : tone.names) setIfExists(set, name, 0.0);
    for (const auto *name : kHueNames) setIfExists(set, name, 0.0);
    if (selected > 1)
        for (const auto &[name, value] : kPresets[selected - 2].values) setIfExists(set, name, value);
}

static OfxStatus describeInContext(OfxImageEffectHandle instance) {
    for (const char *name : {kOfxImageEffectSimpleSourceClipName, kOfxImageEffectOutputClipName}) {
        OfxPropertySetHandle props = nullptr;
        gEffect->clipDefine(instance, name, &props);
        gProp->propSetString(props, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
        gProp->propSetString(props, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);
    }

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    defineStagePresets(set, "lookPreset", kPresets);
    const char *encodings[] = {"Scene-linear Rec.709", "sRGB"};
    defineChoice(set, "lookEncoding", "Input and output encoding", 2, encodings);
    std::vector<const char *> general = {"lookPreset", "lookEncoding"};
    for (const Control &control : kControls) {
        defineDouble(set, control.name, control.label, control.initial, control.minimum, control.maximum, .01);
        general.push_back(control.name);
    }
    addPage(set, "lookGeneral", "Look Development", general);

    const char *channels[] = {"Red (stops)", "Green (stops)", "Blue (stops)"};
    for (const Triplet &tone : kTones) {
        for (int c = 0; c < 3; ++c)
            defineDouble(set, tone.names[c], channels[c], 0, -2, 2, .01);
        addPage(set, tone.page, tone.label, {tone.names[0], tone.names[1], tone.names[2]});
    }
    std::vector<const char *> hues;
    for (int c = 0; c < 6; ++c) {
        defineDouble(set, kHueNames[c], kHueLabels[c], 0, -2, 2, .01);
        hues.push_back(kHueNames[c]);
    }
    addPage(set, "lookHueDensity", "Hue Density (stops)", hues);
    return kOfxStatOK;
}

static float valueAt(OfxParamSetHandle set, const char *name, OfxTime time, double value) {
    if (OfxParamHandle handle = getParam(set, name))
        gParam->paramGetValueAtTime(handle, time, &value);
    return static_cast<float>(value);
}

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxTime time = 0.0;
    gProp->propGetDouble(in, kOfxPropTime, 0, &time);
    OfxRectI window{};
    if (gProp->propGetIntN(in, kOfxImageEffectPropRenderWindow, 4, &window.x1) != kOfxStatOK)
        return kOfxStatFailed;

    OfxImageClipHandle source = nullptr, output = nullptr;
    gEffect->clipGetHandle(instance, kOfxImageEffectSimpleSourceClipName, &source, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &output, nullptr);
    filmlab_lens::Image src, dst;
    if (!source || !output || !src.load(source, time) || !dst.load(output, time))
        return gEffect->abort(instance) ? kOfxStatOK : kOfxStatFailed;

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    filmlab::LookDevParams params;
    int encoding = 0;
    if (OfxParamHandle handle = getParam(set, "lookEncoding"))
        gParam->paramGetValueAtTime(handle, time, &encoding);
    bool altered = false;
    for (const Control &control : kControls) {
        float value = valueAt(set, control.name, time, control.initial);
        params.*(control.member) = value;
        altered |= value != static_cast<float>(control.initial);
    }
    for (const Triplet &tone : kTones) {
        auto &values = params.*(tone.member);
        for (int c = 0; c < 3; ++c) {
            values[c] = valueAt(set, tone.names[c], time, 0);
            altered |= values[c] != 0.0f;
        }
    }

    for (int c = 0; c < 6; ++c) {
        params.hueDensity[c] = valueAt(set, kHueNames[c], time, 0);
        altered |= params.hueDensity[c] != 0.0f;
    }

    const int left = std::max({window.x1, src.bounds.x1, dst.bounds.x1});
    const int right = std::min({window.x2, src.bounds.x2, dst.bounds.x2});
    const int bottom = std::max({window.y1, src.bounds.y1, dst.bounds.y1});
    const int top = std::min({window.y2, src.bounds.y2, dst.bounds.y2});
    for (int y = bottom; y < top; ++y) {
        if (gEffect->abort(instance)) return kOfxStatOK;
        const char *sourceRow = src.row(y);
        char *outputRow = dst.row(y);
        for (int x = left; x < right; ++x) {
            const int from = src.index(x), to = dst.index(x);
            float rgb[3] = {readChan(sourceRow, from, src.depth),
                            readChan(sourceRow, from + 1, src.depth),
                            readChan(sourceRow, from + 2, src.depth)};
            const float alpha = src.opaque ? 1.0f : readChan(sourceRow, from + 3, src.depth);
            if (altered || src.premultiplied != dst.premultiplied) {
                if (src.premultiplied && alpha > 0.0f)
                    for (float &value : rgb) value /= alpha;
                if (altered) {
                    if (encoding == 1) filmlab::srgbToLinear(rgb, rgb, 3);
                    filmlab::applyLookDev(rgb, params);
                    if (encoding == 1) filmlab::linearToSrgb(rgb, rgb, 3);
                }
                if (dst.premultiplied)
                    for (float &value : rgb) value *= alpha;
            }
            for (int c = 0; c < 3; ++c) writeChan(outputRow, to + c, dst.depth, rgb[c]);
            if (dst.channels == 4) writeChan(outputRow, to + 3, dst.depth, alpha);
        }
    }
    return kOfxStatOK;
}

}  // namespace filmlab_lookdev_ofx

static OfxStatus entryLookDev(const char *action, const void *handle, OfxPropertySetHandle in,
                              OfxPropertySetHandle out) {
    auto instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            filmlab_lookdev_ofx::applyPreset(instance, in);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDescribe) == 0) {
            const auto status = describe(instance, FilmStage::Combined);
            OfxPropertySetHandle props = nullptr;
            gEffect->getPropertySet(instance, &props);
            static const std::string label = std::string("FilmLab Look Development ") + kVersion;
            gProp->propSetString(props, kOfxPropLabel, 0, label.c_str());
            gProp->propSetString(props, kOfxImageEffectPluginRenderThreadSafety, 0,
                                 kOfxImageEffectRenderFullySafe);
            return status;
        }
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return filmlab_lookdev_ofx::describeInContext(instance);
        if (std::strcmp(action, kOfxImageEffectActionRender) == 0)
            return filmlab_lookdev_ofx::render(instance, in);
        if (std::strcmp(action, kOfxImageEffectActionGetClipPreferences) == 0)
            return entryLens(action, handle, in, out);
        if (std::strcmp(action, kOfxActionLoad) == 0 || std::strcmp(action, kOfxActionUnload) == 0 ||
            std::strcmp(action, kOfxActionCreateInstance) == 0 ||
            std::strcmp(action, kOfxActionDestroyInstance) == 0)
            return kOfxStatOK;
        return kOfxStatReplyDefault;
    } catch (...) {
        return kOfxStatFailed;
    }
}
