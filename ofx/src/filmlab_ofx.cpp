// CHROMA for OpenFX — three depths, one render path.
//
//   CHROMA Light   — what the look is, six controls. Pick a stock, adjust.
//   CHROMA Studio  — the chain as stages: negative, print, halation, grain.
//   CHROMA Lab     — the process itself: per-layer trims, developer fog,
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
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <sstream>
#include <locale>
#include <string>
#include "filmlab_rows.h"
#include "filmlab_editor.h"
#include <vector>

#include "ofxCore.h"
#include "ofxImageEffect.h"
#include "ofxParam.h"
#include "ofxProperty.h"

#include "filmlab_core.h"
#include "colour_context.h"
#include "element_frame.h"
#include "filmlab_fnws.h"
#ifdef FILMLAB_METAL
#include "metal_pixel.h"
#endif


static OfxHost *gHost = nullptr;
static OfxPropertySuiteV1 *gProp = nullptr;
static OfxImageEffectSuiteV1 *gEffect = nullptr;
static OfxParameterSuiteV1 *gParam = nullptr;
static thread_local int gDepth = 1;  // 0 light, 1 studio, 2 lab
#include "filmlab_preset_state.h"

enum class FilmStage { Combined, Negative, Print, NegativeSpace };

static constexpr const char *P_PRINT_LINEAR = "printLinearOutput";
static constexpr const char *P_OUTPUT = "outputEncoding";

// ---------------------------------------------------------------- param names

static const char *P_PRESET = "preset";
static const char *P_NEG_STOCK = "negativeStock";
static const char *P_PRINT_STOCK = "printStock";
static const char *P_AMOUNT = "amount";
static const char *P_SATURATION = "saturation";
static const char *P_COMP = "printExposureCompensation";
static const char *P_PRINT_SAT = "printSaturation";
static const char *P_EXPOSURE = "exposure";
static const char *P_PUSH = "push";
static const char *P_DEVFOG = "devFog";
static const char *P_CONTRAST = "contrast";
static const char *P_PRPOWER = "printerPower";
static const char *P_PR_R = "printerR";
static const char *P_PR_G = "printerG";
static const char *P_PR_B = "printerB";
static const char *P_BLEACH = "bleach";
static const char *P_SILVERTONE = "silverTone";
extern const char *P_PDTRIM = "printDensityTrim";
static const char *P_HAL_ON = "halationOn";
static const char *P_HAL_AMT = "halationAmount";
static const char *P_HAL_RAD = "halationRadius";
static const char *P_HAL_THR = "halationThreshold";
static const char *P_HAL_WR = "halationWeightR";
static const char *P_HAL_WG = "halationWeightG";
static const char *P_HAL_WB = "halationWeightB";
extern const char *P_FREEZE_GRAIN = "freezeGrain";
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
static const char *P_LAMP_CEIL = "lampCeiling";
static const char *P_CEIL_SOFT = "ceilingSoftness";
static const char *P_SCREEN = "screenBase";
static const char *P_IN_RANGE = "inputRange";
static const char *P_TG_RANGE = "targetRange";
static const char *P_PIVOT = "conditionPivot";
static const char *P_MTF_A = "mtfAcutance";
static const char *P_MTF_S = "mtfSoftness";
static const char *P_MTF_R = "mtfRadius";
static const char *P_SEPARATION = "dyeSeparation";
extern const char *P_REFERENCE = "reference250D";
extern const char *P_RESET_TRIMS = "resetResponseTrims";
extern const char *P_NATURAL = "naturalV1";
extern const char *P_PRESERVE_NEGATIVES = "preserveNegatives";
static const char *P_DNS = "digitalNegativeSpace";
static const char *P_PRINT_PUSH = "printPush";
static const char *P_HALO_GAIN = "haloTrim";
static const char *P_REACH = "haloReach";
static const char *P_GRAIN_GAIN = "grainTrim";
static const char *P_UHD = "textureUhd";
static const char *P_CHART = "referenceChart";
static const char *P_NEG_SPREAD_R = "negSpreadR";
static const char *P_NEG_SPREAD_G = "negSpreadG";
static const char *P_NEG_SPREAD_B = "negSpreadB";
static const char *P_NEG_MIX_R = "negMixR";
static const char *P_NEG_MIX_G = "negMixG";
static const char *P_NEG_MIX_B = "negMixB";
static const char *P_NEG_INTERACTION_R = "negInteractionR";
static const char *P_NEG_INTERACTION_G = "negInteractionG";
static const char *P_NEG_INTERACTION_B = "negInteractionB";
static const char *P_PRINT_SPREAD_R = "printSpreadR";
static const char *P_PRINT_SPREAD_G = "printSpreadG";
static const char *P_PRINT_SPREAD_B = "printSpreadB";
static const char *P_PRINT_MIX_R = "printMixR";
static const char *P_PRINT_MIX_G = "printMixG";
static const char *P_PRINT_MIX_B = "printMixB";
static const char *P_PRINT_INTERACTION_R = "printInteractionR";
static const char *P_PRINT_INTERACTION_G = "printInteractionG";
static const char *P_PRINT_INTERACTION_B = "printInteractionB";
static const char *P_MTF_PRESSURE = "mtfPressure";
static const char *P_SAT_AWARE = "saturationAware";
static const char *P_NEG_TOE = "negToeScale";
static const char *P_NEG_SHOULDER = "negShoulderScale";
static const char *P_NEG_BASE = "negDminOffset";
static const char *P_PRT_TOE = "prtToeScale";
static const char *P_PRT_SHOULDER = "prtShoulderScale";
static const char *P_PRT_BASE = "prtDminOffset";
static const char *P_DIFF_AMT = "diffusionAmount";
static const char *P_DIFF_RAD = "diffusionRadius";
static const char *P_DIG_CONTRAST = "digitalContrast";
static const char *P_DIG_PIVOT = "digitalPivot";
extern const char *P_SPLIT_PROCESS = "splitProcess";
static int splitProcess(int choice) {
    return choice==1 ? filmlab::kDyeIII : choice==2 ? filmlab::kDyeIV : 0;
}
static constexpr const char *recordIds[]={"recordTrimR","recordTrimG","recordTrimB"};
static constexpr const char *P_TRANSFER_DENSITY="transferDensity";
static constexpr const char *P_TRANSFER_CHROMA="transferChroma";
// Advanced dye transfer controls (Process III/IV only)
static constexpr const char *P_RECORD_SEPARATION = "recordSeparation";
static constexpr const char *P_RECORD_CONTRAST_R = "recordContrastR";
static constexpr const char *P_RECORD_CONTRAST_G = "recordContrastG";
static constexpr const char *P_RECORD_CONTRAST_B = "recordContrastB";
static constexpr const char *P_DYE_PURITY = "dyePurity";
static constexpr const char *P_DENSITY_SATURATION = "densitySaturation";
static constexpr const char *P_SHADOW_SEPARATION = "shadowSeparation";
static constexpr const char *P_HIGHLIGHT_COMPRESSION = "highlightCompression";
static constexpr const char *P_NEUTRAL_LOCK = "neutralLock";
static constexpr const char *P_PRINT_DENSITY_TRIM_R = "printDensityTrimR";
static constexpr const char *P_PRINT_DENSITY_TRIM_G = "printDensityTrimG";
static constexpr const char *P_PRINT_DENSITY_TRIM_B = "printDensityTrimB";
static constexpr const char *P_GAMUT_CONTAIN = "gamutContain";
// Two-strip advanced controls
static constexpr const char *P_DYE_STRENGTH = "dyeStrength";
static constexpr const char *P_CROSS_BLEED = "crossBleed";
static constexpr const char *P_RECORD_BALANCE = "recordBalance";
static constexpr const char *P_RECORD_CONTRAST_BG = "recordContrastBG";
static constexpr const char *transferIds[]={recordIds[0],recordIds[1],recordIds[2],P_TRANSFER_DENSITY,P_TRANSFER_CHROMA};
static constexpr const char *advancedTransferIds[]={
    P_RECORD_SEPARATION, P_RECORD_CONTRAST_R, P_RECORD_CONTRAST_G, P_RECORD_CONTRAST_B,
    P_DYE_PURITY, P_DENSITY_SATURATION, P_SHADOW_SEPARATION, P_HIGHLIGHT_COMPRESSION,
    P_NEUTRAL_LOCK, P_PRINT_DENSITY_TRIM_R, P_PRINT_DENSITY_TRIM_G, P_PRINT_DENSITY_TRIM_B,
    P_GAMUT_CONTAIN
};
static constexpr const char *twoStripAdvancedIds[]={
    P_DYE_STRENGTH, P_CROSS_BLEED, P_RECORD_BALANCE, P_RECORD_CONTRAST_BG
};

// Advanced photochemical controls (T14) - parameter IDs with external linkage for preset I/O
extern const char *P_NEG_RESPONSE_R = "negResponseR";
extern const char *P_NEG_RESPONSE_G = "negResponseG";
extern const char *P_NEG_RESPONSE_B = "negResponseB";
extern const char *P_PRT_RESPONSE_R = "prtResponseR";
extern const char *P_PRT_RESPONSE_G = "prtResponseG";
extern const char *P_PRT_RESPONSE_B = "prtResponseB";
extern const char *P_COLOUR_COMPRESSION = "colourCompression";
extern const char *P_EXP_DEP_SAT = "expDepSaturation";
extern const char *P_HL_RESPONSE = "highlightResponse";
extern const char *P_SH_RESPONSE = "shadowResponse";
extern const char *P_HL_CROSSOVER_R = "highlightCrossoverR";
extern const char *P_HL_CROSSOVER_G = "highlightCrossoverG";
extern const char *P_HL_CROSSOVER_B = "highlightCrossoverB";
extern const char *P_SH_CROSSOVER_R = "shadowCrossoverR";
extern const char *P_SH_CROSSOVER_G = "shadowCrossoverG";
extern const char *P_SH_CROSSOVER_B = "shadowCrossoverB";
extern const char *P_TONAL_PIVOT = "tonalPivot";
extern const char *P_TONAL_CONTRAST = "tonalContrast";

static int combinedMode(int mode, int stock) {
    if (mode==8) return filmlab::kModeTechnicolorDRT;
    if (mode==6 || mode==7) return mode==6 ? filmlab::kDyeIII : filmlab::kDyeIV;
    if (stock==kProcessThreeStripIdx || (stock!=kProcessTwoStripIdx && mode==4))
        return filmlab::kModeThreeStrip;
    if (mode==5 || stock==kProcessTwoStripIdx) return filmlab::kModeTwoStrip;
    return mode;
}

static const char *P_MODE = "processingMode";
static const char *P_TESTPAT = "testPattern";
static const char *P_ANTIHAL = "antiHalation";
static const char *P_GRAINCOL = "grainColour";
static const char *P_SKIN_BALANCE = "naturalSkinBalance";
static const char *P_SHADOW_DETAIL = "naturalShadowDetail";
extern const char *P_NAT_SHOULDER = "naturalShoulder";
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
extern const char *P_MIDEXP = "midtoneExpansion";
extern const char *P_CHREXP = "chromaExpansion";
static const char *P_BBR = "bleachBiasR";
static const char *P_BBG = "bleachBiasG";
static const char *P_BBB = "bleachBiasB";

// CHROMA Negative Space (FNWS) parameters. Exposure, contrast and saturation
// reuse the flagship IDs with their own labels and descriptions in this node.
static const char *P_FNWS_INPUT = "fnwsInput";
static const char *P_FNWS_OUTPUT = "fnwsOutput";
static const char *P_FNWS_BALANCE_R = "fnwsBalanceR";
static const char *P_FNWS_BALANCE_G = "fnwsBalanceG";
static const char *P_FNWS_BALANCE_B = "fnwsBalanceB";
static const char *P_FNWS_DENSITY = "fnwsDensity";
static const char *P_FNWS_HUE = "fnwsHue";
static const char *P_FNWS_PRINTER_R = "fnwsPrinterR";
static const char *P_FNWS_PRINTER_G = "fnwsPrinterG";
static const char *P_FNWS_PRINTER_B = "fnwsPrinterB";
static const char *P_FNWS_PRINTER_POWER = "fnwsPrinterPower";
static const char *P_FNWS_CHAIN_POSITION = "fnwsChainPosition";
static const char *P_FNWS_AUTO_CONTEXT = "fnwsAutoContext";
static const char *P_FNWS_CONTEXT_STATUS = "fnwsContextStatus";

// per-stage textures: the negative's block is the set above, under the names it
// has always had; this is the print's, plus the toggle that gangs them
static const char *P_WRAP_ON = "lightWrapOn";
static const char *P_WRAP_AMT = "lightWrapAmount";
static const char *P_WRAP_RAD = "lightWrapRadius";
static const char *P_WRAP_R = "lightWrapColourR";
static const char *P_WRAP_G = "lightWrapColourG";
static const char *P_WRAP_B = "lightWrapColourB";
static const char *P_HAL_GAUGE = "halationGauge";
static const char *P_PRT_BLEACH = "prtBleach";
static const char *P_TEX_FORMAT = "textureFormat";
static const char *P_TEX_SYNC = "textureSync";
static const char *P_PRH_ON = "prtHalationOn";
static const char *P_PRH_AMT = "prtHalationAmount";
static const char *P_PRH_RAD = "prtHalationRadius";
static const char *P_PRH_THR = "prtHalationThreshold";
static const char *P_PRH_WR = "prtHalationWeightR";
static const char *P_PRH_WG = "prtHalationWeightG";
static const char *P_PRH_WB = "prtHalationWeightB";
static const char *P_PRG_ON = "prtGrainOn";
static const char *P_PRG_AMT = "prtGrainAmount";
static const char *P_PRG_SIZE = "prtGrainSize";
static const char *P_PRG_DENS = "prtGrainDensity";
static const char *P_PRG_GAUGE = "prtGrainGauge";
static const char *P_PMTF_A = "prtMtfAcutance";
static const char *P_PMTF_S = "prtMtfSoftness";
static const char *P_PMTF_R = "prtMtfRadius";
static const char *P_PRG_COL = "prtGrainColour";
static const char *P_PRG_SEED = "prtGrainSeed";

// ---------------------------------------------------------------- helpers

// Split effects only define their own page controls. Querying absent handles
// makes Resolve log a warning for every missing control on every frame.
static const char *stageParent(FilmStage stage, const char *name);
static void refreshControls(OfxParamSetHandle set, FilmStage stage, const char *changed);
struct RenderParams {
    OfxParamSetHandle set;
    FilmStage stage;
    double time;
};
static thread_local RenderParams activeRender{nullptr, FilmStage::Combined, 0.0};

static bool lightControl(const char *id);

static OfxParamHandle getParam(OfxParamSetHandle set, const char *name) {
    if (gDepth == 0 && activeRender.set == set && set && !lightControl(name)) return nullptr;
    if (activeRender.stage != FilmStage::Combined && activeRender.set == set &&
        !stageParent(activeRender.stage, name)) return nullptr;
    OfxParamHandle h = nullptr;
    gParam->paramGetHandle(set, name, &h, nullptr);
    return h;
}

static float valueOf(OfxParamSetHandle set, const char *name, float dflt) {
    OfxParamHandle h = getParam(set, name);
    if (!h) return dflt;
    double v = dflt;
    if (activeRender.set != set || !gParam->paramGetValueAtTime ||
        gParam->paramGetValueAtTime(h, activeRender.time, &v) != kOfxStatOK)
        gParam->paramGetValue(h, &v);
    if (!std::isfinite(v)) return dflt;
    // no legitimate control is anywhere near this; clamping keeps a corrupt
    // project value or scripted host call from turning into NaN/overflow
    if (v > 1.0e4) v = 1.0e4;
    if (v < -1.0e4) v = -1.0e4;
    return (float)v;
}

// Light and historical projects lack these handles. Zero is a valid
// creative setting, but zero response gains collapse the entire image.
static filmlab::Params initialFilmParams(OfxParamSetHandle set) {
    auto p = filmlab::defaultParams();
    if (gDepth == 0) return p;
    const char *neg[] = {P_NEG_RESPONSE_R, P_NEG_RESPONSE_G, P_NEG_RESPONSE_B};
    const char *prt[] = {P_PRT_RESPONSE_R, P_PRT_RESPONSE_G, P_PRT_RESPONSE_B};
    const char *hi[] = {P_HL_CROSSOVER_R, P_HL_CROSSOVER_G, P_HL_CROSSOVER_B};
    const char *lo[] = {P_SH_CROSSOVER_R, P_SH_CROSSOVER_G, P_SH_CROSSOVER_B};
    for (int i = 0; i < 3; ++i) {
        p.negResponse[i] = valueOf(set, neg[i], p.negResponse[i]);
        p.prtResponse[i] = valueOf(set, prt[i], p.prtResponse[i]);
        p.highlightCrossover[i] = valueOf(set, hi[i], p.highlightCrossover[i]);
        p.shadowCrossover[i] = valueOf(set, lo[i], p.shadowCrossover[i]);
    }
    p.colourCompression = valueOf(set, P_COLOUR_COMPRESSION, p.colourCompression);
    p.expDepSaturation = valueOf(set, P_EXP_DEP_SAT, p.expDepSaturation);
    p.highlightResponse = valueOf(set, P_HL_RESPONSE, p.highlightResponse);
    p.shadowResponse = valueOf(set, P_SH_RESPONSE, p.shadowResponse);
    p.tonalPivot = valueOf(set, P_TONAL_PIVOT, p.tonalPivot);
    p.tonalContrast = valueOf(set, P_TONAL_CONTRAST, p.tonalContrast);
    // Two-strip advanced controls
    p.dyeStrength = valueOf(set, P_DYE_STRENGTH, p.dyeStrength);
    p.crossBleed = valueOf(set, P_CROSS_BLEED, p.crossBleed);
    p.recordBalance = valueOf(set, P_RECORD_BALANCE, p.recordBalance);
    p.recordContrastBG = valueOf(set, P_RECORD_CONTRAST_BG, p.recordContrastBG);
    return p;
}

// These process controls are only defined at depth 2 (Lab and split stages).
// Resolve logs a warning for every query of an undefined handle on every frame.
static float labValueOf(OfxParamSetHandle set, const char *name, float fallback) {
    return gDepth == 2 ? valueOf(set, name, fallback) : fallback;
}

static int intOf(OfxParamSetHandle set, const char *name, int dflt) {
    OfxParamHandle h = getParam(set, name);
    if (!h) return dflt;
    int v = dflt;
    if (activeRender.set != set || !gParam->paramGetValueAtTime ||
        gParam->paramGetValueAtTime(h, activeRender.time, &v) != kOfxStatOK)
        gParam->paramGetValue(h, &v);
    return v;
}

static bool isDiscreteParam(OfxParamHandle param) {
    OfxPropertySetHandle props = nullptr;
    char *type = nullptr;
    return gParam->paramGetPropertySet(param, &props) == kOfxStatOK && props &&
           gProp->propGetString(props, kOfxParamPropType, 0, &type) == kOfxStatOK && type &&
           (std::strcmp(type, kOfxParamTypeBoolean) == 0 ||
            std::strcmp(type, kOfxParamTypeInteger) == 0 ||
            std::strcmp(type, kOfxParamTypeChoice) == 0);
}

static void setIfExists(OfxParamSetHandle set, const char *name, double v) {
    OfxParamHandle h = getParam(set, name);
    if (!h) return;
    if (isDiscreteParam(h)) gParam->paramSetValue(h, static_cast<int>(v));
    else gParam->paramSetValue(h, v);
}

// A page may only name controls this depth actually defines. Lab-only names
// used to sit in Studio's page lists as dead entries, and a control missing
// from every page is simply invisible - the bug that hid print contrast and the
// printer lights until 3.2.2.
static std::vector<const char *> onlyDefined(OfxParamSetHandle set,
                                             const std::vector<const char *> &names) {
    std::vector<const char *> out;
    for (const char *n : names)
        if (getParam(set, n)) out.push_back(n);
    return out;
}

static void addPage(OfxParamSetHandle set, const char *name, const char *label,
                    const std::vector<const char *> &children) {
    OfxPropertySetHandle p = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypePage, name, &p) != kOfxStatOK || !p) return;
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    const std::vector<const char *> shown = onlyDefined(set, children);
    for (size_t i = 0; i < shown.size(); ++i)
        gProp->propSetString(p, kOfxParamPropPageChild, (int)i, shown[i]);
}

static thread_local FilmStage describeStage = FilmStage::Combined;

// Append-only OFX choice indices. The first three gauges retain their original
// values. Additional formats are creative enlargement presets, not measurements.
struct TextureGauge {
    const char *label;
    double size, grain, radius, halo, soft, acutance;
};
static constexpr TextureGauge gauges[] = {
    {"Set by hand", 0, 0, 0, 0, 0, 0},
    {"65mm", .45, .07, 5, .15, .15, .30},
    {"35mm", .8, .20, 9, .30, .30, .45},
    {"16mm", 1.7, .45, 16, .55, .55, .60},
    {"Super 8", 2.9, .65, 24, .70, .70, .68},
    {"Super 16", 1.45, .38, 14, .48, .48, .56},
    {"VistaVision", .60, .13, 7, .22, .22, .37},
    {"70mm projection", .42, .065, 4.8, .14, .14, .29},
    {"15-perf 65mm", .32, .045, 3.6, .10, .10, .24},
};

// Resolve needs descriptor properties during paramDefine. Instance handles
// may be unavailable until after describeInContext has returned.
static void setControlParent(OfxPropertySetHandle p, const char *name, const char *parent) {
    const bool factory = !strncmp(name, "factory", 7);
    if (factory || parent)
        gProp->propSetString(p, kOfxParamPropParent, 0, factory ? "factoryGroup" : parent);
    if (factory) {
        gProp->propSetInt(p, kOfxParamPropAnimates, 0, 0);
        if (!strcmp(name, "factoryModified"))
            gProp->propSetInt(p, kOfxParamPropEnabled, 0, 0);
    }
}

static void defineFactory(OfxParamSetHandle set, const char *legacy, int count,
                          const char *const *options);

