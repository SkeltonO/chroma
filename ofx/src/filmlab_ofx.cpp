// FilmLab for OpenFX — three depths, one render path.
//
//   FilmLab Light   — what the look is, six controls. Pick a stock, adjust.
//   FilmLab Studio  — the chain as stages: negative, print, halation, grain.
//   FilmLab Lab     — the process itself: per-layer trims, developer fog,
//                     print aim, silver tone, halation weights, grain density.
//
// All three run the same filmlab_core.h, so a Light render and a Lab render of
// the same settings are the same pixels. Light and Studio simply do not expose
// the extra parameters; the render path reads a default when a control is
// absent.
//
// The maths is checked against the Python engine by tests/test_ofx_parity.py.
// Presets come from presets/*.json, so the menu, the CLI and the DCTL all read
// one library.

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
static int gDepth = 1;  // 0 light, 1 studio, 2 lab

// ---------------------------------------------------------------- param names

static const char *P_PRESET = "preset";
static const char *P_STOCK = "stock";
static const char *P_AMOUNT = "amount";
static const char *P_SATURATION = "saturation";
static const char *P_EXPOSURE = "exposure";
static const char *P_PUSH = "push";
static const char *P_DEVFOG = "devFog";
static const char *P_CONTRAST = "contrast";
static const char *P_PR_R = "printerR";
static const char *P_PR_G = "printerG";
static const char *P_PR_B = "printerB";
static const char *P_BLEACH = "bleach";
static const char *P_SILVERTONE = "silverTone";
static const char *P_PDTRIM = "printDensityTrim";
static const char *P_HAL_ON = "halationOn";
static const char *P_HAL_AMT = "halationAmount";
static const char *P_HAL_RAD = "halationRadius";
static const char *P_HAL_THR = "halationThreshold";
static const char *P_HAL_WR = "halationWeightR";
static const char *P_HAL_WG = "halationWeightG";
static const char *P_HAL_WB = "halationWeightB";
static const char *P_GR_ON = "grainOn";
static const char *P_GR_AMT = "grainAmount";
static const char *P_GR_SIZE = "grainSize";
static const char *P_GR_DENS = "grainDensity";
static const char *P_SEED = "seed";
static const char *P_LINEAR = "linearInput";
static const char *P_LS_R = "layerSpeedR";
static const char *P_LS_G = "layerSpeedG";
static const char *P_LS_B = "layerSpeedB";
static const char *P_LG_R = "layerGammaR";
static const char *P_LG_G = "layerGammaG";
static const char *P_LG_B = "layerGammaB";
static const char *P_LD_R = "layerDmaxR";
static const char *P_LD_G = "layerDmaxG";
static const char *P_LD_B = "layerDmaxB";
static const char *P_PP_R = "printerPointsR";
static const char *P_PP_G = "printerPointsG";
static const char *P_PP_B = "printerPointsB";
static const char *P_CAL_R = "printerCalR";
static const char *P_CAL_G = "printerCalG";
static const char *P_CAL_B = "printerCalB";
static const char *P_SCREEN = "screenBase";
static const char *P_IN_RANGE = "inputRange";
static const char *P_TG_RANGE = "targetRange";
static const char *P_PIVOT = "conditionPivot";
static const char *P_MTF_A = "mtfAcutance";
static const char *P_MTF_S = "mtfSoftness";
static const char *P_MTF_R = "mtfRadius";
static const char *P_MODE = "processingMode";
static const char *P_TESTPAT = "testPattern";
static const char *P_ANTIHAL = "antiHalation";
static const char *P_GRAINCOL = "grainColour";
static const char *P_HIGHSOFT = "highlightSoftness";
static const char *P_FILTER = "filmFilter";
static const char *P_PROJ_POWER = "projectorPower";
static const char *P_PROJ_R = "projectorR";
static const char *P_PROJ_G = "projectorG";
static const char *P_PROJ_B = "projectorB";
static const char *P_BLACK = "outputBlack";
static const char *P_BLUYEL = "blueYellow";
static const char *P_DEVCOMP = "developerCompetition";
static const char *P_GAUGE = "grainGauge";
static const char *P_GANG = "gangPrinter";
static const char *P_MIDEXP = "midtoneExpansion";
static const char *P_CHREXP = "chromaExpansion";
static const char *P_BBR = "bleachBiasR";
static const char *P_BBG = "bleachBiasG";
static const char *P_BBB = "bleachBiasB";

// ---------------------------------------------------------------- helpers

static OfxParamHandle getParam(OfxParamSetHandle set, const char *name) {
    OfxParamHandle h = nullptr;
    gParam->paramGetHandle(set, name, &h, nullptr);
    return h;
}

static float valueOf(OfxParamSetHandle set, const char *name, float dflt) {
    OfxParamHandle h = getParam(set, name);
    if (!h) return dflt;
    double v = dflt;
    gParam->paramGetValue(h, &v);
    return (float)v;
}

static int intOf(OfxParamSetHandle set, const char *name, int dflt) {
    OfxParamHandle h = getParam(set, name);
    if (!h) return dflt;
    int v = dflt;
    gParam->paramGetValue(h, &v);
    return v;
}

