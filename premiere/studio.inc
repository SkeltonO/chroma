using namespace chroma::premiere;
enum Index {Source,Space,LookMenu,Elements,Process,Exposure,Contrast,Saturation,GrainGain,
            Seed,Freeze,Associated,Bypass,Response,Count};
PF_Err controls(PF_InData *in_data,PF_OutData *out_data){
    static auto factory=menu(looks), elements=menu(chroma_recipes::recipes);
    PF_ParamDef def{};
    PF_ADD_POPUP("Buffer space",6,1,"Linear Rec.709|sRGB|ACEScct AP1|DaVinci Intermediate DWG|ACES2065-1|Rec.709 Gamma 2.4",201);
    def={}; PF_ADD_POPUP("Factory Looks",1+std::size(looks),1,factory.data(),202);
    def={}; PF_ADD_POPUP("Film Elements",1+std::size(chroma_recipes::recipes),1,elements.data(),203);
    def={}; PF_ADD_POPUP("Process",5,1,"Negative to print|Two-strip|Three-strip|Process III model|Process IV model",204);
    def={}; PF_ADD_SLIDER("Exposure (1/100 stop)",-400,400,-200,200,0,205);
    def={}; PF_ADD_SLIDER("Contrast (%)",40,200,40,200,100,206);
    def={}; PF_ADD_SLIDER("Print saturation (%)",0,200,0,200,100,207);
    def={}; PF_ADD_SLIDER("Grain strength (%)",0,200,0,200,100,208);
    def={}; PF_ADD_SLIDER("Seed",0,32767,0,1000,0,209);
    def={}; PF_ADD_CHECKBOX("Freeze Grain","",false,0,210);
    def={}; PF_ADD_CHECKBOX("Premultiplied alpha","",false,0,211);
    def={}; PF_ADD_CHECKBOX("Bypass","",false,0,212);
    def={}; PF_ADD_SLIDER("Photographic response (%)",0,100,0,100,0,213);
    out_data->num_params=Count;
    return PF_Err_NONE;
}
PF_Err studio(PF_InData *in,PF_ParamDef **p,PF_LayerDef *dst){
    auto &src=p[Source]->u.ld;
    const int space=p[Space]->u.pd.value-1, look=p[LookMenu]->u.pd.value-1;
    const int recipe=p[Elements]->u.pd.value-1, mode=p[Process]->u.pd.value-1;
    if(space<0||space>5||mode<0||mode>4||look<0||look>int(std::size(looks))||
       recipe<0||recipe>int(std::size(chroma_recipes::recipes)))return PF_Err_BAD_CALLBACK_PARAM;
    Grade g;
    if(look)g.look(looks[look-1]);
    if(g.stock<0||g.stock>=kStockCount)return PF_Err_BAD_CALLBACK_PARAM;
    g.p.seed=p[Seed]->u.sd.value;
    g.freeze=p[Freeze]->u.bd.value;
    if(recipe)g.recipe(chroma_recipes::recipes[recipe-1],src.width);
    constexpr int modes[]={0,filmlab::kModeTwoStrip,filmlab::kModeThreeStrip,filmlab::kDyeIII,filmlab::kDyeIV};
    g.p.processingMode=modes[mode];
    if(mode)g.stock=kStockPairs[2][0];
    g.p.exposure=p[Exposure]->u.sd.value/100.f;
    g.p.lightResponse=p[Response]->u.sd.value/100.f;
    g.p.contrast*=p[Contrast]->u.sd.value/100.f;
    g.p.printSaturation*=p[Saturation]->u.sd.value/100.f;
    g.p.grain*=p[GrainGain]->u.sd.value/100.f;
    g.elements.grain.amount*=p[GrainGain]->u.sd.value/100.f;
    auto alpha=p[Associated]->u.bd.value?Alpha::associated:Alpha::straight;
    Clock t{in->current_time,in->local_time_step,in->time_scale};
    return convert(src.data,src.rowbytes,dst->data,dst->rowbytes,src.width,src.height,
        alpha,t,p[Bypass]->u.bd.value,{chroma::BufferSpace(space)},
        [&](auto &rgb,double f,double fps){g.render(rgb,src.width,src.height,f,fps);})
        ?PF_Err_NONE:PF_Err_BAD_CALLBACK_PARAM;
}
