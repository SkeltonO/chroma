// Included inside the existing headless OFX preset suite by split_grades.py.
// Supply RGB float frames to the real wrapper, including both spatial passes.
static void gradeFrame(int i, const std::string &key, const std::filesystem::path &dir) {
    static int w,h;
    static std::vector<float> src,dst;
    std::ifstream size(dir/"size.txt");
    assert(size >> w >> h && w>0 && h>0 && w<=8192 && h<=8192);
    src.resize(size_t(w)*h*3);
    dst.assign(src.size(),NAN);
    auto bytes=src.size()*sizeof(float);
    const auto density=dir/(key+".density");
    std::ifstream input(i==5 ? dir/"input.rgb" : density,std::ios::binary);
    assert(input.read(reinterpret_cast<char *>(src.data()),bytes));
    auto oldEffect=*gEffect;
    auto oldProp=*gProp;
    auto oldParam=*gParam;
    gEffect->clipGetHandle=[](OfxImageEffectHandle,const char *name,OfxImageClipHandle *out,OfxPropertySetHandle *) {
        *out=(OfxImageClipHandle)(!strcmp(name,kOfxImageEffectSimpleSourceClipName) ? src.data() : dst.data());
        return kOfxStatOK;
    };
    gEffect->clipGetImage=[](OfxImageClipHandle handle,double,const OfxRectD *,OfxPropertySetHandle *out) {
        *out=(OfxPropertySetHandle)handle;
        return kOfxStatOK;
    };
    gEffect->clipReleaseImage=[](OfxPropertySetHandle){return kOfxStatOK;};
    gEffect->abort=[](OfxImageEffectHandle){return 0;};
    gProp->propGetPointer=[](OfxPropertySetHandle image,const char *,int,void **out){
        *out=image;
        return kOfxStatOK;
    };
    gProp->propGetIntN=[](OfxPropertySetHandle,const char *,int n,int *out){
        assert(n==4);
        out[0]=out[1]=0; out[2]=w; out[3]=h;
        return kOfxStatOK;
    };
    gProp->propGetInt=[](OfxPropertySetHandle,const char *,int,int *out){
        *out=w*3*sizeof(float);
        return kOfxStatOK;
    };
    gProp->propGetString=[](OfxPropertySetHandle,const char *key,int,char **out){
        *out=const_cast<char *>(!strcmp(key,kOfxImageEffectPropComponents) ? kOfxImageComponentRGB :
              !strcmp(key,kOfxImageEffectPropPixelDepth) ? kOfxBitDepthFloat : kOfxImageOpaque);
        return kOfxStatOK;
    };
    gProp->propGetDouble=[](OfxPropertySetHandle,const char *,int,double *out){
        *out=0;
        return kOfxStatOK;
    };
    gParam->paramGetValueAtTime=readAtTime;
    assert(render(nullptr,(OfxPropertySetHandle)&fields,i==5 ? FilmStage::Negative : FilmStage::Print)==kOfxStatOK);
    *gEffect=oldEffect;
    *gProp=oldProp;
    *gParam=oldParam;
    for (auto v:dst) assert(std::isfinite(v));
    if (i==6) {
        std::filesystem::remove(density);
        for (size_t pos=0;pos<dst.size();pos+=3) {
            float linear[3];
            filmlab::decodeCameraSpace(dst.data()+pos,linear,5,true);
            filmlab::encodeTimeline(linear,dst.data()+pos,3);
        }
    }
    std::ofstream out(i==5 ? density : dir/(key+".rgb"),std::ios::binary);
    assert(out.write(reinterpret_cast<const char *>(dst.data()),bytes));
}

static void grades(int i) {
    if (i!=5 && i!=6) return;
    namespace fs=std::filesystem;
    const auto base=fs::path(std::getenv("CHROMA_GRADE_DIR"));
    std::ifstream settings(base/(std::to_string(i)+".txt"));
    const auto defaults=fields;
    std::string key,stock;
    int count;
    while (settings >> key >> stock >> count) {
        fields=defaults;
        while (count-->0) {
            std::string id;
            double value;
            assert(settings >> id >> value);
            fields.at(id).value=value;
        }
        auto stage=i==5 ? FilmStage::Negative : FilmStage::Print;
        auto file=(base/(key+(i==5 ? "-Negative.flpreset" : "-Print.flpreset"))).string();
        assert(filmlab_presets::transfer(file,i,true,nullptr));
        fields=defaults;
        assert(filmlab_presets::transfer(file,i,false,nullptr));
        if (stock!=kStockKeys[selectedStock((OfxParamSetHandle)&fields,stage)]) fprintf(stderr,"%s vs %s\n",stock.c_str(),kStockKeys[selectedStock((OfxParamSetHandle)&fields,stage)]);
        assert(stock==kStockKeys[selectedStock((OfxParamSetHandle)&fields,stage)]);
        gradeFrame(i,key,base);
    }
    fields=defaults;
}
