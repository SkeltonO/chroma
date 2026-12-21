#pragma once

#include "filmlab_lookdev.h"

namespace filmlab_lookdev_ofx {

using Params = filmlab::LookDevParams;
struct Control {
    const char *name, *label;
    float &(*value)(Params &);
    double minimum, maximum;
};
struct Module {
    const char *group, *label, *enabled, *reset;
    std::vector<Control> controls;
};

// Keep saved parameter IDs independent of position in the inspector.
#define TRIM(id, label, member, lo, hi) {id, label, [](Params &p) -> float & { return p.member; }, lo, hi}
static const Module modules[] = {
    {"lookGroupBalance", "Balance", "lookEnableBalance", "lookResetBalance", {
        TRIM("lookExposure", "Exposure (stops)", exposure, -8, 8),
        TRIM("lookWarmth", "Warmth", warmth, -1, 1),
        TRIM("lookTint", "Tint", tint, -1, 1),
    }},
    {"lookGroupCurve", "Curve", "lookEnableCurve", "lookResetCurve", {
        TRIM("lookContrast", "Contrast", contrast, 0.1, 3),
        TRIM("lookPivot", "Pivot", pivot, 0.01, 1),
        TRIM("lookBlack", "Black point", black, -0.1, 0.1),
        TRIM("lookWhite", "White point", white, 0.5, 2),
        TRIM("lookToeLength", "Toe length (stops)", toeLength, 0.25, 8),
        TRIM("lookToe", "Toe strength", toe, 0, 1),
        TRIM("lookShoulderLength", "Shoulder length (stops)", shoulderLength, 0.25, 8),
        TRIM("lookShoulder", "Shoulder strength", shoulder, 0, 1),
    }},
    {"lookGroupSplit", "Split tone", "lookEnableSplit", "lookResetSplit", {
        TRIM("lookSplit", "Split strength", split, 0, 1),
        TRIM("lookShadowHue", "Shadow hue (degrees)", shadowHue, 0, 360),
        TRIM("lookHighlightHue", "Highlight hue (degrees)", highlightHue, 0, 360),
        TRIM("lookSplitBalance", "Split pivot (stops)", splitBalance, -3, 3),
        TRIM("lookSplitWidth", "Transition (stops)", splitWidth, 0.25, 6),
        TRIM("lookNeutralWidth", "Neutral width (stops)", neutralWidth, 0, 3),
        TRIM("lookSplitBias", "Low vs high", splitBias, -1, 1),
        TRIM("lookLowSubtract", "Subtractive low", lowSubtract, 0, 1),
        TRIM("lookHighSubtract", "Subtractive high", highSubtract, 0, 1),
        TRIM("lookSplitMask", "Sat mask (low to high)", splitMask, -1, 1),
    }},
    {"lookGroupSat", "Saturation", "lookEnableSat", "lookResetSat", {
        TRIM("lookSaturation", "Master saturation", saturation, 0, 2),
        TRIM("lookSatAxis0", "Red vs cyan", satAxis[0], -1, 1),
        TRIM("lookSatAxis1", "Green vs magenta", satAxis[1], -1, 1),
        TRIM("lookSatAxis2", "Blue vs yellow", satAxis[2], -1, 1),
        TRIM("lookSatMask", "Luma mask (low to high)", satMask, -1, 1),
        TRIM("lookSatRed", "Red", hueSat[0], -1, 1),
        TRIM("lookSatGreen", "Green", hueSat[1], -1, 1),
        TRIM("lookSatBlue", "Blue", hueSat[2], -1, 1),
        TRIM("lookSatCyan", "Cyan", hueSat[3], -1, 1),
        TRIM("lookSatMagenta", "Magenta", hueSat[4], -1, 1),
        TRIM("lookSatYellow", "Yellow", hueSat[5], -1, 1),
    }},
    {"lookGroupSplitSat", "Split saturation", "lookEnableSplitSat", "lookResetSplitSat", {
        TRIM("lookLowSat", "Shadows", lowSat, 0, 2),
        TRIM("lookMidSat", "Midtones", midSat, 0, 2),
        TRIM("lookHighSat", "Highlights", highSat, 0, 2),
    }},
    {"lookGroupDensity", "Density", "lookEnableDensity", "lookResetDensity", {
        TRIM("lookDensity", "Colour density", density, -1, 1),
        TRIM("lookFocus", "Chroma focus", focus, 0.25, 4),
        TRIM("lookDensityAxis0", "Red vs cyan", densityAxis[0], -1, 1),
        TRIM("lookDensityAxis1", "Green vs magenta", densityAxis[1], -1, 1),
        TRIM("lookDensityAxis2", "Blue vs yellow", densityAxis[2], -1, 1),
        TRIM("lookDensityMask", "Luma mask (low to high)", densityMask, -1, 1),
        TRIM("lookHueRed", "Red (stops)", hueDensity[0], -2, 2),
        TRIM("lookHueGreen", "Green (stops)", hueDensity[1], -2, 2),
        TRIM("lookHueBlue", "Blue (stops)", hueDensity[2], -2, 2),
        TRIM("lookHueCyan", "Cyan (stops)", hueDensity[3], -2, 2),
        TRIM("lookHueMagenta", "Magenta (stops)", hueDensity[4], -2, 2),
        TRIM("lookHueYellow", "Yellow (stops)", hueDensity[5], -2, 2),
    }},
    {"lookGroupHue", "Hue", "lookEnableHue", "lookResetHue", {
        TRIM("lookRotation", "Master hue (degrees)", rotation, -180, 180),
        TRIM("lookHueMask", "Luma mask (low to high)", hueMask, -1, 1),
        TRIM("lookShiftRed", "Red (degrees)", hueShift[0], -60, 60),
        TRIM("lookShiftGreen", "Green (degrees)", hueShift[1], -60, 60),
        TRIM("lookShiftBlue", "Blue (degrees)", hueShift[2], -60, 60),
        TRIM("lookShiftCyan", "Cyan (degrees)", hueShift[3], -60, 60),
        TRIM("lookShiftMagenta", "Magenta (degrees)", hueShift[4], -60, 60),
        TRIM("lookShiftYellow", "Yellow (degrees)", hueShift[5], -60, 60),
    }},
    {"lookGroupShadow", "Shadows RGB", "lookEnableShadow", "lookResetShadow", {
        TRIM("lookShadowR", "Red (stops)", shadow[0], -2, 2),
        TRIM("lookShadowG", "Green (stops)", shadow[1], -2, 2),
        TRIM("lookShadowB", "Blue (stops)", shadow[2], -2, 2),
    }},
    {"lookGroupMidtone", "Midtones RGB", "lookEnableMidtone", "lookResetMidtone", {
        TRIM("lookMidtoneR", "Red (stops)", midtone[0], -2, 2),
        TRIM("lookMidtoneG", "Green (stops)", midtone[1], -2, 2),
        TRIM("lookMidtoneB", "Blue (stops)", midtone[2], -2, 2),
    }},
    {"lookGroupHighlight", "Highlights RGB", "lookEnableHighlight", "lookResetHighlight", {
        TRIM("lookHighlightR", "Red (stops)", highlight[0], -2, 2),
        TRIM("lookHighlightG", "Green (stops)", highlight[1], -2, 2),
        TRIM("lookHighlightB", "Blue (stops)", highlight[2], -2, 2),
    }},
};
#undef TRIM

static const std::vector<StagePreset> kPresets = {
    {"Selective Density", {{"lookHueRed", .17}, {"lookHueGreen", .24},
        {"lookHueBlue", .18}, {"lookSaturation", .95}}},
    {"Cool Shadows, Warm Highlights", {{"lookShadowB", .13},
        {"lookShadowR", -.05}, {"lookHighlightR", .09}, {"lookHighlightB", -.06}}},
    {"Gentle Colour Timing", {{"lookContrast", 1.08}, {"lookWarmth", .07},
        {"lookSaturation", .95}}},
    {"Soft Neutral", {{"lookContrast", .92},
        {"lookSaturation", .88}, {"lookDensity", .12}}},
};

static void applyPreset(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    char *id = nullptr, *reason = nullptr;
    if (!in || gProp->propGetString(in,kOfxPropName,0,&id) != kOfxStatOK || !id ||
        gProp->propGetString(in,kOfxPropChangeReason,0,&reason) != kOfxStatOK ||
        !reason || strcmp(reason,kOfxChangeUserEdited)) return;
    const int selected = selectedStagePreset(set, in, "lookPreset", kPresets.size());
    Params defaults;
    for (const auto &module : modules) {
        if (!selected && strcmp(id,module.reset)) continue;
        setIfExists(set,module.enabled,1);
        for (auto &control : module.controls)
            setIfExists(set,control.name,control.value(defaults));
    }
    if (selected) setIfExists(set,"lookAmount",1);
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
    const char *encodings[] = {"Scene-linear Rec.709", "sRGB", "ACEScct", "DaVinci Intermediate", "ARRI LogC3",
                               "ACEScct / AP1", "DaVinci Intermediate / Wide Gamut", "ACES2065-1 / AP0"};
    defineChoice(set, "lookEncoding", "Working space", 8, encodings);
    defineDouble(set,"lookAmount","Look amount",1,0,1,.01);
    const char *plots[] = {"Off", "Net RGB", "Contrast", "Split tone", "Saturation", "Density", "Hue"};
    defineChoice(set,"lookPlot","Show curve",7,plots);
    addPage(set,"lookGeneral","Look Development",{"lookPreset","lookEncoding","lookAmount","lookPlot"});
    Params defaults;
    for (const auto &module : modules) {
        const std::string label = std::string("Enable ") + module.label;
        defineBool(set,module.enabled,label.c_str(),1);
        OfxPropertySetHandle group = nullptr;
        if (gParam->paramDefine(set,kOfxParamTypeGroup,module.group,&group)!=kOfxStatOK || !group)
            return kOfxStatFailed;
        gProp->propSetString(group,kOfxPropLabel,0,module.label);
        gProp->propSetInt(group,kOfxParamPropGroupOpen,0,&module == modules || &module == modules+1);
        std::vector<const char *> children = {module.enabled,module.reset};
        OfxPropertySetHandle reset = nullptr;
        if (gParam->paramDefine(set,kOfxParamTypePushButton,module.reset,&reset)==kOfxStatOK && reset) {
            gProp->propSetString(reset,kOfxPropLabel,0,"Reset section");
            gProp->propSetString(reset,kOfxParamPropParent,0,module.group);
        }
        for (auto &c : module.controls) {
            defineDouble(set,c.name,c.label,c.value(defaults),c.minimum,c.maximum,
                         c.maximum >= 60 ? .5 : .01, module.group);
            children.push_back(c.name);
        }

        const std::string page = std::string(module.group)+"Page";
        addPage(set,page.c_str(),module.label,children);
    }
    return kOfxStatOK;
}

static float valueAt(OfxParamSetHandle set, const char *name, OfxTime time, double value) {
    if (OfxParamHandle handle = getParam(set, name))
        gParam->paramGetValueAtTime(handle, time, &value);
    return static_cast<float>(value);
}

// Decode only the transfer curve. Keep signed values in the timeline primaries.
static float decodeLog(float v, int encoding) {
    if (encoding==2) return filmlab::acescctToLinear(v);
    if (encoding==3) return filmlab::davinciIntermediateToLinear(v);
    return v > .149658f ? (std::pow(10.f,(v-.385537f)/.247190f)-.052272f)/5.555556f
                        : (v-.092809f)/5.367655f;
}
static float encodeLog(float v, int encoding) {
    if (encoding==2) return v <= .0078125f ? 10.54023774f*v+.072905534f : (std::log2(v)+9.72f)/17.52f;
    if (encoding==3) return v <= .00262409f ? 10.44426855f*v : (std::log2(v+.0075f)+7.f)*.07329248f;
    return v > .010591f ? .247190f*std::log10(5.555556f*v+.052272f)+.385537f
                         : 5.367655f*v+.092809f;
}

// Sample once per column. Tone plots use a grey ramp, colour plots a hue sweep.
static std::array<float,3> curveSample(float x, int mode, Params p) {
    if (mode != 1) {
        Params isolated;
        const int section[] = {0,0,1,2,3,5,6};
        for (const auto &c : modules[section[mode]].controls) c.value(isolated)=c.value(p);
        if (mode==4) for (const auto &c : modules[4].controls) c.value(isolated)=c.value(p);
        isolated.mix=p.mix;
        p=isolated;
    }
    filmlab::prepareLookDev(p);
    std::array<float,3> sample = {x,x,x};
    if (mode >= 4) {
        for (int c=0;c<3;++c) {
            const float d=std::abs(6*x-2*c);
            sample[c]=.1f+.6f*std::clamp(2.f-std::min(d,6.f-d),0.f,1.f);
        }
    }
    filmlab::applyLookDev(sample.data(),p);
    for (float &v : sample) v=std::clamp(v,0.f,1.f);
    return sample;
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
    params.mix = std::clamp(valueAt(set,"lookAmount",time,1),0.f,1.f);
    for (const auto &module : modules) {
        int on = 1;
        if (auto h = getParam(set,module.enabled)) gParam->paramGetValueAtTime(h,time,&on);
        if (!on || !(params.mix > 0)) continue;
        for (auto &control : module.controls) {
            float &v = control.value(params);
            const float input = valueAt(set,control.name,time,v);
            if (!std::isfinite(input)) continue;
            const float bounded = std::clamp(input,float(control.minimum),float(control.maximum));
            altered |= bounded != v;
            v = bounded;
        }
    }

    const int left = std::max({window.x1, src.bounds.x1, dst.bounds.x1});
    const int right = std::min({window.x2, src.bounds.x2, dst.bounds.x2});
    const int bottom = std::max({window.y1, src.bounds.y1, dst.bounds.y1});
    const int top = std::min({window.y2, src.bounds.y2, dst.bounds.y2});
    int plot=0;
    if (auto h=getParam(set,"lookPlot")) gParam->paramGetValueAtTime(h,time,&plot);
    std::vector<std::array<float,3>> curve;
    const int width=src.bounds.x2-src.bounds.x1, height=src.bounds.y2-src.bounds.y1;
    if (plot>0 && plot<=6 && width>1 && height>1 && right>left) {
        curve.reserve(right-left);
        for (int x=left;x<right;++x)
            curve.push_back(curveSample(float(x-src.bounds.x1)/(width-1),plot,params));
    }
    filmlab::prepareLookDev(params);
    for (int y = bottom; y < top; ++y) {
        if (gEffect->abort(instance)) return kOfxStatOK;
        const char *sourceRow = src.row(y);
        char *outputRow = dst.row(y);
        // A neutral grade can preserve every source code without float conversion.
        if (!altered && curve.empty() && right > left && src.depth == dst.depth &&
            src.channels == dst.channels && src.premultiplied == dst.premultiplied &&
            (src.channels == 3 || !src.opaque)) {
            std::memmove(outputRow + size_t(dst.index(left))*dst.depth,
                         sourceRow + size_t(src.index(left))*src.depth,
                         size_t(right-left)*src.channels*src.depth);
            continue;
        }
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
                    if (encoding >= 5 && encoding <= 7) filmlab::decodeWorking(rgb, encoding);
                    else if (encoding >= 2 && encoding <= 4) for (float &v : rgb) v = decodeLog(v,encoding);
                    filmlab::applyLookDev(rgb, params);
                    if (encoding >= 5 && encoding <= 7) filmlab::encodeWorking(rgb, encoding);
                    else if (encoding >= 2 && encoding <= 4) for (float &v : rgb) v = encodeLog(v,encoding);
                    if (encoding == 1) filmlab::linearToSrgb(rgb, rgb, 3);
                }
                if (dst.premultiplied)
                    for (float &value : rgb) value *= alpha;
            }
            if (!curve.empty()) {
                float line[3];
                for (int c=0;c<3;++c) {
                    const float distance=std::abs((y-src.bounds.y1)-curve[x-left][c]*(height-1));
                    line[c]=std::clamp(1.f+.001f*height-distance,0.f,1.f);
                }
                const float a=std::max({line[0],line[1],line[2]});
                for (int c=0;c<3;++c)
                    rgb[c]=rgb[c]*(1.f-.9f*a)+.9f*line[c]*(dst.premultiplied?alpha:1.f);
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
