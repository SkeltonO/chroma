#pragma once
#include <string>
#if defined(LENS) || defined(DIFFUSION)
struct StagePreset {
    const char *label;
    std::vector<std::pair<const char *, double>> values;
};
#define CHROMA_OPTICS_ONLY
#include "filmlab_lens.h"
#ifdef DIFFUSION
#include "filmlab_diffusion.h"
namespace optics=filmlab_diffusion;
#else
namespace optics=filmlab_lens;
#endif
#undef CHROMA_OPTICS_ONLY
#elif defined(LOOKDEV)
#include "filmlab_lookdev.h"
#elif defined(FNWS)
#include "filmlab_fnws.h"
#else
#include "grade.h"
#endif

// Append only. Premiere saves these trims by their position after the original IDs.
#if defined(LOOKDEV) || defined(LIGHT) || defined(LAB)
#ifdef LOOKDEV
using TrimTarget=filmlab::LookDevParams;
#else
using TrimTarget=chroma::premiere::Grade;
#endif
struct StageTrim {
    const char *label;
    double minimum,maximum;
    float &(*field)(TrimTarget &);
    bool transfer=false;
};
#define FIELD(label,lo,hi,member) {label,lo,hi,[](TrimTarget &t)->float& {return t.member;}}
#define SHARED(label,lo,hi,member) {label,lo,hi,[](TrimTarget &t)->float& {return t.member;},true}
static constexpr StageTrim extraTrims[]={
#ifdef LOOKDEV
    FIELD("Mix",0,1,mix),
    FIELD("Pivot",.01,1,pivot),
    FIELD("Black point",-.1,.1,black),
    FIELD("White point",.5,2,white),
    FIELD("Toe length",.25,8,toeLength),
    FIELD("Shoulder length",.25,8,shoulderLength),
    FIELD("Preserve color",0,1,preserveColor),
    FIELD("Shadow hue",0,360,shadowHue),
    FIELD("Highlight hue",0,360,highlightHue),
    FIELD("Split bias",-1,1,splitBias),
    FIELD("Split pivot",-3,3,splitBalance),
    FIELD("Split transition (stops)",.25,6,splitWidth),
    FIELD("Neutral width",0,3,neutralWidth),
    FIELD("Subtractive shadows",0,1,lowSubtract),
    FIELD("Subtractive highlights",0,1,highSubtract),
    FIELD("Shadow saturation",0,2,lowSat),
    FIELD("Midtone saturation",0,2,midSat),
    FIELD("Highlight saturation",0,2,highSat),
    FIELD("Low chroma saturation",0,2,chromaSat[0]),
    FIELD("Mid chroma saturation",0,2,chromaSat[1]),
    FIELD("High chroma saturation",0,2,chromaSat[2]),
    FIELD("Density focus",.25,4,focus),
    FIELD("Hue focus",0,4,hueFocus),
#define SIX(label,lo,hi,member) \
    FIELD(label " red",lo,hi,member[0]), FIELD(label " green",lo,hi,member[1]), \
    FIELD(label " blue",lo,hi,member[2]), FIELD(label " cyan",lo,hi,member[3]), \
    FIELD(label " magenta",lo,hi,member[4]), FIELD(label " yellow",lo,hi,member[5])
    SIX("Density",-2,2,hueDensity),
    SIX("Hue shift",-60,60,hueShift),
#undef SIX
#define RGB(label,member) FIELD(label " R",-2,2,member[0]), \
    FIELD(label " G",-2,2,member[1]), FIELD(label " B",-2,2,member[2])
    RGB("Shadows",shadow),
    RGB("Midtones",midtone),
    RGB("Highlights",highlight),
#undef RGB
    FIELD("Split sat strength",0,2,splitSatGain),
    FIELD("Split sat pivot",0,1,splitSatPivot),
    FIELD("Split sat lo vs hi",0,1,splitSatLoHi),
#else
    FIELD("Printer power",-2,2,p.printerPower),
    FIELD("Printer R",-2,2,p.printer[0]),
    FIELD("Printer G",-2,2,p.printer[1]),
    FIELD("Printer B",-2,2,p.printer[2]),
    FIELD("Grain size",0,8,p.grainSize),
    FIELD("Grain density response",0,2,p.grainDensity),
    FIELD("Grain colour",0,1,p.grainColour),
    FIELD("Highlight roll-off",0,1,p.naturalShoulder),
    FIELD("Skin balance",0,1,p.skinBalance),
    FIELD("Shadow detail",0,1,p.shadowDetail),
    SHARED("Blue vs yellow",-1,1,p.blueYellow),
    SHARED("Diffusion amount",0,1,p.diffusionAmount),
    SHARED("Diffusion radius (px)",1,200,p.diffusionRadius),
    // P1-1: Midtone/Chroma expansion (both Light and Lab)
    FIELD("Midtone expansion",0,1,p.midtoneExpansion),
    FIELD("Chroma expansion",0,1,p.chromaExpansion),
    // P1-1: MTF master strength (both Light and Lab)
    FIELD("MTF pressure",0,3,p.mtfPressure),
    // P1-1: Light wrap (both Light and Lab)
    SHARED("Light wrap amount",0,1.5,p.lightWrapAmount),
    SHARED("Light wrap radius (px)",0,120,p.lightWrapRadius),
    SHARED("Light wrap threshold",0,2,p.lightWrapThreshold),
    SHARED("Light wrap colour R",0,2,p.lightWrapColour[0]),
    SHARED("Light wrap colour G",0,2,p.lightWrapColour[1]),
    SHARED("Light wrap colour B",0,2,p.lightWrapColour[2]),
    FIELD("Colour compression",0,1,p.colourCompression),
#ifdef LIGHT
    SHARED("Halation",0,1,halo),
    FIELD("Print density R",-.5,.5,p.printDensityTrim[0]),
    FIELD("Print density G",-.5,.5,p.printDensityTrim[1]),
    FIELD("Print density B",-.5,.5,p.printDensityTrim[2]),
#else
    FIELD("Layer dmax R",.6,1.2,p.layerDmax[0]),
    FIELD("Layer dmax G",.6,1.2,p.layerDmax[1]),
    FIELD("Layer dmax B",.6,1.2,p.layerDmax[2]),
    // P1-1: Layer speed/gamma (Lab only)
    FIELD("Layer speed R",-1,1,p.layerSpeed[0]),
    FIELD("Layer speed G",-1,1,p.layerSpeed[1]),
    FIELD("Layer speed B",-1,1,p.layerSpeed[2]),
    FIELD("Layer gamma R",.5,1.6,p.layerGamma[0]),
    FIELD("Layer gamma G",.5,1.6,p.layerGamma[1]),
    FIELD("Layer gamma B",.5,1.6,p.layerGamma[2]),
    FIELD("Negative toe softness",.2,3,p.negToeScale),
    FIELD("Negative shoulder softness",.2,3,p.negShoulderScale),
    FIELD("Negative base density",-.1,.2,p.negDminOffset),
    FIELD("Print toe softness",.2,3,p.prtToeScale),
    FIELD("Print shoulder softness",.2,3,p.prtShoulderScale),
    FIELD("Print base density",-.1,.2,p.prtDminOffset),
    FIELD("Print push / pull (stops)",-3,3,p.printPush),
    // P1-1: Halation weights (Lab only)
    FIELD("Halation weight R",0,2,p.halationWeights[0]),
    FIELD("Halation weight G",0,2,p.halationWeights[1]),
    FIELD("Halation weight B",0,2,p.halationWeights[2]),
    // P1-1: Print halation weights (Lab only)
    FIELD("Print halation weight R",0,2,p.prtHalationWeights[0]),
    FIELD("Print halation weight G",0,2,p.prtHalationWeights[1]),
    FIELD("Print halation weight B",0,2,p.prtHalationWeights[2]),
    // P1-1: Print grain density/colour (Lab only)
    FIELD("Print grain density",0,2,p.prtGrainDensity),
    FIELD("Print grain colour",0,1,p.prtGrainColour),
    // P1-1: Anti-halation, highlight softness (Lab only)
    FIELD("Anti-halation",0,1,p.antiHalation),
    FIELD("Highlight softness",0,1,p.highlightSoftness),
    // P1-1: Projector controls (Lab only)
    FIELD("Projector power",0,2,p.projectorPower),
    FIELD("Projector R",0,2,p.projectorLight[0]),
    FIELD("Projector G",0,2,p.projectorLight[1]),
    FIELD("Projector B",0,2,p.projectorLight[2]),
    // P1-1: Output black, developer competition, bleach bias (Lab only)
    FIELD("Output black",-.2,.2,p.outputBlack),
    FIELD("Developer competition",0,2,p.developerCompetition),
    FIELD("Bleach bias R",0,2,p.bleachBias[0]),
    FIELD("Bleach bias G",0,2,p.bleachBias[1]),
    FIELD("Bleach bias B",0,2,p.bleachBias[2]),
#endif
#endif
};
#undef FIELD
#undef SHARED
#endif
