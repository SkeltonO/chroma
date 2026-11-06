// FilmLab for OpenFX — the full chain in one node.
//
// The inspector is laid out as the film chain, not as a bag of sliders: Film
// (which negative on which print, and how much of the result to keep) then
// Negative, Print, Halation, Grain. That mirrors how the reference tools work
// and how a colourist thinks about the problem — you choose the stock, then
// you adjust the process.
//
// Halation and grain can be switched off because they are additive stages on
// top of the image. Negative and print cannot: a print stock is defined against
// a negative's density, so "print off" would have no meaning. That is physics,
// not a missing feature.
//
// The pixel maths lives in filmlab_core.h and is checked against the Python
// engine by tests/test_ofx_parity.py. Presets come from presets/*.json, so the
// plugin menu, the CLI and the DCTL all read one library.

#include <algorithm>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "ofxCore.h"
#include "ofxImageEffect.h"
#include "ofxParam.h"
#include "ofxProperty.h"

#include "filmlab_core.h"

static OfxHost *gHost = nullptr;
static OfxPropertySuiteV1 *gProp = nullptr;
static OfxImageEffectSuiteV1 *gEffect = nullptr;
static OfxParameterSuiteV1 *gParam = nullptr;

// ---------------------------------------------------------------- param names

static const char *P_PRESET = "preset";
static const char *P_STOCK = "stock";
static const char *P_AMOUNT = "amount";
static const char *P_SATURATION = "saturation";
static const char *P_EXPOSURE = "exposure";
static const char *P_PUSH = "push";
static const char *P_CONTRAST = "contrast";
static const char *P_PR_R = "printerR";
static const char *P_PR_G = "printerG";
static const char *P_PR_B = "printerB";
static const char *P_BLEACH = "bleach";
static const char *P_HAL_ON = "halationOn";
static const char *P_HAL_AMT = "halationAmount";
static const char *P_HAL_RAD = "halationRadius";
static const char *P_HAL_THR = "halationThreshold";
static const char *P_GR_ON = "grainOn";
static const char *P_GR_AMT = "grainAmount";
static const char *P_GR_SIZE = "grainSize";
static const char *P_SEED = "seed";
static const char *P_LINEAR = "linearInput";

static const char *PAGE_FILM = "pageFilm";
static const char *PAGE_NEG = "pageNegative";
static const char *PAGE_PRT = "pagePrint";
static const char *PAGE_HAL = "pageHalation";
static const char *PAGE_GRN = "pageGrain";
static const char *PAGE_OUT = "pageOutput";

// ---------------------------------------------------------------- helpers

static OfxParamHandle getParam(OfxParamSetHandle set, const char *name) {
    OfxParamHandle h = nullptr;
    gParam->paramGetHandle(set, name, &h, nullptr);
    return h;
}

static void addPage(OfxParamSetHandle set, const char *name, const char *label,
                    const std::vector<const char *> &children) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypePage, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    for (size_t i = 0; i < children.size(); ++i)
        gProp->propSetString(p, kOfxParamPropPageChild, (int)i, children[i]);
}

static OfxPropertySetHandle defineDouble(OfxParamSetHandle set, const char *name,
                                         const char *label, double def, double lo, double hi,
                                         double inc) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeDouble, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetDouble(p, kOfxParamPropDefault, 0, def);
    gProp->propSetString(p, kOfxParamPropDoubleType, 0, kOfxParamDoubleTypePlain);
    gProp->propSetDouble(p, kOfxParamPropMin, 0, lo);
    gProp->propSetDouble(p, kOfxParamPropMax, 0, hi);
    gProp->propSetDouble(p, kOfxParamPropDisplayMin, 0, lo);
    gProp->propSetDouble(p, kOfxParamPropDisplayMax, 0, hi);
    gProp->propSetDouble(p, kOfxParamPropIncrement, 0, inc);
    return p;
}

static OfxPropertySetHandle defineInt(OfxParamSetHandle set, const char *name, const char *label,
                                      int def, int lo, int hi) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeInteger, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, def);
    gProp->propSetInt(p, kOfxParamPropMin, 0, lo);
    gProp->propSetInt(p, kOfxParamPropMax, 0, hi);
    return p;
}

