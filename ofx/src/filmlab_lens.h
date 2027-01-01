#pragma once

#include <array>
#include <cstddef>

// Included by filmlab_ofx.cpp after the common OFX utilities.
namespace filmlab_lens {

#ifndef CHROMA_OPTICS_ONLY
constexpr char kSource[] = kOfxImageEffectSimpleSourceClipName;
#endif

// Lens and Diffusion share a compact menu. Look Development reserves
// indices 2–4 for its existing transfer-only modes.
constexpr int opticalWorkingMode(int index) {
    return index == 1 ? 1 : (index >= 2 && index <= 4 ? index + 3 : 0);
}

struct Settings {
    int workingMode = 0;
    float mix = 1.0f;
    float centreX = 0.0f, centreY = 0.0f;
    float zoom = 1.0f;
    float distortion = 0.0f, outerDistortion = 0.0f, aberration = 0.0f;
    float vignette = 0.0f, castRed = 0.0f, castBlue = 0.0f;
    float coma = 0.0f, bokeh = 0.0f, swirl = 0.0f;
    float defocus = 0, stretch = 1, catEye = 0, highlights = 0, detail = 0, autoFit = 0;
    float fringe = 0.0f, fringeThreshold = 0.55f, fringeRadius = 0.25f, fringeTint = 1.0f;
    float contrastLow = 0.0f, contrastMid = 0.0f, contrastHigh = 0.0f;
    float bloom = 0.0f, bloomThreshold = 1.0f, bloomRadius = 1.0f;