static void setIfExists(OfxParamSetHandle set, const char *name, double v) {
    OfxParamHandle h = getParam(set, name);
    if (h) gParam->paramSetValue(h, v);
}

static void addPage(OfxParamSetHandle set, const char *name, const char *label,
                    const std::vector<const char *> &children) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypePage, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    for (size_t i = 0; i < children.size(); ++i)
        gProp->propSetString(p, kOfxParamPropPageChild, (int)i, children[i]);
}

static void defineChoice(OfxParamSetHandle set, const char *name, const char *label,
                         int count, const char **options) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeChoice, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, 0);
    for (int i = 0; i < count; ++i)
        gProp->propSetString(p, kOfxParamPropChoiceOption, i, options[i]);
}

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

static void defineBool(OfxParamSetHandle set, const char *name, const char *label, int def) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeBoolean, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, def);
}

static void defineInt(OfxParamSetHandle set, const char *name, const char *label,
                      int def, int lo, int hi) {
    OfxPropertySetHandle p = nullptr;
    gParam->paramDefine(set, kOfxParamTypeInteger, name, &p);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, def);
    gProp->propSetInt(p, kOfxParamPropMin, 0, lo);
    gProp->propSetInt(p, kOfxParamPropMax, 0, hi);
}

// OFX hands us the host's native depth. We declared Float, Short and Byte, so
// all three have to be read correctly: a float-only reader turns 8-bit footage
// into noise, which is almost every clip on a real timeline.
static int depthOf(OfxPropertySetHandle image) {
    char *d = nullptr;
    if (gProp->propGetString(image, kOfxImageEffectPropPixelDepth, 0, &d) != kOfxStatOK || !d)
        return 4;
    if (std::strcmp(d, kOfxBitDepthByte) == 0) return 1;
    if (std::strcmp(d, kOfxBitDepthShort) == 0) return 2;
    return 4;
}

static inline float readChan(const char *row, int i, int depth) {
    return filmlab::unpackChan(row, i, depth);
}

static inline void writeChan(char *row, int i, int depth, float v) {
    filmlab::packChan(row, i, depth, v);
}

static int channelsOf(OfxPropertySetHandle image) {
    char *comp = nullptr;
    if (gProp->propGetString(image, kOfxImageEffectPropComponents, 0, &comp) != kOfxStatOK || !comp)
        return 4;
    if (std::strcmp(comp, kOfxImageComponentRGB) == 0) return 3;
    if (std::strcmp(comp, kOfxImageComponentAlpha) == 0) return 1;
    return 4;
}

// ---------------------------------------------------------------- hints

struct Hint {
    const char *name;
    const char *text;
};