static OfxPropertySetHandle defineBool(OfxParamSetHandle set, const char *name, const char *label,
                                       int def) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeBoolean, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, def);
    return p;
}

static int channelsOf(OfxPropertySetHandle image) {
    char *comp = nullptr;
    if (gProp->propGetString(image, kOfxImageEffectPropComponents, 0, &comp) != kOfxStatOK || !comp)
        return 4;
    if (std::strcmp(comp, kOfxImageComponentRGB) == 0) return 3;
    if (std::strcmp(comp, kOfxImageComponentAlpha) == 0) return 1;
    return 4;
}

// ---------------------------------------------------------------- describe

static OfxStatus describe(OfxImageEffectHandle instance) {
    OfxPropertySetHandle props = nullptr;
    gEffect->getPropertySet(instance, &props);

    gProp->propSetString(props, kOfxPropLabel, 0, "FilmLab");
    gProp->propSetString(props, kOfxImageEffectPluginPropGrouping, 0, "FilmLab");
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 0, kOfxImageEffectContextFilter);
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 1, kOfxImageEffectContextGeneral);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 0, kOfxBitDepthFloat);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 1, kOfxBitDepthShort);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 2, kOfxBitDepthByte);
    gProp->propSetInt(props, kOfxImageEffectPropSupportsTiles, 0, 0);
    gProp->propSetInt(props, kOfxImageEffectPropTemporalClipAccess, 0, 0);
    gProp->propSetInt(props, kOfxImageEffectPluginPropHostFrameThreading, 0, 0);
    gProp->propSetString(props, kOfxImageEffectPropPreMultiplication, 0, kOfxImageOpaque);
    return kOfxStatOK;
}

static OfxStatus describeInContext(OfxImageEffectHandle instance) {
    OfxPropertySetHandle c = nullptr;
    gEffect->clipDefine(instance, kOfxImageEffectSimpleSourceClipName, &c);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);
    gEffect->clipDefine(instance, kOfxImageEffectOutputClipName, &c);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);

    // --- Film: what you are looking at
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeChoice, P_PRESET, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, "Preset");
    gProp->propSetInt(p, kOfxParamPropDefault, 0, 0);
    for (int i = 0; i < kPresetCount; ++i)
        gProp->propSetString(p, kOfxParamPropChoiceOption, i, kPresets[i].name);

    gParam->paramDefine(set, kOfxParamTypeChoice, P_STOCK, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, "Negative / print");
    gProp->propSetInt(p, kOfxParamPropDefault, 0, 0);
    for (int i = 0; i < kStockCount; ++i)
        gProp->propSetString(p, kOfxParamPropChoiceOption, i, kStocks[i].label);

    defineDouble(set, P_AMOUNT, "Look amount", 1.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_SATURATION, "Dye saturation", 1.0, 0.0, 2.0, 0.01);

    // --- Negative
    defineDouble(set, P_EXPOSURE, "Exposure (stops)", 0.0, -4.0, 4.0, 0.01);
    defineDouble(set, P_PUSH, "Push / pull (stops)", 0.0, -3.0, 3.0, 0.1);

    // --- Print
    defineDouble(set, P_CONTRAST, "Print contrast", 1.0, 0.4, 2.0, 0.01);
    defineDouble(set, P_PR_R, "Printer R", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_G, "Printer G", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_B, "Printer B", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_BLEACH, "Bleach bypass", 0.0, 0.0, 1.0, 0.01);

    // --- Halation
    defineBool(set, P_HAL_ON, "Halation on", 1);
    defineDouble(set, P_HAL_AMT, "Halation amount", 0.3, 0.0, 1.5, 0.01);
    defineDouble(set, P_HAL_RAD, "Radius (px)", 9.0, 0.0, 60.0, 0.5);
    defineDouble(set, P_HAL_THR, "Threshold", 0.55, 0.0, 2.0, 0.01);

    // --- Grain
    defineBool(set, P_GR_ON, "Grain on", 1);
    defineDouble(set, P_GR_AMT, "Grain amount", 0.2, 0.0, 1.0, 0.01);
    defineDouble(set, P_GR_SIZE, "Grain size", 0.8, 0.0, 8.0, 0.1);
    defineInt(set, P_SEED, "Seed", 0, 0, 999);

    // --- Output
    defineBool(set, P_LINEAR, "Input is scene-linear", 0);

    addPage(set, PAGE_FILM, "Film", {P_PRESET, P_STOCK, P_AMOUNT, P_SATURATION});
    addPage(set, PAGE_NEG, "Negative", {P_EXPOSURE, P_PUSH});
    addPage(set, PAGE_PRT, "Print", {P_CONTRAST, P_PR_R, P_PR_G, P_PR_B, P_BLEACH});
    addPage(set, PAGE_HAL, "Halation", {P_HAL_ON, P_HAL_AMT, P_HAL_RAD, P_HAL_THR});
    addPage(set, PAGE_GRN, "Grain", {P_GR_ON, P_GR_AMT, P_GR_SIZE, P_SEED});
    addPage(set, PAGE_OUT, "Output", {P_LINEAR});

    return kOfxStatOK;
}