static void defineChoice(OfxParamSetHandle set, const char *name, const char *label,
                         int count, const char *const *options, int initial = 0) {
    OfxPropertySetHandle p = nullptr;
    const char *parent = stageParent(describeStage, name);
    if (describeStage != FilmStage::Combined && !parent) return;
    const bool preset = !strcmp(name, P_PRESET) || !strcmp(name, "lensPreset") ||
                        !strcmp(name, "lookPreset") || !strcmp(name, "diffusionPreset");
    if (preset) defineFactory(set, name, count, options);
    if (gParam->paramDefine(set, kOfxParamTypeChoice, name, &p) != kOfxStatOK || !p) return;
    setControlParent(p, name, parent);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    // Keep the serialized menu indices while hiding legacy preset selectors.
    if (preset ||
        (describeStage == FilmStage::Negative && !strcmp(name, P_PRINT_STOCK)) ||
        (describeStage == FilmStage::Print && !strcmp(name, P_NEG_STOCK)))
        gProp->propSetInt(p, kOfxParamPropSecret, 0, 1);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, initial);
    const bool stock=!strcmp(name,P_NEG_STOCK) || !strcmp(name,P_PRINT_STOCK);
    for (int i=0;i<count;++i) {
        const char *divider=stock ? std::strstr(options[i]," · ") : nullptr;
        gProp->propSetString(p,kOfxParamPropChoiceOption,i,divider ? divider+std::strlen(" · ") : options[i]);
    }
}

static void defineGauge(OfxParamSetHandle set, const char *name, const char *label) {
    const char *labels[std::size(gauges)];
    for (size_t i=0; i<std::size(gauges); ++i) labels[i]=gauges[i].label;
    defineChoice(set,name,label,std::size(gauges),labels);
}

static void defineDouble(OfxParamSetHandle set, const char *name, const char *label,
                         double def, double lo, double hi, double inc,
                         const char *group = nullptr) {
    OfxPropertySetHandle p = nullptr;
    const char *parent = group ? group : stageParent(describeStage, name);
    if (describeStage != FilmStage::Combined && !parent) return;
    if (gParam->paramDefine(set, kOfxParamTypeDouble, name, &p) != kOfxStatOK || !p) return;
    setControlParent(p, name, parent);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetDouble(p, kOfxParamPropDefault, 0, def);
    gProp->propSetString(p, kOfxParamPropDoubleType, 0, kOfxParamDoubleTypePlain);
    gProp->propSetDouble(p, kOfxParamPropMin, 0, lo);
    gProp->propSetDouble(p, kOfxParamPropMax, 0, hi);
    // Focus the drag range on routine trims. Numeric entry and existing
    // animation retain the entire hard range and original units.
    const auto is = [name](const char *id) { return std::strcmp(name, id) == 0; };
    double displayLo = lo, displayHi = hi;
    if (is(P_EXPOSURE) || is(P_COMP) || is(P_PUSH) || is(P_PRINT_PUSH)) {
        displayLo = -2.0;
        displayHi = 2.0;
    } else if (is(P_PRPOWER) || is(P_PR_R) || is(P_PR_G) || is(P_PR_B)) {
        displayLo = -1.0;
        displayHi = 1.0;
    } else if (is(P_BLACK)) {
        displayLo = -0.1;
        displayHi = 0.1;
    }
    // Keep whole printer points discrete. Give continuous controls fine
    // keyboard steps and enough displayed decimals to see each adjustment.
    if (!is(P_PP_R) && !is(P_PP_G) && !is(P_PP_B)) {
        const double span = displayHi - displayLo;
        const double step = span <= 0.8 ? 0.001 : span <= 2.0 ? 0.005 :
                            span <= 8.0 ? 0.01 : span <= 60.0 ? 0.1 : 0.5;
        inc = std::min(inc, step);
    }
    const int digits = inc < 0.001 ? 4 : inc < 0.01 ? 3 : inc < 0.1 ? 2 : inc < 1.0 ? 1 : 0;
    gProp->propSetDouble(p, kOfxParamPropDisplayMin, 0, displayLo);
    gProp->propSetDouble(p, kOfxParamPropDisplayMax, 0, displayHi);
    gProp->propSetInt(p, kOfxParamPropEvaluateOnChange, 0, 1);
    gProp->propSetDouble(p, kOfxParamPropIncrement, 0, inc);
    gProp->propSetInt(p, kOfxParamPropDigits, 0, digits);
}

static void defineBool(OfxParamSetHandle set, const char *name, const char *label, int def, const char *group=nullptr) {
    OfxPropertySetHandle p = nullptr;
    const char *parent = group ? group : stageParent(describeStage, name);
    if (describeStage != FilmStage::Combined && !parent) return;
    if (gParam->paramDefine(set, kOfxParamTypeBoolean, name, &p) != kOfxStatOK || !p) return;
    setControlParent(p, name, parent);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, def);
}

static void defineInt(OfxParamSetHandle set, const char *name, const char *label,
                      int def, int lo, int hi) {
    OfxPropertySetHandle p = nullptr;
    const char *parent = stageParent(describeStage, name);
    if (describeStage != FilmStage::Combined && !parent) return;
    if (gParam->paramDefine(set, kOfxParamTypeInteger, name, &p) != kOfxStatOK || !p) return;
    if (parent) gProp->propSetString(p, kOfxParamPropParent, 0, parent);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetInt(p, kOfxParamPropDefault, 0, def);
    gProp->propSetInt(p, kOfxParamPropMin, 0, lo);
    gProp->propSetInt(p, kOfxParamPropMax, 0, hi);
}

static void defineString(OfxParamSetHandle set, const char *name, const char *label,
                         const char *def) {
    OfxPropertySetHandle p = nullptr;
    const char *parent = stageParent(describeStage, name);
    if (describeStage != FilmStage::Combined && !parent) return;
    if (gParam->paramDefine(set, kOfxParamTypeString, name, &p) != kOfxStatOK || !p) return;
    if (parent) gProp->propSetString(p, kOfxParamPropParent, 0, parent);
    gProp->propSetString(p, kOfxPropLabel, 0, label);
    gProp->propSetString(p, kOfxParamPropDefault, 0, def);
    gProp->propSetInt(p, kOfxParamPropEnabled, 0, 0);
    gProp->propSetInt(p, kOfxParamPropAnimates, 0, 0);
}

// OFX hands us the host's native depth. We declared Float, Short and Byte, so
// all three have to be read correctly: a float-only reader turns 8-bit footage
// into noise, which is almost every clip on a real timeline.
static int depthOf(OfxPropertySetHandle image) {
    char *d = nullptr;
    if (gProp->propGetString(image, kOfxImageEffectPropPixelDepth, 0, &d) != kOfxStatOK || !d)
        return 0;
    if (std::strcmp(d, kOfxBitDepthByte) == 0) return filmlab::kDepthByte;
    if (std::strcmp(d, kOfxBitDepthShort) == 0) return filmlab::kDepthShort;
    if (std::strcmp(d, kOfxBitDepthFloat) == 0) return filmlab::kDepthFloat;
    return 0;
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
    {P_PRESET, "Apply a stock and process starting point. Partial-strength presets need the source blend on a combined CHROMA node."},
    {P_OUTPUT, "Match the next node or timeline. Legacy keeps the original output. An explicit selection overrides the legacy linear switch."},
    {P_NEG_STOCK, "Choose a camera negative or a still film with its own finish."},
    {P_PRINT_STOCK, "Choose the print for a cinema negative. Still films have a fixed finish."},
    {P_AMOUNT, "Blend the developed look over the source. 1.0 is the film, 0.0 is untouched."},
    {P_SATURATION, "Interlayer coupling. 1.0 is the stock as measured; below 1 pulls the dyes apart."},
    {P_SEPARATION, "Reduce spectral overlap around neutral grey. Zero keeps the natural dye overlap. One compensates the full linear estimate."},
    {P_NATURAL, "Use signed camera decoding and a display shoulder. Select on both split nodes. Explicit linear, AP1, DWG and AP0 outputs skip the shoulder."},
    {P_DNS, "Model 81 wavelengths from 380 to 780 nm. Enable on both Negative and Print when using separate nodes. Use AP0 output for extended range."},
    {P_UHD, "Scale halation, light wrap, MTF and diffusion radii by frame width relative to UHD."},
    {P_CHART, "Replaces the source with a linear test signal. Switch off before export."},
    {P_HALO_GAIN, "Both stages. Minus one removes glow, zero keeps the stock setting, plus one doubles it."},
    {P_GRAIN_GAIN, "Both stages. Minus one removes grain, zero keeps the stock setting, plus one doubles it."},
    {P_REACH, "Both stages. Each stop doubles the radius without moving the threshold."},
    {P_COMP, "After development, one stop doubles projected light without changing negative density."},
    {P_PRINT_SAT, "Adjust projected colour around luminance. Zero gives a monochrome print."},
    {P_EXPOSURE, "Scene exposure in stops, the box-speed dial."},
    {P_PUSH, "Development time. +1 pushes a stop: steeper, denser, grainier."},
    {P_DEVFOG, "Base density from over-active developer or heat. Lifts the blacks."},
    {P_CONTRAST, "Scales negative gamma before printing. The engine recalibrates mid-grey."},
    {P_PRPOWER, "The whole print light. More power activates the print stock harder, so the image prints denser and darker; less gives a thinner, more faded print. The per-channel lights trim it."},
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
    {P_FREEZE_GRAIN, "Hold negative, print and Film Elements grain at the original seed for stills."},
    {P_GR_ON, "Density-dependent grain."},
    {P_GR_AMT, "Grain strength at mid density."},
    {P_GR_SIZE, "Grain clump size."},
    {P_GR_DENS, "How much grain follows density. 0 is even, 1 peaks in the mid-tones like film."},
    {P_SEED, "Changes the grain field without changing its statistics."},
    {P_LINEAR, "Match the source encoding and gamut. The first four choices use Rec.709 primaries. The named camera spaces convert to the CHROMA working primaries."},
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
    {P_LAMP_CEIL, "How far one printer valve can open before the light rolls back toward white. One white lamp split three ways: a valve pinned at the ceiling spills into the other two, so a hard trim goes pale instead of clipping to a colour. 50 is full open, 25 pins the valve at neutral."},
    {P_CEIL_SOFT, "How gently the light rolls into the lamp ceiling. 0 is a hard clip; higher rolls earlier and softer."},
    {P_CAL_R, "Calibration offset for red. Sits outside your grading lights, so balancing a stock costs nothing."},
    {P_CAL_G, "Calibration offset for green."},
    {P_CAL_B, "Calibration offset for blue."},
    {P_SCREEN, "Print base density. Raises the black point: higher is milkier, lower is deeper."},
    {P_IN_RANGE, "Set both ranges above zero to remap scene exposure. Either zero bypasses the mapping."},
    {P_TG_RANGE, "The stock's usable window in stops. Compress a 16-stop capture into 6."},
    {P_PIVOT, "The point the rescale hinges on. 0.18 is mid-grey."},
    {P_MTF_A, "Film's adjacency overshoot: edges gain bite without a digital halo."},
    {P_MTF_S, "Resolving-power roll-off. This is what makes a smaller gauge look softer."},
    {P_MTF_R, "Radius of the MTF kernel in pixels."},
    {P_MTF_PRESSURE, "Master strength for the whole MTF module, both stages. 1 is as drawn, 0 is off, above 1 is strong; it scales acutance and roll-off without moving the per-channel shape."},
    {P_PIVOT, "The point the rescale hinges on. 0.18 is mid-grey."},
    {P_NEG_TOE, "Stock Lab: how softly the negative's toe rolls off, against the datasheet fit. 1 is the stock as measured; higher is a longer, softer toe."},
    {P_NEG_SHOULDER, "Stock Lab: how softly the negative's shoulder rolls. 1 is as measured; higher holds highlights longer before the ceiling."},
    {P_NEG_BASE, "Stock Lab: where the negative's base density sits, in density. Raises or lowers the floor the whole image is printed from."},
    {P_PRT_TOE, "Stock Lab: the print's toe softness against the datasheet fit."},
    {P_PRT_SHOULDER, "Stock Lab: the print's shoulder softness. A print usually shoulders harder than a negative; this is where you change that."},
    {P_PRT_BASE, "Stock Lab: the print's base density, the floor of the printed image."},
    {P_DIFF_AMT, "Optical diffusion: a wide, neutral blur mixed back over the frame, the way a mist filter or a soft lens does. It lifts the blacks and softens local contrast without touching colour. Different from halation, which is light scattered in the film base."},
    {P_DIFF_RAD, "Diffusion spread in pixels. Wide by nature: 20 to 120 is the useful range; a tight radius is just softening."},
    {P_DIG_CONTRAST, "The digital path's contrast about a pivot, in stops. Inert at 1.0 and unused by the film modes, which get their contrast from the negative curve."},
    {P_DIG_PIVOT, "The value the digital contrast hinges on. 0.18 is mid-grey."},
    {P_SAT_AWARE, "How much the rescale preserves colour relationships. 0 stretches each layer by its own factor, which flattens saturated colour as the range compresses; 1 rescales luminance and lets every channel keep its ratio to it."},
    {P_SPLIT_PROCESS, "Choose the same process on Negative and Print. Process III passes two records and Process IV passes three."},
    {P_MODE, "Technicolor 3-strip and 2-strip model dye-transfer separation without the stock curves. Neg to Print runs the whole chain. Scanned Negative stops at the developed negative. Print Only treats the input as a scanned negative."},
    {P_TESTPAT, "Replaces the frame with -1 / 18% / +1 stop bands so you can neutralise the stock on a waveform."},
    {P_ANTIHAL, "Anti-halation backing. 1 suppresses the bleed completely, 0 is no backing at all."},
    {P_GRAINCOL, "0 is shared monochrome grain, 1 is independent per channel. Real stock sits near 0.35."},
    {P_SKIN_BALANCE, "Natural v1 display output. Ease pink and orange casts in warm colours while retaining luminance. Also affects similar colours outside faces."},
    {P_SHADOW_DETAIL, "Natural v1 display output. Open dark tones below middle grey without raising black."},
    {P_NAT_SHOULDER, "Natural v1 only. Lower bright tones above middle grey on display outputs. Zero preserves the original rendering."},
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
    {P_TEX_SYNC, "Keep the negative's and the print's textures moving together. On: one texture set, in the negative, which is how film is usually judged. Off: the print carries its own grain and halation too, so the texture doubles as it does on a real print."},
    {P_PRH_ON, "The print's own bleeds, on the light that reaches the paper."},
    {P_PRH_AMT, "Print halation strength. Real print stock bleeds far less than a camera negative."},
    {P_PRH_RAD, "Print bleed spread in pixels."},
    {P_PRH_THR, "Print transmittance where the print's bleed starts."},
    {P_PRH_WR, "Print bleed weight, red."},
    {P_PRH_WG, "Print bleed weight, green."},
    {P_PRH_WB, "Print bleed weight, blue."},
    {P_PRT_BLEACH, "Bleach bypass on the print: retained silver replaces dye, so the print greys and firms. The negative has its own, on the Film Development page."},
    {P_TEX_FORMAT, "Apply grain, halation and MTF starting values for the selected format. Set by hand keeps current values. For independent print texture disable sync."},
    {P_PRG_ON, "Grain in the print, laid on after the print curve."},
    {P_PRG_AMT, "Print grain strength at mid density."},
    {P_PRG_SIZE, "Print grain clump size."},
    {P_PRG_DENS, "How much the print's grain follows print density."},
    {P_PRG_COL, "0 is shared monochrome print grain, 1 is independent per channel."},
    {P_PRG_SEED, "The print's own seed, so its grain is not the negative's pattern repeated."},
    {P_PRG_GAUGE, "Print gauge sets its grain size and strength together, the way the negative's does. 65mm is fine and quiet, 16mm is coarse."},
    {P_WRAP_ON, "A second, wider glow that reads as light wrapping an edge rather than bleeding through the base."},
    {P_WRAP_AMT, "How much of the wrap is added back. It is deliberately separate from halation: different cause, different radius."},
    {P_WRAP_RAD, "Wrap spread in pixels. Much wider than halation, because it travels further."},
    {P_WRAP_R, "The wrap's tint, red channel. A warm wrap is what a lens and gate usually give."},
    {P_WRAP_G, "Wrap tint, green."},
    {P_WRAP_B, "Wrap tint, blue."},
    {P_HAL_GAUGE, "Halation gauge scales radius and strength together, the same way the grain gauge does."},
    {P_PMTF_A, "The print's adjacency overshoot. A print is a second emulsion, so it sharpens once more."},
    {P_PMTF_S, "The print's resolving-power roll-off: a contact print loses the finest detail twice."},
    {P_PMTF_R, "Radius of the print MTF kernel in pixels."},
    // Advanced dye transfer (Process III/IV)
    {P_RECORD_SEPARATION, "Blend the capture matrix toward pure diagonal. 0 keeps the original crosstalk; 1 isolates each record completely. Process III/IV only."},
    {P_RECORD_CONTRAST_R, "Contrast/gamma of the red/cyan record. 1.0 is neutral; above 1 increases separation. Process III/IV only."},
    {P_RECORD_CONTRAST_G, "Contrast/gamma of the green/magenta record. 1.0 is neutral; above 1 increases separation. Process III/IV only."},
    {P_RECORD_CONTRAST_B, "Contrast/gamma of the blue/yellow record. 1.0 is neutral; above 1 increases separation. Process III/IV only."},
    {P_DYE_PURITY, "Reduce crossover in the print absorption matrix. 0 keeps the original dye overlap; 1 makes each dye absorb only its target band. Process III/IV only."},
    {P_DENSITY_SATURATION, "Modulate dye density by local luminance. Compresses saturation in shadows and highlights where film naturally desaturates. Process III/IV only."},
    {P_SHADOW_SEPARATION, "Expand colour separation in the toe (shadows). Recovers subtle hue differences in dark tones. Process III/IV only."},
    {P_HIGHLIGHT_COMPRESSION, "Compress colour separation in the shoulder (highlights). Prevents hue shifts in bright saturated areas. Process III/IV only."},
    {P_NEUTRAL_LOCK, "Force the neutral axis through development. 1 locks grey balance completely; 0 lets records diverge naturally. Process III/IV only."},
    {P_PRINT_DENSITY_TRIM_R, "Per-channel print density trim in stops. Adds to the global transfer density. Process III/IV only."},
    {P_PRINT_DENSITY_TRIM_G, "Per-channel print density trim in stops, green. Process III/IV only."},
    {P_PRINT_DENSITY_TRIM_B, "Per-channel print density trim in stops, blue. Process III/IV only."},
    {P_GAMUT_CONTAIN, "Soft-clip out-of-gamut dye densities toward neutral. Prevents impossible colours in the print. Process III/IV only."},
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

// Negative Space owns its wording for the shared exposure/contrast/saturation
// IDs, so its table is applied only by this effect.
static const Hint kFnwsHints[] = {
    {P_FNWS_INPUT, "Colour space of the input clip. Converted to scene-linear DaVinci Wide Gamut before FNWS encoding."},
    {P_EXPOSURE, "Scene exposure in stops, applied as a linear gain before FNWS encoding. One stop doubles scene-linear light."},
    {P_FNWS_BALANCE_R, "Scene-linear gain before encoding, red channel in DaVinci Wide Gamut. 1.0 is neutral."},
    {P_FNWS_BALANCE_G, "Scene-linear gain before encoding, green channel in DaVinci Wide Gamut. 1.0 is neutral."},
    {P_FNWS_BALANCE_B, "Scene-linear gain before encoding, blue channel in DaVinci Wide Gamut. 1.0 is neutral."},
    {P_CONTRAST, "Contrast slope around FNWS 0 (middle grey). 1.0 is neutral; above 1 steepens contrast."},
    {P_FNWS_DENSITY, "Smooth odd density shaping around FNWS 0. 0 is neutral; positive steepens near grey and negative softens. Must be greater than -1."},
    {P_SATURATION, "Scales chroma around luminance in FNWS. 1.0 is neutral and 0 is monochrome; neutrals are preserved."},
    {P_FNWS_HUE, "Rotates hue in the FNWS opponent plane around luminance. 0 is neutral; neutrals are preserved."},
    {P_FNWS_PRINTER_R, "Additive stops for the red channel in FNWS after encoding. 0 is neutral."},
    {P_FNWS_PRINTER_G, "Additive stops for the green channel in FNWS after encoding. 0 is neutral."},
    {P_FNWS_PRINTER_B, "Additive stops for the blue channel in FNWS after encoding. 0 is neutral."},
    {P_FNWS_PRINTER_POWER, "Global stop subtracted in FNWS after encoding. Positive power removes a stop from every channel and darkens."},
    {P_FNWS_OUTPUT, "Output colour space. FNWS is decoded to scene-linear DaVinci Wide Gamut, then converted here."},
    {P_FNWS_CHAIN_POSITION, "Chain position this node occupies. Auto resolves from upstream/downstream context; manual overrides suppress duplicate input/output transforms."},
    {P_FNWS_AUTO_CONTEXT, "Auto defaults to scene input. Choose chain position explicitly. Resolve does not expose adjacent nodes."},
    {P_FNWS_CONTEXT_STATUS, "Resolved chain position and diagnostic state. Read-only."},
};

static void applyFnwsHints(OfxParamSetHandle set) {
    for (const Hint &h : kFnwsHints) {
        OfxParamHandle p = nullptr;
        if (gParam->paramGetHandle(set, h.name, &p, nullptr) != kOfxStatOK || !p) continue;
        OfxPropertySetHandle props = nullptr;
        if (gParam->paramGetPropertySet(p, &props) == kOfxStatOK && props)
            gProp->propSetString(props, kOfxParamPropHint, 0, h.text);
    }
}

// ---------------------------------------------------------------- describe

// The label carries the version, so the panel itself says which build the host
// loaded. Without it, "I reinstalled and nothing changed" is unfalsifiable.
static const char *kVersion = "1.2.5";

static const char *depthLabel(FilmStage stage) {
    static const std::string negative = std::string("CHROMA Negative ") + kVersion;
    static const std::string print = std::string("CHROMA Print ") + kVersion;
    static const std::string negativeSpace = std::string("CHROMA Negative Space ") + kVersion;
    if (stage == FilmStage::Negative) return negative.c_str();
    if (stage == FilmStage::Print) return print.c_str();
    if (stage == FilmStage::NegativeSpace) return negativeSpace.c_str();
    static const std::string light = std::string("CHROMA Light ") + kVersion;
    static const std::string studio = std::string("CHROMA Studio ") + kVersion;
    static const std::string lab = std::string("CHROMA Lab ") + kVersion;
    return (gDepth == 0 ? light : (gDepth == 2 ? lab : studio)).c_str();
}

static OfxStatus describe(OfxImageEffectHandle instance, FilmStage stage) {
    OfxPropertySetHandle props = nullptr;
    gEffect->getPropertySet(instance, &props);
    gProp->propSetString(props, kOfxPropLabel, 0, depthLabel(stage));
    gProp->propSetString(props, kOfxImageEffectPluginPropGrouping, 0, "CHROMA");
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 0, kOfxImageEffectContextFilter);
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 1, kOfxImageEffectContextGeneral);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 0, kOfxBitDepthFloat);
    if (stage == FilmStage::Combined) {
        gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 1, kOfxBitDepthShort);
        gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 2, kOfxBitDepthByte);
    }
    gProp->propSetInt(props, kOfxImageEffectPropSupportsTiles, 0, 0);
    gProp->propSetInt(props, kOfxImageEffectPropTemporalClipAccess, 0, 0);
    gProp->propSetInt(props, kOfxImageEffectPluginPropHostFrameThreading, 0, 0);
    gProp->propSetString(props, kOfxImageEffectPropPreMultiplication, 0,
                         kOfxImageUnPreMultiplied);
    return kOfxStatOK;
}

