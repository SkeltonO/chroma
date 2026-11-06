// FilmLab for OpenFX — the full chain, halation included.
//
// The DCTL build cannot read neighbouring pixels, so halation there is a node
// recipe. This build has the whole frame, so it does the bleed itself and can
// also re-solve the print calibration per render — which is why Contrast is a
// real control here and absent from the DCTL.
//
// The pixel maths lives in filmlab_core.h and is checked against the Python
// engine by tests/test_ofx_parity.py. This file is OFX plumbing only.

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

static const char *kStock = "stock";
static const char *kExposure = "exposure";
static const char *kContrast = "contrast";
static const char *kPrinterR = "printerR";
static const char *kPrinterG = "printerG";
static const char *kPrinterB = "printerB";
static const char *kSaturation = "saturation";
static const char *kGrain = "grain";
static const char *kSeed = "seed";
static const char *kHalation = "halation";
static const char *kHalationRadius = "halationRadius";
static const char *kLinearInput = "linearInput";

// ------------------------------------------------------------------ helpers

static void defineDouble(OfxParamSetHandle set, const char *name, const char *label,
                         double def, double lo, double hi, double inc) {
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
}

static OfxParamHandle getParam(OfxParamSetHandle set, const char *name) {
    OfxParamHandle h = nullptr;
    gParam->paramGetHandle(set, name, &h, nullptr);
    return h;
}

static int channelsOf(OfxPropertySetHandle image) {
    char *comp = nullptr;
    if (gProp->propGetString(image, kOfxImageEffectPropComponents, 0, &comp) != kOfxStatOK || !comp)
        return 4;
    if (std::strcmp(comp, kOfxImageComponentRGB) == 0) return 3;
    if (std::strcmp(comp, kOfxImageComponentAlpha) == 0) return 1;
    if (std::strcmp(comp, kOfxImageComponentRGBA) == 0) return 4;
    return 4;
}

// ------------------------------------------------------------------ describe

static OfxStatus describe(OfxImageEffectHandle instance) {
    OfxPropertySetHandle props = nullptr;
    gEffect->getPropertySet(instance, &props);

    gProp->propSetString(props, kOfxPropLabel, 0, "FilmLab");
    gProp->propSetString(props, kOfxImageEffectPluginPropGrouping, 0, "FilmLab");
    gProp->propSetString(props, kOfxPropLabel, 0, "FilmLab");

    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 0, kOfxImageEffectContextFilter);
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 1, kOfxImageEffectContextGeneral);

    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 0, kOfxBitDepthFloat);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 1, kOfxBitDepthShort);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 2, kOfxBitDepthByte);

    // halation needs the whole frame, so tiles must be off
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

    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeChoice, kStock, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, "Stock");
    gProp->propSetInt(p, kOfxParamPropDefault, 0, 0);
    for (int i = 0; i < kStockCount; ++i)
        gProp->propSetString(p, kOfxParamPropChoiceOption, i, kStocks[i].label);

    defineDouble(set, kExposure, "Exposure (stops)", 0.0, -4.0, 4.0, 0.01);
    defineDouble(set, kContrast, "Contrast", 1.0, 0.4, 2.0, 0.01);
    defineDouble(set, kPrinterR, "Printer R", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, kPrinterG, "Printer G", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, kPrinterB, "Printer B", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, kSaturation, "Dye saturation", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, kGrain, "Grain", 0.2, 0.0, 1.0, 0.01);
    defineDouble(set, kHalation, "Halation", 0.3, 0.0, 1.5, 0.01);
    defineDouble(set, kHalationRadius, "Halation radius (px)", 9.0, 0.0, 60.0, 0.5);

    gParam->paramDefine(set, kOfxParamTypeInteger, kSeed, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, "Seed");
    gProp->propSetInt(p, kOfxParamPropDefault, 0, 0);
    gProp->propSetInt(p, kOfxParamPropMin, 0, 0);
    gProp->propSetInt(p, kOfxParamPropMax, 0, 999);

    gParam->paramDefine(set, kOfxParamTypeBoolean, kLinearInput, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, "Input is scene-linear");
    gProp->propSetInt(p, kOfxParamPropDefault, 0, 0);
    return kOfxStatOK;
}

// ------------------------------------------------------------------ render

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle inArgs) {
    double time = 0.0;
    gProp->propGetDouble(inArgs, kOfxPropTime, 0, &time);

    OfxRectI rw;
    gProp->propGetIntN(inArgs, kOfxImageEffectPropRenderWindow, 4, &rw.x1);

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);

    int choice = 0;
    gParam->paramGetValue(getParam(set, kStock), &choice);
    if (choice < 0 || choice >= kStockCount) choice = 0;
    const FilmStock &stock = kStocks[choice];

    filmlab::Params params{};
    double v = 0.0;
    gParam->paramGetValue(getParam(set, kExposure), &v);
    params.exposure = (float)v;
    gParam->paramGetValue(getParam(set, kContrast), &v);
    params.contrast = (float)v;
    gParam->paramGetValue(getParam(set, kPrinterR), &v);
    params.printer[0] = (float)v;
    gParam->paramGetValue(getParam(set, kPrinterG), &v);
    params.printer[1] = (float)v;
    gParam->paramGetValue(getParam(set, kPrinterB), &v);
    params.printer[2] = (float)v;
    gParam->paramGetValue(getParam(set, kSaturation), &v);
    params.saturation = (float)v;
    gParam->paramGetValue(getParam(set, kGrain), &v);
    params.grain = (float)v;
    gParam->paramGetValue(getParam(set, kHalation), &v);
    const float halationAmount = (float)v;
    gParam->paramGetValue(getParam(set, kHalationRadius), &v);
    const float halationRadius = (float)v;
    int seed = 0;
    gParam->paramGetValue(getParam(set, kSeed), &seed);
    params.seed = seed;
    int linear = 0;
    gParam->paramGetValue(getParam(set, kLinearInput), &linear);

    params.wb[0] = params.wb[1] = params.wb[2] = 1.0f;
    params.printBalance[0] = params.printBalance[1] = params.printBalance[2] = 0.0f;

    const filmlab::Calibration cal = filmlab::calibrate(stock, params.contrast);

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

    filmlab::halation(buf, height, width, halationAmount, 0.55f, halationRadius,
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

// ------------------------------------------------------------------ plumbing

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
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0) return describeInContext(instance);
        if (std::strcmp(action, kOfxImageEffectActionRender) == 0) return render(instance, inArgs);
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionBeginInstanceChanged) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionEndInstanceChanged) == 0) return kOfxStatOK;
    } catch (...) {
        // never let a C++ exception cross the C boundary into the host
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

OfxPlugin *OfxGetPlugin(int nth) {
    return nth == 0 ? &gPlugin : nullptr;
}

OfxStatus OfxSetHost(const OfxHost *host) {
    setHost(const_cast<OfxHost *>(host));
    return (gProp && gEffect && gParam) ? kOfxStatOK : kOfxStatFailed;
}

}