// ---------------------------------------------------------------- presets

/// Apply one preset to the instance's parameters. Called when the preset menu
/// changes; the individual parameters stay editable afterwards, which is the
/// whole point of shipping presets rather than locked looks.
static void applyPreset(OfxParamSetHandle set, int index) {
    if (index <= 0 || index >= kPresetCount) return;  // 0 is "Custom"
    const FilmPreset &pr = kPresets[index];

    if (pr.stockIndex >= 0 && pr.stockIndex < kStockCount)
        gParam->paramSetValue(getParam(set, P_STOCK), pr.stockIndex);
    gParam->paramSetValue(getParam(set, P_EXPOSURE), pr.exposure);
    gParam->paramSetValue(getParam(set, P_PUSH), pr.push);
    gParam->paramSetValue(getParam(set, P_CONTRAST), pr.contrast);
    gParam->paramSetValue(getParam(set, P_PR_R), pr.printerR);
    gParam->paramSetValue(getParam(set, P_PR_G), pr.printerG);
    gParam->paramSetValue(getParam(set, P_PR_B), pr.printerB);
    gParam->paramSetValue(getParam(set, P_HAL_ON), pr.halationOn);
    gParam->paramSetValue(getParam(set, P_HAL_AMT), pr.halationAmount);
    gParam->paramSetValue(getParam(set, P_HAL_RAD), pr.halationRadius);
    gParam->paramSetValue(getParam(set, P_HAL_THR), pr.halationThreshold);
    gParam->paramSetValue(getParam(set, P_GR_ON), pr.grainOn);
    gParam->paramSetValue(getParam(set, P_GR_AMT), pr.grainAmount);
    gParam->paramSetValue(getParam(set, P_GR_SIZE), pr.grainSize);
    gParam->paramSetValue(getParam(set, P_SEED), pr.seed);
    gParam->paramSetValue(getParam(set, P_BLEACH), pr.bleach);
    gParam->paramSetValue(getParam(set, P_SATURATION), pr.saturation);
    gParam->paramSetValue(getParam(set, P_AMOUNT), pr.amount);
    gParam->paramSetValue(getParam(set, P_LINEAR), pr.linearInput);
}

