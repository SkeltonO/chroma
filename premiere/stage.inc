using namespace chroma::premiere;
enum Index {
    Source, Space, Associated, Bypass,
#if defined(LENS) || defined(DIFFUSION)
    Preset, First, Count=First+std::size(optics::kControls)
#elif defined(LOOKDEV) || defined(FNWS)
    Exposure, Contrast, Saturation, Density, Hue,
#ifdef LOOKDEV
    Warmth, Tint, Toe, Shoulder, Split,
#else
    Red, Green, Blue, Power, RedLight, GreenLight, BlueLight, Position,
#endif
#ifdef LOOKDEV
    Extra, Count=Extra+std::size(extraTrims)
#else
    Count
#endif
#else
    Stock, Paper, Contrast, Push,
#ifndef PRINT
    Exposure, Grain, Seed, Freeze,
#endif
#ifndef NEGATIVE
    Saturation, Bleach,
#endif
#ifdef LAB
    Fog, Red, Green, Blue, RedGamma, GreenGamma, BlueGamma, Halo, Density,
#endif
#if defined(LIGHT) || defined(LAB)
    Extra, Process=Extra+std::size(extraTrims),
    Record1,Record2,Record3,TransferDensity,TransferChroma,
    SceneRange,StockRange,RescalePivot,SatAware,LookAmount,Count
#elif defined(NEGATIVE)
    Process,Record1,Record2,Record3,SceneRange,StockRange,RescalePivot,SatAware,Count
#elif defined(PRINT)
    Process,TransferDensity,TransferChroma,Count
#endif
#endif
};

#if defined(LIGHT) || defined(LAB) || defined(PRINT) || defined(NEGATIVE)
#include "process.inc"
#endif
PF_Err controls(PF_InData *in_data, PF_OutData *out_data){
    PF_ParamDef def{};
#ifdef NEGATIVE
    const char *spaceName="Input (output is density)";
#elif defined(PRINT)
    const char *spaceName="Output (input is density)";
#else
    const char *spaceName="Buffer space";
#endif
    PF_ADD_POPUP(spaceName,6,1,"Linear Rec.709|sRGB|ACEScct AP1|DaVinci Intermediate DWG|ACES2065-1|Rec.709 Gamma 2.4",301);
    def={}; PF_ADD_CHECKBOX("Premultiplied alpha","",false,0,302);
    def={}; PF_ADD_CHECKBOX("Bypass","",false,0,303);
#define TRIM(id,name,lo,hi,value) PF_ADD_FLOAT_SLIDERX(name,lo,hi,lo,hi,value,2,0,0,300+id)
#if defined(LENS) || defined(DIFFUSION)
    static auto names=[]{
        std::string s="Manual";
        for(auto &v:optics::kPresets){s+='|';s+=v.label;}
        return s;
    }();
    def={}; PF_ADD_POPUP("Preset",1+optics::kPresets.size(),1,names.data(),304);
    for(int i=First;i<Count;i++){
        auto &c=optics::kControls[i-First];
        TRIM(i,c.label,c.minimum,c.maximum,c.initial);
    }
#elif defined(LOOKDEV) || defined(FNWS)
    TRIM(Exposure,"Exposure (stops)",-4,4,0);
    TRIM(Contrast,"Contrast",.4,2,1);
    TRIM(Saturation,"Saturation",0,2,1);
    TRIM(Density,"Density",-1,1,0);
    TRIM(Hue,"Hue (degrees)",-180,180,0);
#ifdef LOOKDEV
    TRIM(Warmth,"Warmth",-1,1,0);
    TRIM(Tint,"Tint",-1,1,0);
    TRIM(Toe,"Toe",0,1,0);
    TRIM(Shoulder,"Shoulder",0,1,0);
    TRIM(Split,"Split tone",0,1,0);
#else
    TRIM(Red,"Red balance",0,2,1);
    TRIM(Green,"Green balance",0,2,1);
    TRIM(Blue,"Blue balance",0,2,1);
    TRIM(Power,"Printer power",-4,4,0);
    TRIM(RedLight,"Red light",-2,2,0);
    TRIM(GreenLight,"Green light",-2,2,0);
    TRIM(BlueLight,"Blue light",-2,2,0);
    def={}; PF_ADD_POPUP("Chain position",7,1,
        "Auto|Scene input|Linear DWG to buffer|FNWS working|Between negative and print|After print|Display referred",300+Position);
#endif
#else
    auto labels=[](auto rows,int count){
        std::string s;
        for(int i=0;i<count;i++){if(i)s+='|';s+=rows[i];}
        return s;
    };
    static auto film=labels(kNegativeMenu,kProcessThreeStripIdx);
    static auto paper=labels(kPrintMenu,std::size(kPrintMenu));
    def={}; PF_ADD_POPUP("Film stock",kProcessThreeStripIdx,3,film.data(),304);
    def={}; PF_ADD_POPUP("Print stock",std::size(kPrintMenu),1,paper.data(),305);
    TRIM(Contrast,"Contrast",.4,2,1);
    TRIM(Push,"Push (stops)",-2,3,0);
#ifndef PRINT
    TRIM(Exposure,"Exposure (stops)",-4,4,0);
    TRIM(Grain,"Grain",0,1,.2);
    def={}; PF_ADD_SLIDER("Seed",0,32767,0,1000,0,300+Seed);
    def={}; PF_ADD_CHECKBOX("Freeze Grain","",false,0,300+Freeze);
#endif
#ifndef NEGATIVE
    TRIM(Saturation,"Print saturation",0,2,1);
    TRIM(Bleach,"Retained silver",0,1,0);
#endif
#ifdef LAB
    TRIM(Fog,"Developer fog",0,.3,0);
    TRIM(Red,"Red speed",-2,2,0);
    TRIM(Green,"Green speed",-2,2,0);
    TRIM(Blue,"Blue speed",-2,2,0);
    TRIM(RedGamma,"Red gamma",.5,2,1);
    TRIM(GreenGamma,"Green gamma",.5,2,1);
    TRIM(BlueGamma,"Blue gamma",.5,2,1);
    TRIM(Halo,"Halation",0,1,0);
    TRIM(Density,"Print density",-.5,.5,0);
#endif
#endif
#if defined(LOOKDEV) || defined(LIGHT) || defined(LAB)
    TrimTarget defaults;
    for(int i=Extra;i<Extra+std::size(extraTrims);i++){
        const auto &t=extraTrims[i-Extra];
        TRIM(i,t.label,t.minimum,t.maximum,t.field(defaults));
    }
#endif
#if defined(LIGHT) || defined(LAB) || defined(PRINT) || defined(NEGATIVE)
    def={}; PF_ADD_POPUP("Process",std::size(processModes),1,processLabels,300+Process);
    if(auto err=transferControls(in_data,300))return err;
#endif
#if defined(LIGHT) || defined(LAB)
    def={}; PF_ADD_FLOAT_SLIDERX("Look amount",0,1,0,1,1,2,0,0,300+LookAmount);
#endif
#undef TRIM
    out_data->num_params=Count;
    return PF_Err_NONE;
}