// Tooltips. A colourist should not have to guess what "print aim trim" moves.
static const Hint kHints[] = {
    {P_PRESET, "A starting point. Sets every control below; nothing is locked."},
    {P_STOCK, "The camera negative on the print stock it was printed to."},
    {P_AMOUNT, "Blend the developed look over the source. 1.0 is the film, 0.0 is untouched."},
    {P_SATURATION, "Interlayer coupling. 1.0 is the stock as measured; below 1 pulls the dyes apart."},
    {P_EXPOSURE, "Scene exposure in stops, the box-speed dial."},
    {P_PUSH, "Development time. +1 pushes a stop: steeper, denser, grainier."},
    {P_DEVFOG, "Base density from over-active developer or heat. Lifts the blacks."},
    {P_CONTRAST, "Print contrast. The engine re-solves mid-grey so it does not drift."},
    {P_PR_R, "Printer light, red. Exposes the print up or down in that channel."},
    {P_PR_G, "Printer light, green."},
    {P_PR_B, "Printer light, blue."},
    {P_BLEACH, "Bleach bypass: retained silver replaces dye, so the image goes neutral and firm."},
    {P_SILVERTONE, "Warm or cool the retained silver. Only does anything with bleach above zero."},
    {P_PDTRIM, "Move the print aim off the stock's rated density, exposing the whole frame."},
    {P_HAL_ON, "Highlight bleed through the base."},
    {P_HAL_AMT, "How much of the bloom is added back."},
    {P_HAL_RAD, "Spread in pixels. Real film bleeds a few tens of microns."},
    {P_HAL_THR, "Scene-linear level where bleed starts. Raise it to keep speculars clean."},
    {P_HAL_WR, "Red penetrates the base deepest, so its bleed carries furthest."},
    {P_HAL_WG, "Green bleed weight."},
    {P_HAL_WB, "Blue bleed weight."},
    {P_GR_ON, "Density-dependent grain."},
    {P_GR_AMT, "Grain strength at mid density."},
    {P_GR_SIZE, "Grain clump size."},
    {P_GR_DENS, "How much grain follows density. 0 is even, 1 peaks in the mid-tones like film."},
    {P_SEED, "Changes the grain field without changing its statistics."},
    {P_LINEAR, "On a scene-linear timeline, tick this. On a plain Rec.709 timeline, leave it off."},
    {P_LS_R, "Trim the red layer's speed against the stock's measured value."},
    {P_LS_G, "Trim the green layer's speed."},
    {P_LS_B, "Trim the blue layer's speed."},
    {P_LG_R, "Scale the red layer's contrast. Mid-grey stays put."},
    {P_LG_G, "Scale the green layer's contrast."},
    {P_LG_B, "Scale the blue layer's contrast."},
    {P_LD_R, "Scale the red layer's maximum density."},
    {P_LD_G, "Scale the green layer's maximum density."},
    {P_LD_B, "Scale the blue layer's maximum density."},
    {P_PP_R, "Printer points, red. 25 is neutral and one point is 1/12 stop; lower prints brighter."},
    {P_PP_G, "Printer points, green."},
    {P_PP_B, "Printer points, blue."},
    {P_CAL_R, "Calibration offset for red. Sits outside your grading lights, so balancing a stock costs nothing."},
    {P_CAL_G, "Calibration offset for green."},
    {P_CAL_B, "Calibration offset for blue."},
    {P_SCREEN, "Print base density. Raises the black point: higher is milkier, lower is deeper."},
    {P_IN_RANGE, "The scene's dynamic range in stops, before the stock sees it."},
    {P_TG_RANGE, "The stock's usable window in stops. Compress a 16-stop capture into 6."},
    {P_PIVOT, "The point the rescale hinges on. 0.18 is mid-grey."},
    {P_MTF_A, "Film's adjacency overshoot: edges gain bite without a digital halo."},
    {P_MTF_S, "Resolving-power roll-off. This is what makes a smaller gauge look softer."},
    {P_MTF_R, "Radius of the MTF kernel in pixels."},
    {P_MODE, "Neg to Print runs the whole chain. Scanned Negative stops at the developed negative. Print Only treats the input as a scanned negative."},
    {P_TESTPAT, "Replaces the frame with -1 / 18% / +1 stop bands so you can neutralise the stock on a waveform."},
    {P_ANTIHAL, "Anti-halation backing. 1 suppresses the bleed completely, 0 is no backing at all."},
    {P_GRAINCOL, "0 is shared monochrome grain, 1 is independent per channel. Real stock sits near 0.35."},
    {P_HIGHSOFT, "Rolls saturated highlights toward white instead of clipping, so hue holds as it nears the top. 0 clips hard."},
    {P_FILTER, "A filter in front of the film, before exposure. This is how a tungsten stock is shot in daylight."},
    {P_PROJ_POWER, "Lamp intensity through the print. Below 1 dims the projection evenly."},
    {P_PROJ_R, "Per-channel lamp tint, the projector's own colour balance."},
    {P_PROJ_G, "Per-channel lamp tint, green."},
    {P_PROJ_B, "Per-channel lamp tint, blue."},
    {P_BLACK, "Lift or crush the floor. Positive fades the blacks, negative deepens them."},
    {P_BLUYEL, "One axis, blue against yellow. Positive cools, negative warms."},
    {P_DEVCOMP, "Shared-developer coupling between the three layers. Higher makes the dyes talk more, which is what rich shadow colour comes from."},
    {P_GAUGE, "Gauge sets grain size and strength together, because they move as a set in real stock. 65mm is fine and quiet, 16mm is coarse."},
    {P_MIDEXP, "Lifts the middle of the density range without moving the toe or shoulder the stock measured."},
    {P_CHREXP, "Colour boost in opponent space, limited per pixel to the headroom it actually has, so hue holds."},
    {P_BBR, "How much silver the red layer retains under bleach bypass. Unequal weights tint the crossover."},
    {P_BBG, "Retained-silver weight, green layer."},
    {P_BBB, "Retained-silver weight, blue layer."},
    {P_GANG, "Link the three printer points so a neutral trim moves them together. Turn off to trim one channel."},
};

static void applyHints(OfxParamSetHandle set) {
    for (const Hint &h : kHints) {
        OfxParamHandle p = getParam(set, h.name);
        if (!p) continue;
        OfxPropertySetHandle props = nullptr;
        if (gParam->paramGetPropertySet(p, &props) == kOfxStatOK && props)
            gProp->propSetString(props, kOfxParamPropHint, 0, h.text);
    }
}

// ---------------------------------------------------------------- describe

static const char *depthLabel() {
    return gDepth == 0 ? "FilmLab Light" : (gDepth == 2 ? "FilmLab Lab" : "FilmLab Studio");
}