struct StagePage {
        const char *name;
        const char *label;
        std::vector<const char *> controls;
};

// Use the descriptor itself to decide which Light controls the host can supply.
static const std::vector<StagePage> &lightPages() {
    static const std::vector<StagePage> pages = {
        {"pageResponse", "Digital Negative Space and Texture",
                {P_RESET_TRIMS, P_NATURAL, P_PRESERVE_NEGATIVES, P_DNS, P_HALO_GAIN, P_REACH, P_GRAIN_GAIN, P_UHD, P_CHART, P_SEPARATION, P_PRINT_PUSH}},
        {"pageFilm", "Film",
                {P_REFERENCE, P_PRESET, P_NEG_STOCK, P_PRINT_STOCK, P_AMOUNT}},
        {"pageDevelopment", "Development",
                {P_EXPOSURE, P_COMP, P_CONTRAST, P_PRINT_SAT, P_PUSH, P_BLEACH, P_SATURATION, P_MIDEXP, P_CHREXP, P_NAT_SHOULDER, "lightResponseV2"}},
        {"pageLights", "Printer Points",
                {P_GANG, P_PP_R, P_PP_G, P_PP_B, P_PRPOWER}},
        {"pageHalation", "Halation",
                {P_HAL_ON, P_HAL_GAUGE, P_HAL_AMT, P_HAL_RAD,
                 P_WRAP_ON, P_WRAP_AMT, P_WRAP_RAD, P_WRAP_R, P_WRAP_G, P_WRAP_B}},
        {"pageGrain", "Grain", {P_GR_ON, P_FREEZE_GRAIN, P_GAUGE, P_GR_AMT, P_GR_SIZE}},
        {"pageDiffusion", "Diffusion", {P_DIFF_AMT, P_DIFF_RAD}},
        {"pageOutput", "Input / Output", {P_LINEAR, P_OUTPUT}},
    };
    return pages;
}

static bool lightControl(const char *id) {
    for (const auto &page : lightPages())
        for (auto control : page.controls)
            if (control == id || !strcmp(control, id)) return true;
    return false;
}

static const std::vector<StagePage> &stagePages(FilmStage stage) {
    static const std::vector<StagePage> combined = {
        {"filmQuick", "Quick Grade", {P_REFERENCE,P_EXPOSURE,P_COMP,P_CONTRAST,P_PRINT_SAT,P_AMOUNT}},
        {"filmCamera", "Film and Print", {P_LINEAR,P_NEG_STOCK,P_TEX_FORMAT,P_MODE,P_PRINT_STOCK,P_PRESET,
            recordIds[0],recordIds[1],recordIds[2],P_TRANSFER_DENSITY,P_TRANSFER_CHROMA,
            P_RECORD_SEPARATION,P_RECORD_CONTRAST_R,P_RECORD_CONTRAST_G,P_RECORD_CONTRAST_B,
            P_DYE_PURITY,P_DENSITY_SATURATION,P_SHADOW_SEPARATION,P_HIGHLIGHT_COMPRESSION,
            P_NEUTRAL_LOCK,P_PRINT_DENSITY_TRIM_R,P_PRINT_DENSITY_TRIM_G,P_PRINT_DENSITY_TRIM_B,
            P_GAMUT_CONTAIN,
            P_DYE_STRENGTH,P_CROSS_BLEED,P_RECORD_BALANCE,P_RECORD_CONTRAST_BG}},
        {"filmPrint", "Output", {P_OUTPUT,P_CHREXP,P_NAT_SHOULDER}},
        {"filmDevelop", "Development", {P_PUSH,P_DEVCOMP,P_SATURATION,P_BLEACH,P_DEVFOG,P_SILVERTONE,
            P_BBR,P_BBG,P_BBB,P_MIDEXP,P_NEG_INTERACTION_R,P_NEG_INTERACTION_G,P_NEG_INTERACTION_B,
            P_PRINT_INTERACTION_R,P_PRINT_INTERACTION_G,P_PRINT_INTERACTION_B,P_PRT_BLEACH,P_PDTRIM,
            P_NEG_RESPONSE_R,P_NEG_RESPONSE_G,P_NEG_RESPONSE_B,
            P_PRT_RESPONSE_R,P_PRT_RESPONSE_G,P_PRT_RESPONSE_B,
            P_COLOUR_COMPRESSION,P_EXP_DEP_SAT,
            P_HL_CROSSOVER_R,P_HL_CROSSOVER_G,P_HL_CROSSOVER_B,
            P_SH_CROSSOVER_R,P_SH_CROSSOVER_G,P_SH_CROSSOVER_B,
            P_HL_RESPONSE,P_SH_RESPONSE,
            P_TONAL_PIVOT,P_TONAL_CONTRAST}},
        {"filmLights", "Printer Lights", {P_GANG,P_PP_R,P_PP_G,P_PP_B,P_PRPOWER,P_PR_R,P_PR_G,P_PR_B}},
        {"filmResponse", "Scene Preparation and Texture", {P_RESET_TRIMS,P_NATURAL,P_PRESERVE_NEGATIVES,P_DNS,
            P_HALO_GAIN,P_REACH,P_GRAIN_GAIN,P_UHD,P_CHART,P_SEPARATION,P_PRINT_PUSH}},
        {"filmHalation", "Halation and Light Wrap", {P_HAL_ON, P_HAL_GAUGE, P_HAL_AMT,
            P_HAL_RAD, P_HAL_THR,
            P_NEG_SPREAD_R, P_NEG_SPREAD_G, P_NEG_SPREAD_B, P_HAL_WR, P_HAL_WG, P_HAL_WB, P_ANTIHAL, P_WRAP_ON,
            P_WRAP_AMT, P_WRAP_RAD, P_WRAP_R, P_WRAP_G, P_WRAP_B}},
        {"filmGrain", "Grain", {P_GR_ON, P_FREEZE_GRAIN, P_GAUGE, P_GR_AMT, P_GR_SIZE,
            P_NEG_MIX_R, P_NEG_MIX_G, P_NEG_MIX_B, P_GR_DENS, P_GRAINCOL, P_SEED}},
        {"filmDiffusion", "Diffusion", {P_DIFF_AMT, P_DIFF_RAD}},
        {"filmDetail", "Texture and Sharpness", {P_MTF_A, P_MTF_S, P_MTF_R, P_MTF_PRESSURE}},
        {"filmPrintTexture", "Print Texture", {P_TEX_SYNC, P_PRH_ON, P_PRH_AMT, P_PRH_RAD,
            P_PRH_THR,
            P_PRINT_SPREAD_R, P_PRINT_SPREAD_G, P_PRINT_SPREAD_B, P_PRH_WR, P_PRH_WG, P_PRH_WB, P_PRG_ON, P_PRG_GAUGE, P_PRG_AMT,
            P_PRG_SIZE,
            P_PRINT_MIX_R, P_PRINT_MIX_G, P_PRINT_MIX_B, P_PRG_DENS, P_PRG_COL, P_PRG_SEED, P_PMTF_A, P_PMTF_S, P_PMTF_R}},
        {"filmProjection", "Projection", {P_CAL_R, P_CAL_G, P_CAL_B, P_LAMP_CEIL, P_CEIL_SOFT,
            P_SCREEN, P_HIGHSOFT, P_SKIN_BALANCE, P_SHADOW_DETAIL, P_PROJ_POWER, P_PROJ_R, P_PROJ_G, P_PROJ_B, P_BLACK, P_BLUYEL}},
        {"filmEmulsion", "Stock Lab", {P_NEG_TOE, P_NEG_SHOULDER, P_NEG_BASE, P_PRT_TOE,
            P_PRT_SHOULDER, P_PRT_BASE, P_LS_R, P_LS_G, P_LS_B, P_LG_R, P_LG_G, P_LG_B,
            P_LD_R, P_LD_G, P_LD_B}},
        {"filmAdvanced", "Advanced", {P_FILTER, P_TESTPAT, P_IN_RANGE, P_TG_RANGE,
            P_PIVOT, P_SAT_AWARE, P_DIG_CONTRAST, P_DIG_PIVOT,
            // Negative Space control names, recorded here only so preset
            // exports of plugin 8 can enumerate them; this effect never
            // defines them in the flagship nodes.
            P_FNWS_INPUT, P_FNWS_OUTPUT, P_FNWS_BALANCE_R, P_FNWS_BALANCE_G, P_FNWS_BALANCE_B,
            P_FNWS_DENSITY, P_FNWS_HUE, P_FNWS_PRINTER_R, P_FNWS_PRINTER_G, P_FNWS_PRINTER_B,
            P_FNWS_PRINTER_POWER, P_FNWS_CHAIN_POSITION, P_FNWS_AUTO_CONTEXT}},
    };
    if (stage == FilmStage::Combined) return combined;
    if (stage == FilmStage::NegativeSpace) {
        static const std::vector<StagePage> negativeSpacePages = {
            {"fnwsInputPage", "Input and Linear",
             {P_FNWS_INPUT, P_EXPOSURE, P_FNWS_BALANCE_R, P_FNWS_BALANCE_G, P_FNWS_BALANCE_B,
              P_FNWS_CHAIN_POSITION, P_FNWS_AUTO_CONTEXT, P_FNWS_CONTEXT_STATUS}},
            {"fnwsGradePage", "Negative Space Grade",
             {P_CONTRAST, P_FNWS_DENSITY, P_SATURATION, P_FNWS_HUE,
              P_FNWS_PRINTER_R, P_FNWS_PRINTER_G, P_FNWS_PRINTER_B, P_FNWS_PRINTER_POWER}},
            {"fnwsOutputPage", "Output", {P_FNWS_OUTPUT}},
        };
        return negativeSpacePages;
    }
    static const std::vector<StagePage> negativePages = {
        {"filmResponse", "Digital Negative Space and Texture", {P_RESET_TRIMS, P_NATURAL, P_DNS, P_HALO_GAIN, P_REACH, P_GRAIN_GAIN, P_UHD, P_CHART}},
        {"negativeInput", "Input", {P_SPLIT_PROCESS,recordIds[0],recordIds[1],recordIds[2],P_PRESET, P_NEG_STOCK, P_PRINT_STOCK, P_TEX_FORMAT, P_LINEAR, P_FILTER, P_TESTPAT,
                                    P_EXPOSURE, P_IN_RANGE, P_TG_RANGE, P_PIVOT, P_SAT_AWARE}},
        {"negativeDevelopment", "Negative Development",
         {P_CONTRAST, P_PUSH, P_DEVFOG, P_SATURATION, P_DEVCOMP,
            P_NEG_INTERACTION_R, P_NEG_INTERACTION_G, P_NEG_INTERACTION_B, P_MIDEXP, P_BLEACH, P_SILVERTONE,
          P_BBR, P_BBG, P_BBB, P_LS_R, P_LS_G, P_LS_B, P_LG_R, P_LG_G, P_LG_B,
          P_LD_R, P_LD_G, P_LD_B, P_NEG_TOE, P_NEG_SHOULDER, P_NEG_BASE}},
        {"negativeTextures", "Negative Textures",
         {P_HAL_ON, P_HAL_GAUGE, P_HAL_AMT, P_HAL_RAD, P_HAL_THR,
            P_NEG_SPREAD_R, P_NEG_SPREAD_G, P_NEG_SPREAD_B, P_ANTIHAL,
          P_HAL_WR, P_HAL_WG, P_HAL_WB, P_WRAP_ON, P_WRAP_AMT, P_WRAP_RAD, P_WRAP_R, P_WRAP_G,
          P_WRAP_B, P_GR_ON, P_FREEZE_GRAIN, P_GAUGE, P_GR_AMT, P_GR_SIZE,
            P_NEG_MIX_R, P_NEG_MIX_G, P_NEG_MIX_B, P_GR_DENS, P_GRAINCOL, P_SEED,
          P_MTF_A, P_MTF_S, P_MTF_R, P_MTF_PRESSURE}},
    };
    static const std::vector<StagePage> printPages = {
        {"filmResponse", "Digital Negative Space and Texture", {P_RESET_TRIMS, P_NATURAL, P_DNS, P_HALO_GAIN, P_REACH, P_GRAIN_GAIN, P_UHD, P_SEPARATION, P_PRINT_PUSH, P_MTF_PRESSURE}},
        {"printStockGroup", "Print and Printer Lights",
         {P_SPLIT_PROCESS,P_TRANSFER_DENSITY,P_TRANSFER_CHROMA,P_PRESET, P_NEG_STOCK, P_PRINT_STOCK, P_PRPOWER, P_PP_R, P_PP_G, P_PP_B, P_GANG, P_PR_R, P_PR_G, P_PR_B,
          P_CAL_R, P_CAL_G, P_CAL_B, P_LAMP_CEIL, P_CEIL_SOFT, P_PDTRIM, P_PRT_TOE,
          P_PRT_SHOULDER, P_PRT_BASE, P_PRT_BLEACH,
            P_PRINT_INTERACTION_R, P_PRINT_INTERACTION_G, P_PRINT_INTERACTION_B, P_SCREEN}},
        {"printTextures", "Print Textures",
         {P_TEX_SYNC, P_TEX_FORMAT, P_PRH_ON, P_PRH_AMT, P_PRH_RAD, P_PRH_THR,
            P_PRINT_SPREAD_R, P_PRINT_SPREAD_G, P_PRINT_SPREAD_B, P_ANTIHAL, P_PRH_WR, P_PRH_WG,
          P_PRH_WB, P_PRG_ON, P_FREEZE_GRAIN, P_PRG_GAUGE, P_PRG_AMT, P_PRG_SIZE,
            P_PRINT_MIX_R, P_PRINT_MIX_G, P_PRINT_MIX_B, P_PRG_DENS, P_PRG_COL,
          P_PRG_SEED, P_PMTF_A, P_PMTF_S, P_PMTF_R}},
        {"printOutput", "Projection and Output",
         {P_OUTPUT, P_PRINT_LINEAR, P_COMP, P_PRINT_SAT, P_PROJ_POWER, P_PROJ_R, P_PROJ_G, P_PROJ_B, P_CHREXP, P_BLACK,
          P_BLUYEL, P_HIGHSOFT, P_NAT_SHOULDER, P_SKIN_BALANCE, P_SHADOW_DETAIL, P_DIFF_AMT, P_DIFF_RAD}},
        {"printNegativeCalibration", "Negative Calibration",
         {P_CONTRAST, P_PUSH, P_DEVFOG, P_DEVCOMP, P_LS_R, P_LS_G, P_LS_B, P_LG_R, P_LG_G,
          P_LG_B, P_LD_R, P_LD_G, P_LD_B, P_NEG_TOE, P_NEG_SHOULDER, P_NEG_BASE}},
    };
    return stage == FilmStage::Negative ? negativePages : printPages;
}

static const char *stageParent(FilmStage stage, const char *name) {
    if (stage == FilmStage::Combined && gDepth > 0 && !strcmp(name, P_PRESET))
        return "factoryGroup";
    for (const StagePage &page : stagePages(stage))
        if (std::find(page.controls.begin(), page.controls.end(), name) != page.controls.end())
            return page.name;
    return nullptr;
}

static void describeStagePages(OfxParamSetHandle set, FilmStage stage) {
    if (stage == FilmStage::Print)
        defineBool(set, P_PRINT_LINEAR, "Legacy linear output", 0);

}

static constexpr const char *P_OPEN_STOCK = "open_film_stock_editor";
static constexpr const char *P_OPEN_TEXTURES = "open_textures_editor";

#include "filmlab_preset_path.h"
#include "filmlab_cube.h"
extern const char *P_MASTER_CURVES = "masterCurves";

static bool readMasterCurves(const char *text, filmlab::Params &p) {
    p.responseMask = 0;
    if (!text || std::strlen(text) > 32768) return false;
    std::string payload(text, std::strcspn(text,"|"));
    if (payload.size()>4096) return false;
    text=payload.c_str();
    const bool extended = !std::strncmp(text, "FL2 ", 4);
    if (!extended && std::strncmp(text, "FL1 ", 4)) return false;
    std::istringstream stream(text + 4);
    stream.imbue(std::locale::classic());
    for (float &v : p.knots)
        if (!(stream >> v) || !std::isfinite(v) || std::abs(v) > 1.f) return false;
    int mask = 0;
    if (extended) for (int i=0; i<36; ++i) {
        float &v=p.response[i];
        if (!(stream >> v) || !std::isfinite(v) || std::abs(v)>16.f) return false;
        if (v!=0) mask |= 1 << (i/9);
    }
    stream >> std::ws;
    if (!stream.eof()) return false;
    p.responseMask = mask;
    return true;
}

// Host restores and animation may deliver the two choices independently.
// Only explicit stock actions may change the authored rendering mode.
static void syncStockMode(OfxParamSetHandle set, int n) {
    if (!getParam(set,P_MODE)) return;
    const int current=intOf(set,P_MODE,0);
    const int mode=n==kProcessThreeStripIdx ? 4 : n==kProcessTwoStripIdx ? 5 :
                   (current>=4) ? 0 : current;
    if (mode!=current) setIfExists(set,P_MODE,mode);
}

#include "filmlab_personal.h"

static void editorButton(OfxParamSetHandle set, const char *id, const char *label,
                         const char *parent) {
    OfxPropertySetHandle props = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypePushButton, id, &props) != kOfxStatOK || !props) return;
    gProp->propSetString(props, kOfxPropLabel, 0, label);
    gProp->propSetString(props, kOfxParamPropParent, 0, parent);
    gProp->propSetString(props, kOfxParamPropHint, 0,
        "Open the installed CHROMA companion. Edits are saved as looks outside this node.");
    gProp->propSetInt(props, kOfxParamPropEvaluateOnChange, 0, 0);
}

static void mirrorTextures(OfxParamSetHandle set, const char *changed = nullptr);
#include "element_controls.h"
#include "factory.h"
#include "stock_search.h"

static void updateContextStatus(OfxParamSetHandle set) {
    int position=intOf(set,P_FNWS_CHAIN_POSITION,0);
    // Resolve and publish the context status string (read-only diagnostic).
    const char *positions[] = {"Auto (scene input)", "Scene input", "After input decode",
                               "FNWS working", "Between negative and print", "After print",
                               "Display referred"};
    const char *status = positions[position < 0 || position > 6 ? 0 : position];
    if (position >= 4 && position <= 6)
        status = "REJECT — pixels already density or display-referred, FNWS suppressed";
    if (OfxParamHandle h = nullptr;
        gParam->paramGetHandle(set, P_FNWS_CONTEXT_STATUS, &h, nullptr) == kOfxStatOK && h)
        gParam->paramSetValue(h, status);

}