    bool identity() const {
        return mix == 0.0f ||
            (zoom == 1.0f && distortion == 0.0f && outerDistortion == 0.0f &&
             aberration == 0.0f && vignette == 0.0f && castRed == 0.0f && castBlue == 0.0f &&
             coma == 0.0f && bokeh == 0.0f && defocus == 0.0f && fringe == 0.0f && bloom == 0.0f &&
             contrastLow == 0.0f && contrastMid == 0.0f && contrastHigh == 0.0f);
    }
};

struct Control {
    const char *name;
    const char *label;
    float Settings::*member;
    float initial, minimum, maximum, increment;
};

constexpr Control kControls[] = {
    {"lensMix", "Lens blend", &Settings::mix, 1, 0, 1, .01f},
    {"lensCentreX", "Optical centre X", &Settings::centreX, 0, -1, 1, .01f},
    {"lensCentreY", "Optical centre Y", &Settings::centreY, 0, -1, 1, .01f},
    {"lensZoom", "Frame scale", &Settings::zoom, 1, .5f, 2, .01f},
    {"lensDistortion", "Radial distortion", &Settings::distortion, 0, -.5f, .5f, .01f},
    {"lensOuterDistortion", "Outer distortion", &Settings::outerDistortion, 0, -.5f, .5f, .01f},
    {"lensAberration", "Lateral colour separation (%)", &Settings::aberration, 0, -2, 2, .01f},
    {"lensVignette", "Edge exposure (stops)", &Settings::vignette, 0, -4, 2, .05f},
    {"lensCastRed", "Edge red (stops)", &Settings::castRed, 0, -1, 1, .01f},
    {"lensCastBlue", "Edge blue (stops)", &Settings::castBlue, 0, -1, 1, .01f},
    {"lensComa", "Highlight coma (%)", &Settings::coma, 0, 0, 2, .01f},
    {"lensBokeh", "Edge bokeh radius (%)", &Settings::bokeh, 0, 0, 3, .01f},
    {"lensSwirl", "Bokeh swirl", &Settings::swirl, 0, -1, 1, .01f},
    {"lensDefocus", "Full-frame defocus (%)", &Settings::defocus, 0, 0, 2, .01f},
    {"lensStretch", "Aperture aspect ratio", &Settings::stretch, 1, .5f, 2, .01f},
    {"lensCatEye", "Cat-eye compression", &Settings::catEye, 0, 0, 1, .01f},
    {"lensHighlights", "Bokeh highlight emphasis", &Settings::highlights, 0, 0, 1, .01f},
    {"lensDetail", "Aperture detail", &Settings::detail, 0, 0, 2, 1},
    {"lensFit", "Distortion crop compensation", &Settings::autoFit, 0, 0, 1, .01f},
    {"lensFringe", "Highlight fringe amount", &Settings::fringe, 0, 0, 1, .01f},
    {"lensFringeThreshold", "Fringe threshold (linear)", &Settings::fringeThreshold, .55f, 0, 8, .05f},
    {"lensFringeRadius", "Fringe radius (%)", &Settings::fringeRadius, .25f, .05f, 2, .05f},
    {"lensFringeTint", "Fringe tint (green to magenta)", &Settings::fringeTint, 1, -1, 1, .01f},
    {"lensContrastLow", "Low-frequency contrast", &Settings::contrastLow, 0, -1, 1, .01f},
    {"lensContrastMid", "Mid-frequency contrast", &Settings::contrastMid, 0, -1, 1, .01f},
    {"lensContrastHigh", "High-frequency contrast", &Settings::contrastHigh, 0, -1, 1, .01f},
    {"lensBloom", "Bloom amount", &Settings::bloom, 0, 0, 1, .01f},
    {"lensBloomThreshold", "Bloom threshold (linear)", &Settings::bloomThreshold, 1, 0, 8, .05f},
    {"lensBloomRadius", "Bloom radius (%)", &Settings::bloomRadius, 1, .05f, 5, .05f},
};

// Optical character presets. Lens names identify the reference family a
// preset approximates; values are original approximations, not measured
// profiles copied from a lens, and imply no affiliation or endorsement.
static const std::vector<StagePreset> kPresets = {
    {"Vintage Spherical", {{"lensDistortion", -.08}, {"lensVignette", -.55},
        {"lensAberration", .22}, {"lensComa", .23}, {"lensBokeh", .35}}},
    {"Swirled Edges", {{"lensVignette", -.8}, {"lensBokeh", 1.1},
        {"lensSwirl", .65}, {"lensContrastHigh", -.15}}},
    {"Soft Highlight Diffusion", {{"lensBloom", .28}, {"lensBloomThreshold", .5},
        {"lensBloomRadius", 1.5}, {"lensContrastHigh", -.12}}},
    {"Warm Glass", {{"lensBloom", .13}, {"lensCastRed", .09},
        {"lensCastBlue", -.06}, {"lensVignette", -.27}}},
    {"Refracted Edges", {{"lensDistortion", .14}, {"lensOuterDistortion", -.12},
        {"lensAberration", .5}, {"lensFringe", .16}}},
    {"Angenieux Zoom", {{"lensZoom", 1.02}, {"lensDistortion", -.035},
        {"lensAberration", .35}, {"lensVignette", -.45}, {"lensCastRed", .06},
        {"lensCastBlue", -.04}, {"lensBokeh", .3}, {"lensComa", .15},
        {"lensBloom", .12}, {"lensBloomThreshold", .7}, {"lensBloomRadius", 1.1},
        {"lensContrastHigh", -.1}}},
    {"Asahi SMC Pentax", {{"lensDistortion", .03}, {"lensOuterDistortion", -.02},
        {"lensAberration", .3}, {"lensVignette", -.4}, {"lensCastRed", .07},
        {"lensCastBlue", -.03}, {"lensBokeh", .25}, {"lensBloom", .08},
        {"lensContrastLow", .08}, {"lensContrastHigh", -.08}}},
    {"Canon FD 50mm", {{"lensDistortion", .025}, {"lensOuterDistortion", .025},
        {"lensAberration", .35}, {"lensVignette", -.55}, {"lensCastRed", .08},
        {"lensCastBlue", -.05}, {"lensSwirl", .18}, {"lensBokeh", .35},
        {"lensComa", .2}, {"lensBloom", .1}, {"lensContrastMid", .06}}},
    {"Canon K35", {{"lensDistortion", -.02}, {"lensAberration", .4},
        {"lensVignette", -.5}, {"lensCastRed", .1}, {"lensCastBlue", -.06},
        {"lensBokeh", .45}, {"lensComa", .25}, {"lensBloom", .22},
        {"lensBloomThreshold", .8}, {"lensBloomRadius", 1.4},
        {"lensContrastLow", .1}, {"lensContrastHigh", -.12}}},
    {"Cooke Panchro", {{"lensDistortion", .02}, {"lensAberration", .4},
        {"lensVignette", -.45}, {"lensCastRed", .09}, {"lensCastBlue", -.05},
        {"lensComa", .22}, {"lensBokeh", .55}, {"lensBloom", .16},
        {"lensBloomThreshold", .9}, {"lensBloomRadius", 1.2},
        {"lensContrastMid", .05}, {"lensContrastHigh", -.08}}},
    {"Cooke S4", {{"lensAberration", .18}, {"lensVignette", -.3},
        {"lensCastRed", .03}, {"lensCastBlue", -.02}, {"lensComa", .12},
        {"lensBokeh", .4}, {"lensBloom", .08}, {"lensBloomThreshold", 1.2},
        {"lensBloomRadius", 1.1}, {"lensContrastMid", .05}}},
    {"Deakinizer", {{"lensDistortion", .18}, {"lensOuterDistortion", -.28},
        {"lensAberration", .9}, {"lensVignette", -1.1}, {"lensCastRed", .04},
        {"lensCastBlue", .05}, {"lensBokeh", .9}, {"lensSwirl", .75},
        {"lensFringe", .12}, {"lensFringeTint", .8}, {"lensBloom", .28},
        {"lensBloomThreshold", .55}, {"lensBloomRadius", 1.8},
        {"lensContrastLow", -.15}, {"lensContrastHigh", -.1}}},
    {"DZO Arles", {{"lensDistortion", .015}, {"lensAberration", .22},
        {"lensVignette", -.35}, {"lensCastRed", .05}, {"lensCastBlue", -.03},
        {"lensBokeh", .35}, {"lensComa", .1}, {"lensBloom", .1},
        {"lensBloomThreshold", 1}, {"lensBloomRadius", 1}, {"lensContrastMid", .04}}},
    {"Helios 44-2", {{"lensDistortion", .04}, {"lensOuterDistortion", .03},
        {"lensAberration", .5}, {"lensVignette", -.7}, {"lensCastRed", .08},
        {"lensCastBlue", -.04}, {"lensComa", .3}, {"lensBokeh", .8},
        {"lensSwirl", .6}, {"lensBloom", .15}, {"lensBloomThreshold", .9},
        {"lensBloomRadius", 1.3}, {"lensContrastMid", .08}, {"lensContrastHigh", -.1}}},
    {"Kowa SETR", {{"lensDistortion", -.05}, {"lensOuterDistortion", -.04},
        {"lensAberration", .55}, {"lensVignette", -.8}, {"lensCastRed", .05},
        {"lensCastBlue", .07}, {"lensComa", .35}, {"lensBokeh", .65},
        {"lensSwirl", .2}, {"lensFringe", .1}, {"lensFringeTint", .5},
        {"lensBloom", .12}, {"lensBloomThreshold", .85}, {"lensBloomRadius", 1.2},
        {"lensContrastMid", .05}}},
    {"Leica Summilux-R", {{"lensDistortion", .01}, {"lensAberration", .16},
        {"lensVignette", -.45}, {"lensCastRed", .03}, {"lensCastBlue", -.02},
        {"lensBokeh", .32}, {"lensBloom", .06}, {"lensContrastLow", .04},
        {"lensContrastMid", .1}, {"lensContrastHigh", .06}}},
    {"Lens Whack", {{"lensCentreX", .18}, {"lensCentreY", -.12}, {"lensZoom", 1.08},
        {"lensDistortion", .08}, {"lensOuterDistortion", -.16}, {"lensAberration", 1.1},
        {"lensVignette", -.9}, {"lensCastRed", .05}, {"lensBokeh", .75},
        {"lensSwirl", .35}, {"lensFringe", .2}, {"lensFringeThreshold", .35},
        {"lensFringeRadius", .35}, {"lensFringeTint", .85}, {"lensBloom", .24},
        {"lensBloomThreshold", .5}, {"lensBloomRadius", 1.7},
        {"lensContrastLow", -.12}, {"lensContrastHigh", -.08}}},
    {"Lensbaby", {{"lensCentreX", -.1}, {"lensCentreY", .05}, {"lensDistortion", .12},
        {"lensOuterDistortion", .16}, {"lensAberration", .75}, {"lensVignette", -.85},
        {"lensBokeh", 1.8}, {"lensComa", .45}, {"lensSwirl", .25},
        {"lensFringe", .12}, {"lensFringeThreshold", .5}, {"lensBloom", .2},
        {"lensBloomThreshold", .65}, {"lensBloomRadius", 1.5},
        {"lensContrastLow", -.2}, {"lensContrastHigh", -.15}}},
    {"LOMO Round Front", {{"lensDistortion", -.05}, {"lensOuterDistortion", -.03},
        {"lensAberration", .6}, {"lensVignette", -1}, {"lensCastRed", .05},
        {"lensCastBlue", .07}, {"lensComa", .3}, {"lensBokeh", .7},
        {"lensSwirl", .35}, {"lensBloom", .12}, {"lensBloomThreshold", .8},
        {"lensBloomRadius", 1.3}, {"lensContrastMid", .08}}},
    {"Mamiya Sekor-C", {{"lensDistortion", .015}, {"lensAberration", .28},
        {"lensVignette", -.4}, {"lensCastRed", .06}, {"lensCastBlue", -.04},
        {"lensComa", .18}, {"lensBokeh", .45}, {"lensBloom", .12},
        {"lensBloomThreshold", .85}, {"lensBloomRadius", 1.3},
        {"lensContrastLow", .08}, {"lensContrastHigh", -.06}}},
    {"MIR-1", {{"lensDistortion", .12}, {"lensOuterDistortion", -.06},
        {"lensAberration", .55}, {"lensVignette", -.8}, {"lensCastRed", .06},
        {"lensCastBlue", -.03}, {"lensComa", .28}, {"lensBokeh", .55},
        {"lensSwirl", .3}, {"lensBloom", .1}, {"lensContrastLow", .06},
        {"lensContrastHigh", -.08}}},
    {"Nikkor 24mm", {{"lensDistortion", .04}, {"lensOuterDistortion", .02},
        {"lensAberration", .2}, {"lensVignette", -.5}, {"lensCastBlue", .02},
        {"lensComa", .15}, {"lensBokeh", .3}, {"lensBloom", .05},
        {"lensContrastMid", .05}, {"lensContrastHigh", .06}}},
    {"Nikkor 85mm", {{"lensDistortion", -.015}, {"lensAberration", .3},
        {"lensVignette", -.45}, {"lensCastRed", .04}, {"lensCastBlue", -.02},
        {"lensComa", .16}, {"lensBokeh", .45}, {"lensSwirl", .12},
        {"lensBloom", .08}, {"lensBloomThreshold", 1}, {"lensContrastMid", .06},
        {"lensContrastHigh", .04}}},
    {"Olympus OM Macro", {{"lensAberration", .12}, {"lensVignette", -.3},
        {"lensCastRed", -.01}, {"lensCastBlue", .03}, {"lensBokeh", .25},
        {"lensBloom", .04}, {"lensContrastMid", .08}, {"lensContrastHigh", .08}}},
    {"Petzval 55", {{"lensDistortion", .08}, {"lensOuterDistortion", -.12},
        {"lensAberration", .9}, {"lensVignette", -1.3}, {"lensCastRed", .04},
        {"lensCastBlue", .06}, {"lensComa", .4}, {"lensBokeh", .85},
        {"lensSwirl", .85}, {"lensFringe", .15}, {"lensFringeThreshold", .6},
        {"lensBloom", .18}, {"lensBloomThreshold", .7}, {"lensBloomRadius", 1.4},
        {"lensContrastLow", -.1}, {"lensContrastHigh", .05}}},
    {"Petzval 85", {{"lensDistortion", -.04}, {"lensOuterDistortion", -.1},
        {"lensAberration", .8}, {"lensVignette", -1}, {"lensCastRed", .05},
        {"lensCastBlue", .03}, {"lensComa", .35}, {"lensBokeh", .7},
        {"lensSwirl", .6}, {"lensFringe", .12}, {"lensBloom", .15},
        {"lensBloomThreshold", .8}, {"lensBloomRadius", 1.3},
        {"lensContrastHigh", .04}}},
    {"Pocket Dispo", {{"lensDistortion", .09}, {"lensOuterDistortion", -.18},
        {"lensAberration", .85}, {"lensVignette", -1.6}, {"lensCastRed", .12},
        {"lensCastBlue", -.09}, {"lensComa", .45}, {"lensBokeh", .9},
        {"lensSwirl", .3}, {"lensFringe", .22}, {"lensFringeThreshold", .4},
        {"lensFringeRadius", .4}, {"lensFringeTint", .9}, {"lensBloom", .25},
        {"lensBloomThreshold", .5}, {"lensBloomRadius", 1.6},
        {"lensContrastLow", -.18}, {"lensContrastMid", .1}, {"lensContrastHigh", -.18}}},
    {"Tokina Vista", {{"lensDistortion", .01}, {"lensAberration", .15},
        {"lensVignette", -.3}, {"lensComa", .08}, {"lensBokeh", .38},
        {"lensBloom", .05}, {"lensBloomThreshold", 1.2}, {"lensContrastMid", .06},
        {"lensContrastHigh", .05}}},
    {"Tribe7 Blackwing7", {{"lensDistortion", .02}, {"lensAberration", .35},
        {"lensVignette", -.55}, {"lensCastRed", .04}, {"lensCastBlue", .03},
        {"lensBokeh", .55}, {"lensSwirl", .15}, {"lensFringe", .1},
        {"lensFringeThreshold", .6}, {"lensFringeRadius", .3},
        {"lensFringeTint", .4}, {"lensBloom", .12}, {"lensBloomThreshold", .9},
        {"lensBloomRadius", 1.2}, {"lensContrastLow", .05},
        {"lensContrastMid", .06}, {"lensContrastHigh", -.05}}},
    {"Voigtlander Nokton", {{"lensDistortion", .02}, {"lensAberration", .32},
        {"lensVignette", -.55}, {"lensCastRed", .04}, {"lensCastBlue", -.02},
        {"lensComa", .18}, {"lensBokeh", .6}, {"lensSwirl", .2},
        {"lensBloom", .1}, {"lensBloomThreshold", 1}, {"lensContrastMid", .06}}},
    {"Zeiss Super Speed", {{"lensDistortion", .015}, {"lensAberration", .25},
        {"lensVignette", -.5}, {"lensCastRed", -.02}, {"lensCastBlue", .04},
        {"lensComa", .15}, {"lensBokeh", .4}, {"lensBloom", .08},
        {"lensContrastMid", .05}, {"lensContrastHigh", .08}}},
    {"Zeiss Standard Speed", {{"lensAberration", .18}, {"lensVignette", -.35},
        {"lensComa", .1}, {"lensBokeh", .3}, {"lensBloom", .05},
        {"lensContrastMid", .04}, {"lensContrastHigh", .04}}},
    {"7Artisans FloralBloom", {{"lensDistortion", .05}, {"lensOuterDistortion", .04},
        {"lensAberration", .7}, {"lensVignette", -.75}, {"lensCastRed", .06},
        {"lensCastBlue", -.03}, {"lensComa", .25}, {"lensBokeh", .65},
        {"lensSwirl", .35}, {"lensFringe", .18}, {"lensFringeThreshold", .45},
        {"lensFringeRadius", .35}, {"lensFringeTint", .75}, {"lensBloom", .3},
        {"lensBloomThreshold", .5}, {"lensBloomRadius", 1.7},
        {"lensContrastLow", -.08}, {"lensContrastHigh", -.12}}},
    {"Contax Zeiss AE", {{"lensDistortion", .012}, {"lensAberration", .22},
        {"lensVignette", -.4}, {"lensCastRed", .04}, {"lensCastBlue", -.02},
        {"lensComa", .15}, {"lensBokeh", .38}, {"lensBloom", .07},
        {"lensBloomThreshold", 1.1}, {"lensContrastMid", .08}, {"lensContrastHigh", .06}}},
    {"Switar Kern-Paillard", {{"lensDistortion", .06}, {"lensOuterDistortion", -.1},
        {"lensAberration", .65}, {"lensVignette", -.9}, {"lensCastRed", .07},
        {"lensCastBlue", -.04}, {"lensComa", .3}, {"lensBokeh", .75},
        {"lensSwirl", .55}, {"lensFringe", .1}, {"lensBloom", .14},
        {"lensBloomThreshold", .8}, {"lensBloomRadius", 1.3},
        {"lensContrastLow", .04}, {"lensContrastMid", .05}}},
    // Full Lomography Art Lens catalogue: Petzval series, Neptune system,
    // Daguerreotype, Nour, Atoll, Minitar, Lomogon, Russar+, Jupiter-3+ and
    // Diana. Existing Petzval 55, Petzval 85 and LOMO Round Front stay above.
    // Names identify reference products; values are original approximations.
    {"Petzval 58 Bokeh Control", {{"lensDistortion", .02}, {"lensAberration", .45},
        {"lensVignette", -.9}, {"lensCastRed", .05}, {"lensCastBlue", -.03},
        {"lensComa", .25}, {"lensBokeh", .7}, {"lensSwirl", .9},
        {"lensBloom", .12}, {"lensBloomThreshold", .8}, {"lensBloomRadius", 1.2},
        {"lensContrastHigh", -.08}}},
    {"Petzval 27 f/1.7", {{"lensDistortion", .06}, {"lensOuterDistortion", -.04},
        {"lensAberration", .4}, {"lensVignette", -.75}, {"lensCastRed", .06},
        {"lensCastBlue", -.03}, {"lensComa", .2}, {"lensBokeh", .5},
        {"lensSwirl", .65}, {"lensBloom", .1}, {"lensBloomThreshold", .9},
        {"lensContrastHigh", -.07}}},
    {"Petzval 35 f/2", {{"lensDistortion", .025}, {"lensAberration", .35},
        {"lensVignette", -.7}, {"lensCastRed", .05}, {"lensCastBlue", -.03},
        {"lensComa", .22}, {"lensBokeh", .55}, {"lensSwirl", .7},
        {"lensBloom", .12}, {"lensBloomThreshold", .85}, {"lensBloomRadius", 1.2},
        {"lensContrastMid", .04}}},
    {"Petzval 80.5 f/1.9", {{"lensDistortion", -.02}, {"lensAberration", .4},
        {"lensVignette", -.85}, {"lensCastRed", .05}, {"lensCastBlue", -.02},
        {"lensComa", .28}, {"lensBokeh", .75}, {"lensSwirl", .8},
        {"lensFringe", .08}, {"lensBloom", .14}, {"lensBloomThreshold", .8},
        {"lensBloomRadius", 1.25}, {"lensContrastMid", .05}}},
    {"Petzval 80.5 MKII", {{"lensDistortion", -.03}, {"lensAberration", .5},
        {"lensVignette", -1}, {"lensCastRed", .06}, {"lensCastBlue", -.03},
        {"lensComa", .35}, {"lensBokeh", .85}, {"lensSwirl", .95},
        {"lensFringe", .12}, {"lensFringeThreshold", .6}, {"lensFringeTint", .8},
        {"lensBloom", .16}, {"lensBloomThreshold", .75}, {"lensBloomRadius", 1.3},
        {"lensContrastLow", -.08}, {"lensContrastHigh", -.1}}},
    {"Petzval 135 f/2.5", {{"lensDistortion", -.015}, {"lensAberration", .32},
        {"lensVignette", -.8}, {"lensCastRed", .04}, {"lensCastBlue", -.02},
        {"lensComa", .25}, {"lensBokeh", .7}, {"lensSwirl", .6},
        {"lensFringe", .08}, {"lensBloom", .1}, {"lensBloomThreshold", .9},
        {"lensBloomRadius", 1.15}, {"lensContrastMid", .05},
        {"lensContrastHigh", .04}}},
    {"Petzval 35 Cine T/1.7", {{"lensDistortion", .03}, {"lensAberration", .3},
        {"lensVignette", -.7}, {"lensCastRed", .05}, {"lensCastBlue", -.03},
        {"lensComa", .3}, {"lensBokeh", .65}, {"lensSwirl", .75},
        {"lensFringe", .1}, {"lensBloom", .15}, {"lensBloomThreshold", .8},
        {"lensBloomRadius", 1.35}, {"lensContrastMid", .05}}},
    {"Petzval Metamorphose 35", {{"lensDistortion", .16}, {"lensOuterDistortion", -.22},
        {"lensAberration", .75}, {"lensVignette", -1.1}, {"lensCastRed", .05},
        {"lensCastBlue", .03}, {"lensComa", .4}, {"lensBokeh", .85},
        {"lensSwirl", .9}, {"lensFringe", .14}, {"lensBloom", .2},
        {"lensBloomThreshold", .7}, {"lensBloomRadius", 1.5},
        {"lensContrastLow", -.1}, {"lensContrastHigh", -.08}}},
    {"Nour Triplet V 64", {{"lensDistortion", .015}, {"lensAberration", .5},
        {"lensVignette", -.65}, {"lensCastRed", .07}, {"lensCastBlue", -.04},
        {"lensComa", .3}, {"lensBokeh", .6}, {"lensSwirl", .45},
        {"lensFringe", .12}, {"lensFringeThreshold", .55}, {"lensFringeTint", .7},
        {"lensBloom", .2}, {"lensBloomThreshold", .7}, {"lensBloomRadius", 1.4},
        {"lensContrastLow", -.12}, {"lensContrastMid", -.04}}},
    {"Daguerreotype Achromat 64", {{"lensDistortion", .02}, {"lensAberration", .7},
        {"lensVignette", -.9}, {"lensCastRed", .08}, {"lensCastBlue", .04},
        {"lensComa", .32}, {"lensBokeh", .9}, {"lensSwirl", .5},
        {"lensFringe", .18}, {"lensFringeThreshold", .5}, {"lensFringeRadius", .35},
        {"lensFringeTint", .65}, {"lensBloom", .34}, {"lensBloomThreshold", .55},
        {"lensBloomRadius", 1.7}, {"lensContrastLow", -.22}, {"lensContrastMid", -.08},
        {"lensContrastHigh", -.12}}},
    {"Neptune Thalassa 35", {{"lensDistortion", .03}, {"lensAberration", .45},
        {"lensVignette", -.75}, {"lensCastRed", .05}, {"lensCastBlue", -.02},
        {"lensComa", .25}, {"lensBokeh", .55}, {"lensSwirl", .5},
        {"lensBloom", .16}, {"lensBloomThreshold", .8}, {"lensContrastLow", -.06}}},
    {"Neptune Despina 50", {{"lensDistortion", .015}, {"lensAberration", .38},
        {"lensVignette", -.65}, {"lensCastRed", .06}, {"lensCastBlue", -.03},
        {"lensComa", .2}, {"lensBokeh", .5}, {"lensSwirl", .4},
        {"lensBloom", .14}, {"lensBloomThreshold", .85}, {"lensContrastMid", .04}}},
    {"Neptune Nemesis 80", {{"lensDistortion", -.015}, {"lensAberration", .35},
        {"lensVignette", -.7}, {"lensCastRed", .04}, {"lensCastBlue", -.02},
        {"lensComa", .22}, {"lensBokeh", .6}, {"lensSwirl", .55},
        {"lensFringe", .08}, {"lensBloom", .12}, {"lensBloomThreshold", .9},
        {"lensContrastMid", .05}, {"lensContrastHigh", .04}}},
    {"Atoll Ultra-Wide 17", {{"lensDistortion", .09}, {"lensOuterDistortion", -.14},
        {"lensAberration", .5}, {"lensVignette", -1}, {"lensCastRed", .03},
        {"lensCastBlue", .04}, {"lensComa", .35}, {"lensBokeh", .45},
        {"lensFringe", .14}, {"lensFringeThreshold", .6}, {"lensFringeTint", .35},
        {"lensBloom", .1}, {"lensBloomThreshold", .9}, {"lensContrastMid", .06},
        {"lensContrastHigh", .04}}},
    {"Lomo LC-A Minitar-1 32", {{"lensDistortion", .05}, {"lensOuterDistortion", .04},
        {"lensAberration", .35}, {"lensVignette", -1.5}, {"lensCastRed", .05},
        {"lensCastBlue", .05}, {"lensComa", .2}, {"lensBokeh", .4},
        {"lensBloom", .1}, {"lensBloomThreshold", .8}, {"lensBloomRadius", 1.2},
        {"lensContrastMid", .1}, {"lensContrastHigh", .06}}},
    {"Lomogon 32", {{"lensDistortion", .03}, {"lensAberration", .25},
        {"lensVignette", -.8}, {"lensCastRed", .04}, {"lensCastBlue", .02},
        {"lensComa", .15}, {"lensBokeh", .5}, {"lensSwirl", .2},
        {"lensBloom", .1}, {"lensBloomThreshold", .9}, {"lensContrastLow", .05},
        {"lensContrastMid", .04}}},
    {"Russar+ 20", {{"lensDistortion", .07}, {"lensOuterDistortion", -.05},
        {"lensAberration", .55}, {"lensVignette", -1.15}, {"lensCastRed", -.01},
        {"lensCastBlue", .06}, {"lensComa", .3}, {"lensBokeh", .35},
        {"lensFringe", .12}, {"lensFringeThreshold", .6}, {"lensFringeTint", .3},
        {"lensBloom", .08}, {"lensBloomThreshold", 1}, {"lensContrastMid", .05}}},
    {"Jupiter-3+ 50", {{"lensDistortion", .01}, {"lensAberration", .4},
        {"lensVignette", -.6}, {"lensCastRed", .08}, {"lensCastBlue", -.05},
        {"lensComa", .25}, {"lensBokeh", .65}, {"lensSwirl", .45},
        {"lensFringe", .1}, {"lensBloom", .14}, {"lensBloomThreshold", .85},
        {"lensBloomRadius", 1.3}, {"lensContrastMid", .05},
        {"lensContrastHigh", -.05}}},
    {"Diana Glass Lens", {{"lensDistortion", .04}, {"lensAberration", .65},
        {"lensVignette", -1.3}, {"lensCastRed", .07}, {"lensCastBlue", .05},
        {"lensComa", .35}, {"lensBokeh", .7}, {"lensSwirl", .35},
        {"lensFringe", .15}, {"lensBloom", .25}, {"lensBloomThreshold", .65},
        {"lensBloomRadius", 1.5}, {"lensContrastLow", -.15}, {"lensContrastMid", -.05},
        {"lensContrastHigh", -.1}}},
};

#ifndef CHROMA_OPTICS_ONLY
static void applyPreset(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    const int selected = selectedStagePreset(set, in, "lensPreset", kPresets.size());
    if (!selected) return;
    for (const auto &control : kControls) setIfExists(set, control.name, control.initial);
    if (selected > 1)
        for (const auto &[name, value] : kPresets[selected - 2].values) setIfExists(set, name, value);
}

static Settings readSettings(OfxImageEffectHandle instance, OfxTime time) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    Settings settings;
    int encoding = 0;
    if (auto handle = getParam(set, "lensEncoding"))
        gParam->paramGetValueAtTime(handle, time, &encoding);
    settings.workingMode = filmlab_lens::opticalWorkingMode(encoding);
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
    static const std::string label = std::string("CHROMA Lens ") + kVersion;
    gProp->propSetString(props, kOfxPropLabel, 0, label.c_str());
    gProp->propSetString(props, kOfxImageEffectPluginPropGrouping, 0, "CHROMA");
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
    defineStagePresets(set, "lensPreset", kPresets);
    const char *encodings[] = {"Scene-linear Rec.709", "sRGB", "ACEScct / AP1",
                               "DaVinci Intermediate / Wide Gamut", "ACES2065-1 / AP0"};
    defineChoice(set, "lensEncoding", "Working space", 5, encodings);
    for (const auto &control : kControls)
        defineDouble(set, control.name, control.label, control.initial,
                     control.minimum, control.maximum, control.increment);
    addPage(set, "lensGeometry", "Geometry", {"lensPreset", "lensEncoding", "lensMix", "lensCentreX",
            "lensCentreY", "lensZoom", "lensDistortion", "lensOuterDistortion", "lensFit"});
    addPage(set, "lensGlass", "Optics", {"lensAberration", "lensVignette", "lensCastRed",
            "lensCastBlue", "lensComa"});
    addPage(set, "lensAperture", "Aperture", {"lensBokeh", "lensSwirl", "lensDefocus",
            "lensStretch", "lensCatEye", "lensHighlights", "lensDetail"});
    addPage(set, "lensLight", "Scattered light", {"lensFringe", "lensFringeThreshold",
            "lensFringeRadius", "lensFringeTint", "lensBloom", "lensBloomThreshold", "lensBloomRadius"});
    addPage(set, "lensContrast", "Optical contrast", {"lensContrastLow", "lensContrastMid",
            "lensContrastHigh"});
    return kOfxStatOK;
}