// ---------------------------------------------------------------- render

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle inArgs) {
    double time = 0.0;
    gProp->propGetDouble(inArgs, kOfxPropTime, 0, &time);

    OfxRectI rw;
    gProp->propGetIntN(inArgs, kOfxImageEffectPropRenderWindow, 4, &rw.x1);

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);

    auto dbl = [&](const char *name) {
        double v = 0.0;
        gParam->paramGetValue(getParam(set, name), &v);
        return (float)v;
    };
    auto integer = [&](const char *name) {
        int v = 0;
        gParam->paramGetValue(getParam(set, name), &v);
        return v;
    };

    int choice = integer(P_STOCK);
    if (choice < 0 || choice >= kStockCount) choice = 0;
    const FilmStock &stock = kStocks[choice];

    const int halationOn = integer(P_HAL_ON);
    const int grainOn = integer(P_GR_ON);
    const int linear = integer(P_LINEAR);

    filmlab::Params params{};
    params.exposure = dbl(P_EXPOSURE);
    params.contrast = dbl(P_CONTRAST);
    params.push = dbl(P_PUSH);
    params.bleach = dbl(P_BLEACH);
    params.amount = dbl(P_AMOUNT);
    params.printer[0] = dbl(P_PR_R);
    params.printer[1] = dbl(P_PR_G);
    params.printer[2] = dbl(P_PR_B);
    params.saturation = dbl(P_SATURATION);
    params.grain = grainOn ? dbl(P_GR_AMT) : 0.0f;
    params.grainSize = dbl(P_GR_SIZE);
    params.seed = integer(P_SEED);
    params.wb[0] = params.wb[1] = params.wb[2] = 1.0f;
    params.printBalance[0] = params.printBalance[1] = params.printBalance[2] = 0.0f;

    const float halationAmount = halationOn ? dbl(P_HAL_AMT) : 0.0f;
    const float halationRadius = dbl(P_HAL_RAD);
    const float halationThreshold = dbl(P_HAL_THR);

    const filmlab::Calibration cal = filmlab::calibrate(stock, params.contrast, params.push);

    OfxImageClipHandle srcClip = nullptr, dstClip = nullptr;
    gEffect->clipGetHandle(instance, kOfxImageEffectSimpleSourceClipName, &srcClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &dstClip, nullptr);

    OfxPropertySetHandle srcImg = nullptr, dstImg = nullptr;
    OfxStatus s1 = gEffect->clipGetImage(srcClip, time, nullptr, &srcImg);
    OfxStatus s2 = gEffect->clipGetImage(dstClip, time, nullptr, &dstImg);
    if (s1 != kOfxStatOK || s2 != kOfxStatOK || !srcImg || !dstImg) {
        if (srcImg) gEffect->clipReleaseImage(srcImg);
        if (dstImg) gEffect->clipReleaseImage(dstImg);
        return kOfxStatFailed;
    }

    void *srcData = nullptr;
    void *dstData = nullptr;
    int srcRowBytes = 0, dstRowBytes = 0;
    gProp->propGetPointer(srcImg, kOfxImagePropData, 0, &srcData);
    gProp->propGetPointer(dstImg, kOfxImagePropData, 0, &dstData);
    gProp->propGetInt(srcImg, kOfxImagePropRowBytes, 0, &srcRowBytes);
    gProp->propGetInt(dstImg, kOfxImagePropRowBytes, 0, &dstRowBytes);

    OfxRectI bounds;
    gProp->propGetIntN(srcImg, kOfxImagePropBounds, 4, &bounds.x1);

    const int width = rw.x2 - rw.x1;
    const int height = rw.y2 - rw.y1;
    const int srcBpp = channelsOf(srcImg);
    const int dstBpp = channelsOf(dstImg);
    if (width <= 0 || height <= 0) {
        gEffect->clipReleaseImage(srcImg);
        gEffect->clipReleaseImage(dstImg);
        return kOfxStatOK;
    }

    std::vector<float> buf((size_t)width * height * 3);
    for (int y = 0; y < height; ++y) {
        const char *row = (const char *)srcData + (size_t)(y + rw.y1 - bounds.y1) * srcRowBytes;
        const float *in = (const float *)row;
        for (int x = 0; x < width; ++x) {
            const int i = (x + rw.x1 - bounds.x1) * srcBpp;
            float rgb[3] = {in[i], in[i + 1], in[i + 2]};
            if (!linear) filmlab::srgbToLinear(rgb, rgb, 3);
            const size_t o = ((size_t)y * width + x) * 3;
            buf[o] = rgb[0];
            buf[o + 1] = rgb[1];
            buf[o + 2] = rgb[2];
        }
    }

    filmlab::halation(buf, height, width, halationAmount, halationThreshold, halationRadius,
                      stock.monochrome != 0);

    unsigned hw = std::thread::hardware_concurrency();
    if (hw == 0) hw = 4;
    const int chunks = (int)std::min<unsigned>(hw, 32);

    auto work = [&](int y0, int y1) {
        for (int y = y0; y < y1; ++y) {
            float *outRow = (float *)((char *)dstData + (size_t)(y + rw.y1 - bounds.y1) * dstRowBytes);
            for (int x = 0; x < width; ++x) {
                const float *p = &buf[((size_t)y * width + x) * 3];
                float out[3];
                filmlab::renderPixel(stock, cal, params, p[0], p[1], p[2],
                                     x + rw.x1, y + rw.y1, out);
                const int i = (x + rw.x1 - bounds.x1) * dstBpp;
                if (!linear) {
                    float srgb[3];
                    filmlab::linearToSrgb(out, srgb, 3);
                    outRow[i] = srgb[0];
                    outRow[i + 1] = srgb[1];
                    outRow[i + 2] = srgb[2];
                } else {
                    outRow[i] = out[0];
                    outRow[i + 1] = out[1];
                    outRow[i + 2] = out[2];
                }
                if (dstBpp == 4) outRow[i + 3] = 1.0f;
            }
        }
    };

    std::vector<std::thread> pool;
    for (int c = 0; c < chunks; ++c) {
        const int y0 = height * c / chunks;
        const int y1 = height * (c + 1) / chunks;
        if (y0 >= y1) continue;
        pool.emplace_back(work, y0, y1);
    }
    for (auto &t : pool) t.join();

    gEffect->clipReleaseImage(srcImg);
    gEffect->clipReleaseImage(dstImg);
    return kOfxStatOK;
}