static OfxStatus describeInContext(OfxImageEffectHandle instance, FilmStage stage) {
    struct DescribeScope {
        FilmStage previous;
        ~DescribeScope() { describeStage = previous; }
    } scope{describeStage};
    describeStage = stage;
    OfxPropertySetHandle c = nullptr;
    gEffect->clipDefine(instance, kOfxImageEffectSimpleSourceClipName, &c);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);
    gEffect->clipDefine(instance, kOfxImageEffectOutputClipName, &c);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
    gProp->propSetString(c, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    if (stage == FilmStage::NegativeSpace) {
        int groupIndex = 0;
        for (const StagePage &page : stagePages(stage)) {
            OfxPropertySetHandle props = nullptr;
            if (gParam->paramDefine(set, kOfxParamTypeGroup, page.name, &props) == kOfxStatOK && props) {
                gProp->propSetString(props, kOfxPropLabel, 0, page.label);
                gProp->propSetInt(props, kOfxParamPropGroupOpen, 0, groupIndex == 0 ? 1 : 0);
            }
            ++groupIndex;
        }
        defineChoice(set, P_FNWS_INPUT, "Input colour space", 4,
                     (const char *[]){"sRGB (Rec.709)", "Scene-linear Rec.709",
                                      "DaVinci Intermediate / Wide Gamut", "ACEScct / AP1"});
        defineDouble(set, P_EXPOSURE, "Exposure (stops)", 0.0, -10.0, 10.0, 0.01);
        defineDouble(set, P_FNWS_BALANCE_R, "Balance R", 1.0, 0.0, 4.0, 0.01);
        defineDouble(set, P_FNWS_BALANCE_G, "Balance G", 1.0, 0.0, 4.0, 0.01);
        defineDouble(set, P_FNWS_BALANCE_B, "Balance B", 1.0, 0.0, 4.0, 0.01);
        defineDouble(set, P_CONTRAST, "Contrast", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_FNWS_DENSITY, "Density", 0.0, -0.9, 2.0, 0.01);
        defineDouble(set, P_SATURATION, "Saturation", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_FNWS_HUE, "Hue rotation (degrees)", 0.0, -180.0, 180.0, 0.1);
        defineDouble(set, P_FNWS_PRINTER_R, "Printer light R (stops)", 0.0, -4.0, 4.0, 0.01);
        defineDouble(set, P_FNWS_PRINTER_G, "Printer light G (stops)", 0.0, -4.0, 4.0, 0.01);
        defineDouble(set, P_FNWS_PRINTER_B, "Printer light B (stops)", 0.0, -4.0, 4.0, 0.01);
        defineDouble(set, P_FNWS_PRINTER_POWER, "Printer power (stops)", 0.0, -4.0, 4.0, 0.01);
        defineChoice(set, P_FNWS_OUTPUT, "Output colour space", 3,
                     (const char *[]){"sRGB", "Linear Rec.709", "Rec.709 Gamma 2.4"});
        defineChoice(set, P_FNWS_CHAIN_POSITION, "Chain position", 7,
                     (const char *[]){"Auto", "Scene input", "After input decode", "FNWS working",
                                     "Between negative and print", "After print", "Display referred"});
        defineBool(set, P_FNWS_AUTO_CONTEXT, "Auto context", 1);
        defineString(set, P_FNWS_CONTEXT_STATUS, "Context status", "resolving...");
        applyFnwsHints(set);
        return kOfxStatOK;
    }
    int groupIndex = 0;
    for (const StagePage &page : stagePages(stage)) {
        const int index = groupIndex++;
        if (index==2) {
            OfxPropertySetHandle browser=nullptr;
            if (gParam->paramDefine(set,kOfxParamTypeGroup,"filmBrowser",&browser)==kOfxStatOK && browser) {
                gProp->propSetString(browser,kOfxPropLabel,0,"Stock Browser");
                gProp->propSetInt(browser,kOfxParamPropGroupOpen,0,0);
            }
        }
        if (stage == FilmStage::Combined && gDepth == 0 && index >= 9) break;
        OfxPropertySetHandle props = nullptr;
        if (gParam->paramDefine(set, kOfxParamTypeGroup, page.name, &props) == kOfxStatOK && props) {
            gProp->propSetString(props, kOfxPropLabel, 0, page.label);
            gProp->propSetInt(props, kOfxParamPropGroupOpen, 0, stage == FilmStage::Combined ? index < 2 : index == 1);
        }
    }

    if(stage==FilmStage::Combined && gDepth>0) elements::define(set);
    defineStockSearch(set,stage);
    addPage(set,"stockSearchPage","Stock Search",{"stockFamily","stockMaker","stockScope","stockQuery","stockCandidate","stockEvidence","stockBrowseNeg","stockFindNeg","stockBrowsePrint","stockFindPrint","stockStar","stockClear","stockResult"});
    editorButton(set, P_OPEN_STOCK, "Open Film Stock Editor",
                 "filmBrowser");
    OfxPropertySetHandle curves = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypeString, P_MASTER_CURVES, &curves) == kOfxStatOK && curves) {
        gProp->propSetString(curves, kOfxPropLabel, 0, "Master curves");
        gProp->propSetString(curves, kOfxParamPropParent, 0,
            "filmBrowser");
        gProp->propSetString(curves, kOfxParamPropDefault, 0, "");
        gProp->propSetInt(curves, kOfxParamPropAnimates, 0, 0);
        gProp->propSetInt(curves, kOfxParamPropEvaluateOnChange, 0, 1);
        gProp->propSetString(curves, kOfxParamPropCacheInvalidation, 0, kOfxParamInvalidateAll);
        gProp->propSetString(curves, kOfxParamPropHint, 0,
            "Paste Copy master curves from the stock editor. Empty or invalid text bypasses the stock overrides.");
    }
    editorButton(set, P_OPEN_TEXTURES, "Open Texture Editor",
                 stageParent(stage, stage == FilmStage::Print ? P_PRG_ON : P_GR_ON));

    std::vector<const char *> presets;
    std::vector<std::string> adjustedLabels;
    adjustedLabels.reserve(kPresetCount);
    presets.push_back("Custom");
    for (int i = 1; i < kPresetCount; ++i) {
        if (stage != FilmStage::Combined && kPresets[i].amount < 1.0f) {
            adjustedLabels.emplace_back(std::string(kPresets[i].name) + " (full strength in split)");
            presets.push_back(adjustedLabels.back().c_str());
        } else {
            presets.push_back(kPresets[i].name);
        }
    }
    if (stage == FilmStage::Combined) {
        OfxPropertySetHandle button = nullptr;
        if (gParam->paramDefine(set,kOfxParamTypePushButton,P_REFERENCE,&button)==kOfxStatOK && button) {
            gProp->propSetString(button,kOfxPropLabel,0,"250D / 2383 reference");
            gProp->propSetString(button,kOfxParamPropParent,0,"filmQuick");
            gProp->propSetString(button,kOfxParamPropHint,0,
                "Apply to a fresh node. DWG Intermediate to Rec.709 Gamma 2.4. Sets colour and disables halation. Grain is unchanged.");
        }
    }
    OfxPropertySetHandle reset = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypePushButton, P_RESET_TRIMS, &reset) == kOfxStatOK && reset) {
        gProp->propSetString(reset, kOfxPropLabel, 0, "Reset texture and colour trims");
        gProp->propSetString(reset, kOfxParamPropParent, 0, "filmResponse");
        gProp->propSetString(reset, kOfxParamPropHint, 0,
            "Zero the added trims and turn off the reference chart. Keep stock, DNS, scaling and original grade.");
    }
    // Resolve can omit controls left at their descriptor defaults in saved grades.
    // Keep the split pair's 1.0.2 defaults together, including Print's hidden negative.
    const bool split = stage == FilmStage::Negative || stage == FilmStage::Print;
    defineBool(set, P_NATURAL, "Natural v1", !split);
    defineBool(set, P_PRESERVE_NEGATIVES, "Preserve negative RGB", 0);
    defineBool(set, P_DNS, "Digital Negative Space (81 bands)", 0);
    defineDouble(set, P_SEPARATION, "Dye separation", 0., 0., 1., .01);
    defineBool(set, P_UHD, "Scale radii from UHD", 0);
    defineDouble(set, P_HALO_GAIN, "Halation trim", 0., -1., 1., .01);
    defineDouble(set, P_REACH, "Halation reach (stops)", 0., -1., 1., .01);
    defineDouble(set, P_GRAIN_GAIN, "Grain trim", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_PUSH, "Print push / pull (stops)", 0., -3., 3., .1);
    defineChoice(set, P_CHART, "Reference chart", 4,
                 (const char *[]){"Off", "Exposure ramp", "Halation points", "MTF sweep"});
    defineChoice(set, P_LINEAR, "Input colour space", 15,
                 (const char *[]){"sRGB (Rec.709)", "Scene-linear", "ACEScct",
                                  "DaVinci Intermediate", "ACEScct / AP1",
                                  "DaVinci Intermediate / Wide Gamut", "ARRI LogC3 EI 800 / AWG3",
                                  "Sony S-Log3 / S-Gamut3.Cine", "RED Log3G10 / REDWideGamutRGB", "ACES2065-1 / AP0",
                                  "Panasonic V-Log / Rec.2020", "Fujifilm F-Log / Rec.2020",
                                  "Fujifilm F-Log2 / Rec.2020", "DJI D-Log / Rec.2020",
                                  "Apple Log / Rec.2020"}, split ? 0 : 5);
    defineChoice(set, P_OUTPUT, "Output colour space", 9,
                 (const char *[]){"Legacy", "Linear Rec.709", "sRGB", "Rec.709 Gamma 2.4",
                                  "DaVinci Intermediate / Wide Gamut", "ACEScct / AP1", "ACES2065-1 / AP0",
                                  "Rec.2100 PQ (ST 2084)", "ARRI LogC4 / AWG4"}, split ? 0 : 3);
    const auto personalLooks=personal::read();
    for(const auto &look:personalLooks) presets.push_back(look.label.c_str());
    if(stage==FilmStage::Combined && gDepth>0)
        for(const auto &r:elements::recipes) presets.push_back(r.name);
    defineChoice(set, P_PRESET, "Workflow preset", (int)presets.size(), presets.data());
    // Old projects stored one choice index. Keep its original range hidden
    // and migrate once, before the host starts rendering the instance.
    OfxPropertySetHandle legacy = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypeChoice, "stock", &legacy) == kOfxStatOK && legacy) {
        gProp->propSetInt(legacy, kOfxParamPropSecret, 0, 1);
        for (int i = 0; i < kLegacyCount; ++i)
            gProp->propSetString(legacy, kOfxParamPropChoiceOption, i, kStocks[i].label);
        gProp->propSetString(legacy, kOfxParamPropChoiceOption, kLegacyCount, "Separate menus");
        gProp->propSetInt(legacy, kOfxParamPropDefault, 0, kLegacyCount);
    }
    defineChoice(set, P_NEG_STOCK, "Film stock", split ? kProcessThreeStripIdx : std::size(kNegativeMenu), kNegativeMenu, split ? 3 : 2);
    if (gDepth>0) {
        defineGauge(set, P_TEX_FORMAT, "Film format");
        defineChoice(set, P_MODE, "Rendering mode", split ? 5 : 9,
                     (const char *[]){"Neg to Print", "Scanned Negative", "Print Only",
                                      "Digital Look", "Technicolor 3-strip (estimated)",
                                      "Technicolor 2-strip (estimated)", "Process III / six-band (model)", "Process IV / six-band (model)", "Technicolor DRT (model)"});
    }
    if (split)
        defineChoice(set,P_SPLIT_PROCESS,"Process (match both nodes)",3,
                     (const char *[]){"Film stock","Process III / two records (model)","Process IV / three records (model)"});
    if (gDepth>0) {
        defineDouble(set,recordIds[0],"Red record (stops)",0,-2,2,.01);
        defineDouble(set,recordIds[1],"Green / blue-green record (stops)",0,-2,2,.01);
        defineDouble(set,recordIds[2],"Blue record (stops)",0,-2,2,.01);
        defineDouble(set,P_TRANSFER_DENSITY,"Transfer density (log10)",0,-.5,.5,.01);
        defineDouble(set,P_TRANSFER_CHROMA,"Transfer chroma",1,0,2,.01);
        // Advanced dye transfer controls (Process III/IV only, Lab depth)
        defineDouble(set, P_RECORD_SEPARATION, "Record separation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_R, "Record contrast R", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_G, "Record contrast G", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_B, "Record contrast B", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_DYE_PURITY, "Dye purity", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_DENSITY_SATURATION, "Density saturation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_SHADOW_SEPARATION, "Shadow separation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_HIGHLIGHT_COMPRESSION, "Highlight compression", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_NEUTRAL_LOCK, "Neutral lock", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_PRINT_DENSITY_TRIM_R, "Print density trim R (stops)", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_PRINT_DENSITY_TRIM_G, "Print density trim G (stops)", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_PRINT_DENSITY_TRIM_B, "Print density trim B (stops)", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_GAMUT_CONTAIN, "Gamut containment", 0.0, 0.0, 1.0, 0.01);

        // Two-strip advanced controls (Technicolor 2-strip mode)
        defineDouble(set, P_DYE_STRENGTH, "Dye strength", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_CROSS_BLEED, "Cross bleed", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_RECORD_BALANCE, "Record balance (stops)", 0.0, -2.0, 2.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_BG, "Record contrast BG", 1.0, 0.2, 3.0, 0.01);

        // Advanced photochemical controls (T14) - available in Studio and Lab
        defineDouble(set, P_NEG_RESPONSE_R, "Neg response R", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_NEG_RESPONSE_G, "Neg response G", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_NEG_RESPONSE_B, "Neg response B", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRT_RESPONSE_R, "Print response R", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRT_RESPONSE_G, "Print response G", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRT_RESPONSE_B, "Print response B", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_COLOUR_COMPRESSION, "Colour compression", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_EXP_DEP_SAT, "Exposure-dependent saturation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_HL_CROSSOVER_R, "Highlight crossover R", 0.0, -0.5, 0.5, 0.01);
        defineDouble(set, P_HL_CROSSOVER_G, "Highlight crossover G", 0.0, -0.5, 0.5, 0.01);
        defineDouble(set, P_HL_CROSSOVER_B, "Highlight crossover B", 0.0, -0.5, 0.5, 0.01);
        defineDouble(set, P_SH_CROSSOVER_R, "Shadow crossover R", 0.0, -0.5, 0.5, 0.01);
        defineDouble(set, P_SH_CROSSOVER_G, "Shadow crossover G", 0.0, -0.5, 0.5, 0.01);
        defineDouble(set, P_SH_CROSSOVER_B, "Shadow crossover B", 0.0, -0.5, 0.5, 0.01);
        defineDouble(set, P_HL_RESPONSE, "Highlight response", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_SH_RESPONSE, "Shadow response", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_TONAL_PIVOT, "Tonal pivot", 0.0, -6.0, 6.0, 0.01);
        defineDouble(set, P_TONAL_CONTRAST, "Tonal contrast", 1.0, 0.0, 3.0, 0.01);
    }
    defineChoice(set, P_PRINT_STOCK, "Print / paper", std::size(kPrintMenu), kPrintMenu);
    defineDouble(set, P_AMOUNT, "Look amount", 1.0, 0.0, 1.0, 0.01);

    defineDouble(set, P_COMP, "Compensation (stops)", 0.0, -4.0, 4.0, 0.01);
    defineDouble(set, P_PRINT_SAT, "Print saturation", 1.0, 0.0, 2.0, 0.01);

    defineDouble(set, P_MIDEXP, "Midtone expansion", split ? 0.18 : 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_CHREXP, "Chroma expansion", split ? 0.08 : 0.0, 0.0, 1.0, 0.01);

    // --- Light stops here
    if (gDepth == 0) {
        defineDouble(set,"lightResponseV2","Photographic response",0,0,1,.01,"filmQuick");
        defineDouble(set, P_NAT_SHOULDER, "Highlight roll-off", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_EXPOSURE, "Exposure (stops)", 0.0, -4.0, 4.0, 0.01);
        defineDouble(set, P_CONTRAST, stage==FilmStage::Negative ? "Negative contrast" : "Print contrast", 1.0, 0.4, 2.0, 0.01);
        defineDouble(set, P_PUSH, "Push / pull (stops)", 0.0, -3.0, 3.0, 0.1);
        defineDouble(set, P_BLEACH, "Bleach bypass", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_SATURATION, "Interlayer coupling", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRPOWER, "Printer power", 0.0, -2.0, 2.0, 0.01);
        defineDouble(set, P_PP_R, "Printer points R", 25.0, 0.0, 50.0, 1.0);
        defineDouble(set, P_PP_G, "Printer points G", 25.0, 0.0, 50.0, 1.0);
        defineDouble(set, P_PP_B, "Printer points B", 25.0, 0.0, 50.0, 1.0);
        defineBool(set, P_GANG, "Gang printer points", 0);
        defineBool(set, P_HAL_ON, "Neg halation on", split);
        defineGauge(set, P_HAL_GAUGE, "Neg halation gauge");
        defineDouble(set, P_HAL_AMT, "Neg halation amount", 0.3, 0.0, 1.5, 0.01);
        defineDouble(set, P_HAL_RAD, "Neg radius (px)", 9.0, 0.0, 60.0, 0.5);
        defineBool(set, P_WRAP_ON, "Light wrap on", 0);
        defineDouble(set, P_WRAP_AMT, "Light wrap amount", 0.25, 0.0, 1.5, 0.01);
        defineDouble(set, P_WRAP_RAD, "Light wrap radius (px)", 28.0, 0.0, 120.0, 1.0);
        defineDouble(set, P_WRAP_R, "Light wrap tint R", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_WRAP_G, "Light wrap tint G", 0.85, 0.0, 2.0, 0.01);
        defineDouble(set, P_WRAP_B, "Light wrap tint B", 0.65, 0.0, 2.0, 0.01);
        defineBool(set, P_GR_ON, "Neg grain on", 1);
        defineBool(set, P_FREEZE_GRAIN, "Freeze grain", 0);
        defineGauge(set, P_GAUGE, "Neg grain gauge");
        defineDouble(set, P_GR_AMT, "Neg grain amount", 0.2, 0.0, 1.0, 0.01);
        defineDouble(set, P_GR_SIZE, "Neg grain size", 0.8, 0.0, 8.0, 0.1);
        defineDouble(set, P_DIFF_AMT, "Diffusion amount", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_DIFF_RAD, "Diffusion radius (px)", 40.0, 1.0, 200.0, 1.0);
        for (const auto &page : lightPages())
            addPage(set, page.name, page.label, page.controls);
        applyHints(set);
        return kOfxStatOK;
    }

    // --- Studio and Lab
    defineDouble(set, P_NEG_SPREAD_R, "Neg halo spread (stops) R", 0., -1., 1., .01);
    defineDouble(set, P_NEG_SPREAD_G, "Neg halo spread (stops) G", 0., -1., 1., .01);
    defineDouble(set, P_NEG_SPREAD_B, "Neg halo spread (stops) B", 0., -1., 1., .01);
    defineDouble(set, P_NEG_MIX_R, "Neg grain mix R", 0., -1., 1., .01);
    defineDouble(set, P_NEG_MIX_G, "Neg grain mix G", 0., -1., 1., .01);
    defineDouble(set, P_NEG_MIX_B, "Neg grain mix B", 0., -1., 1., .01);
    defineDouble(set, P_NEG_INTERACTION_R, "Neg interimage trim R", 0., -1., 1., .01);
    defineDouble(set, P_NEG_INTERACTION_G, "Neg interimage trim G", 0., -1., 1., .01);
    defineDouble(set, P_NEG_INTERACTION_B, "Neg interimage trim B", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_SPREAD_R, "Print halo spread (stops) R", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_SPREAD_G, "Print halo spread (stops) G", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_SPREAD_B, "Print halo spread (stops) B", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_MIX_R, "Print grain mix R", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_MIX_G, "Print grain mix G", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_MIX_B, "Print grain mix B", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_INTERACTION_R, "Print interimage trim R", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_INTERACTION_G, "Print interimage trim G", 0., -1., 1., .01);
    defineDouble(set, P_PRINT_INTERACTION_B, "Print interimage trim B", 0., -1., 1., .01);
    defineDouble(set, P_SATURATION, "Interlayer coupling", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_EXPOSURE, "Exposure (stops)", 0.0, -4.0, 4.0, 0.01);
    defineDouble(set, P_PUSH, "Push / pull (stops)", 0.0, -3.0, 3.0, 0.1);
    defineDouble(set, P_CONTRAST, stage==FilmStage::Negative ? "Negative contrast" : "Print contrast", 1.0, 0.4, 2.0, 0.01);
    defineDouble(set, P_PRPOWER, "Printer power", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_R, "Printer R", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_G, "Printer G", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_PR_B, "Printer B", 0.0, -2.0, 2.0, 0.01);
    defineDouble(set, P_BLEACH, "Bleach bypass", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_BBR, "Retained silver R", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_BBG, "Retained silver G", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_BBB, "Retained silver B", 1.0, 0.0, 2.0, 0.01);
    // --- Textures, block 1: the negative. The older labels are prefixed "Neg"
    // so the two blocks read as stages in a flat page.
    defineBool(set, P_TEX_SYNC,
               stage == FilmStage::Print ? "Use negative texture only" : "Sync neg / print", 1);
    defineBool(set, P_HAL_ON, "Neg halation on", split);
    defineGauge(set, P_HAL_GAUGE, "Neg halation gauge");
    defineDouble(set, P_HAL_AMT, "Neg halation amount", 0.3, 0.0, 1.5, 0.01);
    defineDouble(set, P_HAL_RAD, "Neg radius (px)", 9.0, 0.0, 60.0, 0.5);
    defineDouble(set, P_HAL_THR, "Neg threshold", 0.55, 0.0, 2.0, 0.01);
    defineBool(set, P_WRAP_ON, "Light wrap on", 0);
    defineDouble(set, P_WRAP_AMT, "Light wrap amount", 0.25, 0.0, 1.5, 0.01);
    defineDouble(set, P_WRAP_RAD, "Light wrap radius (px)", 28.0, 0.0, 120.0, 1.0);
    defineDouble(set, P_WRAP_R, "Light wrap tint R", 1.0, 0.0, 2.0, 0.01);
    defineDouble(set, P_WRAP_G, "Light wrap tint G", 0.85, 0.0, 2.0, 0.01);
    defineDouble(set, P_WRAP_B, "Light wrap tint B", 0.65, 0.0, 2.0, 0.01);
    defineBool(set, P_GR_ON, "Neg grain on", 1);
    defineBool(set, P_FREEZE_GRAIN, "Freeze grain", 0);
    defineGauge(set, P_GAUGE, "Neg grain gauge");
    defineBool(set, P_GANG, "Gang printer points", 0);
    defineDouble(set, P_GR_AMT, "Neg grain amount", 0.2, 0.0, 1.0, 0.01);
    defineDouble(set, P_GR_SIZE, "Neg grain size", 0.8, 0.0, 8.0, 0.1);
    defineInt(set, P_SEED, "Neg seed", 0, 0, 999);


    defineDouble(set, P_PRT_BLEACH, "Print bleach bypass", 0.0, 0.0, 1.0, 0.01);

    // --- Textures, block 2: the print. Same five shapes as the negative's,
    // which is what makes Sync a straight copy.
    defineBool(set, P_PRH_ON, "Print halation on", split);
    defineDouble(set, P_PRH_AMT, "Print halation amount", 0.3, 0.0, 1.5, 0.01);
    defineDouble(set, P_PRH_RAD, "Print radius (px)", 9.0, 0.0, 60.0, 0.5);
    defineDouble(set, P_PRH_THR, "Print threshold", 0.55, 0.0, 2.0, 0.01);
    defineBool(set, P_PRG_ON, "Print grain on", 1);
    defineGauge(set, P_PRG_GAUGE, "Print grain gauge");
    defineDouble(set, P_PRG_AMT, "Print grain amount", 0.2, 0.0, 1.0, 0.01);
    defineDouble(set, P_PRG_SIZE, "Print grain size", 0.8, 0.0, 8.0, 0.1);
    defineDouble(set, P_PRG_COL, "Print grain colour", 0.35, 0.0, 1.0, 0.01);
    defineInt(set, P_PRG_SEED, "Print seed", 1, 0, 999);
    defineDouble(set, P_PMTF_A, "Print MTF acutance", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_PMTF_S, "Print MTF softness", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_PMTF_R, "Print MTF radius (px)", 1.2, 0.0, 8.0, 0.1);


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
    defineDouble(set, P_LAMP_CEIL, "Lamp ceiling", 50.0, 20.0, 80.0, 1.0);
    defineDouble(set, P_CEIL_SOFT, "Ceiling softness", 0.5, 0.0, 0.9, 0.01);
    defineDouble(set, P_SCREEN, "Screen base density", 0.0, 0.0, 0.3, 0.005);

    // film MTF
    defineDouble(set, P_MTF_A, "Neg MTF acutance", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_MTF_S, "Neg MTF softness", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_MTF_R, "Neg MTF radius (px)", 1.2, 0.0, 8.0, 0.1);
    defineDouble(set, P_MTF_PRESSURE, "MTF pressure", 1.0, 0.0, 3.0, 0.01);
    defineDouble(set, P_SAT_AWARE, "Saturation awareness", 1.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_NEG_TOE, "Neg toe softness", 1.0, 0.2, 3.0, 0.01);
    defineDouble(set, P_NEG_SHOULDER, "Neg shoulder softness", 1.0, 0.2, 3.0, 0.01);
    defineDouble(set, P_NEG_BASE, "Neg base density", 0.0, -0.1, 0.2, 0.005);
    defineDouble(set, P_PRT_TOE, "Print toe softness", 1.0, 0.2, 3.0, 0.01);
    defineDouble(set, P_PRT_SHOULDER, "Print shoulder softness", 1.0, 0.2, 3.0, 0.01);
    defineDouble(set, P_PRT_BASE, "Print base density", 0.0, -0.1, 0.2, 0.005);
    defineDouble(set, P_DIFF_AMT, "Diffusion amount", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_DIFF_RAD, "Diffusion radius (px)", 40.0, 1.0, 200.0, 1.0);
    defineDouble(set, P_DIG_CONTRAST, "Digital contrast", 1.0, 0.2, 3.0, 0.01);
    defineDouble(set, P_DIG_PIVOT, "Digital pivot", 0.18, 0.01, 1.0, 0.01);
    defineBool(set, P_TESTPAT, "Mid-grey test pattern", 0);
    defineDouble(set, P_ANTIHAL, "Neg anti-halation", 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_GRAINCOL, "Neg grain colour", 0.35, 0.0, 1.0, 0.01);
    defineDouble(set, P_SKIN_BALANCE, "Skin balance", stage == FilmStage::Combined ? .72 : 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_SHADOW_DETAIL, "Shadow detail", stage == FilmStage::Combined ? .65 : 0.0, 0.0, 1.0, 0.01);
    defineDouble(set, P_NAT_SHOULDER, "Highlight roll-off", stage == FilmStage::Combined ? .35 : 0.0, 0.0, 1.0, 0.01);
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

    std::vector<const char *> dev = {P_BBR, P_BBG, P_BBB};
    // The main page already holds contrast and printer points.
    std::vector<const char *> printPage = {P_PR_R, P_PR_G, P_PR_B};
    std::vector<const char *> texPage = {
        P_TEX_FORMAT, P_TEX_SYNC,
        // block 1: the negative
        P_HAL_ON, P_HAL_GAUGE, P_HAL_AMT, P_HAL_RAD, P_HAL_THR,
        P_WRAP_ON, P_WRAP_AMT, P_WRAP_RAD, P_WRAP_R, P_WRAP_G, P_WRAP_B,
        P_GR_ON, P_FREEZE_GRAIN, P_GR_AMT, P_GR_SIZE, P_SEED, P_GRAINCOL, P_GAUGE,
        P_MTF_A, P_MTF_S, P_MTF_R, P_MTF_PRESSURE, P_ANTIHAL,
        // block 2: the print
        P_PRH_ON, P_PRH_AMT, P_PRH_RAD, P_PRH_THR,
        P_PRT_BLEACH,
        P_PRG_ON, P_PRG_GAUGE, P_PRG_AMT, P_PRG_SIZE, P_PRG_COL, P_PRG_SEED,
        P_PMTF_A, P_PMTF_S, P_PMTF_R,
    };

    defineDouble(set, P_PDTRIM, "Print aim trim", 0.0, -0.4, 0.4, 0.005);
    printPage.push_back(P_PDTRIM);
    if (gDepth == 2) {
        // the process itself
        defineDouble(set, P_DEVFOG, "Developer fog", 0.0, -0.2, 0.5, 0.005);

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
        defineDouble(set, P_HAL_WR, "Neg bleed weight R", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_HAL_WG, "Neg bleed weight G", 0.55, 0.0, 2.0, 0.01);
        defineDouble(set, P_HAL_WB, "Neg bleed weight B", 0.25, 0.0, 2.0, 0.01);
        defineDouble(set, P_GR_DENS, "Neg grain density response", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRH_WR, "Print bleed weight R", 1.0, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRH_WG, "Print bleed weight G", 0.55, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRH_WB, "Print bleed weight B", 0.25, 0.0, 2.0, 0.01);
        defineDouble(set, P_PRG_DENS, "Print grain density response", 1.0, 0.0, 2.0, 0.01);

        dev.insert(dev.end(), {P_DEVFOG, P_LS_R, P_LS_G, P_LS_B});
        dev.insert(dev.end(), {P_LG_R, P_LG_G, P_LG_B, P_LD_R, P_LD_G, P_LD_B});
        printPage.push_back(P_SILVERTONE);
        texPage.insert(texPage.end(), {P_HAL_WR, P_HAL_WG, P_HAL_WB, P_GR_DENS,
                                       P_PRH_WR, P_PRH_WG, P_PRH_WB, P_PRG_DENS});
    }

    if (stage==FilmStage::Combined && gDepth>0) {
        addPage(set, "pageFactory", "Factory Looks & Presets", {"factoryLook","factoryMode","factoryIntensity",
            "factoryStockLock","factoryPrintLock","factoryTrimLock","factoryTextureLock","factoryReset","factoryModified"});
    }
    // Pages follow the grading order. Keep the primary controls together.
    std::vector<const char *> quick = {
        P_REFERENCE, P_NEG_STOCK, P_PRINT_STOCK, P_AMOUNT, P_EXPOSURE, P_COMP, P_CONTRAST, P_PRINT_SAT,
        P_PUSH, P_BLEACH, P_SATURATION, P_DEVCOMP,
        P_PRPOWER, P_PP_R, P_PP_G, P_PP_B, P_CAL_R, P_CAL_G, P_CAL_B,
        P_LAMP_CEIL, P_CEIL_SOFT, P_GANG,
        P_SCREEN, P_HIGHSOFT, P_NAT_SHOULDER, P_SKIN_BALANCE, P_SHADOW_DETAIL, P_MIDEXP, P_CHREXP,
        P_PROJ_POWER, P_PROJ_R, P_PROJ_G, P_PROJ_B, P_BLACK, P_BLUYEL,
    };
    std::vector<const char *> io = {
        P_MODE, recordIds[0],recordIds[1],recordIds[2],P_TRANSFER_DENSITY,P_TRANSFER_CHROMA,
        P_FILTER, P_TESTPAT, P_LINEAR, P_OUTPUT,
    };
    // Input Condition is its own group, as it is in PhotoChemist: the rescale
    // is a scene-wide decision, not an I/O setting
    std::vector<const char *> condition = {P_IN_RANGE, P_TG_RANGE, P_PIVOT, P_SAT_AWARE};
    if (stage != FilmStage::Combined) {
        describeStagePages(set, stage);
        applyHints(set);
        return kOfxStatOK;
    }

    addPage(set, "pageResponse", "Digital Negative Space and Texture",
            {P_RESET_TRIMS, P_NATURAL, P_PRESERVE_NEGATIVES, P_DNS, P_HALO_GAIN, P_REACH, P_GRAIN_GAIN, P_UHD, P_CHART, P_SEPARATION, P_PRINT_PUSH,
            P_NEG_SPREAD_R, P_NEG_SPREAD_G, P_NEG_SPREAD_B,
            P_NEG_MIX_R, P_NEG_MIX_G, P_NEG_MIX_B,
            P_NEG_INTERACTION_R, P_NEG_INTERACTION_G, P_NEG_INTERACTION_B,
            P_PRINT_SPREAD_R, P_PRINT_SPREAD_G, P_PRINT_SPREAD_B,
            P_PRINT_MIX_R, P_PRINT_MIX_G, P_PRINT_MIX_B,
            P_PRINT_INTERACTION_R, P_PRINT_INTERACTION_G, P_PRINT_INTERACTION_B});
    addPage(set, "pageQuick", "1 · Film and Development", quick);
    addPage(set, "pageCondition", "2 · Input Condition", condition);
    addPage(set, "pageDevelop", "3 · Film Development", dev);
    addPage(set, "pagePrint", "4 · Print", printPage);
    addPage(set, "pageTextures", "5 · Textures", texPage);
    addPage(set, "pageDiffusion", "6 · Diffusion", {P_DIFF_AMT, P_DIFF_RAD});
    addPage(set, "pageStockLab", "7 · Stock Lab",
            {P_NEG_TOE, P_NEG_SHOULDER, P_NEG_BASE,
             P_PRT_TOE, P_PRT_SHOULDER, P_PRT_BASE});
    addPage(set, "pageDigital", "8 · Digital Look", {P_DIG_CONTRAST, P_DIG_PIVOT});
    addPage(set, "pageTransfer", "Dye Transfer",
            {P_RECORD_SEPARATION,P_RECORD_CONTRAST_R,P_RECORD_CONTRAST_G,P_RECORD_CONTRAST_B,
            P_DYE_PURITY,P_DENSITY_SATURATION,P_SHADOW_SEPARATION,P_HIGHLIGHT_COMPRESSION,
            P_NEUTRAL_LOCK,P_PRINT_DENSITY_TRIM_R,P_PRINT_DENSITY_TRIM_G,P_PRINT_DENSITY_TRIM_B,
            P_GAMUT_CONTAIN,
            P_DYE_STRENGTH,P_CROSS_BLEED,P_RECORD_BALANCE,P_RECORD_CONTRAST_BG});
    addPage(set, "pagePhotochemical", "Photochemical Response",
            {P_NEG_RESPONSE_R,P_NEG_RESPONSE_G,P_NEG_RESPONSE_B,
            P_PRT_RESPONSE_R,P_PRT_RESPONSE_G,P_PRT_RESPONSE_B,
            P_COLOUR_COMPRESSION,P_EXP_DEP_SAT,
            P_HL_CROSSOVER_R,P_HL_CROSSOVER_G,P_HL_CROSSOVER_B,
            P_SH_CROSSOVER_R,P_SH_CROSSOVER_G,P_SH_CROSSOVER_B,
            P_HL_RESPONSE,P_SH_RESPONSE,
            P_TONAL_PIVOT,P_TONAL_CONTRAST});
    addPage(set, "pageIO", "9 · Input / Output", io);

    applyHints(set);
    return kOfxStatOK;
}

// ---------------------------------------------------------------- texture sync

// The negative's block and the print's block carry the same shapes, in the same
// order, which is what makes Sync a straight copy: the same mechanism the gauge
// and the printer ganging already use. The renderer reads both blocks; Sync on
// also tells it to run one texture set, in the negative.
struct TexturePair {
    const char *neg;
    const char *prt;
};

static const TexturePair kTexturePairs[] = {
    {P_HAL_ON, P_PRH_ON},
    {P_HAL_AMT, P_PRH_AMT},
    {P_NEG_SPREAD_R, P_PRINT_SPREAD_R},
    {P_NEG_SPREAD_G, P_PRINT_SPREAD_G},
    {P_NEG_SPREAD_B, P_PRINT_SPREAD_B},
    {P_NEG_MIX_R, P_PRINT_MIX_R},
    {P_NEG_MIX_G, P_PRINT_MIX_G},
    {P_NEG_MIX_B, P_PRINT_MIX_B},
    {P_HAL_RAD, P_PRH_RAD},
    {P_HAL_THR, P_PRH_THR},
    {P_HAL_WR, P_PRH_WR},
    {P_HAL_WG, P_PRH_WG},
    {P_HAL_WB, P_PRH_WB},
    {P_GR_ON, P_PRG_ON},
    {P_GR_AMT, P_PRG_AMT},
    {P_GR_SIZE, P_PRG_SIZE},
    {P_GR_DENS, P_PRG_DENS},
    {P_GRAINCOL, P_PRG_COL},
    {P_SEED, P_PRG_SEED},
    {P_GAUGE, P_PRG_GAUGE},
    {P_MTF_A, P_PMTF_A},
    {P_MTF_S, P_PMTF_S},
    {P_MTF_R, P_PMTF_R},
};

static void mirrorTextures(OfxParamSetHandle set, const char *changed) {
    for (const TexturePair &t : kTexturePairs) {
        if (changed && std::strcmp(changed, t.neg)) continue;
        OfxParamHandle src = getParam(set, t.neg);
        if (!src) continue;
        if (isDiscreteParam(src)) {
            int v = 0;
            if (gParam->paramGetValue(src, &v) == kOfxStatOK) setIfExists(set, t.prt, v);
        } else {
            double v = 0.0;
            if (gParam->paramGetValue(src, &v) == kOfxStatOK) setIfExists(set, t.prt, v);
        }
    }
}

static bool isNegTextureControl(const char *name) {
    for (const TexturePair &t : kTexturePairs)
        if (std::strcmp(name, t.neg) == 0) return true;
    return false;
}

// ---------------------------------------------------------------- presets

static int selectedStock(OfxParamSetHandle set, FilmStage stage = FilmStage::Combined) {
    int n = intOf(set, P_NEG_STOCK, 3);
    int p = intOf(set, P_PRINT_STOCK, 0);
    if (n < 0 || n >= int(std::size(kNegativeMenu))) n = 3;
    if (p < 0 || p >= int(std::size(kPrintMenu))) p = 0;
    // A still finish carries its built-in paper. The print menu is disabled
    // for stills, and any saved print index is ignored without changing n.
    if (!kCanPrint[n]) return kStockPairs[n][0];
    (void)stage;
    return kStockPairs[n][p];
}

static void applyPreset(OfxParamSetHandle set, int index, FilmStage stage, bool respectLocks = false) {
    if (index <= 0 || index >= kPresetCount) return;
    const FilmPreset &pr = kPresets[index];
    const bool stock = !respectLocks || !intOf(set, "factoryStockLock", 0);
    const bool print = !respectLocks || !intOf(set, "factoryPrintLock", 0);
    const bool trims = !respectLocks || !intOf(set, "factoryTrimLock", 0);
    const bool texture = !respectLocks || !intOf(set, "factoryTextureLock", 0);
    if (pr.stockIndex >= 0 && pr.stockIndex < kStockCount) {
        if (stock) setIfExists(set, P_NEG_STOCK, kStockMenus[pr.stockIndex][0]);
        if (stock && stage==FilmStage::Combined) syncStockMode(set,kStockMenus[pr.stockIndex][0]);
        if (print) setIfExists(set, P_PRINT_STOCK, kStockMenus[pr.stockIndex][1]);
    }
    setIfExists(set, P_EXPOSURE, pr.exposure);
    if (trims) {
        setIfExists(set, P_PUSH, pr.push);
        setIfExists(set, P_CONTRAST, pr.contrast);
        setIfExists(set, P_PR_R, pr.printerR);
        setIfExists(set, P_PR_G, pr.printerG);
        setIfExists(set, P_PR_B, pr.printerB);
    }
    if (texture) {
        setIfExists(set, P_HAL_ON, pr.halationOn);
        setIfExists(set, P_HAL_AMT, pr.halationAmount);
        setIfExists(set, P_HAL_RAD, pr.halationRadius);
        setIfExists(set, P_HAL_THR, pr.halationThreshold);
        setIfExists(set, P_GR_ON, pr.grainOn);
        setIfExists(set, P_GR_AMT, pr.grainAmount);
        setIfExists(set, P_GR_SIZE, pr.grainSize);
        setIfExists(set, P_SEED, pr.seed);
        setIfExists(set, P_TEX_SYNC, pr.textureSync);
        setIfExists(set, P_PRH_ON, pr.prtHalationOn);
        setIfExists(set, P_PRH_AMT, pr.prtHalationAmount);
        setIfExists(set, P_PRH_RAD, pr.prtHalationRadius);
        setIfExists(set, P_PRH_THR, pr.prtHalationThreshold);
        setIfExists(set, P_PRG_ON, pr.prtGrainOn);
        setIfExists(set, P_PRG_AMT, pr.prtGrainAmount);
        setIfExists(set, P_PRG_SIZE, pr.prtGrainSize);
        setIfExists(set, P_PRG_SEED, pr.prtSeed);
    }
    if (trims) {
        setIfExists(set, P_BLEACH, pr.bleach);
        setIfExists(set, P_SATURATION, pr.saturation);
    }
    setIfExists(set, P_AMOUNT, pr.amount);
    setIfExists(set, P_LINEAR, pr.linearInput);
    setIfExists(set, P_PRESERVE_NEGATIVES, pr.preserveNegatives);
    // a preset describes one texture, and the two blocks are ganged by default
    if (texture && stage == FilmStage::Combined && gDepth > 0 && intOf(set, P_TEX_SYNC, 1)) mirrorTextures(set);
}

// Old project choice IDs stay in the descriptor. New selections are commands,
// never a reason to run a recipe again while restoring an instance.
static void applyWorkflow(OfxParamSetHandle set, int index, FilmStage stage, bool deep) {
    const bool grouped = gParam->paramEditBegin && gParam->paramEditEnd &&
        gParam->paramEditBegin(set, "Apply workflow") == kOfxStatOK;
    setIfExists(set, P_PRESET, index);
    if (index < kPresetCount) applyPreset(set, index, stage, deep);
    else {
        if (!deep || !elements::apply(set,index)) personal::apply(set, index, stage, deep);
        else setIfExists(set,P_PRESET,0);
        setIfExists(set, "factoryLook", 0);
    }
    if (deep) {
        setIfExists(set, "factoryModified", 0);
        factoryAvailability(set, false);
    }
    if (grouped) gParam->paramEditEnd(set);
}

// ---------------------------------------------------------------- render

#include "filmlab_live.h"

// CHROMA Negative Space: a single point operation in FNWS. No stock, spectral
// or spatial stage runs here. Float input/output only, like the other split
// nodes; cube export writes the same transform over the 33³ grid.
static OfxStatus renderNegativeSpace(OfxImageEffectHandle instance, OfxParamSetHandle set,
                                     double time, bool cube, const OfxRectI &rw,
                                     const std::string &cubeBase) {
    fnws::Params p;
    p.input = intOf(set, P_FNWS_INPUT, 0);
    p.output = intOf(set, P_FNWS_OUTPUT, 0);
    if (p.input < 0 || p.input > 3) p.input = 0;
    if (p.output < 0 || p.output > 2) p.output = 0;
    p.chainPosition = intOf(set, P_FNWS_CHAIN_POSITION, 0);
    p.autoContext = intOf(set, P_FNWS_AUTO_CONTEXT, 1);

    p.exposure = valueOf(set, P_EXPOSURE, 0.0f);
    p.balance[0] = valueOf(set, P_FNWS_BALANCE_R, 1.0f);
    p.balance[1] = valueOf(set, P_FNWS_BALANCE_G, 1.0f);
    p.balance[2] = valueOf(set, P_FNWS_BALANCE_B, 1.0f);
    p.contrast = valueOf(set, P_CONTRAST, 1.0f);
    p.density = valueOf(set, P_FNWS_DENSITY, 0.0f);
    p.saturation = valueOf(set, P_SATURATION, 1.0f);
    p.hueShift = valueOf(set, P_FNWS_HUE, 0.0f);
    p.printerLight[0] = valueOf(set, P_FNWS_PRINTER_R, 0.0f);
    p.printerLight[1] = valueOf(set, P_FNWS_PRINTER_G, 0.0f);
    p.printerLight[2] = valueOf(set, P_FNWS_PRINTER_B, 0.0f);
    p.printerPower = valueOf(set, P_FNWS_PRINTER_POWER, 0.0f);

    if (cube) {
        if (cubeBase.empty()) return kOfxStatFailed;
        std::vector<float> v = filmlab_cube::grid();
        for (size_t i = 0; i < v.size(); i += 3)
            fnws::transform(&v[i], p);
        return filmlab_cube::write(cubeBase, v);
    }

    OfxImageClipHandle srcClip = nullptr, dstClip = nullptr;
    gEffect->clipGetHandle(instance, kOfxImageEffectSimpleSourceClipName, &srcClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &dstClip, nullptr);
    OfxPropertySetHandle srcImg = nullptr, dstImg = nullptr;
    OfxStatus s1 = gEffect->clipGetImage(srcClip, time, nullptr, &srcImg);
    OfxStatus s2 = gEffect->clipGetImage(dstClip, time, nullptr, &dstImg);
    if (s1 != kOfxStatOK || s2 != kOfxStatOK || !srcImg || !dstImg) {
        if (srcImg) gEffect->clipReleaseImage(srcImg);
        if (dstImg) gEffect->clipReleaseImage(dstImg);
        return gEffect->abort(instance) ? kOfxStatOK : kOfxStatFailed;
    }
    struct FrameImages {
        OfxPropertySetHandle src, dst;
        ~FrameImages() {
            gEffect->clipReleaseImage(src);
            gEffect->clipReleaseImage(dst);
        }
    } images{srcImg, dstImg};

    void *srcData = nullptr;
    void *dstData = nullptr;
    int srcRowBytes = 0, dstRowBytes = 0;
    gProp->propGetPointer(srcImg, kOfxImagePropData, 0, &srcData);
    gProp->propGetPointer(dstImg, kOfxImagePropData, 0, &dstData);
    gProp->propGetInt(srcImg, kOfxImagePropRowBytes, 0, &srcRowBytes);
    gProp->propGetInt(dstImg, kOfxImagePropRowBytes, 0, &dstRowBytes);

    OfxRectI srcBounds{}, dstBounds{};
    if (gProp->propGetIntN(srcImg, kOfxImagePropBounds, 4, &srcBounds.x1) != kOfxStatOK ||
        gProp->propGetIntN(dstImg, kOfxImagePropBounds, 4, &dstBounds.x1) != kOfxStatOK)
        return kOfxStatFailed;

    const int width = rw.x2 - rw.x1;
    const int height = rw.y2 - rw.y1;
    if (width <= 0 || height <= 0) return kOfxStatOK;

    const int srcBpp = channelsOf(srcImg);
    const int dstBpp = channelsOf(dstImg);
    const int srcDepth = depthOf(srcImg);
    const int dstDepth = depthOf(dstImg);
    if (srcDepth == 0 || dstDepth == 0 || srcBpp < 3 || dstBpp < 3 ||
        srcDepth != filmlab::kDepthFloat || dstDepth != filmlab::kDepthFloat)
        return kOfxStatErrUnsupported;

    const auto containsWindow = [&rw](const OfxRectI &bounds) {
        return bounds.x1 <= rw.x1 && bounds.y1 <= rw.y1 &&
               bounds.x2 >= rw.x2 && bounds.y2 >= rw.y2;
    };
    if (!srcData || !dstData || !containsWindow(srcBounds) || !containsWindow(dstBounds))
        return kOfxStatFailed;
    const auto strideFits = [](int rowBytes, const OfxRectI &bounds, int bpp, int depth) {
        const long long rowPixels = (long long)bounds.x2 - bounds.x1;
        const long long minimum = rowPixels * bpp * depth;
        return rowBytes > 0 && (long long)rowBytes >= minimum;
    };
    if (!strideFits(srcRowBytes, srcBounds, srcBpp, srcDepth) ||
        !strideFits(dstRowBytes, dstBounds, dstBpp, dstDepth))
        return kOfxStatFailed;

    if (gEffect->abort(instance)) return kOfxStatOK;
    char *alphaMode = nullptr;
    gProp->propGetString(srcImg, kOfxImageEffectPropPreMultiplication, 0, &alphaMode);
    const bool premultiplied = srcBpp == 4 && alphaMode &&
                               std::strcmp(alphaMode, kOfxImagePreMultiplied) == 0;
    const bool hasAlpha = srcBpp == 4 && (!alphaMode || std::strcmp(alphaMode, kOfxImageOpaque) != 0);
    char *dstAlphaMode = nullptr;
    gProp->propGetString(dstImg, kOfxImageEffectPropPreMultiplication, 0, &dstAlphaMode);
    const bool multiplyOutput = dstBpp == 4 && dstAlphaMode &&
        std::strcmp(dstAlphaMode, kOfxImagePreMultiplied) == 0;

    auto work = [&](int y0, int y1) {
        for (int y = y0; y < y1; ++y) {
            const char *srcRow = (const char *)srcData +
                (std::ptrdiff_t)(y + rw.y1 - srcBounds.y1) * srcRowBytes;
            char *dstRow = (char *)dstData +
                (std::ptrdiff_t)(y + rw.y1 - dstBounds.y1) * dstRowBytes;
            for (int x = 0; x < width; ++x) {
                const int si = (x + rw.x1 - srcBounds.x1) * srcBpp;
                const int di = (x + rw.x1 - dstBounds.x1) * dstBpp;
                float rgb[3] = {readChan(srcRow, si, srcDepth),
                                readChan(srcRow, si + 1, srcDepth),
                                readChan(srcRow, si + 2, srcDepth)};
                const float srcAlpha = hasAlpha && srcBpp == 4
                    ? readChan(srcRow, si + 3, srcDepth) : 1.f;
                if (premultiplied) {
                    for (float &v : rgb) v = srcAlpha > 0.0f ? v / srcAlpha : 0.0f;
                }
                fnws::transform(rgb, p);
                const float alpha = hasAlpha && dstBpp == 4 ? srcAlpha : 1.f;
                const float factor = multiplyOutput ? alpha : 1.f;
                for (int c = 0; c < 3; ++c)
                    writeChan(dstRow, di + c, dstDepth, rgb[c] * factor);
                if (dstBpp == 4) writeChan(dstRow, di + 3, dstDepth, alpha);
            }
        }
    };
    if (gEffect->abort(instance)) return kOfxStatOK;
    filmlab::runRows(width, height, work);
    return kOfxStatOK;
}

// Film Elements grain is the FL_Grain companion of negative density grain.
// Suppress only that duplicated stage while it is active; print grain is an
// independent creative control. Shared by CPU and Metal rendering.
static void routeElementGrain(filmlab::Params &p,
                              const filmlab_filmelements::FilmElementsSettings &s) {
    if (s.grain.enabled) p.grain = 0;
}

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle inArgs, FilmStage stage, bool cube=false) {
    if (!inArgs) return kOfxStatErrBadHandle;
    double time = 0.0;
    if (gProp->propGetDouble(inArgs, kOfxPropTime, 0, &time) != kOfxStatOK || !std::isfinite(time))
        return kOfxStatErrValue;

    OfxRectI rw{};
    if (!cube && gProp->propGetIntN(inArgs, kOfxImageEffectPropRenderWindow, 4, &rw.x1) != kOfxStatOK)
        return kOfxStatFailed;

    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);

    // Refresh dynamic parameter enabling before reading parameters
    refreshControls(set, stage, nullptr);

    const auto cubeBase = cube ? filmlab_presets::basePath(set) : std::string{};
    struct RestoreParams {
        RenderParams previous;
        ~RestoreParams() { activeRender = previous; }
    } restore{activeRender};
    activeRender = {set, stage, time};

    if (stage == FilmStage::NegativeSpace)
        return renderNegativeSpace(instance, set, time, cube, rw, cubeBase);

    const int modeChoice = intOf(set, P_MODE, 0);
    const int negChoice = intOf(set, P_NEG_STOCK, 2);
    int choice = selectedStock(set, stage);
    const int splitMode=stage==FilmStage::Combined ? 0 : splitProcess(intOf(set,P_SPLIT_PROCESS,0));
    if (splitMode || (stage == FilmStage::Combined &&
        (modeChoice >= 4 ||
         negChoice == kProcessThreeStripIdx || negChoice == kProcessTwoStripIdx)))
        choice = kStockPairs[2][0];
    if (choice < 0 || choice >= kStockCount) choice = 0;
    const FilmStock &stock = kStocks[choice];

    const int halationOn = intOf(set, P_HAL_ON, 1);
    const int grainOn = intOf(set, P_GR_ON, 1);
    const int transfer = intOf(set, P_LINEAR, 0);
    const bool readsDensity = stage == FilmStage::Print;
    const int outputEncoding = intOf(set, P_OUTPUT, 0);
    const bool transform = stage != FilmStage::Negative && outputEncoding >= 3 && outputEncoding <= 8;
    const bool linearOutput = transform || outputEncoding == 1 ||
        (outputEncoding == 0 && (readsDensity ? intOf(set, P_PRINT_LINEAR, 0) != 0
                                               : transfer == filmlab::kTransferLinear));
    const int testPattern = intOf(set, P_TESTPAT, 0);

    auto p = initialFilmParams(set);
    OfxParamHandle curves = nullptr;
    char *curveText = nullptr;
    if (gParam->paramGetHandle(set, P_MASTER_CURVES, &curves, nullptr) == kOfxStatOK && curves &&
        gParam->paramGetValue(curves, &curveText) == kOfxStatOK)
        p.masterCurves = readMasterCurves(curveText, p);