static OfxStatus describe(OfxImageEffectHandle instance) {
    OfxPropertySetHandle props = nullptr;
    gEffect->getPropertySet(instance, &props);
    gProp->propSetString(props, kOfxPropLabel, 0, depthLabel());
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

    std::vector<const char *> presets, stocks;
    presets.push_back("Custom");
    for (int i = 1; i < kPresetCount; ++i) presets.push_back(kPresets[i].name);
    for (int i = 0; i < kStockCount; ++i) stocks.push_back(kStocks[i].label);
    defineChoice(set, P_PRESET, "Preset", (int)presets.size(), presets.data());
    defineChoice(set, P_STOCK, "Negative / print", (int)stocks.size(), stocks.data());
    {
        int defaultStock = 0;
        for (int i = 0; i < kStockCount; ++i)
            if (std::strcmp(kStocks[i].label, "Kodak Vision3 500T / Kodak 2383") == 0) defaultStock = i;
        OfxParamHandle sp = getParam(set, P_STOCK);
        if (sp) {
            OfxPropertySetHandle spp = nullptr;
            if (gParam->paramGetPropertySet(sp, &spp) == kOfxStatOK && spp)
                gProp->propSetInt(spp, kOfxParamPropDefault, 0, defaultStock);
        }
    }
    defineDouble(set, P_AMOUNT, "Look amount", 1.0, 0.0, 1.0, 0.01);

    // --- Light stops here
    if (gDepth == 0) {
        defineDouble(set, P_EXPOSURE, "Exposure (stops)", 0.0, -4.0, 4.0, 0.01);
        defineDouble(set, P_PUSH, "Development push / pull", 0.0, -3.0, 3.0, 0.1);
        defineDouble(set, P_BLEACH, "Bleach bypass", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_PP_R, "Red printer points", 25.0, 0.0, 50.0, 1.0);
        defineDouble(set, P_PP_G, "Green printer points", 25.0, 0.0, 50.0, 1.0);
        defineDouble(set, P_PP_B, "Blue printer points", 25.0, 0.0, 50.0, 1.0);
        defineBool(set, P_GANG, "Gang printer points", 0);
        defineBool(set, P_HAL_ON, "Enable halation", 1);
        defineDouble(set, P_HAL_AMT, "Halation strength", 0.3, 0.0, 1.5, 0.01);
        defineDouble(set, P_HAL_RAD, "Halation radius (px)", 9.0, 0.0, 60.0, 0.5);
        defineBool(set, P_GR_ON, "Enable grain", 1);
        defineChoice(set, P_GAUGE, "Grain gauge", 4,
                     (const char *[]){"Set by hand", "65mm", "35mm", "16mm"});
        defineDouble(set, P_GR_AMT, "Grain strength", 0.2, 0.0, 1.0, 0.01);
        defineDouble(set, P_GR_SIZE, "Grain size", 0.8, 0.0, 8.0, 0.1);
        addPage(set, "pageFilm", "Film",
                {P_PRESET, P_STOCK, P_AMOUNT});
        addPage(set, "pageDevelopment", "Development",
                {P_EXPOSURE, P_PUSH, P_BLEACH, P_PP_R, P_PP_G, P_PP_B, P_GANG});
        addPage(set, "pageHalation", "Halation",
                {P_HAL_ON, P_HAL_AMT, P_HAL_RAD});
        addPage(set, "pageGrain", "Grain", {P_GR_ON, P_GAUGE, P_GR_AMT, P_GR_SIZE});
        applyHints(set);
        return kOfxStatOK;
    }

    // --- Studio and Lab
    defineDouble(set, P_SATURATION, "Interlayer coupling", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_EXPOSURE, "Exposure (stops)", 0.0, -4.0, 4.0, 0.01);
    defineDouble(set, P_PUSH, "Push / pull (stops)", 0.0, -3.0, 3.0, 0.1);
    defineDouble(set, P_CONTRAST, "Print contrast", 1.0, 0.4, 2.0, 0.01);
    defineDouble(set, P_PR_R, "Printer R", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_G, "Printer G", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_B, "Printer B", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_BLEACH, "Bleach bypass", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_MIDEXP, "Midtone expansion", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_CHREXP, "Chroma expansion", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_BBR, "Retained silver R", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_BBG, "Retained silver G", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_BBB, "Retained silver B", 1.0, 0.0, 2.0, 0.01);
    defineBool(set, P_HAL_ON, "Halation on", 1);
    defineDouble(set, P_HAL_AMT, "Halation amount", 0.3, 0.0, 1.5, 0.01);
    defineDouble(set, P_HAL_RAD, "Radius (px)", 9.0, 0.0, 60.0, 0.5);
    defineDouble(set, P_HAL_THR, "Threshold", 0.55, 0.0, 2.0, 0.01);
    defineBool(set, P_GR_ON, "Grain on", 1);
    defineChoice(set, P_GAUGE, "Grain gauge", 4,
                 (const char *[]){"Set by hand", "65mm", "35mm", "16mm"});
    defineBool(set, P_GANG, "Gang printer points", 0);
    defineDouble(set, P_GR_AMT, "Grain amount", 0.2, 0.0, 1.0, 0.01);
    defineDouble(set, P_GR_SIZE, "Grain size", 0.8, 0.0, 8.0, 0.1);
    defineInt(set, P_SEED, "Seed", 0, 0, 999);
    defineBool(set, P_LINEAR, "Input is scene-linear", 0);

    // PhotoChemist's Input Condition: squeeze the scene into the stock's window
    defineDouble(set, P_IN_RANGE, "Scene range (stops)", 0.0, 0.0, 20.0, 0.5);
    defineDouble(set, P_TG_RANGE, "Stock range (stops)", 0.0, 0.0, 14.0, 0.5);
    defineDouble(set, P_PIVOT, "Rescale pivot", 0.18, 0.01, 1.0, 0.01);

    // lab printer points, the convention every colourist already has in their hands
    defineDouble(set, P_PP_R, "Printer points R", 25.0, 0.0, 50.0, 1.0);
    defineDouble(set, P_PP_G, "Printer points G", 25.0, 0.0, 50.0, 1.0);
    defineDouble(set, P_PP_B, "Printer points B", 25.0, 0.0, 50.0, 1.0);
    defineDouble(set, P_CAL_R, "Calibration R", 25.0, 0.0, 50.0, 1.0);
    defineDouble(set, P_CAL_G, "Calibration G", 25.0, 0.0, 50.0, 1.0);
    defineDouble(set, P_CAL_B, "Calibration B", 25.0, 0.0, 50.0, 1.0);
    defineDouble(set, P_SCREEN, "Screen base density", 0.0, 0.0, 0.3, 0.005);

    // film MTF
    defineDouble(set, P_MTF_A, "MTF acutance", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_MTF_S, "MTF softness", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_MTF_R, "MTF radius (px)", 1.2, 0.0, 8.0, 0.1);
    defineChoice(set, P_MODE, "Processing mode", 3,
                 (const char *[]){"Neg to Print", "Scanned Negative", "Print Only"});
    defineBool(set, P_TESTPAT, "Mid-grey test pattern", 0);
    defineDouble(set, P_ANTIHAL, "Anti-halation", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_GRAINCOL, "Grain colour", 0.35, 0.0, 1.0, 0.01);
    defineDouble(set, P_HIGHSOFT, "Highlight softness", 0.35, 0.0, 1.0, 0.01);

    // a filter in front of the film: the thing you actually screw onto the lens
    defineChoice(set, P_FILTER, "Camera filter", 7,
                 (const char *[]){"None", "85", "85B", "80A", "81EF", "CTO 1/4", "CTB 1/4"});
    defineDouble(set, P_PROJ_POWER, "Projector power", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_PROJ_R, "Projector R", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_PROJ_G, "Projector G", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_PROJ_B, "Projector B", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_BLACK, "Black point", 0.0, -0.2, 0.2, 0.002);
    defineDouble(set, P_BLUYEL, "Blue vs yellow", 0.0, -1.0, 1.0, 0.01);
    defineDouble(set, P_DEVCOMP, "Developer competition", 0.0, 0.0, 2.0, 0.01);

    std::vector<const char *> negPage = {P_EXPOSURE};
    std::vector<const char *> devPage;
    std::vector<const char *> prtPage = {P_CONTRAST, P_PP_R, P_PP_G, P_PP_B,
                                        P_CAL_R, P_CAL_G, P_CAL_B, P_SCREEN,
                                        P_HIGHSOFT, P_BLEACH, P_BBR, P_BBG, P_BBB, P_GANG};
    std::vector<const char *> texPage = {P_HAL_ON, P_HAL_AMT, P_HAL_RAD, P_HAL_THR,
                                        P_GR_ON, P_GR_AMT, P_GR_SIZE, P_SEED,
                                        P_MTF_A, P_MTF_S, P_MTF_R, P_GRAINCOL, P_ANTIHAL, P_GAUGE};

    if (gDepth == 2) {
        // the process itself
        defineDouble(set, P_DEVFOG, "Developer fog", 0.0, -0.2, 0.5, 0.005);
        defineDouble(set, P_PDTRIM, "Print aim trim", 0.0, -0.4, 0.4, 0.005);
        defineDouble(set, P_SILVERTONE, "Silver tone", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_LS_R, "Layer speed R", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_LS_G, "Layer speed G", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_LS_B, "Layer speed B", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_LG_R, "Layer gamma R", 1.0, 0.5, 1.6, 0.01);
        defineDouble(set, P_LG_G, "Layer gamma G", 1.0, 0.5, 1.6, 0.01);
        defineDouble(set, P_LG_B, "Layer gamma B", 1.0, 0.5, 1.6, 0.01);
        defineDouble(set, P_LD_R, "Layer dmax R", 1.0, 0.6, 1.2, 0.01);
        defineDouble(set, P_LD_G, "Layer dmax G", 1.0, 0.6, 1.2, 0.01);
        defineDouble(set, P_LD_B, "Layer dmax B", 1.0, 0.6, 1.2, 0.01);
        defineDouble(set, P_HAL_WR, "Bleed weight R", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_HAL_WG, "Bleed weight G", 0.55, 0.0, 2.0, 0.01);
        defineDouble(set, P_HAL_WB, "Bleed weight B", 0.25, 0.0, 2.0, 0.01);
        defineDouble(set, P_GR_DENS, "Grain density response", 1.0, 0.0, 2.0, 0.01);

        devPage = {P_PUSH, P_DEVFOG, P_LS_R, P_LS_G, P_LS_B};
        negPage.insert(negPage.end(), {P_LG_R, P_LG_G, P_LG_B, P_LD_R, P_LD_G, P_LD_B});
        prtPage.insert(prtPage.end(), {P_PDTRIM, P_SILVERTONE});
        texPage.insert(texPage.end(), {P_HAL_WR, P_HAL_WG, P_HAL_WB, P_GR_DENS});
    }

    // Pages follow PhotoChemist's own grouping, because that is the model the
    // user asked to match: Quick Processing holds the things you nudge while
    // looking at the picture, everything else holds the things you set once.
    std::vector<const char *> quick = {
        P_PRESET, P_STOCK, P_AMOUNT, P_SATURATION, P_DEVCOMP,
        P_PP_R, P_PP_G, P_PP_B, P_CAL_R, P_CAL_G, P_CAL_B, P_GANG,
        P_SCREEN, P_HIGHSOFT, P_MIDEXP, P_CHREXP,
        P_PROJ_POWER, P_PROJ_R, P_PROJ_G, P_PROJ_B, P_BLACK, P_BLUYEL,
    };
    std::vector<const char *> io = {
        P_MODE, P_FILTER, P_IN_RANGE, P_TG_RANGE, P_PIVOT, P_TESTPAT, P_LINEAR,
    };
    std::vector<const char *> dev = {P_EXPOSURE, P_PUSH, P_DEVFOG};
    dev.insert(dev.end(), negPage.begin(), negPage.end());
    if (!devPage.empty()) dev.insert(dev.end(), devPage.begin() + 1, devPage.end());
    dev.insert(dev.end(), {P_BLEACH, P_SILVERTONE, P_BBR, P_BBG, P_BBB});
    // dedupe while keeping order, so a control never appears twice
    {
        std::vector<const char *> seen, uniq;
        for (const char *c : dev) {
            bool dup = false;
            for (const char *u : seen) if (std::strcmp(u, c) == 0) { dup = true; break; }
            if (!dup) { seen.push_back(c); uniq.push_back(c); }
        }
        dev.swap(uniq);
    }

    addPage(set, "pageQuick", "Quick Processing", quick);
    addPage(set, "pageIO", "Input / Output", io);
    addPage(set, "pageDevelop", "Film Development", dev);
    addPage(set, "pageTextures", "Textures", texPage);

    applyHints(set);
    return kOfxStatOK;
}

