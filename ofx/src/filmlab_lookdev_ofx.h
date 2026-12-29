#pragma once

#include "filmlab_lookdev.h"
#if defined(__APPLE__) && defined(FILMLAB_METAL)
#define GL_SILENCE_DEPRECATION
#include <OpenGL/OpenGL.h>
#include <OpenGL/gl.h>
#endif

namespace filmlab_lookdev_ofx {

using Params = filmlab::LookDevParams;
struct Control {
    const char *name, *label;
    float &(*value)(Params &);
    double minimum, maximum;
    bool toggle=false;
};
struct Module {
    const char *group, *label, *enabled, *reset;
    std::vector<Control> controls;
};

// Keep saved parameter IDs independent of position in the inspector.
#define FLAG(id,label,member) {id,label,[](Params &p)->float& { return p.member; },0,1,true}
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
        TRIM("lookBlack", "Black Point", black, -0.1, 0.1),
        TRIM("lookWhite", "White Point", white, 0.5, 2),
        TRIM("lookToeLength", "Toe Length", toeLength, 0.25, 8),
        TRIM("lookToe", "Toe Strength", toe, 0, 1),
        TRIM("lookShoulderLength", "Shoulder Length", shoulderLength, 0.25, 8),
        TRIM("lookShoulder", "Shoulder Strength", shoulder, 0, 1),
        TRIM("lookPreserveColor", "Preserve Color", preserveColor, 0, 1),
    }},
    {"lookGroupSplit", "Split", "lookEnableSplit", "lookResetSplit", {
        TRIM("lookSplit", "Split Strength", split, 0, 1),
        TRIM("lookShadowHue", "Shadow Hue", shadowHue, 0, 360),
        TRIM("lookHighlightHue", "Highlight Hue", highlightHue, 0, 360),
        TRIM("lookSplitBias", "Lo vs Hi Strength", splitBias, -1, 1),
        TRIM("lookSplitBalance", "Pivot", splitBalance, -3, 3),
        TRIM("lookLowSubtract", "Subtractive Lo", lowSubtract, 0, 1),
        TRIM("lookHighSubtract", "Subtractive Hi", highSubtract, 0, 1),
        TRIM("lookNeutralWidth", "Neutral Segment Width", neutralWidth, 0, 3),
        TRIM("lookSplitWidth", "Transition (stops)", splitWidth, 0.25, 6),
        TRIM("lookSplitCurveStart", "Curve Start", splitCurveStart, 0, 1),
        TRIM("lookSplitCurveEnd", "Curve End", splitCurveEnd, 0, 1),
        TRIM("lookSplitFloorDiverge", "Floor Divergence", splitFloorDiverge, 0, 1),
        TRIM("lookSplitPeakDiverge", "Peak Divergence", splitPeakDiverge, 0, 1),
        TRIM("lookSplitMask", "Sat Mask", splitMask, -1, 1),
        FLAG("lookSplitInvert", "Invert Sat Mask", splitInvert),
        FLAG("lookSplitHighlight", "Show Mask", splitHighlight),
    }},
    {"lookGroupSat", "Saturation", "lookEnableSat", "lookResetSat", {
        TRIM("lookChromaLo", "Lo Sat Strength", chromaSat[0], 0, 2),
        TRIM("lookChromaMid", "Mid Sat Strength", chromaSat[1], 0, 2),
        TRIM("lookChromaHi", "Hi Sat Strength", chromaSat[2], 0, 2),
        TRIM("lookSaturation", "Master Sat Strength", saturation, 0, 2),
        TRIM("lookSatAxis0", "Red vs Cyan", satAxis[0], -1, 1),
        TRIM("lookSatAxis1", "Green vs Magenta", satAxis[1], -1, 1),
        TRIM("lookSatAxis2", "Blue vs Yellow", satAxis[2], -1, 1),
        TRIM("lookSatMask", "Lum Mask", satMask, -1, 1),
        FLAG("lookSatOn0", "Enable Red/Cyan Sat", satOn[0]),
        FLAG("lookSatOn1", "Enable Green/Magenta Sat", satOn[1]),
        FLAG("lookSatOn2", "Enable Blue/Yellow Sat", satOn[2]),
        FLAG("lookSatInvert", "Invert Lum Mask", invert[0]),
        FLAG("lookSatHighlight", "Show Mask", highlightMask[0]),
        TRIM("lookSatRed", "Red", hueSat[0], -1, 1),
        TRIM("lookSatGreen", "Green", hueSat[1], -1, 1),
        TRIM("lookSatBlue", "Blue", hueSat[2], -1, 1),
        TRIM("lookSatCyan", "Cyan", hueSat[3], -1, 1),
        TRIM("lookSatMagenta", "Magenta", hueSat[4], -1, 1),
        TRIM("lookSatYellow", "Yellow", hueSat[5], -1, 1),
    }},
    {"lookGroupSplitSat", "Split Saturation", "lookEnableSplitSat", "lookResetSplitSat", {
        TRIM("lookSplitSatStrength", "Strength", splitSatGain, 0, 2),
        TRIM("lookSplitSatPivot", "Pivot", splitSatPivot, 0, 1),
        TRIM("lookSplitSatLoHi", "Lo vs Hi", splitSatLoHi, 0, 1),
        TRIM("lookLowSat", "Shadows", lowSat, 0, 2),
        TRIM("lookMidSat", "Midtones", midSat, 0, 2),
        TRIM("lookHighSat", "Highlights", highSat, 0, 2),
    }},
    {"lookGroupDensity", "Density", "lookEnableDensity", "lookResetDensity", {
        TRIM("lookDensity", "Density", density, -1, 1),
        TRIM("lookDensityAxis0", "Red vs Cyan", densityAxis[0], -1, 1),
        TRIM("lookDensityAxis1", "Green vs Magenta", densityAxis[1], -1, 1),
        TRIM("lookDensityAxis2", "Blue vs Yellow", densityAxis[2], -1, 1),
        TRIM("lookFocus", "Focus", focus, 0.25, 4),
        FLAG("lookDensityOn0", "Enable Red/Cyan Density", densityOn[0]),
        FLAG("lookDensityOn1", "Enable Green/Magenta Density", densityOn[1]),
        FLAG("lookDensityOn2", "Enable Blue/Yellow Density", densityOn[2]),
        TRIM("lookDensityMask", "Lum Mask", densityMask, -1, 1),
        FLAG("lookDensityInvert", "Invert Lum Mask", invert[1]),
        FLAG("lookDensityHighlight", "Show Mask", highlightMask[1]),
        TRIM("lookHueRed", "Red (stops)", hueDensity[0], -2, 2),
        TRIM("lookHueGreen", "Green (stops)", hueDensity[1], -2, 2),
        TRIM("lookHueBlue", "Blue (stops)", hueDensity[2], -2, 2),
        TRIM("lookHueCyan", "Cyan (stops)", hueDensity[3], -2, 2),
        TRIM("lookHueMagenta", "Magenta (stops)", hueDensity[4], -2, 2),
        TRIM("lookHueYellow", "Yellow (stops)", hueDensity[5], -2, 2),
    }},
    {"lookGroupHue", "Hue", "lookEnableHue", "lookResetHue", {
        TRIM("lookRotation", "Master hue (degrees)", rotation, -180, 180),
        TRIM("lookShiftRed", "Red", hueShift[0], -60, 60),
        TRIM("lookShiftGreen", "Green", hueShift[1], -60, 60),
        TRIM("lookShiftBlue", "Blue", hueShift[2], -60, 60),
        TRIM("lookShiftCyan", "Cyan", hueShift[3], -60, 60),
        TRIM("lookShiftMagenta", "Magenta", hueShift[4], -60, 60),
        TRIM("lookShiftYellow", "Yellow", hueShift[5], -60, 60),
        TRIM("lookHueFocus", "Focus", hueFocus, 0, 4),
        TRIM("lookHueMask", "Lum Mask", hueMask, -1, 1),
        FLAG("lookHueInvert", "Invert Lum Mask", invert[2]),
        FLAG("lookHueHighlight", "Show Mask", highlightMask[2]),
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
    {"lookGroupTetra", "Tetra", "lookEnableTetra", "lookResetTetra", {
#include "tetra_controls.inc"
    }},
};
#undef TRIM
#undef FLAG

struct Preview { int section, mode; const char *id, *label; };
static constexpr Preview previews[] = {
    {1,2,"lookShowContrast","Show Contrast Curve"},
    {2,3,"lookShowSplit","Show Split Curve"},
    {3,4,"lookShowSat","Show Sat Curve"},
    {5,5,"lookShowDensity","Show Density Curve"},
    {6,6,"lookShowHue","Show Hue Curve"},
};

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
    for (auto &preview : previews) {
        if (strcmp(id,preview.id)) continue;
        int on=0;
        if (auto h=getParam(set,id)) gParam->paramGetValue(h,&on);
        if (on) {
            setIfExists(set,"lookPlot",0);
            for (auto &other : previews) if (&other!=&preview) setIfExists(set,other.id,0);
        }
        return;
    }
    if (!strcmp(id,"lookPlot"))
        for (auto &preview : previews) setIfExists(set,preview.id,0);
    const int selected = selectedStagePreset(set, in, "lookPreset", kPresets.size());
    Params defaults;
    for (const auto &module : modules) {
        if (!selected && strcmp(id,module.reset)) continue;
        setIfExists(set,module.enabled,1);
        for (auto &preview : previews)
            if (&module==modules+preview.section) setIfExists(set,preview.id,0);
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
    const char *plots[] = {"Off", "Net RGB", "Contrast", "Split", "Saturation", "Density", "Hue"};
    defineChoice(set,"lookPlot","Show plot",7,plots);
    addPage(set,"lookGeneral","Look Development",{"lookPreset","lookEncoding","lookAmount","lookPlot"});
    Params defaults;
    // Preserve descriptor order for stored presets. Put the six grading
    // sections first in the host, with balancing tools below them.
    for (int index : {1,2,3,4,5,6,0,7,8,9,10}) {
        const auto &module=modules[index];
        const std::string label = std::string("Enable ") + module.label;
        defineBool(set,module.enabled,label.c_str(),1);
        OfxPropertySetHandle group = nullptr;
        if (gParam->paramDefine(set,kOfxParamTypeGroup,module.group,&group)!=kOfxStatOK || !group)
            return kOfxStatFailed;
        gProp->propSetString(group,kOfxPropLabel,0,module.label);
        gProp->propSetInt(group,kOfxParamPropGroupOpen,0,index==1 || index==2);
        std::vector<const char *> children = {module.enabled,module.reset};
        OfxPropertySetHandle reset = nullptr;
        if (gParam->paramDefine(set,kOfxParamTypePushButton,module.reset,&reset)==kOfxStatOK && reset) {
            gProp->propSetString(reset,kOfxPropLabel,0,"Reset");
            gProp->propSetString(reset,kOfxParamPropParent,0,module.group);
        }
        auto checkbox = [&](const char *id,const char *label,int def) {
            OfxPropertySetHandle props=nullptr;
            if (gParam->paramDefine(set,kOfxParamTypeBoolean,id,&props)!=kOfxStatOK || !props) return;
            gProp->propSetString(props,kOfxPropLabel,0,label);
            gProp->propSetString(props,kOfxParamPropParent,0,module.group);
            gProp->propSetInt(props,kOfxParamPropDefault,0,def);
        };
        for (auto &preview : previews) if (&module==modules+preview.section) {
            checkbox(preview.id,preview.label,0);
            children.push_back(preview.id);
        }
        std::vector<const Control *> ordered;
        for (auto &c : module.controls) ordered.push_back(&c);
        if (index==1) std::rotate(ordered.begin()+1,ordered.begin()+2,ordered.end());
        if (index==6) std::rotate(ordered.begin(),ordered.begin()+1,ordered.end());
        const char *extra=index==1 ? "lookCurveFine" : index==3 ? "lookSatFine" :
                          index==5 ? "lookDensityFine" : index==6 ? "lookHueFine" : nullptr;
        const char *parent=module.group;
        for (auto control : ordered) {
            auto &c=*control;
            if (extra && (!strcmp(c.name,"lookPivot") || !strcmp(c.name,"lookSatRed") ||
                          !strcmp(c.name,"lookHueRed") || !strcmp(c.name,"lookRotation"))) {
                OfxPropertySetHandle detail=nullptr;
                if (gParam->paramDefine(set,kOfxParamTypeGroup,extra,&detail)==kOfxStatOK && detail) {
                    gProp->propSetString(detail,kOfxPropLabel,0,index==1 ? "Pivot" :
                                         index==6 ? "Master Hue" : "Individual Colors");
                    gProp->propSetString(detail,kOfxParamPropParent,0,module.group);
                    gProp->propSetInt(detail,kOfxParamPropGroupOpen,0,0);
                    parent=extra;
                }
            }
            if (c.toggle) checkbox(c.name,c.label,int(c.value(defaults)));
            else defineDouble(set,c.name,c.label,c.value(defaults),c.minimum,c.maximum,
                              c.maximum>60 ? .1 : .001,parent);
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
    return v > 0.149657834105f ? (std::pow(10.f,(v-.385537f)/.247190f)-.052272f)/5.555556f
                        : (v-.092809f)/5.367655f;
}
static float encodeLog(float v, int encoding) {
    if (encoding==2) return v <= .0078125f ? 10.54023774f*v+.072905534f : (std::log2(v)+9.72f)/17.52f;
    if (encoding==3) return v <= .00262409f ? 10.44426855f*v : (std::log2(v+.0075f)+7.f)*.07329248f;
    return v > .010591f ? .247190f*std::log10(5.555556f*v+.052272f)+.385537f
                         : 5.367655f*v+.092809f;
}

// Sample once per column. Tone plots use a grey ramp, colour plots a hue sweep.
static std::array<float,3> curveSample(float x, int mode, Params p, float chroma=1) {
    if (mode != 1) {
        Params isolated;
        const int section[] = {0,0,1,2,3,5,6};
        for (const auto &c : modules[section[mode]].controls) c.value(isolated)=c.value(p);
        if (mode==4) for (const auto &c : modules[4].controls) c.value(isolated)=c.value(p);
        isolated.mix=p.mix;
        p=isolated;
    }
    filmlab::prepareLookDev(p);
    // A stop scale keeps both shoulder and toe visible for HDR inputs.
    const float ramp = mode==2 ? p.pivot*std::exp2(16*x-8) : x;
    std::array<float,3> sample = {ramp,ramp,ramp};
    if (mode >= 4) {
        for (int c=0;c<3;++c) {
            const float d=std::abs(6*x-2*c);
            sample[c]=.7f*(1-chroma)+.7f*chroma*std::clamp(2.f-std::min(d,6.f-d),0.f,1.f);
        }
    }
    filmlab::applyLookDev(sample.data(),p);
    if (mode==2)
        for (float &v : sample) v=.5f+std::log2(std::max(v/p.pivot,1e-8f))/16.f;
    for (float &v : sample) v=std::clamp(v,0.f,1.f);
    return sample;
}

// Keep the viewer graph out of image buffers, caches, stills and deliveries.
static bool readLook(OfxParamSetHandle set, OfxTime time, Params &params, bool diagnostics, int *plotOut) {
    bool altered = false;
    params.mix = std::clamp(valueAt(set,"lookAmount",time,1),0.f,1.f);


    bool moduleEnabled[sizeof(modules)/sizeof(modules[0])] = {};
    for (const auto &module : modules) {
        int on = 1;
        if (auto h = getParam(set,module.enabled)) gParam->paramGetValueAtTime(h,time,&on);
        moduleEnabled[&module-modules] = on != 0;
        if (!on || !(params.mix > 0)) continue;
        for (auto &control : module.controls) {
            float &v = control.value(params);
            if (control.toggle) {
                const bool maskToggle = &v==&params.splitHighlight ||
                    &v==&params.highlightMask[0] || &v==&params.highlightMask[1] ||
                    &v==&params.highlightMask[2];
                if (maskToggle && !diagnostics) continue;
                int flag=int(v);
                if (auto h=getParam(set,control.name)) gParam->paramGetValueAtTime(h,time,&flag);
                altered |= flag!=v;
                v=flag!=0;

                continue;
            }
            const float input = valueAt(set,control.name,time,v);
            if (!std::isfinite(input)) continue;
            const float bounded = std::clamp(input,float(control.minimum),float(control.maximum));
            altered |= bounded != v;
            v = bounded;
        }
    }

    int plot=0;
    if (plotOut) {
        if (auto h=getParam(set,"lookPlot")) gParam->paramGetValueAtTime(h,time,&plot);
        for (const auto &preview : previews)
            if (plot==preview.mode && !moduleEnabled[preview.section]) plot=0;
        for (const auto &preview : previews) {
            if (!moduleEnabled[preview.section]) continue;
            int on=0;
            if (auto h=getParam(set,preview.id)) gParam->paramGetValueAtTime(h,time,&on);
            if (on) plot=preview.mode;
        }
    }
    if (plotOut) *plotOut=plot;
    return altered;
}

#if defined(__APPLE__) && defined(FILMLAB_METAL)
static OfxStatus drawLook(const char *action,const void *,OfxPropertySetHandle in,OfxPropertySetHandle) {
    if (!strcmp(action,kOfxActionDescribe) || !strcmp(action,kOfxActionCreateInstance) ||
        !strcmp(action,kOfxActionDestroyInstance)) return kOfxStatOK;
    if (strcmp(action,kOfxInteractActionDraw) || !in || !CGLGetCurrentContext()) return kOfxStatReplyDefault;
    try {
        void *handle=nullptr;
        if(gProp->propGetPointer(in,kOfxPropEffectInstance,0,&handle)!=kOfxStatOK || !handle)
            return kOfxStatReplyDefault;
        auto instance=(OfxImageEffectHandle)handle;
        OfxParamSetHandle set=nullptr;
        OfxPropertySetHandle props=nullptr;
        if(gEffect->getParamSet(instance,&set)!=kOfxStatOK ||
           gEffect->getPropertySet(instance,&props)!=kOfxStatOK) return kOfxStatReplyDefault;
        double time=0, size[2]={}, origin[2]={}, pixel[2]={1,1};
        gProp->propGetDouble(in,kOfxPropTime,0,&time);
        int plot=0;
        Params p;
        readLook(set,time,p,false,&plot);
        if(plot<1 || plot>6) return kOfxStatReplyDefault;
        if(gProp->propGetDoubleN(props,kOfxImageEffectPropProjectSize,2,size)!=kOfxStatOK ||
           !(size[0]>0 && size[1]>0)) return kOfxStatReplyDefault;
        gProp->propGetDoubleN(props,kOfxImageEffectPropProjectOffset,2,origin);
        gProp->propGetDoubleN(in,kOfxInteractPropPixelScale,2,pixel);
        const int n=int(std::clamp(size[0]/std::max(.001,pixel[0]),128.,2048.));
        auto point=[&](double x,double y) {glVertex2d(origin[0]+size[0]*x,origin[1]+size[1]*y);};
        glPushAttrib(GL_ENABLE_BIT|GL_CURRENT_BIT|GL_COLOR_BUFFER_BIT|GL_LINE_BIT);
        glDisable(GL_TEXTURE_2D);glDisable(GL_DEPTH_TEST);glDisable(GL_LIGHTING);
        glEnable(GL_BLEND);glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
        if(plot>=4) {
            const int bands=plot==4?12:1;
            const double height=plot==4?.056:.018;
            for(int k=0;k<bands;++k) {
                glBegin(GL_QUAD_STRIP);
                for(int i=0;i<=n;++i) {
                    float x=float(i)/n;
                    auto col=curveSample(x,plot,p,bands==1?1.f:float(k)/(bands-1));
                    glColor3fv(col.data());
                    for(int b=0;b<2;++b)point(x,.5+height*((k+b)/double(bands)-.5));
                }
                glEnd();
            }
        } else {
            glEnable(GL_LINE_SMOOTH);glLineWidth(1.8f);
            glBlendFunc(GL_SRC_ALPHA,GL_ONE);
            for(int c=0;c<(plot==2?1:3);++c) {
                glColor3f(plot==2 || c==0,plot==2 || c==1,plot==2 || c==2);
                glBegin(GL_LINE_STRIP);
                for(int i=0;i<=n;++i) {
                    float x=float(i)/n;
                    point(x,curveSample(x,plot,p)[c]);
                }
                glEnd();
            }
            glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
            if(plot==2){
                glColor3f(1,1,1);
                glBegin(GL_LINES);
                for(float stop:{-p.toeLength,p.shoulderLength}) {
                    float x=.5f+stop/16.f,y=curveSample(x,plot,p)[0];
                    point(x,std::max(0.f,y-.055f));point(x,std::min(1.f,y+.055f));
                }
                glEnd();
            }
            if(plot==3) {
                glBegin(GL_QUADS);
                for(int k=0;k<2;k++){
                    float hue=k?p.highlightHue:p.shadowHue;
                    float col[3];
                    for(int c=0;c<3;c++)col[c]=(k?.55f:.22f)+.13f*std::cos((hue-120*c)*.01745329252f);
                    glColor3fv(col);
                    double x=.8+.1*k;
                    point(x,0);point(x+.1,0);point(x+.1,.18);point(x,.18);
                }
                glEnd();
            }
        }
        glPopAttrib();
        return kOfxStatOK;
    } catch(...) {return kOfxStatFailed;}
}
#endif

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle in, bool cube=false) {
    OfxTime time = 0.0;
    gProp->propGetDouble(in, kOfxPropTime, 0, &time);
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    filmlab::LookDevParams params;
    int encoding = 0;
    if (OfxParamHandle handle = getParam(set, "lookEncoding"))
        gParam->paramGetValueAtTime(handle, time, &encoding);
    int interactive=0,sequential=0,background=1;
    // Only show mask isolation while the host explicitly reports a foreground edit.
    const bool diagnostics=!cube && gHost && gHost->host &&
        gProp->propGetInt(gHost->host,kOfxImageEffectHostPropIsBackground,0,&background)==kOfxStatOK && !background &&
        gProp->propGetInt(in,kOfxImageEffectPropInteractiveRenderStatus,0,&interactive)==kOfxStatOK && interactive &&
        gProp->propGetInt(in,kOfxImageEffectPropSequentialRenderStatus,0,&sequential)==kOfxStatOK && !sequential;
    const bool altered=readLook(set,time,params,diagnostics,nullptr);
    const bool showMask=params.splitHighlight || params.highlightMask[0] || params.highlightMask[1] || params.highlightMask[2];
    auto grade = [&](float *rgb) {
        if (encoding == 1) filmlab::srgbToLinear(rgb, rgb, 3);
        if (encoding >= 5 && encoding <= 7) filmlab::decodeWorking(rgb, encoding);
        else if (encoding >= 2 && encoding <= 4) for (int c=0;c<3;++c) rgb[c] = decodeLog(rgb[c],encoding);
        filmlab::applyLookDev(rgb, params);
        if (showMask) return;
        if (encoding >= 5 && encoding <= 7) filmlab::encodeWorking(rgb, encoding);
        else if (encoding >= 2 && encoding <= 4) for (int c=0;c<3;++c) rgb[c] = encodeLog(rgb[c],encoding);
        if (encoding == 1) filmlab::linearToSrgb(rgb, rgb, 3);
    };
    if (cube) {
        filmlab::prepareLookDev(params);
        auto v=filmlab_cube::grid();
        if (altered) for (size_t i=0;i<v.size();i+=3) grade(v.data()+i);
        return filmlab_cube::write(filmlab_presets::basePath(set),v);
    }
    OfxRectI window{};
    if (gProp->propGetIntN(in, kOfxImageEffectPropRenderWindow, 4, &window.x1) != kOfxStatOK)
        return kOfxStatFailed;

    OfxImageClipHandle source = nullptr, output = nullptr;
    gEffect->clipGetHandle(instance, kOfxImageEffectSimpleSourceClipName, &source, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &output, nullptr);
    filmlab_lens::Image src, dst;
    if (!source || !output || !src.load(source, time) || !dst.load(output, time))
        return gEffect->abort(instance) ? kOfxStatOK : kOfxStatFailed;

    const int left = std::max({window.x1, src.bounds.x1, dst.bounds.x1});
    const int right = std::min({window.x2, src.bounds.x2, dst.bounds.x2});
    const int bottom = std::max({window.y1, src.bounds.y1, dst.bounds.y1});
    const int top = std::min({window.y2, src.bounds.y2, dst.bounds.y2});
    filmlab::prepareLookDev(params);
    for (int y = bottom; y < top; ++y) {
        if (gEffect->abort(instance)) return kOfxStatOK;
        const char *sourceRow = src.row(y);
        char *outputRow = dst.row(y);
        // A neutral grade can preserve every source code without float conversion.
        if (!altered && right > left && src.depth == dst.depth &&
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
                    grade(rgb);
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
            if (filmlab_cube::requested(in)) return filmlab_lookdev_ofx::render(instance,in,true);
            filmlab_lookdev_ofx::applyPreset(instance, in);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDescribe) == 0) {
            const auto status = describe(instance, FilmStage::Combined);
            OfxPropertySetHandle props = nullptr;
            gEffect->getPropertySet(instance, &props);
#if defined(__APPLE__) && defined(FILMLAB_METAL)
            gProp->propSetPointer(props,kOfxImageEffectPluginPropOverlayInteractV1,0,
                                  reinterpret_cast<void *>(filmlab_lookdev_ofx::drawLook));
#endif
            static const std::string label = std::string("CHROMA Look Development ") + kVersion;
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