#if defined(__APPLE__) && defined(FILMLAB_METAL)
    const auto feedback = !cube && p.masterCurves ? liveStock::capture(instance, curveText)
                                                 : liveStock::Feedback{};
#endif
    p.naturalV1 = intOf(set, P_NATURAL, 0);
    p.spectral = intOf(set, P_DNS, 0);
    p.dyeSeparation = valueOf(set, P_SEPARATION, 0.f);
    p.extendedOutput = outputEncoding == 6 || outputEncoding == 7 || outputEncoding == 8 || ((p.spectral || p.naturalV1) && (outputEncoding == 1 || outputEncoding == 4 || outputEncoding == 5));
    p.printPush = valueOf(set, P_PRINT_PUSH, 0.f);
    const int chart = intOf(set, P_CHART, 0);
    const float grainGain = 1.f + valueOf(set, P_GRAIN_GAIN, 0.f);
    const float haloGain = 1.f + valueOf(set, P_HALO_GAIN, 0.f);
    const float reach = exp2f(valueOf(set, P_REACH, 0.f));
    p.negSpread[0] = valueOf(set, P_NEG_SPREAD_R, 0.f);
    p.negSpread[1] = valueOf(set, P_NEG_SPREAD_G, 0.f);
    p.negSpread[2] = valueOf(set, P_NEG_SPREAD_B, 0.f);
    p.negMix[0] = valueOf(set, P_NEG_MIX_R, 0.f);
    p.negMix[1] = valueOf(set, P_NEG_MIX_G, 0.f);
    p.negMix[2] = valueOf(set, P_NEG_MIX_B, 0.f);
    p.negInteraction[0] = valueOf(set, P_NEG_INTERACTION_R, 0.f);
    p.negInteraction[1] = valueOf(set, P_NEG_INTERACTION_G, 0.f);
    p.negInteraction[2] = valueOf(set, P_NEG_INTERACTION_B, 0.f);
    p.printSpread[0] = valueOf(set, P_PRINT_SPREAD_R, 0.f);
    p.printSpread[1] = valueOf(set, P_PRINT_SPREAD_G, 0.f);
    p.printSpread[2] = valueOf(set, P_PRINT_SPREAD_B, 0.f);
    p.printMix[0] = valueOf(set, P_PRINT_MIX_R, 0.f);
    p.printMix[1] = valueOf(set, P_PRINT_MIX_G, 0.f);
    p.printMix[2] = valueOf(set, P_PRINT_MIX_B, 0.f);
    p.printInteraction[0] = valueOf(set, P_PRINT_INTERACTION_R, 0.f);
    p.printInteraction[1] = valueOf(set, P_PRINT_INTERACTION_G, 0.f);
    p.printInteraction[2] = valueOf(set, P_PRINT_INTERACTION_B, 0.f);

    p.exposure = valueOf(set, P_EXPOSURE, 0.0f);
    p.contrast = valueOf(set, P_CONTRAST, 1.0f);
    p.push = valueOf(set, P_PUSH, 0.0f);
    p.devFog = labValueOf(set, P_DEVFOG, 0.0f);
    p.printDensityTrimGlobal = valueOf(set, P_PDTRIM, 0.0f);
    p.bleach = valueOf(set, P_BLEACH, 0.0f);
    p.silverTone = labValueOf(set, P_SILVERTONE, 0.0f);
    p.amount = valueOf(set, P_AMOUNT, 1.0f);
    p.printerPower = valueOf(set, P_PRPOWER, 0.0f);
    p.printer[0] = valueOf(set, P_PR_R, 0.0f);
    p.printer[1] = valueOf(set, P_PR_G, 0.0f);
    p.printer[2] = valueOf(set, P_PR_B, 0.0f);
    p.saturation = valueOf(set, P_SATURATION, 1.0f);
    p.preserveNegatives = intOf(set, P_PRESERVE_NEGATIVES, 0);
    p.grain = grainOn ? valueOf(set, P_GR_AMT, 0.2f) : 0.0f;
    p.grainSize = valueOf(set, P_GR_SIZE, 0.8f);
    p.grainDensity = labValueOf(set, P_GR_DENS, 1.0f);
    p.seed = intOf(set, P_SEED, 0);
    p.wb[0] = p.wb[1] = p.wb[2] = 1.0f;
    p.printBalance[0] = p.printBalance[1] = p.printBalance[2] = 0.0f;

    p.layerSpeed[0] = labValueOf(set, P_LS_R, 0.0f);
    p.layerSpeed[1] = labValueOf(set, P_LS_G, 0.0f);
    p.layerSpeed[2] = labValueOf(set, P_LS_B, 0.0f);
    p.layerGamma[0] = labValueOf(set, P_LG_R, 1.0f);
    p.layerGamma[1] = labValueOf(set, P_LG_G, 1.0f);
    p.layerGamma[2] = labValueOf(set, P_LG_B, 1.0f);
    p.layerDmax[0] = labValueOf(set, P_LD_R, 1.0f);
    p.layerDmax[1] = labValueOf(set, P_LD_G, 1.0f);
    p.layerDmax[2] = labValueOf(set, P_LD_B, 1.0f);
    p.halationWeights[0] = labValueOf(set, P_HAL_WR, 1.0f);
    p.halationWeights[1] = labValueOf(set, P_HAL_WG, 0.55f);
    p.halationWeights[2] = labValueOf(set, P_HAL_WB, 0.25f);
    p.printerPoints[0] = valueOf(set, P_PP_R, 25.0f);
    p.printerPoints[1] = valueOf(set, P_PP_G, 25.0f);
    p.printerPoints[2] = valueOf(set, P_PP_B, 25.0f);
    p.printerCal[0] = valueOf(set, P_CAL_R, 25.0f);
    p.printerCal[1] = valueOf(set, P_CAL_G, 25.0f);
    p.printerCal[2] = valueOf(set, P_CAL_B, 25.0f);
    p.lampCeiling = valueOf(set, P_LAMP_CEIL, 50.0f);
    p.ceilingSoftness = valueOf(set, P_CEIL_SOFT, 0.5f);
    p.screenBase = valueOf(set, P_SCREEN, 0.0f);
    p.inputRange = valueOf(set, P_IN_RANGE, 0.0f);
    p.targetRange = valueOf(set, P_TG_RANGE, 0.0f);
    p.conditionPivot = valueOf(set, P_PIVOT, 0.18f);
    p.saturationAware = valueOf(set, P_SAT_AWARE, 1.0f);
    p.mtfPressure = valueOf(set, P_MTF_PRESSURE, 1.0f);
    p.negToeScale = valueOf(set, P_NEG_TOE, 1.0f);
    p.negShoulderScale = valueOf(set, P_NEG_SHOULDER, 1.0f);
    p.negDminOffset = valueOf(set, P_NEG_BASE, 0.0f);
    p.prtToeScale = valueOf(set, P_PRT_TOE, 1.0f);
    p.prtShoulderScale = valueOf(set, P_PRT_SHOULDER, 1.0f);
    p.prtDminOffset = valueOf(set, P_PRT_BASE, 0.0f);
    p.diffusionAmount = valueOf(set, P_DIFF_AMT, 0.0f);
    p.diffusionRadius = valueOf(set, P_DIFF_RAD, 40.0f);
    p.digitalContrast = valueOf(set, P_DIG_CONTRAST, 1.0f);
    p.digitalPivot = valueOf(set, P_DIG_PIVOT, 0.18f);
    p.mtfAcutance = valueOf(set, P_MTF_A, 0.0f);
    p.mtfSoftness = valueOf(set, P_MTF_S, 0.0f);
    p.mtfRadius = valueOf(set, P_MTF_R, 1.2f);
    p.splitTransferMode=splitMode;
    p.processingMode=stage==FilmStage::Negative ? filmlab::kModeDevelopedDensity :
                     readsDensity ? filmlab::kModePrintDevelopedDensity : combinedMode(modeChoice,negChoice);
    if (gDepth>0 && (splitMode || (p.processingMode>=filmlab::kModeThreeStrip && p.processingMode<=filmlab::kDyeIV))) {
        if (!readsDensity)
            for (int i=0;i<3;++i) p.recordTrim[i]=valueOf(set,recordIds[i],0.f);
        if (stage!=FilmStage::Negative) {
            p.transferDensity=valueOf(set,P_TRANSFER_DENSITY,0.f);
            p.transferChroma=valueOf(set,P_TRANSFER_CHROMA,1.f);
        }
        // Advanced dye transfer controls (Process III/IV only)
        p.recordSeparation = valueOf(set, P_RECORD_SEPARATION, 0.0f);
        p.recordContrast[0] = valueOf(set, P_RECORD_CONTRAST_R, 1.0f);
        p.recordContrast[1] = valueOf(set, P_RECORD_CONTRAST_G, 1.0f);
        p.recordContrast[2] = valueOf(set, P_RECORD_CONTRAST_B, 1.0f);
        p.dyePurity = valueOf(set, P_DYE_PURITY, 0.0f);
        p.densitySaturation = valueOf(set, P_DENSITY_SATURATION, 0.0f);
        p.shadowSeparation = valueOf(set, P_SHADOW_SEPARATION, 0.0f);
        p.highlightCompression = valueOf(set, P_HIGHLIGHT_COMPRESSION, 0.0f);
        p.neutralLock = valueOf(set, P_NEUTRAL_LOCK, 0.0f);
        p.printDensityTrim[0] = valueOf(set, P_PRINT_DENSITY_TRIM_R, 0.0f);
        p.printDensityTrim[1] = valueOf(set, P_PRINT_DENSITY_TRIM_G, 0.0f);
        p.printDensityTrim[2] = valueOf(set, P_PRINT_DENSITY_TRIM_B, 0.0f);
        p.gamutContain = valueOf(set, P_GAMUT_CONTAIN, 0.0f);
    }
    p.antiHalation = valueOf(set, P_ANTIHAL, 0.0f);
    p.grainColour = valueOf(set, P_GRAINCOL, 0.35f);
    if(gDepth==0) p.lightResponse=std::clamp(valueOf(set,"lightResponseV2",0),0.f,1.f);
    p.skinBalance = valueOf(set, P_SKIN_BALANCE, 0.f);
    p.shadowDetail = valueOf(set, P_SHADOW_DETAIL, 0.f);
    p.naturalShoulder = valueOf(set, P_NAT_SHOULDER, 0.f);
    p.highlightSoftness = valueOf(set, P_HIGHSOFT, 0.35f);

    static const float kFilters[7][3] = {
        {1.000f, 1.000f, 1.000f}, {1.000f, 0.880f, 0.700f}, {1.000f, 0.840f, 0.630f},
        {0.620f, 0.800f, 1.000f}, {1.000f, 0.960f, 0.900f}, {1.000f, 0.940f, 0.820f},
        {0.860f, 0.940f, 1.000f},
    };
    int f = intOf(set, P_FILTER, 0);
    if (f < 0 || f > 6) f = 0;
    for (int i = 0; i < 3; ++i) p.filmFilter[i] = kFilters[f][i];

    p.projectorPower = valueOf(set, P_PROJ_POWER, 1.0f) * exp2f(valueOf(set, P_COMP, 0.f));
    p.printSaturation = valueOf(set, P_PRINT_SAT, 1.f);
    p.projectorLight[0] = valueOf(set, P_PROJ_R, 1.0f);
    p.projectorLight[1] = valueOf(set, P_PROJ_G, 1.0f);
    p.projectorLight[2] = valueOf(set, P_PROJ_B, 1.0f);
    p.outputBlack = valueOf(set, P_BLACK, 0.0f);
    p.blueYellow = valueOf(set, P_BLUYEL, 0.0f);
    p.developerCompetition = valueOf(set, P_DEVCOMP, 0.0f);
    p.midtoneExpansion = valueOf(set, P_MIDEXP, 0.18f);
    p.chromaExpansion = valueOf(set, P_CHREXP, 0.08f);
    p.bleachBias[0] = valueOf(set, P_BBR, 1.0f);
    p.bleachBias[1] = valueOf(set, P_BBG, 1.0f);
    p.bleachBias[2] = valueOf(set, P_BBB, 1.0f);

    // print-stage texture. Absent controls (CHROMA Light) read as off, and Sync
    // defaults on, so a Light render is the same pixels it always was.
    p.textureSync = intOf(set, P_TEX_SYNC, 1);
    const int prtHalOn = intOf(set, P_PRH_ON, 0);
    const int prtGrainOn = intOf(set, P_PRG_ON, 0);
    p.prtHalationAmount = prtHalOn
        ? valueOf(set, P_PRH_AMT, 0.3f) * (1.0f - std::min(1.0f, std::max(0.0f, p.antiHalation)))
        : 0.0f;
    p.prtHalationRadius = valueOf(set, P_PRH_RAD, 9.0f);
    p.prtHalationThreshold = valueOf(set, P_PRH_THR, 0.55f);
    p.prtHalationWeights[0] = labValueOf(set, P_PRH_WR, 1.0f);
    p.prtHalationWeights[1] = labValueOf(set, P_PRH_WG, 0.55f);
    p.prtHalationWeights[2] = labValueOf(set, P_PRH_WB, 0.25f);
    p.prtBleach = valueOf(set, P_PRT_BLEACH, 0.0f);
    p.prtGrain = prtGrainOn ? valueOf(set, P_PRG_AMT, 0.2f) : 0.0f;
    p.prtGrainSize = valueOf(set, P_PRG_SIZE, 0.8f);
    p.prtGrainDensity = labValueOf(set, P_PRG_DENS, 1.0f);
    p.prtGrainColour = valueOf(set, P_PRG_COL, 0.35f);
    p.prtSeed = intOf(set, P_PRG_SEED, 1);
    p.prtMtfAcutance = valueOf(set, P_PMTF_A, 0.0f);
    p.prtMtfSoftness = valueOf(set, P_PMTF_S, 0.0f);
    p.prtMtfRadius = valueOf(set, P_PMTF_R, 1.2f);

    p.grain *= grainGain;
    p.prtGrain *= grainGain;
    p.prtHalationAmount *= haloGain;
    const int wrapOn = intOf(set, P_WRAP_ON, 0);
    p.lightWrapAmount = wrapOn ? valueOf(set, P_WRAP_AMT, 0.25f) : 0.0f;
    p.lightWrapRadius = valueOf(set, P_WRAP_RAD, 28.0f);
    p.lightWrapThreshold = valueOf(set, P_HAL_THR, 0.55f);
    p.lightWrapColour[0] = valueOf(set, P_WRAP_R, 1.0f);
    p.lightWrapColour[1] = valueOf(set, P_WRAP_G, 0.85f);
    p.lightWrapColour[2] = valueOf(set, P_WRAP_B, 0.65f);

    // A monochrome stock has one emulsion, so its bleed is neutral. The engine
    // uses neutral weights there unless they are given, and the sliders would
    // otherwise tint a B&W frame red through both stages.
    if (stock.monochrome) {
        for (int i = 0; i < 3; ++i) {
            p.halationWeights[i] = 1.0f;
            p.prtHalationWeights[i] = 1.0f;
        }
    }

    float halationAmount = halationOn
        ? haloGain * valueOf(set, P_HAL_AMT, 0.3f) * (1.0f - std::min(1.0f, std::max(0.0f, p.antiHalation)))
        : 0.0f;
    const float halationRadius = valueOf(set, P_HAL_RAD, 9.0f);
    const float halationThreshold = valueOf(set, P_HAL_THR, 0.55f);

    const filmlab::Calibration cal = filmlab::calibrate(
        stock, p.contrast, p.push, p.devFog, p.printDensityTrimGlobal,
        p.layerGamma, p.layerDmax, p.layerSpeed, p.developerCompetition,
        p.negToeScale, p.negShoulderScale, p.negDminOffset,
        p.prtToeScale, p.prtShoulderScale, p.prtDminOffset);

    if (cube) return filmlab_cube::film(cubeBase,stock,cal,p,
                                          stage,transfer,outputEncoding,linearOutput);

    OfxImageClipHandle srcClip = nullptr, dstClip = nullptr;
    gEffect->clipGetHandle(instance, kOfxImageEffectSimpleSourceClipName, &srcClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &dstClip, nullptr);

    OfxPropertySetHandle srcImg = nullptr, dstImg = nullptr;
    OfxStatus s1 = gEffect->clipGetImage(srcClip, time, nullptr, &srcImg);
    OfxStatus s2 = gEffect->clipGetImage(dstClip, time, nullptr, &dstImg);
    if (s1 != kOfxStatOK || s2 != kOfxStatOK || !srcImg || !dstImg) {
        if (srcImg) gEffect->clipReleaseImage(srcImg);
        if (dstImg) gEffect->clipReleaseImage(dstImg);
        return gEffect->abort(instance) ? kOfxStatOK : kOfxStatFailed;
    }

    struct FrameImages {
        OfxPropertySetHandle src, dst;
        ~FrameImages() {
            gEffect->clipReleaseImage(src);
            gEffect->clipReleaseImage(dst);
        }
    } images{srcImg, dstImg};
    void *srcData = nullptr;
    void *dstData = nullptr;
    int srcRowBytes = 0, dstRowBytes = 0;
    gProp->propGetPointer(srcImg, kOfxImagePropData, 0, &srcData);
    gProp->propGetPointer(dstImg, kOfxImagePropData, 0, &dstData);
    gProp->propGetInt(srcImg, kOfxImagePropRowBytes, 0, &srcRowBytes);
    gProp->propGetInt(dstImg, kOfxImagePropRowBytes, 0, &dstRowBytes);

    OfxRectI srcBounds{}, dstBounds{};
    if (gProp->propGetIntN(srcImg, kOfxImagePropBounds, 4, &srcBounds.x1) != kOfxStatOK ||
        gProp->propGetIntN(dstImg, kOfxImagePropBounds, 4, &dstBounds.x1) != kOfxStatOK)
        return kOfxStatFailed;

    const int width = rw.x2 - rw.x1;
    const int height = rw.y2 - rw.y1;
    if (width <= 0 || height <= 0) {
        return kOfxStatOK;
    }
    const bool freezeGrain=intOf(set,P_FREEZE_GRAIN,0)!=0;
    filmlab::ElementFrame elementData{};
    const filmlab::ElementFrame *elementPass=nullptr;
    if(stage==FilmStage::Combined && gDepth>0 && intOf(set,"feEnabled",0)) {
        auto settings=elements::read(set);
        if(!settings.identity()) {
            double fps=24;
            OfxPropertySetHandle props=nullptr;
            if(gEffect->clipGetPropertySet && gEffect->clipGetPropertySet(srcClip,&props)==kOfxStatOK && props)
                gProp->propGetDouble(props,kOfxImageEffectPropFrameRate,0,&fps);
            elementData=filmlab::prepareElements(settings,time,std::isfinite(fps) && fps>0?fps:24,freezeGrain);
            elementPass=&elementData;
        }
        // Optical-only Film Elements and feGrain=0 leave both density grain
        // stages alone. FL_Grain mirrors the negative grain controls, so when
        // active it replaces p.grain only; print grain remains independent.
        routeElementGrain(p,settings);
        if(!intOf(set,"feHalo",1)) halationAmount=p.prtHalationAmount=0;
        if(!intOf(set,"feMTF",1)) p.mtfPressure=0;
        if(intOf(set,"feScale",0)) {
            p.grainSize*=width/3840.f;
            p.prtGrainSize*=width/3840.f;
            if(elementPass) elementData.grainSize*=width/3840.f;
        }
    }
    if (!freezeGrain) filmlab::animateGrain(p,time);
    const float scale = intOf(set, P_UHD, 0) ? width / 3840.f : 1.f;
    p.prtHalationRadius *= scale * reach;
    p.lightWrapRadius *= scale;
    p.mtfRadius *= scale;
    p.prtMtfRadius *= scale;
    p.diffusionRadius *= scale;
    const size_t pixels = (size_t)width * (size_t)height;
    if (pixels / (size_t)width != (size_t)height ||
        pixels > (std::numeric_limits<size_t>::max() / sizeof(float)) / 3)
        return kOfxStatErrMemory;
    const int srcBpp = channelsOf(srcImg);
    const int dstBpp = channelsOf(dstImg);
    const int srcDepth = depthOf(srcImg);
    const int dstDepth = depthOf(dstImg);
    if (srcDepth == 0 || dstDepth == 0 || srcBpp < 3 || dstBpp < 3 ||
        (stage != FilmStage::Combined &&
         (srcDepth != filmlab::kDepthFloat || dstDepth != filmlab::kDepthFloat))) {
        return kOfxStatErrUnsupported;
    }

    const auto containsWindow = [&rw](const OfxRectI &bounds) {
        return bounds.x1 <= rw.x1 && bounds.y1 <= rw.y1 &&
               bounds.x2 >= rw.x2 && bounds.y2 >= rw.y2;
    };
    if (!srcData || !dstData || !containsWindow(srcBounds) || !containsWindow(dstBounds)) {
        return kOfxStatFailed;
    }
    // A row stride smaller than the declared row would make every pixel read
    // or write cross into the next row (or past the buffer).
    const auto strideFits = [](int rowBytes, const OfxRectI &bounds, int bpp, int depth) {
        const long long rowPixels = (long long)bounds.x2 - bounds.x1;
        const long long minimum = rowPixels * bpp * depth;
        return rowBytes > 0 && (long long)rowBytes >= minimum;
    };
    if (!strideFits(srcRowBytes, srcBounds, srcBpp, srcDepth) ||
        !strideFits(dstRowBytes, dstBounds, dstBpp, dstDepth))
        return kOfxStatFailed;

    if (gEffect->abort(instance)) return kOfxStatOK;
    char *alphaMode = nullptr;
    gProp->propGetString(srcImg, kOfxImageEffectPropPreMultiplication, 0, &alphaMode);
    const bool premultiplied = srcBpp == 4 && alphaMode &&
                               std::strcmp(alphaMode, kOfxImagePreMultiplied) == 0;
    const bool hasAlpha = srcBpp == 4 && (!alphaMode || std::strcmp(alphaMode, kOfxImageOpaque) != 0);
    char *dstAlphaMode = nullptr;
    gProp->propGetString(dstImg, kOfxImageEffectPropPreMultiplication, 0, &dstAlphaMode);
    const bool multiplyOutput = dstBpp == 4 && dstAlphaMode &&
        std::strcmp(dstAlphaMode, kOfxImagePreMultiplied) == 0;
    auto decodeFrame = [&](float *buf) {
        auto readRows = [&](int first,int last) {
            for (int y = first; y < last; ++y) {
                const char *row = (const char *)srcData + (std::ptrdiff_t)(y + rw.y1 - srcBounds.y1) * srcRowBytes;
                for (int x = 0; x < width; ++x) {
                    const int i = (x + rw.x1 - srcBounds.x1) * srcBpp;
                    float rgb[3] = {readChan(row, i, srcDepth), readChan(row, i + 1, srcDepth),
                                    readChan(row, i + 2, srcDepth)};
                    if (premultiplied) {
                        const float alpha = readChan(row, i + 3, srcDepth);
                        for (float &v : rgb) v = alpha > 0.0f ? v / alpha : 0.0f;
                    }
                    if (!readsDensity && chart) {
                        const float u = (x + .5f) / width;
                        const float v = (y + .5f) / height;
                        const float dx = (u - .5f) * width, dy = (v - .5f) * height;
                        const float spot = fmaxf(1.f, width / 250.f);
                        const float level = chart == 1 ? .18f * exp2f(16.f * (u - .5f))
                            : chart == 2 ? (dx*dx + dy*dy <= spot*spot ? 8.f : .005f)
                            : .5f + .49f * cosf(1.570796327f * width * u*u);
                        for (int c = 0; c < 3; ++c) rgb[c] = level;
                    } else if (!readsDensity && testPattern) {
                        const float third = std::max(1.0f, width / 3.0f);
                        rgb[0] = rgb[1] = rgb[2] = (x < third) ? 0.09f
                                               : (x < 2.0f * third ? 0.18f : 0.36f);
                    } else if (!readsDensity) {
                        filmlab_cube::decode(rgb,transfer,p.spectral || p.naturalV1 || p.preserveNegatives);
                    }
                    // the engine folds a mono stock before any texture stage, so the
                    // spatial passes below see the folded value
                    if (!readsDensity) filmlab::foldMono(stock, rgb);
                    const size_t o = ((size_t)y * width + x) * 3;
                    buf[o] = rgb[0];
                    buf[o + 1] = rgb[1];
                    buf[o + 2] = rgb[2];
                }
            }

        };
        filmlab::runRows(width,height,readRows);
        return !gEffect->abort(instance);
    };
    auto outputFrame = [&](const float *buf) {
        if (gEffect->abort(instance)) return;
        auto write = [&](int y0, int y1) {
            for (int y = y0; y < y1; ++y) {
                char *outRow = (char *)dstData + (std::ptrdiff_t)(y + rw.y1 - dstBounds.y1) * dstRowBytes;
                const char *sourceRow = (const char *)srcData +
                    (std::ptrdiff_t)(y + rw.y1 - srcBounds.y1) * srcRowBytes;
                for (int x = 0; x < width; ++x) {
                    const float *q = &buf[((size_t)y * width + x) * 3];
                    const int i = (x + rw.x1 - dstBounds.x1) * dstBpp;
                    const int srcIndex = (x + rw.x1 - srcBounds.x1) * srcBpp;
                    const float alpha = hasAlpha && dstBpp == 4
                        ? readChan(sourceRow, srcIndex + 3, srcDepth) : 1.f;
                    float encoded[3];
                    if (transform) {
                        if (outputEncoding == 6) {
                            std::copy_n(q, 3, encoded);
                            filmlab::encodeWorking(encoded, 7);
                        } else filmlab::encodeTimeline(q, encoded, outputEncoding);
                        q = encoded;
                    }
                    const float factor = multiplyOutput ? alpha : 1.f;
                    for (int c = 0; c < 3; ++c)
                        writeChan(outRow, i + c, dstDepth, q[c] * factor);
                    if (dstBpp == 4) writeChan(outRow, i + 3, dstDepth, alpha);
                }
            }
        };

        filmlab::runRows(width,height,write);
    };