struct Image {
    OfxPropertySetHandle handle = nullptr;
    char *data = nullptr;
    OfxRectI bounds{};
    int stride = 0, channels = 0, depth = 0;
    bool premultiplied = false, opaque = false;

    Image() = default;
    Image(const Image &) = delete;
    Image &operator=(const Image &) = delete;

    ~Image() {
        if (handle) gEffect->clipReleaseImage(handle);
    }

    bool load(OfxImageClipHandle clip, OfxTime time) {
        if (gEffect->clipGetImage(clip, time, nullptr, &handle) != kOfxStatOK || !handle)
            return false;
        void *pixels = nullptr;
        if (gProp->propGetPointer(handle, kOfxImagePropData, 0, &pixels) != kOfxStatOK ||
            gProp->propGetInt(handle, kOfxImagePropRowBytes, 0, &stride) != kOfxStatOK ||
            gProp->propGetIntN(handle, kOfxImagePropBounds, 4, &bounds.x1) != kOfxStatOK)
            return false;
        data = static_cast<char *>(pixels);
        channels = channelsOf(handle);
        depth = depthOf(handle);
        char *alphaMode = nullptr;
        gProp->propGetString(handle, kOfxImageEffectPropPreMultiplication, 0, &alphaMode);
        premultiplied = alphaMode && std::strcmp(alphaMode, kOfxImagePreMultiplied) == 0;
        opaque = channels == 3 || (alphaMode && std::strcmp(alphaMode, kOfxImageOpaque) == 0);
        if (!data || depth <= 0 || channels < 3 || bounds.x1 >= bounds.x2 || bounds.y1 >= bounds.y2)
            return false;
        const long long rowBytes = (long long)(bounds.x2 - bounds.x1) * channels * depth;
        return stride > 0 && (long long)stride >= rowBytes;
    }

