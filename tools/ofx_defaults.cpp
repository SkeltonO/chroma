// Minimal descriptor-only host. Capture defaults without loading Resolve or touching a grade.
#include "filmlab_ofx.cpp"
#include <map>
#include <cstdio>
#include <string>
#include <sstream>
#include <iomanip>

struct Descriptor { std::string type, value; };
static std::map<std::string,Descriptor> descriptors;
static Descriptor placeholder;
static void capture(OfxPropertySetHandle h, const char *key, const std::string &value) {
    if (h && !strcmp(key,kOfxParamPropDefault))
        reinterpret_cast<Descriptor *>(h)->value=value;
}
int main() {
    OfxParameterSuiteV1 params{};
    OfxImageEffectSuiteV1 effect{};
    OfxPropertySuiteV1 props{};
    gParam=&params; gEffect=&effect; gProp=&props;
    effect.clipDefine=[](OfxImageEffectHandle,const char *,OfxPropertySetHandle *out){
        *out=(OfxPropertySetHandle)&placeholder; return kOfxStatOK; };
    effect.getParamSet=[](OfxImageEffectHandle,OfxParamSetHandle *out){
        *out=(OfxParamSetHandle)&descriptors; return kOfxStatOK; };
    params.paramDefine=[](OfxParamSetHandle,const char *type,const char *id,OfxPropertySetHandle *out){
        auto &d=descriptors[id]; d.type=type;
        *out=(OfxPropertySetHandle)&d; return kOfxStatOK; };
    params.paramGetHandle=[](OfxParamSetHandle,const char *id,OfxParamHandle *out,OfxPropertySetHandle *props){
        auto it=descriptors.find(id);
        if(it==descriptors.end()) return kOfxStatFailed;
        if(out) *out=(OfxParamHandle)&it->second;
        if(props) *props=(OfxPropertySetHandle)&it->second;
        return kOfxStatOK; };
    params.paramGetPropertySet=[](OfxParamHandle param,OfxPropertySetHandle *out){
        *out=(OfxPropertySetHandle)param; return kOfxStatOK; };
    props.propSetString=[](OfxPropertySetHandle h,const char *key,int,const char *v){
        capture(h,key,v?v:""); return kOfxStatOK; };
    props.propSetInt=[](OfxPropertySetHandle h,const char *key,int,int v){
        capture(h,key,std::to_string(v)); return kOfxStatOK; };
    props.propSetDouble=[](OfxPropertySetHandle h,const char *key,int,double v){
        std::ostringstream s; s<<std::setprecision(17)<<v;
        capture(h,key,s.str()); return kOfxStatOK; };
    puts("effect\tid\ttype\texplicit_default");
    const char *names[]={"Light","Studio","Lab","Negative","Print","Lens","LookDev","Diffusion"};
    for(int i=0;i<8;++i) {
        descriptors.clear();
        gDepth=std::min(i,2);
        auto stage=i==3?FilmStage::Negative:i==4?FilmStage::Print:FilmStage::Combined;
        auto status=i==5?filmlab_lens::describeInContext(nullptr):
                    i==6?filmlab_lookdev_ofx::describeInContext(nullptr):
                    i==7?filmlab_diffusion::describeInContext(nullptr):describeInContext(nullptr,stage);
        if(status!=kOfxStatOK || descriptors.empty()) return 1;
        for(const auto &entry:descriptors)
            printf("%s\t%s\t%s\t%s\n",names[i],entry.first.c_str(),entry.second.type.c_str(),entry.second.value.c_str());
    }
}