#ifdef FILMLAB_METAL
    if (pixels >= 65536 && filmlab::metalFrame(nullptr,width,height,rw.x1,rw.y1,stock,cal,p,!linearOutput,
            {halationAmount,halationThreshold,halationRadius*scale*reach,!readsDensity,elementPass,
             decodeFrame,outputFrame})) {
#if defined(__APPLE__)
        feedback.finish();
#endif
        return kOfxStatOK;
    }
#endif
    // Unsupported modes and failed commands restart from immutable host pixels.
    if (gEffect->abort(instance)) return kOfxStatOK;
    std::vector<float> buf(pixels * 3);
    // the look is blended against the source as it entered the chain, which only
    // the per-pixel pass has, so it is carried to the second pass when needed
    const bool blended = stage == FilmStage::Combined && p.amount < 1.0f && p.processingMode != 1;
    std::vector<float> blendSource;
    if (!decodeFrame(buf.data())) return kOfxStatOK;
    bool processed=false, projected=false;
    if (elementPass) filmlab::applyElements(buf,width,height,*elementPass);
    if (!readsDensity) {
        filmlab::halation(buf, height, width, halationAmount, halationThreshold, halationRadius * scale * reach,
                          stock.monochrome != 0, p.halationWeights, p.negSpread);
        // the wrap is the same bloom with a wider radius and a tint instead of
        // weights, so it runs here rather than in the per-pixel pass
        if (p.lightWrapAmount > 0.0f)
            filmlab::halation(buf, height, width, p.lightWrapAmount, p.lightWrapThreshold,
                              p.lightWrapRadius, stock.monochrome != 0, p.lightWrapColour);
        filmlab::applyMtf(buf, height, width, p.mtfAcutance * p.mtfPressure,
                          p.mtfSoftness * p.mtfPressure, p.mtfRadius);
    }

    auto work = [&](int y0, int y1) {
        for (int y = y0; y < y1; ++y) {
            for (int x = 0; x < width; ++x) {
                const size_t o = ((size_t)y * width + x) * 3;
                const float *q = &buf[o];
                filmlab::renderPixel(stock, cal, p, q[0], q[1], q[2], x + rw.x1, y + rw.y1,
                                     &buf[o], blended ? &blendSource[o] : nullptr);
            }
        }
    };

    if (gEffect->abort(instance)) return kOfxStatOK;
    // A partial mix also needs a second output containing the blend source.
