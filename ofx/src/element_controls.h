#pragma once
// Combined Studio/Lab descriptors share the established grain, halation
// and MTF controls. New switches only affect this instance.
namespace elements {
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
inline void define(OfxParamSetHandle set) {
    auto group=[&](const char *id,const char *label,const char *parent) {
        OfxPropertySetHandle prop=nullptr;
        if(gParam->paramDefine(set,kOfxParamTypeGroup,id,&prop)==kOfxStatOK && prop) {
            gProp->propSetString(prop,kOfxPropLabel,0,label);
            if(parent) gProp->propSetString(prop,kOfxParamPropParent,0,parent);
            gProp->propSetInt(prop,kOfxParamPropGroupOpen,0,0);
        }
    };
    group("feGroup","Film Elements",nullptr);
    defineBool(set,"feEnabled","Enable Film Elements",0,"feGroup");
    std::vector<const char*> page={"feEnabled"};
    for(auto section:sections) group(section.id,section.label,"feGroup");
    for(auto c:controls) {
        auto parent=sections[c.section].id;
        if(c.lo==c.hi) defineBool(set,c.id,c.label,int(c.def),parent);
        else defineDouble(set,c.id,c.label,c.def,c.lo,c.hi,c.hi>=48?1:.001,parent);
        page.push_back(c.id);
    }
    addPage(set,"pageElements","Film Elements",page);
}

inline filmlab_filmelements::FilmElementsSettings read(OfxParamSetHandle set) {
    filmlab_filmelements::FilmElementsSettings s;
    auto on=[&](const char *id){return intOf(set,id,0)!=0;};
    auto get=[&](const char *id){
        for(auto c:controls) if(!strcmp(c.id,id))
            return std::clamp(valueOf(set,id,c.def),float(c.lo),float(c.hi));
        return 0.f;
    };
    auto &a=s.chromaticAberration;
    if((a.enabled=on("feCAOn"))) {a.amount=get("feCA");a.direction=get("feDirection");}
    auto &b=s.edgeBlur;
    if((b.enabled=on("feBlurOn"))) {b.amount=get("feBlur");b.radius=get("feRadius");}
    auto &l=s.lensDistortion;
    if((l.enabled=on("feLensOn"))) l.amount=get("feLens");
    auto &v=s.vignette;
    if((v.enabled=on("feVignetteOn"))) {
        v.amount=get("feVignette");
        v.radialCentreX=get("feVigCentreX");v.radialCentreY=get("feVigCentreY");
        v.radius=get("feVigRadius");v.radialFeather=get("feVigFeather");
        v.aspect=get("feVigAspect");
    }
    auto &e=s.vignetteEdge;
    if((e.enabled=on("feBorderOn"))) e.amount=get("feBorder");
    auto &g=s.gateWeave;
    if((g.enabled=on("feWeaveOn"))) {g.amount=get("feWeave");g.frequency=get("feHz");}
    auto &f=s.flicker;
    if((f.enabled=on("feFlickerOn"))) {f.amount=get("feFlicker");f.frequency=get("feRate");}
    auto &r=s.reframe;
    if((r.enabled=on("feReframeOn"))) {
        r.scale=get("feZoom");r.centreX=get("feX");r.centreY=get("feY");r.rotation=get("feRotation");
    }
    s.seed=int(get("feSeed"));
    auto &d=s.dirtSpots;
    if((d.enabled=on("feDustOn"))) d.density=get("feDust");
    if((s.dirtAndHair.enabled=on("feHairOn"))) s.dirtAndHair.density=get("feHair");
    if(d.enabled || s.dirtAndHair.enabled) {
        d.size=get("feSize");d.contrast=get("feOpacity");s.persistence=int(get("feHold"));
    }
    auto &grain=s.grain;
    if(on("feGrain") && intOf(set,P_GR_ON,1)!=0) {
        grain.enabled=true;
        grain.amount=std::clamp(valueOf(set,P_GR_AMT,.2f),0.f,1.f);
        grain.size=std::clamp(valueOf(set,P_GR_SIZE,.8f),0.f,8.f);
        grain.density=std::clamp(valueOf(set,P_GR_DENS,1.f),0.f,1.f);
        grain.correlation=1.f-std::clamp(valueOf(set,P_GRAINCOL,.35f),0.f,1.f);
        grain.seed=intOf(set,P_SEED,0);
    }
    return s;
}

// falloff is the FL_Vignette linear AMOUNT (0..1), not exposure stops.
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
inline bool apply(OfxParamSetHandle set,int index) {
    OfxPropertySetHandle props=nullptr;char *label=nullptr;
    auto menu=getParam(set,P_PRESET);
    if(!menu || gParam->paramGetPropertySet(menu,&props)!=kOfxStatOK || !props ||
       gProp->propGetString(props,kOfxParamPropChoiceOption,index,&label)!=kOfxStatOK || !label) return false;
    for(auto r:recipes) if(!strcmp(label,r.name)) {
        if(intOf(set,"factoryTextureLock",0)) return true;
        // Optical Only must keep the existing negative and print grain scales.
        const bool scaled=intOf(set,"feEnabled",0) && intOf(set,"feScale",0);
        for(auto c:controls) if(strcmp(c.id,"feScale")) setIfExists(set,c.id,c.def);
        auto setPair=[&](const char *toggle,const char *amount,double v){
            setIfExists(set,toggle,v!=0);setIfExists(set,amount,v);
        };
        setPair("feCAOn","feCA",r.ca);setPair("feBlurOn","feBlur",r.soft);
        setPair("feVignetteOn","feVignette",r.falloff);setPair("feWeaveOn","feWeave",r.gate);
        setPair("feFlickerOn","feFlicker",r.flicker);setPair("feDustOn","feDust",r.dust);
        setPair("feHairOn","feHair",r.hair);
        setIfExists(set,"feDirection",strstr(r.name,"Anamorphic")?.7:0);
        setIfExists(set,"feScale",r.grain>0 || scaled);
        if(r.grain>0) setPair(P_GR_ON,P_GR_AMT,r.grain);
        setPair(P_HAL_ON,P_HAL_AMT,r.halo);
        setIfExists(set,P_MTF_S,r.mtf);
        setIfExists(set,"feGrain",r.grain>0);setIfExists(set,"feHalo",r.halo>0);
        setIfExists(set,"feEnabled",1);
        return true;
    }
    return false;
}
}
