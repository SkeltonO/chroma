using namespace chroma::premiere;
enum Index {Source,Space,LookMenu,Elements,Process,Exposure,Contrast,Saturation,GrainGain,
            Seed,Freeze,Associated,Bypass,Response,
            Stock, Paper, Push, Fog, Bleach, Density, Separation, GrainSize, GrainDensity,
            GrainColour, Halo, Softness, Radius, Manual, FirstElement,
            Record1=FirstElement+std::size(chroma_recipes::controls),
            Record2,Record3,TransferDensity,TransferChroma,
    SceneRange,StockRange,RescalePivot,SatAware,Count};
#include "process.inc"
PF_Err controls(PF_InData *in_data,PF_OutData *out_data){
    static auto factory=menu(looks), elements=menu(chroma_recipes::recipes);
    PF_ParamDef def{};
    PF_ADD_POPUP("Buffer space",6,1,"Linear Rec.709|sRGB|ACEScct AP1|DaVinci Intermediate DWG|ACES2065-1|Rec.709 Gamma 2.4",201);
    def={}; PF_ADD_POPUP("Factory Looks",1+std::size(looks),1,factory.data(),202);
    def={}; PF_ADD_POPUP("Film Elements",1+std::size(chroma_recipes::recipes),1,elements.data(),203);
    def={}; PF_ADD_POPUP("Process",5,1,"Factory or stock|Technicolor 2-strip (estimated)|Technicolor 3-strip (estimated)|Process III model|Process IV model",204);
    def={}; PF_ADD_SLIDER("Exposure (1/100 stop)",-400,400,-200,200,0,205);
    def={}; PF_ADD_SLIDER("Contrast (%)",40,200,40,200,100,206);
    def={}; PF_ADD_SLIDER("Print saturation (%)",0,200,0,200,100,207);
    def={}; PF_ADD_SLIDER("Grain strength (%)",0,200,0,200,100,208);
    def={}; PF_ADD_SLIDER("Seed",0,32767,0,1000,0,209);
    def={}; PF_ADD_CHECKBOX("Freeze Grain","",false,0,210);
    def={}; PF_ADD_CHECKBOX("Premultiplied alpha","",false,0,211);
    def={}; PF_ADD_CHECKBOX("Bypass","",false,0,212);
    def={}; PF_ADD_SLIDER("Photographic response (%)",0,100,0,100,0,213);
    static auto film=[]{
        std::string names="Use look or default";
        for(int i=0;i<kProcessThreeStripIdx;++i){names+='|';names+=kNegativeMenu[i];}
        return names;
    }();
    static auto paper=[]{
        std::string names;
        for(auto label:kPrintMenu){if(!names.empty())names+='|';names+=label;}
        return names;
    }();
    def={}; PF_ADD_POPUP("Film stock",1+kProcessThreeStripIdx,1,film.data(),200+Stock);
    def={}; PF_ADD_POPUP("Print (manual stock)",std::size(kPrintMenu),1,paper.data(),200+Paper);
#define TRIM(i,label,lo,hi,v) PF_ADD_FLOAT_SLIDERX(label,lo,hi,lo,hi,v,3,0,0,200+i)
    TRIM(Push,"Push / pull (stops)",-3,3,0);
    TRIM(Fog,"Developer fog",0,.3,0);
    TRIM(Bleach,"Retained silver trim",-1,1,0);
    TRIM(Density,"Print density trim",-.5,.5,0);
    TRIM(Separation,"Dye separation",0,1,0);
    TRIM(GrainSize,"Grain size",0,8,.8);
    TRIM(GrainDensity,"Grain density response",0,1,1);
    TRIM(GrainColour,"Grain colour",0,1,.35);
    TRIM(Halo,"Halation trim",-1.5,1.5,0);
    TRIM(Softness,"MTF softness trim",-1,1,0);
    TRIM(Radius,"MTF radius (px)",0,8,1.2);
    def={}; PF_ADD_CHECKBOX("Replace recipe with manual","",false,0,200+Manual);
    for(int i=FirstElement;i<Record1;++i){
        auto &c=chroma_recipes::controls[i-FirstElement];
        if(c.lo==c.hi){
            def={}; PF_ADD_CHECKBOX(c.label,"",int(c.def),0,200+i);
        }else{
            TRIM(i,c.label,c.lo,c.hi,c.def);
        }
    }
#undef TRIM
    if(auto err=transferControls(in_data,200))return err;
    out_data->num_params=Count;
    return PF_Err_NONE;
}
void manualElements(PF_ParamDef **p,Grade &grade,int width){
    auto &s=grade.elements;
    auto &q=grade.p;
    auto get=[&](const char *name){
        for(int i=FirstElement;i<Record1;++i){
            auto &c=chroma_recipes::controls[i-FirstElement];
            if(!strcmp(name,c.id)){
                if(c.lo==c.hi)return float(p[i]->u.bd.value);
                return std::clamp(float(p[i]->u.fs_d.value),float(c.lo),float(c.hi));
            }
        }
        return 0.f;
    };
    auto on=[&](const char *name){return get(name)!=0;};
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
    if(on("feScale")){
        q.grainSize*=width/3840.f;
        q.prtGrainSize*=width/3840.f;
    }
    if(on("feGrain")){
        s.grain={std::clamp(q.grain,0.f,1.f),q.grainSize,q.grainDensity,1.f-q.grainColour,q.seed,true};
        q.grain=0;
    }
    if(!on("feHalo"))grade.halo=q.prtHalationAmount=0;
    if(!on("feMTF"))q.mtfSoftness=q.mtfPressure=0;
}