#ifdef FILMLAB_METAL
    if ((!blended || filmlab::canProjectOnMetal(p)) && size_t(width) * height >= 65536 && p.processingMode != 3 &&
        p.processingMode != filmlab::kModeTechnicolorDRT) {
        const bool fuse = filmlab::canProjectOnMetal(p);
        processed = filmlab::metalPixels(buf.data(), width, height, rw.x1, rw.y1, stock, cal, p,
                                         fuse, !linearOutput);
        projected = processed && fuse;
    }
#endif
    if (!processed) {
        if (blended) blendSource.resize(buf.size());
        filmlab::runRows(width, height, work);
    }

    // second pass: the print's own halation needs neighbours, so it runs on the
    // whole frame, and the display tail lives with it
    if (gEffect->abort(instance)) return kOfxStatOK;
    if (!projected)
        filmlab::finishFrame(buf, height, width, p, stock,
                             blended ? &blendSource : nullptr, !linearOutput);

    outputFrame(buf.data());
#if defined(__APPLE__) && defined(FILMLAB_METAL)
    feedback.finish();
#endif

    return kOfxStatOK;
}

// ---------------------------------------------------------------- plumbing

static void setHost(OfxHost *host) {
    gHost = host;
    gProp = nullptr;
    gEffect = nullptr;
    gParam = nullptr;
    if (!host) return;
    gProp = (OfxPropertySuiteV1 *)host->fetchSuite(host->host, kOfxPropertySuite, 1);
    gEffect = (OfxImageEffectSuiteV1 *)host->fetchSuite(host->host, kOfxImageEffectSuite, 1);
    gParam = (OfxParameterSuiteV1 *)host->fetchSuite(host->host, kOfxParameterSuite, 1);
}

// Only switches update widget state. Slider drags never traverse the whole panel.
static void refreshControls(OfxParamSetHandle set, FilmStage stage, const char *changed = nullptr) {
    if (!set) return;
    if (!changed && stage == FilmStage::Combined && gDepth > 0) {
        const int choice = factoryRecipeIndex(intOf(set, "factoryLook", 0));
        factoryAvailability(set, choice > 0 && choice <= int(std::size(factoryLooks)));
    }
    // Split effects expose different controls. Skip the other panel's switches.
    auto matches = [&](const char *id) {
        return (!changed || !std::strcmp(changed, id)) &&
               (gDepth != 0 || lightControl(id)) &&
               (stage == FilmStage::Combined || stageParent(stage, id));
    };
    auto enable = [&](bool on, std::initializer_list<const char *> ids) {
        for (const char *id : ids) {
            if (gDepth == 0 && !lightControl(id)) continue;
            if (stage != FilmStage::Combined && !stageParent(stage, id)) continue;
            // The enable lists below contain only the static IDs defined above.
            if (gDepth != 2 && (id == P_HAL_WR || id == P_HAL_WG || id == P_HAL_WB ||
                                id == P_PRH_WR || id == P_PRH_WG || id == P_PRH_WB ||
                                id == P_GR_DENS || id == P_PRG_DENS)) continue;
            auto h = getParam(set, id);
            OfxPropertySetHandle props = nullptr;
            if (h && gParam->paramGetPropertySet(h, &props) == kOfxStatOK && props)
                gProp->propSetInt(props, kOfxParamPropEnabled, 0, chroma::availability(true,false,on)==chroma::State::Active);
        }
    };
    if (stage==FilmStage::Combined && gDepth>0 &&
        (!changed || !std::strncmp(changed,"fe",2))) {
        const bool master=intOf(set,"feEnabled",0)!=0;
        auto active=[&](const char *id){return master && intOf(set,id,0)!=0;};
        auto hasMarks=active("feDustOn")||active("feHairOn");
        for (const auto &c:elements::controls) {
            if (c.lo==c.hi) enable(master,{c.id});
        }
        enable(active("feCAOn"),{"feCA","feDirection"});
        enable(active("feBlurOn"),{"feBlur","feRadius"});
        enable(active("feLensOn"),{"feLens"});
        enable(active("feVignetteOn"),{"feVignette","feVigCentreX","feVigCentreY","feVigRadius","feVigFeather","feVigAspect"});
        enable(active("feBorderOn"),{"feBorder"});
        enable(active("feWeaveOn"),{"feWeave","feHz"});
        enable(active("feFlickerOn"),{"feFlicker","feRate"});
        enable(active("feDustOn"),{"feDust"});
        enable(active("feHairOn"),{"feHair"});
        enable(hasMarks,{"feSize","feOpacity","feHold"});
        enable(hasMarks||active("feWeaveOn")||active("feFlickerOn"),{"feSeed"});
        enable(active("feReframeOn"),{"feZoom","feX","feY","feRotation"});
    }
    if (stage != FilmStage::NegativeSpace && (matches(P_NEG_STOCK) || matches(P_PRINT_STOCK) || matches(P_MODE) || matches(P_SPLIT_PROCESS))) {
        if (stage!=FilmStage::Print) syncFamilyView(set, stage);
        showStockPair(set);
        const int n = intOf(set, P_NEG_STOCK, 3);
        const int mode=stage==FilmStage::Combined ? combinedMode(intOf(set,P_MODE,0),n) : splitProcess(intOf(set,P_SPLIT_PROCESS,0));
        const bool transfer=mode>=filmlab::kModeThreeStrip;
        enable(!transfer && n >= 0 && n < int(std::size(kCanPrint)) && kCanPrint[n], {P_PRINT_STOCK});
        auto hide=[&](const char *id,bool hidden) {
            auto h=getParam(set,id);
            OfxPropertySetHandle props=nullptr;
            if (h && gParam->paramGetPropertySet(h,&props)==kOfxStatOK && props)
                gProp->propSetInt(props,kOfxParamPropSecret,0,hidden);
        };
        if (gDepth>0) {
            // Dynamic enabling for transfer controls matching Premiere behavior:
            // Process 1 (Stock chain, mode 0): All disabled
            // Process 2 (TwoStrip, mode 7): Record1, Record2, TransferDensity, TransferChroma enabled; Record3 disabled
            // Process 3 (ThreeStrip, mode 6): All 5 enabled
            // Process 4 (Process III, mode 8): Record1, Record2, TransferDensity, TransferChroma enabled; Record3 disabled
            // Process 5 (Process IV, mode 9): All 5 enabled
            const bool isTransferMode = transfer && mode!=filmlab::kModeTechnicolorDRT;
            const bool isTwoStrip = (mode == filmlab::kModeTwoStrip);
            const bool isThreeStrip = (mode == filmlab::kModeThreeStrip);
            const bool isProcessIII = (mode == filmlab::kDyeIII);
            const bool isProcessIV = (mode == filmlab::kDyeIV);
            
            for (auto id : transferIds) {
                if (!stageParent(stage, id)) continue;
                
                bool enabled = false;
                bool hidden = false;
                if (isTransferMode) {
                    // Process 3 (ThreeStrip): all enabled, visible
                    // Process 4 (Process III): Record3 disabled, hidden
                    // Process 5 (Process IV): all enabled, visible
                    if (id == recordIds[2]) { // Record3
                        enabled = isThreeStrip || isProcessIV;
                        hidden = !(isThreeStrip || isProcessIV); // Hidden for Process III
                    } else {
                        // Record1, Record2, TransferDensity, TransferChroma
                        enabled = true;
                        hidden = false;
                    }
                } else {
                    // Stock chain (Process 1): all disabled and hidden
                    // TwoStrip (Process 2): Record3 disabled/hidden, others enabled/visible
                    if (isTwoStrip) {
                        if (id == recordIds[2]) { // Record3
                            enabled = false;
                            hidden = true;
                        } else {
                            enabled = true;
                            hidden = false;
                        }
                    } else {
                        // Stock chain: all disabled and hidden
                        enabled = false;
                        hidden = true;
                    }
                }
                enable(enabled, {id});
                hide(id, hidden);
            }
        }
        if (stage==FilmStage::Negative || stage==FilmStage::Print) {
            const char *group=stage==FilmStage::Negative ? "negativeDevelopment" : "printStockGroup";
            for (const auto &page:stagePages(stage)) {
                if (strcmp(page.name,group)) continue;
                for (auto id:page.controls)
                    if (id!=P_SPLIT_PROCESS && id!=P_TRANSFER_DENSITY && id!=P_TRANSFER_CHROMA &&
                        id!=P_PRESET && id!=P_NEG_STOCK && id!=P_CONTRAST) hide(id,transfer);
            }
            hide("filmBrowser",transfer);
        }
        if (stage==FilmStage::Negative) hide(P_NEG_STOCK,transfer);
        if (stage==FilmStage::Print) {
            hide("printNegativeCalibration",transfer);
            hide(P_SEPARATION,transfer);
            hide(P_PRINT_PUSH,transfer);
        }
    }
    if (stage==FilmStage::Print && matches(P_TEX_SYNC))
        enable(!intOf(set,P_TEX_SYNC,1),{P_TEX_FORMAT,P_REACH,P_GRAIN_GAIN,P_HALO_GAIN});
    if (stage != FilmStage::Negative && (matches(P_NATURAL) || matches(P_OUTPUT))) {
        const int output = intOf(set, P_OUTPUT, 0);
        const bool natural = intOf(set, P_NATURAL, 0);
        enable(!natural, {P_HIGHSOFT});
        enable(natural && (output == 0 || output == 2 || output == 3), {P_NAT_SHOULDER, P_SKIN_BALANCE, P_SHADOW_DETAIL});
    }
    if (matches(P_IN_RANGE) || matches(P_TG_RANGE)) {
        const bool mapping=valueOf(set,P_IN_RANGE,0)>0 && valueOf(set,P_TG_RANGE,0)>0;
        enable(mapping,{P_PIVOT,P_SAT_AWARE});
    }
    if (matches(P_DNS)) enable(intOf(set, P_DNS, 0), {P_SEPARATION});
    if (matches(P_HAL_ON) || matches(P_WRAP_ON))
        enable(intOf(set,P_HAL_ON,0) || intOf(set,P_WRAP_ON,0), {P_HAL_THR});
    if (matches(P_HAL_ON))
        enable(intOf(set, P_HAL_ON, 1), {P_HAL_AMT,P_HAL_RAD,P_HAL_WR,P_HAL_WG,P_HAL_WB, P_NEG_SPREAD_R, P_NEG_SPREAD_G, P_NEG_SPREAD_B});
    if (matches(P_WRAP_ON))
        enable(intOf(set, P_WRAP_ON, 0), {P_WRAP_AMT,P_WRAP_RAD,P_WRAP_R,P_WRAP_G,P_WRAP_B});
    if (matches(P_GR_ON))
        enable(intOf(set, P_GR_ON, 1), {P_GR_AMT,P_GR_SIZE,P_GR_DENS,P_GRAINCOL,P_SEED, P_NEG_MIX_R, P_NEG_MIX_G, P_NEG_MIX_B});
    if (stage==FilmStage::Print && matches(P_OUTPUT) && getParam(set, P_PRINT_LINEAR))
        enable(intOf(set, P_OUTPUT, 0) == 0, {P_PRINT_LINEAR});
    if ((matches(P_TEX_SYNC) || matches(P_PRH_ON) || matches(P_PRG_ON)) && getParam(set, P_TEX_SYNC)) {
        const bool separate = !intOf(set, P_TEX_SYNC, 1);
        enable(separate, {P_PRH_ON,P_PRG_ON,P_PRG_GAUGE,P_PMTF_A,P_PMTF_S,P_PMTF_R});
        enable(separate && intOf(set,P_PRH_ON,1), {P_PRH_AMT,P_PRH_RAD,P_PRH_THR,P_PRH_WR,P_PRH_WG,P_PRH_WB, P_PRINT_SPREAD_R, P_PRINT_SPREAD_G, P_PRINT_SPREAD_B});
        enable(separate && intOf(set,P_PRG_ON,1), {P_PRG_AMT,P_PRG_SIZE,P_PRG_DENS,P_PRG_COL,P_PRG_SEED, P_PRINT_MIX_R, P_PRINT_MIX_G, P_PRINT_MIX_B});
    }
}


