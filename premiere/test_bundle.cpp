// Exercise the compiled Mach-O entry against SDK types. No Adobe host involved.
#include "frame.h"
#ifdef CHROMA_CAMERA_REFERENCE
#include "grade.h"
#endif
#include "AEConfig.h"
#include "AE_Effect.h"
#include "AE_EffectCB.h"
#include "SPBasic.h"
#include "PrSDKAESupport.h"
#include <cassert>
#include "test_ui.h"
#include <dlfcn.h>
#include <cstdio>
#include <chrono>
#ifdef NDEBUG
#error SDK harness requires assertions enabled
#endif

static PF_PixelFormatSuite1 formats{};
static PrPixelFormat format{};
static int held=0, count=1;
#ifdef CHROMA_STUDIO
constexpr int slots=77,base=200;
#else
constexpr int slots=9,base=100;
#endif
static PF_ParamDef fields[slots]{};
int main(int argc,char**argv){
#ifdef CHROMA_CAMERA_REFERENCE
    assert(argc==3);
#else
    assert(argc==2 || (argc==3 && !strcmp(argv[2],"--bench")));
#endif
    void* bundle=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if(!bundle){puts(dlerror());return 1;}
    using Entry=PF_Err(*)(PF_Cmd,PF_InData*,PF_OutData*,PF_ParamDef**,PF_LayerDef*,void*);
    auto entry=reinterpret_cast<Entry>(dlsym(bundle,"EffectMain"));
    assert(entry);
    SPBasicSuite sp{};
    sp.AcquireSuite=[](const char* name,int32 v,const void** s)->SPErr{
        if(acquireUI(name,v,s)){++held;return 0;}
        assert(!strcmp(name,kPFPixelFormatSuite)&&v==kPFPixelFormatSuiteVersion1);
        *s=&formats;++held;return 0;
    };
    sp.ReleaseSuite=[](const char*,int32)->SPErr{--held;return 0;};
    formats.ClearSupportedPixelFormats=[](PF_ProgPtr)->PF_Err{format={};return 0;};
    formats.AddSupportedPixelFormat=[](PF_ProgPtr,PrPixelFormat f)->PF_Err{format=f;return 0;};
    formats.GetPixelFormat=[](PF_EffectWorld*,PrPixelFormat* f)->PF_Err{*f=format;return 0;};
    PF_InData in{}; PF_OutData out{};
    in.appl_id=kAppID_Premiere;in.pica_basicP=&sp;
    in.inter.add_param=[](PF_ProgPtr,PF_ParamIndex idx,PF_ParamDefPtr p)->PF_Err{
        assert(idx==-1 && count<slots && p->uu.id==base+count);
        fields[count++]=*p;return 0;
    };
    assert(!entry(PF_Cmd_GLOBAL_SETUP,&in,&out,nullptr,nullptr,nullptr));
    assert(!held && format==PrPixelFormat_BGRA_4444_32f && out.my_version==PF_VERSION(1,2,5,PF_Stage_DEVELOP,1) && out.out_flags==0x04000004);
    assert(!entry(PF_Cmd_PARAMS_SETUP,&in,&out,nullptr,nullptr,nullptr));
    assert(count==slots&&out.num_params==slots);
    PF_ParamDef* params[slots];for(int i=0;i<slots;i++)params[i]=fields+i;
    using namespace chroma::premiere;
    std::vector<BGRA> src(64*32,{.1f,.25f,.55f,.8f}),dst(src.size());
    auto &w=fields[0].u.ld;
    w.width=64;w.height=32;w.rowbytes=64*sizeof(BGRA);
    w.data=reinterpret_cast<PF_Pixel*>(src.data());
    auto result=w;result.data=reinterpret_cast<PF_Pixel*>(dst.data());
    in.local_time_step=1001;in.time_scale=24000;
    auto render=[&](int frame,bool freeze){
        in.current_time=frame*1001;fields[slots==9?6:10].u.bd.value=freeze;
        auto status=entry(PF_Cmd_RENDER,&in,&out,params,&result,nullptr);
        assert(!held);
        return status;
    };
#ifdef CHROMA_CAMERA_REFERENCE
    // One 1080p DWG/Intermediate frame, packed little-endian RGB48.
    constexpr int width=1920,height=1080;
    src.resize(width*height);dst.resize(src.size());
    FILE *file=fopen(argv[2],"rb");assert(file);
    std::vector<uint16_t> raw(3*src.size());
    assert(fread(raw.data(),2,raw.size(),file)==raw.size() && fgetc(file)==EOF);
    fclose(file);
    for(size_t i=0;i<src.size();++i)
        src[i]={raw[3*i+2]/65535.f,raw[3*i+1]/65535.f,raw[3*i]/65535.f,1};
    w.width=width;w.height=height;w.rowbytes=width*sizeof(BGRA);
    w.data=reinterpret_cast<PF_Pixel*>(src.data());
    result=w;result.data=reinterpret_cast<PF_Pixel*>(dst.data());
    fields[1].u.pd.value=4;
    const int modes[]={0,filmlab::kModeTwoStrip,filmlab::kModeThreeStrip,filmlab::kDyeIII,filmlab::kDyeIV};
    std::vector<BGRA> cpu(src.size());
    for(int mode=0;mode<5;mode++){
        fields[4].u.pd.value=mode+1;
        Grade g;
        g.p.processingMode=modes[mode];
        g.p.seed=0;
        assert(convert(src.data(),w.rowbytes,cpu.data(),w.rowbytes,width,height,
            Alpha::straight,{0,1001,24000},false,{chroma::BufferSpace(3)},
            [&](auto &rgb,double frame,double fps){g.render(rgb,width,height,frame,fps);}));
        assert(!render(0,false));
        double peak=0,sum=0;
        for(size_t i=0;i<src.size();++i){
            auto a=cpu[i],b=dst[i];
            assert(b.a==1);
            for(double d:{a.r-b.r,a.g-b.g,a.b-b.b}){
                assert(std::isfinite(d));
                peak=std::max(peak,std::abs(d));sum+=d*d;
            }
        }
        printf("process %d peak %.9g RMS %.9g\n",mode+1,peak,sqrt(sum/(3*src.size())));
    }
    return 0;
#endif
    if(argc==3){
        for(int width:{1920,3840}){
            const int height=width*9/16;
            src.resize(size_t(width)*height); dst.resize(src.size());
            for(int y=0;y<height;++y)for(int x=0;x<width;++x)
                src[y*width+x]={float(x)/width,.18f,float(y)/height,.8f};
            w.width=width;w.height=height;w.rowbytes=width*sizeof(BGRA);
            w.data=reinterpret_cast<PF_Pixel*>(src.data());
            result=w;result.data=reinterpret_cast<PF_Pixel*>(dst.data());
            for(int recipe=0;recipe<=(slots!=9?1:0);++recipe){
#ifdef CHROMA_STUDIO
                fields[2].u.pd.value=recipe?2:1;
                fields[3].u.pd.value=recipe?3:1;
#endif
                assert(!render(0,false));
                double ms[5];
                for(int i=0;i<5;++i){
                    auto start=std::chrono::steady_clock::now();
                    assert(!render(i+1,false));
                    ms[i]=std::chrono::duration<double,std::milli>(
                        std::chrono::steady_clock::now()-start).count();
                }
                for(auto px:dst)assert(std::isfinite(px.r+px.g+px.b) && px.a==.8f);
                std::sort(ms,ms+5);
                printf("%dx%d recipe=%d median %.2f ms (5 callbacks)\n",width,height,recipe,ms[2]);
            }
        }
        return 0;
    }
    assert(!render(0,false));auto first=dst;
    for(auto px:first)assert(std::isfinite(px.r+px.g+px.b) && px.r+px.g+px.b>0.f && px.a==.8f);
    assert(memcmp(first.data(),src.data(),src.size()*16));
    for(int i=1;i<120;i++){
        assert(!render(i,false)&&memcmp(first.data(),dst.data(),dst.size()*16));
        assert(!render(i,true)&&!memcmp(first.data(),dst.data(),dst.size()*16));
    }
#ifdef CHROMA_STUDIO
    // Exercise the registered menu lengths, including future appended entries.
    for(int index : {1,2,3,4,14,15}){
        auto &menu=fields[index].u.pd;
        const int initial=menu.value;
        const int minimum[]={0,6,33,11,5};
        assert(menu.num_choices>=(index<5?minimum[index]:2));
        for(int i=1;i<=menu.num_choices;i++){
            menu.value=i;
            assert(!render(1,false));
            for(auto v:dst)assert(std::isfinite(v.r+v.g+v.b)&&v.a==.8f);
        }
        for(int invalid : {0,int(menu.num_choices)+1}){
            menu.value=invalid;
            assert(render(1,false)==PF_Err_BAD_CALLBACK_PARAM);
        }
        menu.value=initial;
    }
    checkProcess(entry,in,out,params,4,68,14);
    fields[73].u.fs_d.value=15;
    fields[74].u.fs_d.value=9;
    assert(!render(0,true));
    auto conditioned=dst;
    fields[75].u.fs_d.value=.35;
    assert(!render(0,true)&&memcmp(conditioned.data(),dst.data(),dst.size()*16));
    fields[73].u.fs_d.value=fields[74].u.fs_d.value=0;
    fields[75].u.fs_d.value=.18;
    for(int look:{34,35}){
        fields[2].u.pd.value=look;
        assert(!entry(PF_Cmd_UPDATE_PARAMS_UI,&in,&out,params,nullptr,nullptr));
        assert(!(fields[68].ui_flags&PF_PUI_DISABLED));
        assert(bool(fields[70].ui_flags&PF_PUI_DISABLED)==(look==34));
        assert(!render(0,true));
        auto implicit=dst;
        fields[4].u.pd.value=look-30;
        assert(!render(0,true)&&!memcmp(implicit.data(),dst.data(),dst.size()*16));
        fields[4].u.pd.value=1;
    }
    fields[2].u.pd.value=1;
    // Process 1 is the stock chain, followed by four distinct dye models.
    std::vector<BGRA> samples;
    for(int mode=1;mode<=5;mode++){
        fields[4].u.pd.value=mode;
        assert(!render(0,true));
        for(auto previous:samples)assert(memcmp(&previous,&dst[0],sizeof(BGRA)));
        samples.push_back(dst[0]);
    }
    fields[4].u.pd.value=1;
    fields[27].u.bd.value=1; // Manual replaces the selected recipe.
    fields[45].u.bd.value=0; // Keep density grain.
    assert(!render(0,true)&&!memcmp(first.data(),dst.data(),dst.size()*16));
    fields[3].u.pd.value=3;
    assert(!render(0,true)&&!memcmp(first.data(),dst.data(),dst.size()*16));
    fields[36].u.bd.value=1; // Vignette
    assert(!render(0,true)&&memcmp(first.data(),dst.data(),dst.size()*16));
    fields[45].u.bd.value=1; // Freeze applies to grain only.
    assert(!render(0,true));
    auto frozen=dst;
    for(auto v:dst)assert(std::isfinite(v.r+v.g+v.b)&&v.a==.8f);
    assert(!render(12,true)&&!memcmp(frozen.data(),dst.data(),dst.size()*16));
    assert(!render(12,false)&&memcmp(frozen.data(),dst.data(),dst.size()*16));
    for(int i=28;i<slots;++i)
        if(fields[i].param_type==PF_Param_CHECKBOX)fields[i].u.bd.value=1;
    assert(!render(0,true));
    auto moving=dst;
    assert(!render(12,true)&&memcmp(moving.data(),dst.data(),dst.size()*16));
    for(auto v:dst)assert(std::isfinite(v.r+v.g+v.b)&&v.a==.8f);
    fields[12].u.bd.value=1;
#else
    fields[1].u.sd.value=0;
#endif
    assert(!render(24,false)&&!memcmp(src.data(),dst.data(),dst.size()*16));
    format=PrPixelFormat_BGRA_4444_8u;
    assert(render(1,false)!=0);
    puts("SDK callback harness passed: float, temporal, freeze, bypass, unsupported format");
    dlclose(bundle);
}
