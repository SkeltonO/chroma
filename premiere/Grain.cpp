#include "frame.h"
#include "AEConfig.h"
#include "AE_Effect.h"
#include "AE_EffectCB.h"
#include "AE_Macros.h"
#include "SPBasic.h"
#include "AE_EffectSuites.h"
#include "PrSDKAESupport.h"
#include "Param_Utils.h"

#if defined(CHROMA_STAGE)
#include "stage.h"
#elif defined(CHROMA_STUDIO)
#include "grade.h"
#endif
namespace {
#if defined(CHROMA_STAGE)
#include "stage.inc"
#elif defined(CHROMA_STUDIO)
#include "studio.inc"
#else
enum Index { Source, Amount, GrainSize, Density, Colour, Seed, Freeze, Associated, Space, Count };
PF_Err controls(PF_InData *in_data, PF_OutData *out_data) {
    PF_ParamDef def{};
    PF_ADD_SLIDER("Amount (%)",0,100,0,100,20,101);
    def={}; PF_ADD_SLIDER("Size (hundredths)",0,800,0,320,80,102);
    def={}; PF_ADD_SLIDER("Density (%)",0,100,0,100,100,103);
    def={}; PF_ADD_SLIDER("Colour (%)",0,100,0,100,35,104);
    def={}; PF_ADD_SLIDER("Seed",0,32767,0,1000,0,105);
    def={}; PF_ADD_CHECKBOX("Freeze Grain","",false,0,106);
    def={}; PF_ADD_CHECKBOX("Premultiplied alpha","",false,0,107);
    def={}; PF_ADD_POPUP("Buffer space",6,1,"Linear Rec.709|sRGB|ACEScct AP1|DaVinci Intermediate DWG|ACES2065-1|Rec.709 Gamma 2.4",108);
    out_data->num_params=Count;
    return PF_Err_NONE;
}

#endif
PF_Err dispatch(PF_Cmd cmd,PF_InData* in,PF_OutData* out,PF_ParamDef** p,
                PF_LayerDef* dst,const PF_PixelFormatSuite1* suite) {
    if(cmd==PF_Cmd_GLOBAL_SETUP){
        out->my_version=PF_VERSION(1,1,1,PF_Stage_DEVELOP,1);
        out->out_flags=PF_OutFlag_NON_PARAM_VARY|PF_OutFlag_SEND_UPDATE_PARAMS_UI;
        if(auto err=suite->ClearSupportedPixelFormats(in->effect_ref))return err;
        return suite->AddSupportedPixelFormat(in->effect_ref,PrPixelFormat_BGRA_4444_32f);
    }
    using namespace chroma::premiere;
    auto &src=p[Source]->u.ld;
    for(auto *world:{&src,dst}){
        PrPixelFormat fmt{};
        if(suite->GetPixelFormat(world,&fmt)||fmt!=PrPixelFormat_BGRA_4444_32f)
            return PF_Err_BAD_CALLBACK_PARAM;
    }
    if(src.width!=dst->width||src.height!=dst->height)return PF_Err_BAD_CALLBACK_PARAM;
#if defined(CHROMA_STAGE)
    return stage(in,p,dst);
#elif defined(CHROMA_STUDIO)
    return studio(in,p,dst);
#else
    Settings s;
    auto fraction=[&](Index i){return p[i]->u.sd.value/100.f;};
    s.grain={fraction(Amount),fraction(GrainSize),fraction(Density),1.f-fraction(Colour),
             int(p[Seed]->u.sd.value),true};
    auto alpha=p[Associated]->u.bd.value?Alpha::associated:Alpha::straight;
    Clock time{in->current_time,in->local_time_step,in->time_scale};
    const int space=p[Space]->u.pd.value-1;
    if(space<0 || space>5)return PF_Err_BAD_CALLBACK_PARAM;
    return process(src.data,src.rowbytes,dst->data,dst->rowbytes,src.width,src.height,
                   alpha,time,s,p[Freeze]->u.bd.value,false,{chroma::BufferSpace(space)})?PF_Err_NONE:PF_Err_BAD_CALLBACK_PARAM;
#endif
}
}
extern "C" __attribute__((visibility("default"))) PF_Err EffectMain(
    PF_Cmd cmd,PF_InData* in,PF_OutData* out,PF_ParamDef** params,PF_LayerDef* output,void*) {
    if(in->appl_id!=kAppID_Premiere)return PF_Err_BAD_CALLBACK_PARAM;
    if(cmd==PF_Cmd_PARAMS_SETUP)return controls(in,out);
#if defined(CHROMA_STUDIO) || !defined(CHROMA_STAGE) || defined(LIGHT) || defined(LAB) || defined(PRINT) || defined(NEGATIVE)
    if(cmd==PF_Cmd_UPDATE_PARAMS_UI){
        auto *sp=in->pica_basicP;
        const void *suite=nullptr;
        if(!sp || sp->AcquireSuite(kPFParamUtilsSuite,kPFParamUtilsSuiteVersion3,&suite))
            return PF_Err_NONE;
        auto *ui=static_cast<const PF_ParamUtilsSuite3*>(suite);
        const int mode = effectiveMode(params);
        for(int i=1;i<Count;i++){
#if defined(CHROMA_STUDIO) || defined(LIGHT) || defined(LAB) || defined(NEGATIVE) || defined(PRINT)
            bool active=processActive(params,i);
            bool visible=true;
#if !defined(CHROMA_STUDIO)
            const int n=params[Stock]->u.pd.value-1;
            if(i==Paper){
                active &= n>=0 && n<kProcessThreeStripIdx && kCanPrint[n];
                visible = active; // Hide print stock if not applicable
            }
            // P1-3: Hide transfer block controls for modes that don't use them
            if(mode==filmlab::kModeTwoStrip || mode==filmlab::kDyeIII){
                if(i==Record3) visible=false; // Record 3 not used in 2-strip modes
            }
            if(mode==0){
                // Ordinary stock mode: hide transfer controls
                if(i==TransferDensity || i==TransferChroma) visible=false;
            }
            // SceneRange/StockRange gate RescalePivot and SatAware
            if(i==RescalePivot || i==SatAware){
                visible = active; // Hide when gated off
            }
#endif
#else
            if(i<GrainSize)continue;
            bool active=params[Amount]->u.sd.value>0;
            bool visible=active;
#endif
            auto copy=*params[i];
            if(active) copy.ui_flags &= ~PF_PUI_DISABLED;
            else copy.ui_flags |= PF_PUI_DISABLED;
            if(!visible) copy.ui_flags |= PF_PUI_INVISIBLE;
            else copy.ui_flags &= ~PF_PUI_INVISIBLE;
            if(copy.ui_flags!=params[i]->ui_flags) ui->PF_UpdateParamUI(in->effect_ref,i,&copy);
        }
        sp->ReleaseSuite(kPFParamUtilsSuite,kPFParamUtilsSuiteVersion3);
        return PF_Err_NONE;
    }
#endif
    if(cmd!=PF_Cmd_GLOBAL_SETUP && cmd!=PF_Cmd_RENDER)return PF_Err_NONE;
    auto *sp=in->pica_basicP;
    const void *raw=nullptr;
    if(!sp||sp->AcquireSuite(kPFPixelFormatSuite,kPFPixelFormatSuiteVersion1,&raw)||!raw)
        return PF_Err_BAD_CALLBACK_PARAM;
    PF_Err result;
    try {
        result=dispatch(cmd,in,out,params,output,static_cast<const PF_PixelFormatSuite1*>(raw));
    } catch(const std::bad_alloc&){result=PF_Err_OUT_OF_MEMORY;}
      catch(...){result=PF_Err_INTERNAL_STRUCT_DAMAGED;}
    sp->ReleaseSuite(kPFPixelFormatSuite,kPFPixelFormatSuiteVersion1);
    return result;
}