    char *row(int y) const {
        return data + std::ptrdiff_t(y - bounds.y1) * stride;
    }

    int index(int x) const {
        return (x - bounds.x1) * channels;
    }
};

#endif

using Pixel = std::array<float, 4>;

static Pixel interpolate(const Pixel &a, const Pixel &b, float t) {
    return {a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]),
            a[2] + t * (b[2] - a[2]), a[3] + t * (b[3] - a[3])};
}

struct Frame {
    int width, height;
    std::vector<Pixel> pixels;

    Frame(int w, int h) : width(w), height(h), pixels((size_t)w * h) {}

    const Pixel &at(int x, int y) const { return pixels[(size_t)y * width + x]; }
    Pixel &at(int x, int y) { return pixels[(size_t)y * width + x]; }

    Pixel sample(float x, float y) const {
        x = std::clamp(x, 0.0f, float(width - 1));
        y = std::clamp(y, 0.0f, float(height - 1));
        const int x0 = (int)x, y0 = (int)y;
        const int x1 = std::min(x0 + 1, width - 1), y1 = std::min(y0 + 1, height - 1);
        return interpolate(interpolate(at(x0, y0), at(x1, y0), x - x0),
                           interpolate(at(x0, y1), at(x1, y1), x - x0), y - y0);
    }
};

