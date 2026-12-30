// Exercise the compiled Mach-O entry against SDK types. No Adobe host involved.
#include "frame.h"
#include "AEConfig.h"
#include "AE_Effect.h"
#include "AE_EffectCB.h"
#include "SPBasic.h"
#include "PrSDKAESupport.h"
#include <cassert>
#include <dlfcn.h>
#include <cstdio>

static PF_PixelFormatSuite1 formats{};
static PrPixelFormat format{};
static int held=0, count=1;
#ifdef CHROMA_STUDIO
constexpr int slots=14,base=200;
#else
constexpr int slots=9,base=100;
#endif
static PF_ParamDef fields[slots]{};
int main(int argc,char**argv){
    assert(argc==2);
    void* bundle=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);
    if(!bundle){puts(dlerror());return 1;}
    using Entry=PF_Err(*)(PF_Cmd,PF_InData*,PF_OutData*,PF_ParamDef**,PF_LayerDef*,void*);
    auto entry=reinterpret_cast<Entry>(dlsym(bundle,"EffectMain"));
    assert(entry);
    SPBasicSuite sp{};
    sp.AcquireSuite=[](const char* name,int32 v,const void** s)->SPErr{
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
    assert(!held && format==PrPixelFormat_BGRA_4444_32f && out.my_version==559105 && out.out_flags==0x04000004);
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
    assert(!render(0,false));auto first=dst;
    assert(memcmp(first.data(),src.data(),src.size()*16));
    for(int i=1;i<120;i++){
        assert(!render(i,false)&&memcmp(first.data(),dst.data(),dst.size()*16));
        assert(!render(i,true)&&!memcmp(first.data(),dst.data(),dst.size()*16));
    }
#ifdef CHROMA_STUDIO
    for(int i=1;i<=33;i++){
        fields[2].u.pd.value=i;
        assert(!render(1,false));
        for(auto v:dst)assert(std::isfinite(v.r+v.g+v.b)&&v.a==.8f);
    }
    fields[2].u.pd.value=1;
    for(int i=1;i<=11;i++) {
        fields[3].u.pd.value=i;
        assert(!render(1,false));
        for(auto v:dst)assert(std::isfinite(v.r+v.g+v.b)&&v.a==.8f);
    }
    for(int i=1;i<=5;i++){
        fields[4].u.pd.value=i;
        assert(!render(1,false));
    }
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