PF_Err studio(PF_InData *in,PF_ParamDef **p,PF_LayerDef *dst){
    auto &src=p[Source]->u.ld;
    const int space=p[Space]->u.pd.value-1, look=p[LookMenu]->u.pd.value-1;
    const int recipe=p[Elements]->u.pd.value-1, mode=effectiveMode(p);
    if(space<0||space>5||mode<0||look<0||look>int(std::size(looks))||
       recipe<0||recipe>int(std::size(chroma_recipes::recipes)))return PF_Err_BAD_CALLBACK_PARAM;
    const int stock=p[Stock]->u.pd.value-2, paper=p[Paper]->u.pd.value-1;
    if(stock < -1 || stock>=kProcessThreeStripIdx || paper<0 || paper>=int(std::size(kPrintMenu)))
        return PF_Err_BAD_CALLBACK_PARAM;
    Grade g;
    if(look)g.look(looks[look-1]);
    if(stock>=0)g.stock=kStockPairs[stock][kCanPrint[stock]?paper:0];
    if(g.stock<0||g.stock>=kStockCount)return PF_Err_BAD_CALLBACK_PARAM;
    g.p.seed=p[Seed]->u.sd.value;
    g.freeze=p[Freeze]->u.bd.value;
    const bool manual=p[Manual]->u.bd.value;
    if(recipe&&!manual)g.recipe(chroma_recipes::recipes[recipe-1],src.width);
    applyProcess(p,g,mode);
    g.p.exposure=p[Exposure]->u.sd.value/100.f;
    g.p.lightResponse=p[Response]->u.sd.value/100.f;
    g.p.contrast*=p[Contrast]->u.sd.value/100.f;
    g.p.printSaturation*=p[Saturation]->u.sd.value/100.f;
    g.p.grain*=p[GrainGain]->u.sd.value/100.f;
    g.elements.grain.amount*=p[GrainGain]->u.sd.value/100.f;
    auto value=[&](int i){return float(p[i]->u.fs_d.value);};
    g.p.push=value(Push);
    g.p.devFog=value(Fog);
    g.p.bleach=std::clamp(g.p.bleach+value(Bleach),0.f,1.f);
    float dens=value(Density);
    g.p.printDensityTrim[0]+=dens;
    g.p.printDensityTrim[1]+=dens;
    g.p.printDensityTrim[2]+=dens;
    g.p.dyeSeparation=value(Separation);
    g.p.grainSize=value(GrainSize);
    g.p.grainDensity=value(GrainDensity);
    g.p.grainColour=value(GrainColour);
    if(g.elements.grain.enabled){
        g.elements.grain.size=g.p.grainSize*src.width/3840.f;
        g.elements.grain.density=g.p.grainDensity;
        g.elements.grain.correlation=1.f-g.p.grainColour;
    }
    g.halo=std::clamp(g.halo+value(Halo),0.f,1.5f);
    g.p.mtfSoftness=std::clamp(g.p.mtfSoftness+value(Softness),0.f,1.f);
    g.p.mtfRadius=value(Radius);
    if(manual)manualElements(p,g,src.width);
    auto alpha=p[Associated]->u.bd.value?Alpha::associated:Alpha::straight;
    Clock t{in->current_time,in->local_time_step,in->time_scale};
    return convert(src.data,src.rowbytes,dst->data,dst->rowbytes,src.width,src.height,
        alpha,t,p[Bypass]->u.bd.value,{chroma::BufferSpace(space)},
        [&](auto &rgb,double f,double fps){g.render(rgb,src.width,src.height,f,fps);})
        ?PF_Err_NONE:PF_Err_BAD_CALLBACK_PARAM;
}