static float luminance(const Pixel &p) {
    return 0.2126f * p[0] + 0.7152f * p[1] + 0.0722f * p[2];
}

static void applyOpticalContrast(Frame &frame, const Settings &settings, float shortEdge,
                                 bool opaque) {
    const float low = settings.contrastLow, mid = settings.contrastMid, high = settings.contrastHigh;
    if (low == 0.0f && mid == 0.0f && high == 0.0f) return;

    // Differencing the three successive low-pass scales removes the DC
    // component, so a flat field stays at its original exposure for every gain.
    // Combining the weights before filtering also lets us skip unused scales.
    const float scale = shortEdge / 1080.0f;
    const struct Band { float gain, sigma; } bands[] = {
        {mid - high, 0.7f}, {low - mid, 2.2f}, {-low, 6.0f},
    };
    const size_t count = frame.pixels.size();
    std::vector<float> light(count), correction(count);
    for (size_t i = 0; i < count; ++i) {
        const Pixel &p = frame.pixels[i];
        light[i] = luminance(p);
        correction[i] = high * light[i];
    }
    std::vector<float> blurred, alpha;
    for (const auto &band : bands) {
        if (band.gain == 0.0f) continue;
        const float sigma = std::max(0.35f, band.sigma * scale);
        blurred = light;
        filmlab::blurPlane(blurred, frame.height, frame.width, sigma);
        if (!opaque) {
            alpha.resize(count);
            for (size_t i = 0; i < count; ++i) alpha[i] = frame.pixels[i][3];
            filmlab::blurPlane(alpha, frame.height, frame.width, sigma);
            for (size_t i = 0; i < count; ++i)
                blurred[i] = alpha[i] > 1e-6f
                    ? blurred[i] / alpha[i] * frame.pixels[i][3] : light[i];
        }
        for (size_t i = 0; i < count; ++i)
            correction[i] += band.gain * blurred[i];
    }
    for (size_t i = 0; i < count; ++i) {
        Pixel &p = frame.pixels[i];
        if (light[i] > 1e-6f) {
            const float ratio = std::max(0.0f, 1.0f + correction[i] / light[i]);
            for (int c = 0; c < 3; ++c) p[c] *= ratio;
        } else {
            for (int c = 0; c < 3; ++c) p[c] += correction[i];
        }
    }
}