// ---------------------------------------------------------------- presets

static void applyPreset(OfxParamSetHandle set, int index) {
    if (index <= 0 || index >= kPresetCount) return;
    const FilmPreset &pr = kPresets[index];
    if (pr.stockIndex >= 0) setIfExists(set, P_STOCK, pr.stockIndex);
    setIfExists(set, P_EXPOSURE, pr.exposure);
    setIfExists(set, P_PUSH, pr.push);
    setIfExists(set, P_CONTRAST, pr.contrast);
    setIfExists(set, P_PR_R, pr.printerR);
    setIfExists(set, P_PR_G, pr.printerG);
    setIfExists(set, P_PR_B, pr.printerB);
    setIfExists(set, P_HAL_ON, pr.halationOn);
    setIfExists(set, P_HAL_AMT, pr.halationAmount);
    setIfExists(set, P_HAL_RAD, pr.halationRadius);
    setIfExists(set, P_HAL_THR, pr.halationThreshold);
    setIfExists(set, P_GR_ON, pr.grainOn);
    setIfExists(set, P_GR_AMT, pr.grainAmount);
    setIfExists(set, P_GR_SIZE, pr.grainSize);
    setIfExists(set, P_SEED, pr.seed);
    setIfExists(set, P_BLEACH, pr.bleach);
    setIfExists(set, P_SATURATION, pr.saturation);
    setIfExists(set, P_AMOUNT, pr.amount);
    setIfExists(set, P_LINEAR, pr.linearInput);
}

