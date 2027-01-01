#pragma once
namespace chroma_recipes {
struct Section { const char *id,*label; };
constexpr Section sections[]={
    {"feOptics","Optical Characteristics"},{"feFilm","Photochemical Characteristics"},
    {"feMotion","Mechanical Characteristics"},{"feMarks","Physical Imperfections"},
    {"feGeometry","Geometry"}
};
struct Control { int section; const char *id,*label; double def,lo,hi; };
constexpr Control controls[]={
    {0,"feCAOn","Chromatic aberration",0,0,0},{0,"feCA","Separation (UHD px)",2,-20,20},
    {0,"feDirection","Horizontal bias",0,-1,1},
    {0,"feBlurOn","Edge blur",0,0,0},{0,"feBlur","Peripheral softness",.5,0,1},
    {0,"feRadius","Softness radius (UHD px)",2,0,8},
    {0,"feLensOn","Lens distortion",0,0,0},{0,"feLens","Barrel / pincushion",-.04,-.28,.28},
    {0,"feVignetteOn","Vignette",0,0,0},{0,"feVignette","Vignette amount",.6,0,1},
    {0,"feVigCentreX","Vignette centre X",.5,0,1},
    {0,"feVigCentreY","Vignette centre Y",.5,0,1},
    {0,"feVigRadius","Vignette radius",.75,.1,1.5},
    {0,"feVigFeather","Vignette feather",.5,.02,1},
    {0,"feVigAspect","Vignette aspect (width/height)",1,.25,4},
    {0,"feBorderOn","Vignette edge",0,0,0},{0,"feBorder","Edge density (stops)",.35,-2,4},
    {1,"feGrain","Use current grain",1,0,0},{1,"feHalo","Use current halation",1,0,0},
    {1,"feMTF","Use current MTF",1,0,0},{1,"feScale","Scale grain from UHD",0,0,0},
    {2,"feWeaveOn","Gate weave",0,0,0},{2,"feWeave","Transport (UHD px)",2,0,30},
    {2,"feHz","Weave frequency (Hz)",1.7,.05,10},
    {2,"feFlickerOn","Flicker",0,0,0},{2,"feFlicker","Exposure variation (stops)",.04,0,1},
    {2,"feRate","Flicker frequency (Hz)",3,.05,10},
    {3,"feDustOn","Dirt spots",0,0,0},{3,"feDust","Spot density",.06,0,1},
    {3,"feHairOn","Dirt and hair",0,0,0},{3,"feHair","Fibre density",.012,0,1},
    {3,"feSize","Particle size",1,.25,3},{3,"feOpacity","Opacity",.65,0,1},
    {3,"feHold","Persistence (frames)",3,1,48},{3,"feSeed","Random seed",1,0,10000},
    {4,"feReframeOn","Reframe",0,0,0},{4,"feZoom","Scale",1,.5,3},
    {4,"feX","Position X",0,-1,1},{4,"feY","Position Y",0,-1,1},
    {4,"feRotation","Rotation (degrees)",0,-180,180}
};
struct Recipe { const char *name; double ca,soft,falloff,gate,flicker,dust,hair,grain,halo,mtf; };
constexpr Recipe recipes[]={
    {"Film Elements / Clean 35mm",.3,.05,.16,0,0,0,0,.12,.06,.04},
    {"Film Elements / 35mm Cinema",.75,.2,.42,.55,.018,0,0,.21,.15,.1},
    {"Film Elements / 65mm Large Format",.24,.04,.2,.18,.006,0,0,.08,.05,.02},
    {"Film Elements / 16mm Documentary",1.2,.3,.55,2,.055,.02,.002,.36,.18,.17},
    {"Film Elements / Super 8",2,.62,.93,6,.11,.065,.012,.55,.22,.32},
    {"Film Elements / Vintage Technicolor",1.5,.24,.5,.8,.03,.01,0,.19,.1,.08},
    {"Film Elements / Archival Film",1,.45,.7,4,.13,.16,.03,.45,.16,.24},
    {"Film Elements / Anamorphic Cinema",1.4,.43,.48,.35,.01,0,0,.16,.14,.08},
    {"Film Elements / Contemporary Film Scan",.4,.08,.2,.2,.01,.005,0,.18,.08,.04},
    {"Film Elements / Optical Only",1,.32,.5,0,0,0,0,0,0,.12}
};
}