static void applyHighlightFringe(Frame &frame, const Settings &settings, float pixelUnit) {
    if (settings.fringe == 0.0f) return;

    // Scatter only the part of the linear signal above threshold. Subtract
    // the local highlight so a flat bright area does not acquire a cast.
    const auto highlight = [&](const Pixel &p) {
        return std::max(0.0f, luminance(p) - settings.fringeThreshold * p[3]);
    };
    const size_t count = frame.pixels.size();
    std::vector<float> spill(count);
    for (size_t i = 0; i < count; ++i) spill[i] = highlight(frame.pixels[i]);
    const float sigma = std::max(0.35f, settings.fringeRadius * pixelUnit / 2.0f);
    filmlab::blurPlane(spill, frame.height, frame.width, sigma);

    const float magenta = 0.5f * (1.0f + settings.fringeTint);
    const float green = 1.0f - magenta;
    for (size_t i = 0; i < count; ++i) {
        Pixel &p = frame.pixels[i];
        const float fringe = settings.fringe * std::max(0.0f, spill[i] - highlight(p)) * p[3];
        p[0] += fringe * magenta;
        p[1] += fringe * green;
        p[2] += fringe * magenta;
    }
}

// Maximise the radial scale over the actual field, including an off-axis centre.
static float cropFactor(const Settings &s, float limit) {
    auto scale = [&](float t) { return 1.f + t*(s.distortion + t*s.outerDistortion); };
    float peak = std::max(1.f, scale(limit));
    if (s.outerDistortion < 0.f)
        peak = std::max(peak, scale(std::clamp(-.5f*s.distortion/s.outerDistortion, 0.f, limit)));
    return 1.f + s.autoFit * (peak - 1.f);
}

