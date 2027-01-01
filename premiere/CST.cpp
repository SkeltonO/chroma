#include "frame.h"
#include "AEConfig.h"
#include "AE_Effect.h"
#include "AE_EffectCBSuites.h"
#include "AE_EffectCB.h"
#include "AE_Macros.h"
#include "SPBasic.h"
#include "AE_EffectSuites.h"
#include "PrSDKAESupport.h"
#include "Param_Utils.h"

namespace {
enum Index { Source, InputSpace, OutputSpace, Signed, Bypass, Amount, Count };
PF_Err controls(PF_InData *in_data, PF_OutData *out_data) {
    PF_ParamDef def{};
    PF_ADD_POPUP("Input Space",15,1,
        "sRGB (Rec.709)|Scene-linear|ACEScct|DaVinci Intermediate|ACEScct / AP1|DaVinci Intermediate / Wide Gamut|ARRI LogC3 EI 800 / AWG3|Sony S-Log3 / S-Gamut3.Cine|RED Log3G10 / REDWideGamutRGB|ACES2065-1 / AP0|Panasonic V-Log / Rec.2020|Fujifilm F-Log / Rec.2020|Fujifilm F-Log2 / Rec.2020|DJI D-Log / Rec.2020|Apple Log / Rec.2020",401);
    def={}; PF_ADD_POPUP("Output Space",6,1,
        "Linear Rec.709|sRGB|ACEScct AP1|DaVinci Intermediate DWG|ACES2065-1|Rec.709 Gamma 2.4",402);
    def={}; PF_ADD_CHECKBOX("Signed Input","",false,0,403);
    def={}; PF_ADD_CHECKBOX("Bypass","",false,0,404);
    def={}; PF_ADD_FLOAT_SLIDERX("Amount",0,1,0,1,1,2,0,0,405);
    out_data->num_params=Count;
    return PF_Err_NONE;
}

PF_Err dispatch(PF_Cmd cmd,PF_InData* in,PF_OutData* out,PF_ParamDef** p,
                PF_LayerDef* dst,const PF_PixelFormatSuite1* suite) {
    if(cmd==PF_Cmd_GLOBAL_SETUP){
        out->my_version=PF_VERSION(1,2,0,PF_Stage_DEVELOP,1);
        out->out_flags=PF_OutFlag_NON_PARAM_VARY|PF_OutFlag_SEND_UPDATE_PARAMS_UI|PF_OutFlag_DEEP_COLOR_AWARE;
        out->out_flags2=PF_OutFlag2_FLOAT_COLOR_AWARE|PF_OutFlag2_SUPPORTS_SMART_RENDER;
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
    const int input=p[InputSpace]->u.pd.value-1, output=p[OutputSpace]->u.pd.value-1;
    if(input<0 || input>=15 || output<0 || output>=6)return PF_Err_BAD_CALLBACK_PARAM;
    const bool keepSigned=p[Signed]->u.bd.value;
    const float amount=p[Amount]->u.fs_d.value;
    const chroma::ColourContext target{chroma::BufferSpace(output)};
    auto transform=[&](std::vector<float>& rgb,double,double){
        for(size_t i=0;i<rgb.size();i+=3){
            float *v=rgb.data()+i;
            float original[]={v[0],v[1],v[2]};
            chroma::ColourContext::decodeFilmInput(v,input,keepSigned);
            if(amount<1.f){
                // The unchanged endpoint is the source read in the destination space.
                target.decode(original);
                for(int c=0;c<3;++c)v[c]=original[c]+amount*(v[c]-original[c]);
            }
            target.encode(v);
            for(int c=0;c<3;++c)v[c]=std::clamp(v[c],0.f,1.f);
        }
    };
    return convert(src.data,src.rowbytes,dst->data,dst->rowbytes,src.width,src.height,
                   Alpha::straight,{0,1,1},p[Bypass]->u.bd.value || amount==0.f,
                   {chroma::BufferSpace::Linear709},transform) ? PF_Err_NONE : PF_Err_BAD_CALLBACK_PARAM;
}
}

PF_Err smartRender(PF_InData* in, PF_OutData* out, PF_ParamDef** params, PF_LayerDef* output,
                   const PF_PixelFormatSuite1* suite, void* extra) {
    auto *sr = static_cast<PF_SmartRenderExtra*>(extra);
    const bool bypass = params[Bypass]->u.bd.value;
    const float amount = params[Amount]->u.fs_d.value;
    if (bypass || amount == 0.f) {
        return PF_Err_NONE;
    }
    PF_EffectWorld *input_world = nullptr, *output_world = nullptr;
    if (auto err = sr->cb->checkout_layer_pixels(in->effect_ref, 0, &input_world)) return err;
    if (auto err = sr->cb->checkout_output(in->effect_ref, &output_world)) return err;
    const int input = params[InputSpace]->u.pd.value - 1;
    const int outputSpace = params[OutputSpace]->u.pd.value - 1;
    const bool keepSigned = params[Signed]->u.bd.value;
    using namespace chroma::premiere;
    const chroma::ColourContext target{chroma::BufferSpace(outputSpace)};
    auto transform = [&](std::vector<float>& rgb, double, double) {
        for (size_t i = 0; i < rgb.size(); i += 3) {
            float *v = rgb.data() + i;
            float original[] = {v[0], v[1], v[2]};
            chroma::ColourContext::decodeFilmInput(v, input, keepSigned);
            if (amount < 1.f) {
                target.decode(original);
                for (int c = 0; c < 3; ++c) v[c] = original[c] + amount * (v[c] - original[c]);
            }
            target.encode(v);
            for (int c = 0; c < 3; ++c) v[c] = std::clamp(v[c], 0.f, 1.f);
        }
    };
    convert(input_world->data, input_world->rowbytes, output_world->data, output_world->rowbytes,
            input_world->width, input_world->height,
            Alpha::straight, {0, 1, 1}, false,
            {chroma::BufferSpace::Linear709}, transform);
    return PF_Err_NONE;
}

extern "C" __attribute__((visibility("default"))) PF_Err EffectMain(
    PF_Cmd cmd,PF_InData* in,PF_OutData* out,PF_ParamDef** params,PF_LayerDef* output,void* extra) {
    if(in->appl_id!=kAppID_Premiere)return PF_Err_BAD_CALLBACK_PARAM;
    if(cmd==PF_Cmd_PARAMS_SETUP)return controls(in,out);
    if(cmd==PF_Cmd_SMART_RENDER){
        auto *sp = in->pica_basicP;
        const void *raw = nullptr;
        if(!sp || sp->AcquireSuite(kPFPixelFormatSuite, kPFPixelFormatSuiteVersion1, &raw) || !raw)
            return PF_Err_BAD_CALLBACK_PARAM;
        PF_Err result;
        try {
            result = smartRender(in, out, params, output,
                                 static_cast<const PF_PixelFormatSuite1*>(raw), extra);
        } catch(const std::bad_alloc&){result = PF_Err_OUT_OF_MEMORY;}
        catch(...){result = PF_Err_INTERNAL_STRUCT_DAMAGED;}
        sp->ReleaseSuite(kPFPixelFormatSuite, kPFPixelFormatSuiteVersion1);
        return result;
    }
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