// ---------------------------------------------------------------- render

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle inArgs) {
    double time = 0.0;
    gProp->propGetDouble(inArgs, kOfxPropTime, 0, &time);

    OfxRectI rw;
    gProp->propGetIntN(inArgs, kOfxImageEffectPropRenderWindow, 4, &rw.x1);

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);

    int choice = intOf(set, P_STOCK, 0);
    if (choice < 0 || choice >= kStockCount) choice = 0;
    const FilmStock &stock = kStocks[choice];

    const int halationOn = intOf(set, P_HAL_ON, gDepth == 0 ? 1 : 1);
    const int grainOn = intOf(set, P_GR_ON, gDepth == 0 ? 1 : 1);
    const int linear = intOf(set, P_LINEAR, 0);
    const int testPattern = intOf(set, P_TESTPAT, 0);

    filmlab::Params p{};
    p.exposure = valueOf(set, P_EXPOSURE, 0.0f);
    p.contrast = valueOf(set, P_CONTRAST, 1.0f);
    p.push = valueOf(set, P_PUSH, 0.0f);
    p.devFog = valueOf(set, P_DEVFOG, 0.0f);
    p.printDensityTrim = valueOf(set, P_PDTRIM, 0.0f);
    p.bleach = valueOf(set, P_BLEACH, 0.0f);
    p.silverTone = valueOf(set, P_SILVERTONE, 0.0f);
    p.amount = valueOf(set, P_AMOUNT, 1.0f);
    p.printer[0] = valueOf(set, P_PR_R, 0.0f);
    p.printer[1] = valueOf(set, P_PR_G, 0.0f);
    p.printer[2] = valueOf(set, P_PR_B, 0.0f);
    p.saturation = valueOf(set, P_SATURATION, 1.0f);
    p.grain = grainOn ? valueOf(set, P_GR_AMT, 0.2f) : 0.0f;
    p.grainSize = valueOf(set, P_GR_SIZE, 0.8f);
    p.grainDensity = valueOf(set, P_GR_DENS, 1.0f);
    p.seed = intOf(set, P_SEED, 0);
    p.wb[0] = p.wb[1] = p.wb[2] = 1.0f;
    p.printBalance[0] = p.printBalance[1] = p.printBalance[2] = 0.0f;

    p.layerSpeed[0] = valueOf(set, P_LS_R, 0.0f);
    p.layerSpeed[1] = valueOf(set, P_LS_G, 0.0f);
    p.layerSpeed[2] = valueOf(set, P_LS_B, 0.0f);
    p.layerGamma[0] = valueOf(set, P_LG_R, 1.0f);
    p.layerGamma[1] = valueOf(set, P_LG_G, 1.0f);
    p.layerGamma[2] = valueOf(set, P_LG_B, 1.0f);
    p.layerDmax[0] = valueOf(set, P_LD_R, 1.0f);
    p.layerDmax[1] = valueOf(set, P_LD_G, 1.0f);
    p.layerDmax[2] = valueOf(set, P_LD_B, 1.0f);
    p.halationWeights[0] = valueOf(set, P_HAL_WR, 1.0f);
    p.halationWeights[1] = valueOf(set, P_HAL_WG, 0.55f);
    p.halationWeights[2] = valueOf(set, P_HAL_WB, 0.25f);
    p.printerPoints[0] = valueOf(set, P_PP_R, 25.0f);
    p.printerPoints[1] = valueOf(set, P_PP_G, 25.0f);
    p.printerPoints[2] = valueOf(set, P_PP_B, 25.0f);
    p.printerCal[0] = valueOf(set, P_CAL_R, 25.0f);
    p.printerCal[1] = valueOf(set, P_CAL_G, 25.0f);
    p.printerCal[2] = valueOf(set, P_CAL_B, 25.0f);
    p.screenBase = valueOf(set, P_SCREEN, 0.0f);
    p.inputRange = valueOf(set, P_IN_RANGE, 0.0f);
    p.targetRange = valueOf(set, P_TG_RANGE, 0.0f);
    p.conditionPivot = valueOf(set, P_PIVOT, 0.18f);
    p.mtfAcutance = valueOf(set, P_MTF_A, 0.0f);
    p.mtfSoftness = valueOf(set, P_MTF_S, 0.0f);
    p.mtfRadius = valueOf(set, P_MTF_R, 1.2f);
    p.processingMode = intOf(set, P_MODE, 0);
    p.antiHalation = valueOf(set, P_ANTIHAL, 0.0f);
    p.grainColour = valueOf(set, P_GRAINCOL, 0.35f);
    p.highlightSoftness = valueOf(set, P_HIGHSOFT, 0.35f);

    static const float kFilters[7][3] = {
        {1.000f, 1.000f, 1.000f}, {1.000f, 0.880f, 0.700f}, {1.000f, 0.840f, 0.630f},
        {0.620f, 0.800f, 1.000f}, {1.000f, 0.960f, 0.900f}, {1.000f, 0.940f, 0.820f},
        {0.860f, 0.940f, 1.000f},
    };
    int f = intOf(set, P_FILTER, 0);
    if (f < 0 || f > 6) f = 0;
    for (int i = 0; i < 3; ++i) p.filmFilter[i] = kFilters[f][i];

    p.projectorPower = valueOf(set, P_PROJ_POWER, 1.0f);
    p.projectorLight[0] = valueOf(set, P_PROJ_R, 1.0f);
    p.projectorLight[1] = valueOf(set, P_PROJ_G, 1.0f);
    p.projectorLight[2] = valueOf(set, P_PROJ_B, 1.0f);
    p.outputBlack = valueOf(set, P_BLACK, 0.0f);
    p.blueYellow = valueOf(set, P_BLUYEL, 0.0f);
    p.developerCompetition = valueOf(set, P_DEVCOMP, 0.0f);
    p.midtoneExpansion = valueOf(set, P_MIDEXP, 0.0f);
    p.chromaExpansion = valueOf(set, P_CHREXP, 0.0f);
    p.bleachBias[0] = valueOf(set, P_BBR, 1.0f);
    p.bleachBias[1] = valueOf(set, P_BBG, 1.0f);
    p.bleachBias[2] = valueOf(set, P_BBB, 1.0f);

    const float halationAmount = halationOn
        ? valueOf(set, P_HAL_AMT, 0.3f) * (1.0f - std::min(1.0f, std::max(0.0f, p.antiHalation)))
        : 0.0f;
    const float halationRadius = valueOf(set, P_HAL_RAD, 9.0f);
    const float halationThreshold = valueOf(set, P_HAL_THR, 0.55f);

    const filmlab::Calibration cal = filmlab::calibrate(
        stock, p.contrast, p.push, p.devFog, p.printDensityTrim,
        p.layerGamma, p.layerDmax, p.layerSpeed, p.developerCompetition);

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
    const int srcDepth = depthOf(srcImg);
    const int dstDepth = depthOf(dstImg);
    if (width <= 0 || height <= 0) {
        gEffect->clipReleaseImage(srcImg);
        gEffect->clipReleaseImage(dstImg);
        return kOfxStatOK;
    }

    std::vector<float> buf((size_t)width * height * 3);
    for (int y = 0; y < height; ++y) {
        const char *row = (const char *)srcData + (size_t)(y + rw.y1 - bounds.y1) * srcRowBytes;
        for (int x = 0; x < width; ++x) {
            const int i = (x + rw.x1 - bounds.x1) * srcBpp;
            float rgb[3] = {readChan(row, i, srcDepth), readChan(row, i + 1, srcDepth),
                            readChan(row, i + 2, srcDepth)};
            if (testPattern) {
                const float third = std::max(1.0f, width / 3.0f);
                rgb[0] = rgb[1] = rgb[2] = (x < third) ? 0.09f
                                       : (x < 2.0f * third ? 0.18f : 0.36f);
            } else if (!linear) {
                filmlab::srgbToLinear(rgb, rgb, 3);
            }
            const size_t o = ((size_t)y * width + x) * 3;
            buf[o] = rgb[0];
            buf[o + 1] = rgb[1];
            buf[o + 2] = rgb[2];
        }
    }

    filmlab::halation(buf, height, width, halationAmount, halationThreshold, halationRadius,
                      stock.monochrome != 0, p.halationWeights);
    filmlab::applyMtf(buf, height, width, p.mtfAcutance, p.mtfSoftness, p.mtfRadius);

    unsigned hw = std::thread::hardware_concurrency();
    if (hw == 0) hw = 4;
    const int chunks = (int)std::min<unsigned>(hw, 32);

    auto work = [&](int y0, int y1) {
        for (int y = y0; y < y1; ++y) {
            char *outRow = (char *)dstData + (size_t)(y + rw.y1 - bounds.y1) * dstRowBytes;
            for (int x = 0; x < width; ++x) {
                const float *q = &buf[((size_t)y * width + x) * 3];
                float out[3];
                filmlab::renderPixel(stock, cal, p, q[0], q[1], q[2], x + rw.x1, y + rw.y1, out);
                const int i = (x + rw.x1 - bounds.x1) * dstBpp;
                if (!linear) {
                    float srgb[3];
                    filmlab::linearToSrgb(out, srgb, 3);
                    writeChan(outRow, i, dstDepth, srgb[0]);
                    writeChan(outRow, i + 1, dstDepth, srgb[1]);
                    writeChan(outRow, i + 2, dstDepth, srgb[2]);
                } else {
                    writeChan(outRow, i, dstDepth, out[0]);
                    writeChan(outRow, i + 1, dstDepth, out[1]);
                    writeChan(outRow, i + 2, dstDepth, out[2]);
                }
                if (dstBpp == 4) writeChan(outRow, i + 3, dstDepth, 1.0f);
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

static OfxStatus commonEntry(const char *action, const void *handle, OfxPropertySetHandle inArgs) {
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
            if (gProp->propGetString(inArgs, kOfxPropName, 0, &name) == kOfxStatOK && name) {
                OfxParamSetHandle set = nullptr;
                gEffect->getParamSet(instance, &set);

                if (std::strcmp(name, P_PRESET) == 0) {
                    applyPreset(set, intOf(set, P_PRESET, 0));
                } else if (std::strcmp(name, P_GAUGE) == 0) {
                    // one gauge, not two independent sliders: size and strength
                    // move together on real stock
                    const int gauge = intOf(set, P_GAUGE, 0);
                    const double sizes[4] = {0.8, 0.45, 0.8, 1.7};
                    const double amounts[4] = {0.20, 0.07, 0.20, 0.45};
                    if (gauge > 0) {
                        setIfExists(set, P_GR_SIZE, sizes[gauge]);
                        setIfExists(set, P_GR_AMT, amounts[gauge]);
                        setIfExists(set, P_GR_ON, 1);
                    }
                } else if (std::strcmp(name, P_GANG) == 0 && intOf(set, P_GANG, 0)) {
                    const double r = valueOf(set, P_PP_R, 25.0f);
                    setIfExists(set, P_PP_G, r);
                    setIfExists(set, P_PP_B, r);
                } else if (std::strcmp(name, P_PP_R) == 0 && intOf(set, P_GANG, 0)) {
                    const double r = valueOf(set, P_PP_R, 25.0f);
                    setIfExists(set, P_PP_G, r);
                    setIfExists(set, P_PP_B, r);
                }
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

static OfxStatus entryLight(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 0;
    return commonEntry(a, h, i);
}
static OfxStatus entryStudio(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 1;
    return commonEntry(a, h, i);
}
static OfxStatus entryLab(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 2;
    return commonEntry(a, h, i);
}

static OfxPlugin gPlugins[] = {
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.light", 1, 1, setHost, entryLight},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx", 1, 1, setHost, entryStudio},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.lab", 1, 1, setHost, entryLab},
};

extern "C" {

int OfxGetNumberOfPlugins(void) { return (int)(sizeof(gPlugins) / sizeof(gPlugins[0])); }

OfxPlugin *OfxGetPlugin(int nth) {
    if (nth < 0 || nth >= OfxGetNumberOfPlugins()) return nullptr;
    return &gPlugins[nth];
}

OfxStatus OfxSetHost(const OfxHost *host) {
    setHost(const_cast<OfxHost *>(host));
    return (gProp && gEffect && gParam) ? kOfxStatOK : kOfxStatFailed;
}

}