struct Aperture {
    // Opposite pairs keep the centre of light fixed, also on animated shots.
    std::array<std::array<float,2>, 48> points;
    int count;
    float stretch;

    explicit Aperture(const Settings &s) : count(12 << int(std::round(s.detail))),
                                          stretch(std::sqrt(s.stretch)) {
        for (int i=0; i<count/2; ++i) {
            const float angle = 2.39996323f * i;
            const float r = std::sqrt((2*i+1.f)/count);
            points[2*i] = {r*std::cos(angle), r*std::sin(angle)};
            points[2*i+1] = {-points[2*i][0], -points[2*i][1]};
        }
    }

    template<class Sample>
    Pixel gather(Sample &sample, float x, float y, float dx, float dy, float par,
                 float radius, float field, const Settings &s) const {
        const float d2 = dx*dx + dy*dy;
        const float radial = (1.f - .65f*s.swirl*field) * (1.f - .75f*s.catEye*field);
        const float tangent = 1.f + .65f*s.swirl*field;
        // Project onto the radial axis without rotating the pattern at the centre.
        const float k = d2 > 0 ? (radial-tangent)/d2 : 0.f;
        Pixel sum{};
        float total = 0;
        for (int i=0; i<count; ++i) {
            const auto [u,v] = points[i];
            const float along = k * (u*dx + v*dy);
            auto p = sample(x + radius*stretch*(tangent*u + along*dx)/par,
                            y + radius*(tangent*v + along*dy)/stretch);
            float weight = 1.f;
            if (s.highlights > 0 && p[3] > 1e-6f) {
                const float bright = std::max(0.f, luminance(p)/p[3] - .5f);
                weight += 4.f*s.highlights * (bright/(1.f+bright));
            }
            for (int c=0;c<4;++c) sum[c] += weight*p[c];
            total += weight;
        }
        for (float &v:sum) v /= total;
        return sum;
    }
};