static OfxStatus commonEntry(const char *action, const void *handle, OfxPropertySetHandle inArgs,
                             OfxPropertySetHandle outArgs, FilmStage stage = FilmStage::Combined) {
    if (!action) return kOfxStatErrBadHandle;
    OfxImageEffectHandle instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionLoad) == 0) return kOfxStatOK;
        if (std::strcmp(action, kOfxActionUnload) == 0) return kOfxStatOK;
        if (!gProp || !gEffect || !gParam) return kOfxStatErrUnsupported;
        if (std::strcmp(action, kOfxActionDescribe) == 0) return describe(instance, stage);
        if (std::strcmp(action, kOfxActionCreateInstance) == 0) {
            OfxParamSetHandle set = nullptr;
            gEffect->getParamSet(instance, &set);
            if (stage == FilmStage::NegativeSpace) updateContextStatus(set);
            else {
                const int old = intOf(set, "stock", kLegacyCount);
                if (old >= 0 && old < kLegacyCount) {
                    setIfExists(set, P_NEG_STOCK, kStockMenus[old][0]);
                    setIfExists(set, P_PRINT_STOCK, kStockMenus[old][1]);
                    setIfExists(set, "stock", kLegacyCount);
                }
                refreshControls(set, stage);
            }
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDestroyInstance) == 0) {
#if defined(__APPLE__) && defined(FILMLAB_METAL)
            liveStock::stop(instance);
#endif
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return describeInContext(instance, stage);
        if (std::strcmp(action, kOfxImageEffectActionRender) == 0) return render(instance, inArgs, stage);
        if (std::strcmp(action, kOfxImageEffectActionGetClipPreferences) == 0) {
            // Static input still requires a fresh procedural field each frame.
            if (stage!=FilmStage::NegativeSpace)
                gProp->propSetInt(outArgs,kOfxImageEffectFrameVarying,0,1);
            gProp->propSetString(outArgs, kOfxImageEffectPropPreMultiplication, 0, kOfxImageUnPreMultiplied);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            char *changedName = nullptr;
            if (gProp->propGetString(inArgs, kOfxPropName, 0, &changedName) == kOfxStatOK && changedName) {
                const char *name = changedName;
                OfxParamSetHandle set = nullptr;
                if (gEffect->getParamSet(instance, &set) != kOfxStatOK || !set) return kOfxStatFailed;
                if (filmlab_cube::requested(inArgs)) return render(instance,inArgs,stage,true);
                if (stage == FilmStage::NegativeSpace) {
                    if (!strcmp(name,P_FNWS_CHAIN_POSITION)) updateContextStatus(set);
                    return kOfxStatOK;
                }
                if (!strcmp(name, "factoryLook")) {
                    const bool deep = stage == FilmStage::Combined && gDepth > 0;
                    if (!factoryUserEdit(inArgs)) return kOfxStatOK;
                    const int recipe = workflowIndex(set, deep);
                    if (recipe > 0) {
                        applyWorkflow(set, recipe, stage, deep);
                        refreshControls(set, stage);
                        return kOfxStatOK;
                    }
                    if (!deep) return kOfxStatOK;
                }
                if (!strncmp(name,"stockView",9)) {
                    char *reason=nullptr;
                    const int f=intOf(set,"stockFamily",0);
                    if (f<=0 || f>=int(std::size(familyViews)) || strcmp(name,familyViews[f]) ||
                        gProp->propGetString(inArgs,kOfxPropChangeReason,0,&reason)!=kOfxStatOK ||
                        !reason || strcmp(reason,kOfxChangeUserEdited)) return kOfxStatReplyDefault;
                    const int row=intOf(set,name,0);
                    const auto indices=familyIndices(f);
                    if (row>0 && row<=int(indices.size())) {
                        const int n=indices[row-1];
                        setIfExists(set,P_NEG_STOCK,n);
                        if (stage==FilmStage::Combined) syncStockMode(set,n);
                        markStock(kNegativeInfo[n],false);
                        if (gDepth>0) stockMessage(set,"");
                    }
                    refreshControls(set,stage,P_NEG_STOCK);
                    return kOfxStatOK;
                }
                if (!strcmp(name,"stockEvidence") || !strcmp(name,"stockResult") || !strcmp(name,"stockCandidate")) return kOfxStatReplyDefault;
                const bool filter=!strcmp(name,"stockFamily") || !strcmp(name,"stockQuery") ||
                    !strcmp(name,"stockMaker") || !strcmp(name,"stockScope");
                const bool browse=!strcmp(name,"stockBrowseNeg") || !strcmp(name,"stockBrowsePrint");
                const bool star=!strcmp(name,"stockStar");
                if (filter || browse || star || !strcmp(name,"stockClear") ||
                    !strcmp(name,"stockFindNeg") || !strcmp(name,"stockFindPrint")) {
                    char *reason=nullptr;
                    if (gProp->propGetString(inArgs,kOfxPropChangeReason,0,&reason)!=kOfxStatOK ||
                        !reason || strcmp(reason,kOfxChangeUserEdited)) return kOfxStatReplyDefault;
                    if (!strcmp(name,"stockClear")) {
                        for (auto key : {"stockFamily","stockMaker","stockScope"}) setIfExists(set,key,0);
                        if (auto h=getParam(set,"stockQuery")) gParam->paramSetValue(h,"");
                    }
                    if (filter || !strcmp(name,"stockClear")) {
                        if (stage!=FilmStage::Print) syncFamilyView(set, stage);
                        if (getParam(set,"stockCandidate")) {
                            const bool print=stage==FilmStage::Print || stockText(set,"stockCandidate").rfind("P · ",0)==0;
                            stockMessage(set,"");
                            if (filter) {
                                searchStock(set,print,true,false,true);
                                if (stockText(set,"stockCandidate").find("No match")==0)
                                    searchStock(set,!print,true,false,true);
                            }
                        }
                        showStockPair(set);
                    } else {
                        const bool print=!strcmp(name,"stockFindPrint") || !strcmp(name,"stockBrowsePrint") ||
                            (star && stockText(set,"stockCandidate").rfind("P · ",0)==0);
                        if (searchStock(set,print,browse,star)) {
                            if (!print && stage==FilmStage::Combined) syncStockMode(set,intOf(set,P_NEG_STOCK,2));
                            refreshControls(set,stage);
                        }
                    }
                    return kOfxStatOK;
                }
                char *editReason=nullptr;
                if (stage==FilmStage::Combined && gDepth>0 &&
                    gProp->propGetString(inArgs,kOfxPropChangeReason,0,&editReason)==kOfxStatOK &&
                    editReason && !strcmp(editReason,kOfxChangeUserEdited) && factoryChange(set,name)) {
                    refreshControls(set,stage);
                    return kOfxStatOK;
                }
                if (stage == FilmStage::Combined && !std::strcmp(name, P_REFERENCE)) {
                    char *reason = nullptr;
                    if (gProp->propGetString(inArgs,kOfxPropChangeReason,0,&reason) != kOfxStatOK ||
                        !reason || std::strcmp(reason,kOfxChangeUserEdited)) return kOfxStatReplyDefault;
                    const bool grouped = gParam->paramEditBegin && gParam->paramEditEnd &&
                        gParam->paramEditBegin(set,"250D / 2383 reference") == kOfxStatOK;
                    for (const char *id : {P_PRESET,P_PRINT_STOCK,P_DNS,P_EXPOSURE,P_PUSH,P_PRINT_PUSH,
                            P_BLEACH,P_PRT_BLEACH,P_MIDEXP,P_CHREXP,P_HAL_ON,P_PRH_ON,P_WRAP_ON,
                            P_MODE,P_PRPOWER,P_SKIN_BALANCE,P_SHADOW_DETAIL})
                        setIfExists(set,id,0);
                    setIfExists(set,P_LINEAR,5);
                    setIfExists(set,P_OUTPUT,3);
                    setIfExists(set,P_NEG_STOCK,2);
                    for (const char *id : {P_AMOUNT,P_NATURAL,P_SATURATION}) setIfExists(set,id,1);
                    for (const char *id : {P_PP_R,P_PP_G,P_PP_B}) setIfExists(set,id,25);
                    setIfExists(set,P_COMP,-1.10);
                    setIfExists(set,P_CONTRAST,1.25);
                    setIfExists(set,P_PRINT_SAT,.83);
                    setIfExists(set,P_NAT_SHOULDER,.23);
                    if (grouped) gParam->paramEditEnd(set);
                    refreshControls(set,stage);
                    return kOfxStatOK;
                }
                if (!std::strcmp(name, P_RESET_TRIMS)) {
                    char *reason = nullptr;
                    if (gProp->propGetString(inArgs, kOfxPropChangeReason, 0, &reason) != kOfxStatOK ||
                        !reason || std::strcmp(reason, kOfxChangeUserEdited)) return kOfxStatReplyDefault;
                    const bool grouped = gParam->paramEditBegin && gParam->paramEditEnd &&
                        gParam->paramEditBegin(set, "Reset CHROMA trims") == kOfxStatOK;
                    // P1-5: Reset transfer block uniformly across all depths (not just gDepth>0)
                    for (auto id:transferIds) if (stageParent(stage,id)) setIfExists(set,id,id==P_TRANSFER_CHROMA ? 1. : 0.);
                    for (const char *id : {P_CHART, P_SEPARATION, P_HALO_GAIN, P_REACH, P_GRAIN_GAIN, P_PRINT_PUSH,
                            P_NEG_MIX_R, P_NEG_MIX_G, P_NEG_MIX_B, P_NEG_SPREAD_R, P_NEG_SPREAD_G, P_NEG_SPREAD_B,
                            P_NEG_INTERACTION_R, P_NEG_INTERACTION_G, P_NEG_INTERACTION_B,
                            P_PRINT_MIX_R, P_PRINT_MIX_G, P_PRINT_MIX_B, P_PRINT_SPREAD_R, P_PRINT_SPREAD_G,
                            P_PRINT_SPREAD_B, P_PRINT_INTERACTION_R, P_PRINT_INTERACTION_G, P_PRINT_INTERACTION_B})
                        if (stageParent(stage, id)) setIfExists(set, id, 0.);
                    if (grouped) gParam->paramEditEnd(set);
                    refreshControls(set, stage);
                    return kOfxStatOK;
                }
                const bool stockButton = !std::strcmp(name, P_OPEN_STOCK);
                if (stockButton || !std::strcmp(name, P_OPEN_TEXTURES)) {
                    char *reason = nullptr;
                    if (gProp->propGetString(inArgs, kOfxPropChangeReason, 0, &reason) != kOfxStatOK ||
                        !reason || std::strcmp(reason, kOfxChangeUserEdited)) return kOfxStatReplyDefault;
                    const int selected = selectedStock(set, stage);
                    if (selected < 0 || selected >= kStockCount) return kOfxStatFailed;
                    std::string live;
#if defined(__APPLE__) && defined(FILMLAB_METAL)
                    if(stockButton) live=liveStock::start(instance,set,stage,selected);
#endif
                    if(filmlab::launchEditor(stockButton,stage==FilmStage::Print,kStockKeys[selected],live))
                        return kOfxStatOK;
#if defined(__APPLE__) && defined(FILMLAB_METAL)
                    if(stockButton) liveStock::stop(instance);
#endif
                    return kOfxStatFailed;
                }
                if (!std::strcmp(name, P_NEG_STOCK) && stage != FilmStage::Print) {
                    // Only a deliberate menu change loads texture defaults.
                    // Preset application, animation and project restore keep authored values.
                    char *reason = nullptr;
                    const int n = intOf(set, P_NEG_STOCK, 2);
                    const bool isProcess = (n == kProcessThreeStripIdx || n == kProcessTwoStripIdx);
                    const bool userEdited = gProp->propGetString(inArgs, kOfxPropChangeReason, 0, &reason) == kOfxStatOK &&
                        reason && !std::strcmp(reason, kOfxChangeUserEdited);
                    if (userEdited && stage==FilmStage::Combined) syncStockMode(set,n);
                    const int selected = selectedStock(set, stage);
                    if (!isProcess && selected >= 0 && selected < kStockCount && userEdited) {
                        setIfExists(set, P_GR_AMT, double(kStocks[selected].grain));
                        setIfExists(set, P_HAL_AMT, double(kStocks[selected].halation));
                        if (stage == FilmStage::Combined && intOf(set, P_TEX_SYNC, 1))
                            mirrorTextures(set);
                    }
                } else if (!std::strcmp(name, P_MODE) && stage == FilmStage::Combined) {
                    char *reason = nullptr;
                    if (gProp->propGetString(inArgs, kOfxPropChangeReason, 0, &reason) == kOfxStatOK &&
                        reason && !std::strcmp(reason, kOfxChangeUserEdited)) {
                        const int mode = intOf(set, P_MODE, 0);
                        const int n = intOf(set, P_NEG_STOCK, 2);
                        if (mode == 4 && n != kProcessThreeStripIdx) setIfExists(set, P_NEG_STOCK, kProcessThreeStripIdx);
                        else if (mode == 5 && n != kProcessTwoStripIdx) setIfExists(set, P_NEG_STOCK, kProcessTwoStripIdx);
                        else if (mode < 4 && (n == kProcessThreeStripIdx || n == kProcessTwoStripIdx))
                            setIfExists(set, P_NEG_STOCK, 2);
                    }
                } else if (std::strcmp(name, P_PRESET) == 0) {
                    if (!factoryUserEdit(inArgs)) return kOfxStatOK;
                    const int index=intOf(set,P_PRESET,0);
                    if(index<kPresetCount) applyPreset(set,index,stage);
                    else {
                        char *reason=nullptr;
                        if(gProp->propGetString(inArgs,kOfxPropChangeReason,0,&reason)==kOfxStatOK &&
                           reason && !strcmp(reason,kOfxChangeUserEdited)) {
                            if(stage==FilmStage::Combined && gDepth>0 && elements::apply(set,index))
                                setIfExists(set,P_PRESET,0);
                            else personal::apply(set,index,stage);
                        }
                    }
                } else if (!strcmp(name,P_GAUGE) || !strcmp(name,P_PRG_GAUGE) ||
                           !strcmp(name,P_HAL_GAUGE) || !strcmp(name,P_TEX_FORMAT)) {
                    // Loading a preset or scrubbing a keyframe must not reseed authored trims.
                    // P1-4: Also skip gauge reapplication during preset load (gPresetLoading flag).
                    char *reason=nullptr;
                    const int index=intOf(set,name,0);
                    if (index>0 && index<int(std::size(gauges)) &&
                        !isPresetLoading() &&
                        gProp->propGetString(inArgs,kOfxPropChangeReason,0,&reason)==kOfxStatOK &&
                        reason && !strcmp(reason,kOfxChangeUserEdited)) {
                        const auto &g=gauges[index];
                        const bool all=!strcmp(name,P_TEX_FORMAT);
                        const bool grouped=gParam->paramEditBegin && gParam->paramEditEnd &&
                            gParam->paramEditBegin(set,"Apply texture format")==kOfxStatOK;
                        if (all || !strcmp(name,P_GAUGE)) {
                            setIfExists(set,P_GR_SIZE,g.size);
                            setIfExists(set,P_GR_AMT,g.grain);
                            setIfExists(set,P_GR_ON,1);
                        }
                        if (all || !strcmp(name,P_PRG_GAUGE)) {
                            setIfExists(set,P_PRG_SIZE,g.size);
                            setIfExists(set,P_PRG_AMT,g.grain);
                            setIfExists(set,P_PRG_ON,1);
                        }
                        if (all || !strcmp(name,P_HAL_GAUGE)) {
                            setIfExists(set,P_HAL_RAD,g.radius);
                            setIfExists(set,P_HAL_AMT,g.halo);
                            setIfExists(set,P_HAL_ON,1);
                        }
                        if (all) {
                            setIfExists(set,P_PRH_RAD,g.radius);
                            setIfExists(set,P_PRH_AMT,g.halo);
                            setIfExists(set,P_PRH_ON,1);
                            for (auto id : {P_MTF_S,P_PMTF_S}) setIfExists(set,id,g.soft);
                            for (auto id : {P_MTF_A,P_PMTF_A}) setIfExists(set,id,g.acutance);
                        }
                        if (grouped) gParam->paramEditEnd(set);
                    }
                } else if ((std::strcmp(name, P_GANG) == 0 || std::strcmp(name, P_PP_R) == 0 ||
                            std::strcmp(name, P_PP_G) == 0 || std::strcmp(name, P_PP_B) == 0) &&
                           intOf(set, P_GANG, 0)) {
                    const float points = valueOf(set, std::strcmp(name, P_GANG) == 0 ? P_PP_R : name, 25.f);
                    for (auto id : {P_PP_R, P_PP_G, P_PP_B})
                        if (valueOf(set, id, 25.f) != points) setIfExists(set, id, double(points));
                } else if (std::strcmp(name, P_TEX_SYNC) == 0) {
                    // switching Sync on pulls the print block onto the negative's
                    // values, so the sliders show what is actually being applied
                    if (stage == FilmStage::Combined && intOf(set, P_TEX_SYNC, 1))
                        mirrorTextures(set);
                } else if (stage == FilmStage::Combined && isNegTextureControl(name) &&
                           intOf(set, P_TEX_SYNC, 1)) {
                    mirrorTextures(set, name);
                }
                const bool batch = !strcmp(name,P_PRESET) || !strcmp(name,P_TEX_FORMAT) ||
                    !strcmp(name,P_GAUGE) || !strcmp(name,P_HAL_GAUGE) || !strcmp(name,P_PRG_GAUGE);
                refreshControls(set, stage, batch ? nullptr : name);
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

struct StagePreset {
    const char *label;
    std::vector<std::pair<const char *, double>> values;
};

static void defineStagePresets(OfxParamSetHandle set, const char *id,
                                const std::vector<StagePreset> &presets) {
    std::vector<const char *> names = {"Custom", "Reset"};
    for (const auto &preset : presets) names.push_back(preset.label);
    defineChoice(set, id, "Preset", static_cast<int>(names.size()), names.data());
}

static int selectedStagePreset(OfxParamSetHandle set, OfxPropertySetHandle in, const char *id,
                               size_t count) {
    char *name = nullptr;
    if (!in || gProp->propGetString(in, kOfxPropName, 0, &name) != kOfxStatOK ||
        !name || !factoryUserEdit(in)) return 0;
    if (!strcmp(name, "factoryLook")) {
        const int index = workflowIndex(set, false);
        if (index > 0 && size_t(index) <= count + 1) {
            setIfExists(set, id, index);
            return index;
        }
        return 0;
    }
    if (strcmp(name, id)) return 0;
    const int selected = intOf(set, id, 0);
    return selected > 0 && static_cast<size_t>(selected - 1) <= count ? selected : 0;
}

#include "filmlab_lens.h"
#include "filmlab_lookdev_ofx.h"
#include "filmlab_diffusion.h"

static OfxStatus entryLight(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 0;
    return commonEntry(a, h, i, o);
}
static OfxStatus entryStudio(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 1;
    return commonEntry(a, h, i, o);
}
static OfxStatus entryLab(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 2;
    return commonEntry(a, h, i, o);
}

static OfxStatus entryNegative(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 2;
    return commonEntry(a, h, i, o, FilmStage::Negative);
}
static OfxStatus entryPrint(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 2;
    return commonEntry(a, h, i, o, FilmStage::Print);
}

static OfxStatus entryNegativeSpace(const char *a, const void *h, OfxPropertySetHandle i, OfxPropertySetHandle o) {
    gDepth = 3;
    return commonEntry(a, h, i, o, FilmStage::NegativeSpace);
}

#include "filmlab_preset_io.h"

static OfxPlugin gPlugins[] = {
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.light", 1, 0, setHost, filmlab_presets::entry<0, entryLight>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx", 1, 0, setHost, filmlab_presets::entry<1, entryStudio>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.lab", 1, 0, setHost, filmlab_presets::entry<2, entryLab>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.lens", 1, 0, setHost, filmlab_presets::entry<3, entryLens>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.lookdev", 1, 0, setHost, filmlab_presets::entry<4, entryLookDev>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.negative", 1, 0, setHost, filmlab_presets::entry<5, entryNegative>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.print", 1, 0, setHost, filmlab_presets::entry<6, entryPrint>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.diffusion", 1, 0, setHost, filmlab_presets::entry<7, entryDiffusion>},
    {kOfxImageEffectPluginApi, 1, "com.filmlab.ofx.negative_space", 1, 0, setHost, filmlab_presets::entry<8, entryNegativeSpace>},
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