PF_Err stage(PF_InData *in,PF_ParamDef **p,PF_LayerDef *dst){
    auto &src=p[Source]->u.ld;
    const int w=src.width,h=src.height;
    auto value=[&](int i){return float(p[i]->u.fs_d.value);};
    auto choice=[&](int i){return int(p[i]->u.pd.value)-1;};
    if(choice(Space)<0 || choice(Space)>5)return PF_Err_BAD_CALLBACK_PARAM;
    chroma::ColourContext context{chroma::BufferSpace(choice(Space))};
    bool bypass=p[Bypass]->u.bd.value;
    bool effectiveBypass = bypass;  // default, may be overridden in main branch
    std::vector<float> *coverage=nullptr;
#if defined(LENS) || defined(DIFFUSION)
    optics::Settings settings;
    int preset=choice(Preset);
    if(preset<0 || preset>int(optics::kPresets.size()))return PF_Err_BAD_CALLBACK_PARAM;
    for(int i=First;i<Count;i++){
        auto &c=optics::kControls[i-First];
        float base=c.initial;
        if(preset)for(auto &[name,v]:optics::kPresets[preset-1].values)
            if(!strcmp(name,c.name))base=v;
        settings.*c.member=std::clamp(base+(value(i)-c.initial),c.minimum,c.maximum);
    }
    bypass|=settings.identity();
    std::vector<float> alphaPlane;
    coverage=&alphaPlane;
    auto apply=[&](auto &rgb,double,double){
        filmlab_lens::Frame source(w,h),result(w,h);
        for(size_t i=0;i<source.pixels.size();i++){
            auto &v=source.pixels[i];
            v[3]=alphaPlane[i];
            for(int c=0;c<3;c++){
                v[c]=rgb[3*i+c];
#ifdef LENS
                v[c]*=v[3];
#endif
            }
        }
#ifdef LENS
        const auto ratio=in->pixel_aspect_ratio;
        float par=ratio.num>0 && ratio.den>0 ? float(ratio.num)/ratio.den : 1.f;
        optics::applyLens(source,result,settings,par,false,[]{return false;});
#else
        optics::applyDiffusion(source,result,settings);
#endif
        for(size_t i=0;i<result.pixels.size();i++){
            auto v=result.pixels[i];
#ifdef LENS
            v=optics::interpolate(source.pixels[i],v,settings.mix);
            if(v[3]>0)for(int c=0;c<3;c++)v[c]/=v[3];
            alphaPlane[i]=v[3];
#endif
            for(int c=0;c<3;c++)rgb[3*i+c]=v[c];
        }
    };
#elif defined(LOOKDEV) || defined(FNWS)
#ifdef LOOKDEV
    filmlab::LookDevParams q;
    q.rotation=value(Hue);q.warmth=value(Warmth);q.tint=value(Tint);
    q.toe=value(Toe);q.shoulder=value(Shoulder);q.split=value(Split);
#else
    fnws::Params q;
    q.input=q.output=1;
    q.chainPosition=choice(Position);
    if(q.chainPosition<0 || q.chainPosition>6)return PF_Err_BAD_CALLBACK_PARAM;
    const auto output=context;
    if(q.chainPosition>=2)context.space=chroma::BufferSpace::Linear709;
    if(q.chainPosition>=4)bypass=true;
    q.hueShift=value(Hue);q.printerPower=value(Power);
    for(int i=0;i<3;i++){
        q.balance[i]=value(Red+i);q.printerLight[i]=value(RedLight+i);
    }
#endif
    q.exposure=value(Exposure);q.contrast=value(Contrast);
    q.saturation=value(Saturation);q.density=value(Density);
#ifdef LOOKDEV
    for(int i=Extra;i<Extra+std::size(extraTrims);i++)extraTrims[i-Extra].field(q)=value(i);
    filmlab::prepareLookDev(q);
#endif
    auto apply=[&](auto &rgb,double,double){
        auto rows=[&](int a,int b){
            for(int i=a*w;i<b*w;i++){
#ifdef LOOKDEV
                filmlab::applyLookDev(rgb.data()+3*i,q);
#else
                fnws::transform(rgb.data()+3*i,q);
                if(q.chainPosition==2)output.encode(rgb.data()+3*i);
#endif
            }
        };
        filmlab::runRows(w,h,rows);
    };
#else
    Grade g;
    int n=choice(Stock),paper=choice(Paper);
    if(n<0 || n>=kProcessThreeStripIdx || paper<0 || paper>=int(std::size(kPrintMenu)))
        return PF_Err_BAD_CALLBACK_PARAM;
    g.stock=kStockPairs[n][kCanPrint[n]?paper:0];
    g.p.contrast=value(Contrast);g.p.push=value(Push);
#ifndef PRINT
    g.p.exposure=value(Exposure);g.p.grain=value(Grain);
    g.p.seed=p[Seed]->u.sd.value;g.freeze=p[Freeze]->u.bd.value;
#else
    g.p.grain=0;
    g.p.processingMode=filmlab::kModePrintDevelopedDensity;
#endif
#ifndef NEGATIVE
    g.p.printSaturation=value(Saturation);g.p.bleach=value(Bleach);
#else
    g.p.processingMode=filmlab::kModeDevelopedDensity;
#endif
#ifdef LAB
    g.p.devFog=value(Fog);g.halo=value(Halo);
    for(int c=0;c<3;c++){
        g.p.layerSpeed[c]=value(Red+c);g.p.layerGamma[c]=value(RedGamma+c);
    }
#endif
#if defined(LIGHT) || defined(LAB)
    for(int i=Extra;i<Extra+std::size(extraTrims);i++)extraTrims[i-Extra].field(g)=value(i);
#endif
    const int mode=effectiveMode(p);
    if(mode<0)return PF_Err_BAD_CALLBACK_PARAM;
    applyProcess(p,g,mode);
    // Split stages exchange raw densities. Only the scene side is encoded.
#if defined(NEGATIVE) || defined(PRINT)
    const auto scene=context;
    context.space=chroma::BufferSpace::Linear709;
#endif
#if defined(LIGHT) || defined(LAB)
    float lookAmount=value(LookAmount);
    effectiveBypass = bypass || (lookAmount == 0.0f);
#else
    effectiveBypass = bypass;
#endif
    auto apply=[&](auto &rgb,double f,double fps){
        // Capture source for partial LookAmount blending AFTER decode, BEFORE grading
        std::vector<float> source;
#if defined(LIGHT) || defined(LAB)
        if(lookAmount > 0.0f && lookAmount < 1.0f){
            source = rgb;  // capture after decode, before grading
        }
#endif
#ifdef NEGATIVE
        for(size_t i=0;i<rgb.size();i+=3)scene.decode(rgb.data()+i);
#endif
        g.render(rgb,w,h,f,fps);
#if defined(LIGHT) || defined(LAB)
        if(lookAmount > 0.0f && lookAmount < 1.0f){
            for(size_t i=0;i<rgb.size();i+=3){
                rgb[i]=source[i]+(rgb[i]-source[i])*lookAmount;
                rgb[i+1]=source[i+1]+(rgb[i+1]-source[i+1])*lookAmount;
                rgb[i+2]=source[i+2]+(rgb[i+2]-source[i+2])*lookAmount;
            }
        }
#endif
#ifdef PRINT
        for(size_t i=0;i<rgb.size();i+=3)scene.encode(rgb.data()+i);
#endif
    };
#endif
    auto alpha=p[Associated]->u.bd.value?Alpha::associated:Alpha::straight;
    Clock time{in->current_time,in->local_time_step,in->time_scale};
    return convert(src.data,src.rowbytes,dst->data,dst->rowbytes,w,h,alpha,time,
                   effectiveBypass,context,apply,coverage)?PF_Err_NONE:PF_Err_BAD_CALLBACK_PARAM;
}

#if defined(LIGHT) || defined(LAB) || defined(PRINT) || defined(NEGATIVE)
// Adaptive UI removed for stable release. All parameters statically registered.
// Host manages visibility via standard Premiere UI conventions.
#endif