template<class Cancel>
static bool applyLens(const Frame &original, Frame &result, const Settings &settings,
                      float par, bool opaque, Cancel cancelled) {
    const int width = original.width, height = original.height;
    const float halfW = 0.5f * (width - 1), halfH = 0.5f * (height - 1);
    const float halfDiagonal = std::max(1.0f, std::hypot(halfW * par, halfH));
    const float centreX = halfW * (1.0f + settings.centreX);
    const float centreY = halfH * (1.0f + settings.centreY);
    const float pixelUnit = std::min(width * par, (float)height) / 100.0f;

    const Aperture aperture(settings);
    const float maxX = halfW + std::abs(centreX - halfW);
    const float maxY = halfH + std::abs(centreY - halfH);
    const float maxR2 = (maxX*maxX*par*par + maxY*maxY) / (halfDiagonal*halfDiagonal);
    const float zoom = settings.zoom * cropFactor(settings, maxR2);
    auto draw = [&](int first, int last) {
      for (int y = first; y < last; ++y) {
        for (int x = 0; x < width; ++x) {
            const float dx = x - centreX, dy = y - centreY;
            const float r2 = (dx * dx * par * par + dy * dy) / (halfDiagonal * halfDiagonal);
            const float field = std::min(r2, 1.0f);
            const float scale = (1.0f + r2 * (settings.distortion + settings.outerDistortion * r2)) /
                                zoom;
            const float sx = centreX + dx * scale, sy = centreY + dy * scale;
            const float chromaticOffset = settings.aberration * pixelUnit * field / halfDiagonal;
            auto sampleLens = [&](float sampleX, float sampleY) {
                Pixel pixel = original.sample(sampleX, sampleY);
                if (chromaticOffset != 0.0f) {
                    const auto red = original.sample(sampleX + dx * chromaticOffset, sampleY + dy * chromaticOffset);
                    const auto blue = original.sample(sampleX - dx * chromaticOffset, sampleY - dy * chromaticOffset);
                    if (red[3] > 0.0f) pixel[0] = red[0] / red[3] * pixel[3];
                    if (blue[3] > 0.0f) pixel[2] = blue[2] / blue[3] * pixel[3];
                }
                return pixel;
            };
            const float radius = pixelUnit * (settings.defocus + settings.bokeh * field);
            Pixel pixel = radius > 0.f
                ? aperture.gather(sampleLens, sx, sy, dx * par, dy, par, radius, field, settings)
                : sampleLens(sx, sy);

            if (settings.coma > 0.0f && field > 0.0f) {
                const float offset = settings.coma * pixelUnit * field / halfDiagonal;
                for (int tap = 1; tap <= 3; ++tap) {
                    const float step = offset * tap / 3.0f;
                    const auto light = original.sample(sx - dx * step, sy - dy * step);
                    if (light[3] > 0.0f)
                        for (int c = 0; c < 3; ++c)
                            pixel[c] += std::max(0.0f, light[c] / light[3] * pixel[3] - pixel[c]) *
                                        field * 0.18f;
                }
            }

            const float edge = settings.vignette * field;
            pixel[0] *= std::exp2(edge + settings.castRed * field);
            pixel[1] *= std::exp2(edge);
            pixel[2] *= std::exp2(edge + settings.castBlue * field);
            result.at(x, y) = pixel;
        }
      }
    };
    // Synchronous bands keep host cancellation on the calling thread.
    for (int first = 0; first < height; first += 256) {
        if (cancelled()) return false;
        const int rows = std::min(256, height - first);
        auto band = [&](int lo, int hi) { draw(first + lo, first + hi); };
        filmlab::runRows(width, rows, band);
    }

    if (cancelled()) return false;
    applyOpticalContrast(result, settings, pixelUnit * 100.0f, opaque);
    if (cancelled()) return false;
    applyHighlightFringe(result, settings, pixelUnit);
    if (settings.bloom > 0.0f) {
        const float sigma = std::max(0.1f, settings.bloomRadius * pixelUnit / 2.0f);
        std::vector<float> plane(result.pixels.size());
        for (int c = 0; c < 3; ++c) {
            if (cancelled()) return false;
            for (size_t i = 0; i < plane.size(); ++i) {
                const auto &p = result.pixels[i];
                plane[i] = std::max(0.0f, p[c] - settings.bloomThreshold * p[3]);
            }
            filmlab::blurPlane(plane, height, width, sigma);
            for (size_t i = 0; i < plane.size(); ++i)
                result.pixels[i][c] += settings.bloom * plane[i] * result.pixels[i][3];
        }
    }

    return true;
}

#ifndef CHROMA_OPTICS_ONLY
static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle args,
                        OfxTime time, const Settings &settings) {
    OfxImageClipHandle sourceClip = nullptr, outputClip = nullptr;
    gEffect->clipGetHandle(instance, kSource, &sourceClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &outputClip, nullptr);
    Image src, dst;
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
    const long long windowPixels = (long long)(window.x2 - window.x1) * (window.y2 - window.y1);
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
            if (src.premultiplied && settings.workingMode == 0)
                continue;
            if (src.premultiplied && p[3] > 0.0f)
                for (int c = 0; c < 3; ++c) p[c] /= p[3];
            if (settings.workingMode == 1) filmlab::srgbToLinear(p.data(), p.data(), 3);
            else if (settings.workingMode >= 5) filmlab::decodeWorking(p.data(), settings.workingMode);
            for (int c = 0; c < 3; ++c) p[c] *= p[3];
        }
    }

    double sourcePAR = 1.0;
    gProp->propGetDouble(src.handle, kOfxImagePropPixelAspectRatio, 0, &sourcePAR);
    const float par = sourcePAR > 0.0 && std::isfinite(sourcePAR) ? (float)sourcePAR : 1.0f;
    if (!applyLens(original, result, settings, par, src.opaque,
                   [&] { return gEffect->abort(instance); })) return kOfxStatOK;

    for (int y = window.y1; y < window.y2; ++y) {
        char *row = dst.row(y);
        const int sy = std::clamp(y - src.bounds.y1, 0, height - 1);
        for (int x = window.x1; x < window.x2; ++x) {
            const int sx = std::clamp(x - src.bounds.x1, 0, width - 1);
            Pixel p = interpolate(original.at(sx, sy), result.at(sx, sy), settings.mix);
            if (p[3] > 0.0f)
                for (int c = 0; c < 3; ++c) p[c] /= p[3];
            if (settings.workingMode == 1) filmlab::linearToSrgb(p.data(), p.data(), 3);
            else if (settings.workingMode >= 5) filmlab::encodeWorking(p.data(), settings.workingMode);
            if (dst.premultiplied)
                for (int c = 0; c < 3; ++c) p[c] *= p[3];
            const int to = dst.index(x);
            for (int c = 0; c < 3; ++c) writeChan(row, to + c, dst.depth, p[c]);
            if (dst.channels == 4) writeChan(row, to + 3, dst.depth, p[3]);
        }
    }
    return kOfxStatOK;
}

#endif
}  // namespace filmlab_lens

#ifndef CHROMA_OPTICS_ONLY
static OfxStatus entryLens(const char *action, const void *handle, OfxPropertySetHandle in,
                           OfxPropertySetHandle out) {
    using namespace filmlab_lens;
    auto instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionLoad) == 0 || std::strcmp(action, kOfxActionUnload) == 0 ||
            std::strcmp(action, kOfxActionCreateInstance) == 0 ||
            std::strcmp(action, kOfxActionDestroyInstance) == 0)
            return kOfxStatOK;
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            filmlab_lens::applyPreset(instance, in);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDescribe) == 0) return filmlab_lens::describe(instance);
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return filmlab_lens::describeInContext(instance);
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
            return filmlab_lens::render(instance, in, time, readSettings(instance, time));
    } catch (...) {
        return kOfxStatFailed;
    }
    return kOfxStatReplyDefault;
}
#endif
