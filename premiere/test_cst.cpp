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
constexpr int slots=6,base=400;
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
    assert(!held && format==PrPixelFormat_BGRA_4444_32f && out.my_version==PF_VERSION(1,2,5,PF_Stage_DEVELOP,1) && out.out_flags==(PF_OutFlag_NON_PARAM_VARY|PF_OutFlag_SEND_UPDATE_PARAMS_UI|PF_OutFlag_DEEP_COLOR_AWARE) && out.out_flags2==PF_OutFlag2_FLOAT_COLOR_AWARE);
    assert(!entry(PF_Cmd_PARAMS_SETUP,&in,&out,nullptr,nullptr,nullptr));
    assert(count==slots&&out.num_params==slots);
    PF_ParamDef* params[slots];for(int i=0;i<slots;i++)params[i]=fields+i;
    using namespace chroma::premiere;
    assert(fields[1].u.pd.num_choices==15 && fields[2].u.pd.num_choices==6);
    BGRA src{},dst{};
    auto &w=fields[0].u.ld;
    w.width=w.height=1;w.rowbytes=sizeof src;
    w.data=reinterpret_cast<PF_Pixel*>(&src);
    auto result=w;result.data=reinterpret_cast<PF_Pixel*>(&dst);
    auto render=[&](){return entry(PF_Cmd_RENDER,&in,&out,params,&result,nullptr);};
    auto run=[&](BGRA px,int input,int output,float amount=1.f,bool bypass=false){
        src=px; dst={};
        fields[1].u.pd.value=input;fields[2].u.pd.value=output;
        fields[4].u.bd.value=bypass;fields[5].u.fs_d.value=amount;
        assert(!render() && !held && dst.a==px.a);
        return dst;
    };
    auto close=[](BGRA a,BGRA b){
        assert(fabsf(a.r-b.r)<1e-5f && fabsf(a.g-b.g)<1e-5f && fabsf(a.b-b.b)<1e-5f && a.a==b.a);
    };
    BGRA hdr={-.2f,1.4f,-0.f,.3f},px={.14f,.32f,.5f,.8f};
    run(hdr,1,3,1,true);assert(!memcmp(&hdr,&dst,sizeof hdr));
    run(hdr,1,3,0);assert(!memcmp(&hdr,&dst,sizeof hdr));
    close(run(px,2,1),px);
    float linear=powf((.5f+.055f)/1.055f,2.4f);
    assert(fabsf(run(px,1,1).r-linear)<1e-5f);
    assert(fabsf(run(px,1,1,.5f).r-(linear+.5f)/2)<1e-5f);
    assert(fabsf(run(px,2,6).r-powf(.5f,1.f/2.4f))<1e-5f);
    const int inverse[]={0,2,1,5,6,10};
    for(int output=2;output<=5;++output){
        auto encoded=run(px,2,output);
        assert(fabsf(encoded.r-px.r)>1e-5f);
        close(run(encoded,inverse[output],1),px);
    }
    float rgb[]={px.r,px.g,px.b},ap1[3];
    filmlab::encodeTimeline(rgb,ap1,5);
    close(run({ap1[2],ap1[1],ap1[0],px.a},5,1),px);
    BGRA dark={.04f,.04f,.04f,.5f};
    auto clipped=run(dark,5,3);
    fields[3].u.bd.value=true;
    close(run(dark,5,3),dark);
    assert(clipped.r>dark.r);
    close(run(hdr,2,1),{0,1,0,hdr.a});
    format=PrPixelFormat_BGRA_4444_8u;
    assert(render()==PF_Err_BAD_CALLBACK_PARAM && !held);
    puts("CST format, bypass, alpha, signed, blend and colour transforms passed");
}
