// Load the real bundles side by side. Exercise setup, float frames and density handoff.
#include "frame.h"
#include "AEConfig.h"
#include "AE_Effect.h"
#include "AE_EffectCB.h"
#include "SPBasic.h"
#include "PrSDKAESupport.h"
#include <cassert>
#include "test_ui.h"
#include <cstdio>
#include <dlfcn.h>
using namespace chroma::premiere;
using Pixels=std::vector<BGRA>;
using Entry=PF_Err(*)(PF_Cmd,PF_InData*,PF_OutData*,PF_ParamDef**,PF_LayerDef*,void*);
static PF_PixelFormatSuite1 formats{};
static SPBasicSuite sp{};
static int held;
struct Effect {
    PF_InData in{};
    PF_OutData out{};
    PF_ParamDef fields[128]{};
    PF_ParamDef *p[128]{};
    int count=1;
    Entry entry;
    explicit Effect(const char *path){
        auto bundle=dlopen(path,RTLD_NOW|RTLD_LOCAL);
        assert(bundle);
        entry=reinterpret_cast<Entry>(dlsym(bundle,"EffectMain"));
        assert(entry);
        in.appl_id=kAppID_Premiere;in.pica_basicP=&sp;
        in.effect_ref=reinterpret_cast<PF_ProgPtr>(this);
        in.inter.add_param=[](PF_ProgPtr ref,PF_ParamIndex idx,PF_ParamDefPtr def)->PF_Err{
            auto &fx=*reinterpret_cast<Effect*>(ref);
            assert(idx==-1 && fx.count<128 && def->uu.id==300+fx.count);
            fx.fields[fx.count++]=*def;
            return 0;
        };
        assert(!entry(PF_Cmd_GLOBAL_SETUP,&in,&out,nullptr,nullptr,nullptr));
        assert(!held && out.my_version==559105 && out.out_flags==0x04000004);
        assert(!entry(PF_Cmd_PARAMS_SETUP,&in,&out,nullptr,nullptr,nullptr));
        assert(out.num_params==count);
        for(int i=0;i<count;i++)p[i]=fields+i;
        in.local_time_step=1001;in.time_scale=24000;in.current_time=3003;
    }
    Pixels render(Pixels &src,bool invalid=false){
        Pixels dst(src.size());
        auto &w=fields[0].u.ld;
        w.width=32;w.height=16;w.rowbytes=32*sizeof(BGRA);
        w.data=reinterpret_cast<PF_Pixel*>(src.data());
        auto result=w;result.data=reinterpret_cast<PF_Pixel*>(dst.data());
        auto err=entry(PF_Cmd_RENDER,&in,&out,p,&result,nullptr);
        assert(!held && err==(invalid?PF_Err_BAD_CALLBACK_PARAM:PF_Err_NONE));
        if(!invalid)for(auto v:dst)assert(std::isfinite(v.r+v.g+v.b)&&v.a==.75f);
        return dst;
    }
};
static bool exact(const Pixels &a,const Pixels &b){
    return !memcmp(a.data(),b.data(),a.size()*sizeof(BGRA));
}
int main(int argc,char **argv){
    assert(argc==9);
    sp.AcquireSuite=[](const char* name,int32 v,const void** s)->SPErr{
        if(acquireUI(name,v,s)){++held;return 0;}
        assert(!strcmp(name,kPFPixelFormatSuite)&&v==kPFPixelFormatSuiteVersion1);
        *s=&formats;++held;return 0;
    };
    sp.ReleaseSuite=[](const char*,int32)->SPErr{--held;return 0;};
    formats.ClearSupportedPixelFormats=[](PF_ProgPtr)->PF_Err{return 0;};
    formats.AddSupportedPixelFormat=[](PF_ProgPtr,PrPixelFormat f)->PF_Err{
        assert(f==PrPixelFormat_BGRA_4444_32f);return 0;
    };
    formats.GetPixelFormat=[](PF_EffectWorld*,PrPixelFormat* f)->PF_Err{
        *f=PrPixelFormat_BGRA_4444_32f;return 0;
    };
    Pixels src(32*16);
    for(int i=0;i<512;i++)src[i]={.01f+.01f*(i%33),.03f+.02f*(i%19),.04f+.05f*(i%27),.75f};
    for(int i=1;i<argc;i++){
        Effect fx(argv[i]);
        fx.fields[3].u.bd.value=1;
        assert(exact(fx.render(src),src));
        fx.fields[3].u.bd.value=0;
        for(int j=1;j<fx.count;j++){
            if(fx.fields[j].param_type!=PF_Param_POPUP)continue;
            auto &menu=fx.fields[j].u.pd;
            auto initial=menu.value;
            menu.value=0;fx.render(src,true);
            menu.value=menu.num_choices+1;fx.render(src,true);
            for(int k=1;k<=menu.num_choices;k++){menu.value=k;fx.render(src);}
            menu.value=initial;
        }
        auto baseline=fx.render(src);
        if(i==1 || i==2){
            const int first = i==1 ? 25 : 58; // index of Extra in Light/Lab enum
            const int expected_count = i==1 ? 52 : 92; // actual counts for Light/Lab
            const int process = expected_count - 11; // Process + 5 transfer + 4 range + LookAmount
            printf("DEBUG: i=%d fx.count=%d expected=%d\n", i, fx.count, expected_count);
            assert(fx.count == expected_count);
            // Test each process mode renders differently
            for(int mode=2;mode<=5;mode++){
                fx.fields[process].u.pd.value=mode;
                auto reference=fx.render(src);
                assert(!exact(reference,baseline));
                // Test transfer controls affect output where applicable
                for(int j=1;j<=5;j++){
                    auto &v=fx.fields[process+j].u.fs_d.value;
                    const auto initial=v;
                    v+=.15;
                    auto result = fx.render(src);
                    // Record3 (j=3) inactive for modes 2,4
                    bool shouldChange = !(j==3 && (mode==2 || mode==4));
                    assert(exact(reference,result) == !shouldChange);
                    v=initial;
                }
            }
            fx.fields[process].u.pd.value=1;
            assert(exact(fx.render(src),baseline));
            // Extra trims affect output
            fx.fields[first].u.fs_d.value=.7;
            assert(!exact(fx.render(src),baseline));
            fx.fields[first].u.fs_d.value=0;
            if(i==2){
                for(int j=36;j<46;j++){
                    auto &v=fx.fields[j].u.fs_d.value;
                    const auto initial=v;
                    v=initial+.1;
                    assert(!exact(fx.render(src),baseline));
                    v=initial;
                }
            }
        }
        if(i==1 || i==2){
            fx.fields[2].u.bd.value=1; // Associated alpha: decode/encode cancel on straight source
            auto baseAssoc=fx.render(src);
            auto &amount=fx.fields[fx.count-1].u.fs_d.value; // Look Amount
            const auto initial=amount;
            amount=0.f;
            assert(exact(fx.render(src),src)); // zero amount passes source straight through
            amount=.5f;
            assert(!exact(fx.render(src),src));
            assert(!exact(fx.render(src),baseAssoc));
            amount=initial;
            assert(exact(fx.render(src),baseAssoc));
            // amount=0.f; // reset Look Amount - keep at initial for subsequent tests
            fx.fields[2].u.bd.value=0; // reset Associated
        }
        if(i<=3){
            // Re-establish clean baseline for range test
            auto rangeBaseline = fx.render(src);
            const int range=fx.count-5; // SceneRange: four range trims + LookAmount follow
            auto trim=[&](int offset)->auto&{return fx.fields[range+offset].u.fs_d.value;};
            fprintf(stderr, "Range test: range index=%d, fx.count=%d\n", range, fx.count);
            fprintf(stderr, "Range test: SceneRange idx=%d, StockRange idx=%d\n", range, range+1);
            // Range adaptation: incomplete ranges don't affect output
            trim(0)=15; // SceneRange only
            fprintf(stderr, "Range test: set SceneRange=15, SceneRange param=%.2f, StockRange param=%.2f\n", 
                fx.fields[range].u.fs_d.value, fx.fields[range+1].u.fs_d.value);
            auto r1 = fx.render(src);
            assert(exact(rangeBaseline,r1)); // StockRange=0 so no effect
            trim(1)=8; // Both positive
            fprintf(stderr, "Range test: set StockRange=8, SceneRange param=%.2f, StockRange param=%.2f\n", 
                fx.fields[range].u.fs_d.value, fx.fields[range+1].u.fs_d.value);
            auto r2 = fx.render(src);
            assert(!exact(rangeBaseline,r2)); // Should differ
            auto conditioned=r2;
            trim(2)=.3; // RescalePivot
            auto r3 = fx.render(src);
            assert(!exact(conditioned,r3));
            trim(3)=0; // SatAware
            auto r4 = fx.render(src);
            assert(!exact(r3,r4));
            trim(0)=trim(1)=0; // Reset both
            auto r5 = fx.render(src);
            assert(exact(rangeBaseline,r5));
        }
        if(i==5){
            assert(fx.count==17);
            fx.fields[4].u.fs_d.value=1;
            fx.fields[1].u.pd.value=3;
            for(int position=4;position<=7;position++){
                fx.fields[16].u.pd.value=position;
                assert(exact(fx.render(src),src));
            }
            fx.fields[16].u.pd.value=1;
            fx.fields[1].u.pd.value=1;
        }
        if(i==6){
            assert(fx.count==61);
            for(int space=1;space<=6;space++){
                fx.fields[1].u.pd.value=space;
                auto neutral=fx.render(src);
                fx.fields[29].u.fs_d.value=.4; // Shadow saturation
                fx.fields[31].u.fs_d.value=1.3;
                auto split=fx.render(src);
                assert(!exact(split,neutral));
                fx.fields[59].u.fs_d.value=.8;
                auto shifted=fx.render(src);
                assert(!exact(split,shifted));
                fx.fields[60].u.fs_d.value=.7;
                assert(!exact(shifted,fx.render(src)));
                fx.fields[58].u.fs_d.value=0;
                assert(exact(neutral,fx.render(src)));
                fx.fields[58].u.fs_d.value=1;
                fx.fields[59].u.fs_d.value=fx.fields[60].u.fs_d.value=.5;
                fx.fields[29].u.fs_d.value=fx.fields[31].u.fs_d.value=1;
            }
            fx.fields[1].u.pd.value=1;
            fx.fields[4].u.fs_d.value=1;
            fx.fields[14].u.fs_d.value=0;
            assert(exact(fx.render(src),src));
            fx.fields[14].u.fs_d.value=1;
            fx.fields[4].u.fs_d.value=0;
            fx.fields[57].u.fs_d.value=.5;
            assert(!exact(fx.render(src),baseline));
            fx.fields[57].u.fs_d.value=0;
        }
        if(i>=7)fx.fields[4].u.pd.value=2;
        else if(i>=5)fx.fields[4].u.fs_d.value=.4;
        else if(i==2)fx.fields[15].u.fs_d.value=.12;
        else fx.fields[6].u.fs_d.value=1.3;
        auto changed=fx.render(src);
        assert(!exact(changed,baseline)&&exact(changed,fx.render(src)));
        printf("%s OK (%d parameters)\n",argv[i],fx.count);
    }
    Effect light(argv[1]),neg(argv[3]),print(argv[4]);
    int checked=0;
    for(int paper=1;paper<=neg.fields[5].u.pd.num_choices;paper++)
    for(int space=1;space<=6;space++)for(int stock=1;stock<=neg.fields[4].u.pd.num_choices;stock++){
        for(auto fx:{&light,&neg,&print}){
            fx->fields[1].u.pd.value=space;
            fx->fields[4].u.pd.value=stock;
            fx->fields[5].u.pd.value=paper;
        }
        ++checked;
        auto density=neg.render(src);
        assert(exact(print.render(density),light.render(src)));
    }
    printf("%d split and combined renders match across all stocks, prints and six encodings\n",checked);
    assert(neg.count==20 && print.count==13);
    float peak=0;
    for(int mode:{2,3,1}){
        neg.fields[12].u.pd.value=print.fields[10].u.pd.value=mode;
        for(auto fx:{&neg,&print}){
            uiFields=fx->fields;
            assert(!fx->entry(PF_Cmd_UPDATE_PARAMS_UI,&fx->in,&fx->out,fx->p,nullptr,nullptr));
            auto active=[&](int j){return !(fx->fields[j].ui_flags&PF_PUI_DISABLED);};
            assert(active(4)==(mode==1) && active(7)==(mode==1));
            assert(active(6)==(mode==1 || fx==&neg));
            if(fx==&neg){
                assert(active(8) && active(13)==(mode>1) && active(15)==(mode==3));
            }else assert(active(11)==(mode>1) && active(12)==(mode>1));
        }
        if(mode==1)break;
        light.fields[29].u.pd.value=mode+2;
        for(int space=1;space<=6;space++)for(int trim:{0,1}){
            for(auto fx:{&light,&neg,&print})fx->fields[1].u.pd.value=space;
            neg.fields[6].u.fs_d.value=light.fields[6].u.fs_d.value=1+.17*trim;
            neg.fields[8].u.fs_d.value=light.fields[8].u.fs_d.value=.23*trim;
            for(int i=0;i<3;i++)
                neg.fields[13+i].u.fs_d.value=light.fields[30+i].u.fs_d.value=(.18-.15*i)*trim;
            print.fields[11].u.fs_d.value=light.fields[33].u.fs_d.value=.09*trim;
            print.fields[12].u.fs_d.value=light.fields[34].u.fs_d.value=1-.22*trim;
            print.fields[6].u.fs_d.value=1.6; // Contrast belongs to capture.
            auto records=neg.render(src);
            auto result=print.render(records),reference=light.render(src);
            for(size_t j=0;j<src.size();j++){
                const auto a=result[j],b=reference[j];
                peak=std::max({peak,std::abs(a.r-b.r),std::abs(a.g-b.g),std::abs(a.b-b.b)});
            }
        }
    }
    printf("24 split Process III/IV comparisons against Light, peak %.9g\n",peak);
    assert(peak<1e-5f);
}