// ---------------------------------------------------------------- plumbing

static void setHost(OfxHost *host) {
    gHost = host;
    if (!host) return;
    gProp = (OfxPropertySuiteV1 *)host->fetchSuite(host->host, kOfxPropertySuite, 1);
    gEffect = (OfxImageEffectSuiteV1 *)host->fetchSuite(host->host, kOfxImageEffectSuite, 1);
    gParam = (OfxParameterSuiteV1 *)host->fetchSuite(host->host, kOfxParameterSuite, 1);
}

static OfxStatus mainEntry(const char *action, const void *handle, OfxPropertySetHandle inArgs,
                           OfxPropertySetHandle) {
    OfxImageEffectHandle instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionLoad) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionUnload) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionDescribe) == 0) return describe(instance);
        if (std::strcmp(action, kOfxActionCreateInstance) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionDestroyInstance) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return describeInContext(instance);
        if (std::strcmp(action, kOfxImageEffectActionRender) == 0) return render(instance, inArgs);
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            char *name = nullptr;
            if (gProp->propGetString(inArgs, kOfxPropName, 0, &name) == kOfxStatOK && name &&
                std::strcmp(name, P_PRESET) == 0) {
                OfxParamSetHandle set = nullptr;
                gEffect->getParamSet(instance, &set);
                int index = 0;
                gParam->paramGetValue(getParam(set, P_PRESET), &index);
                applyPreset(set, index);
            }
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionBeginInstanceChanged) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionEndInstanceChanged) == 0) return kOfxStatOK;
    } catch (...) {
        return kOfxStatFailed;
    }
    return kOfxStatReplyDefault;
}

static OfxPlugin gPlugin = {
    kOfxImageEffectPluginApi,
    1,
    "com.filmlab.ofx",
    1,
    0,
    setHost,
    mainEntry,
};

extern "C" {

int OfxGetNumberOfPlugins(void) { return 1; }

OfxPlugin *OfxGetPlugin(int nth) { return nth == 0 ? &gPlugin : nullptr; }

OfxStatus OfxSetHost(const OfxHost *host) {
    setHost(const_cast<OfxHost *>(host));
    return (gProp && gEffect && gParam) ? kOfxStatOK : kOfxStatFailed;
}

}
