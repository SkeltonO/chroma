// Minimal descriptor-only host. Capture defaults without loading Resolve or touching a grade.
#include "filmlab_ofx.cpp"
#include <map>
#include <iterator>
#include <cstdio>
#include <string>
#include <sstream>
#include <iomanip>

struct Descriptor { std::string type, value, parent, low, high, label; };
static std::map<std::string,Descriptor> descriptors;
static Descriptor placeholder;
static void capture(OfxPropertySetHandle h, const char *key, const std::string &value) {
    if (!h) return;
    auto &d=*reinterpret_cast<Descriptor *>(h);
    if (!strcmp(key,kOfxParamPropDefault)) d.value=value;
    if (!strcmp(key,kOfxParamPropParent)) d.parent=value;
    if (!strcmp(key,kOfxParamPropMin)) d.low=value;
    if (!strcmp(key,kOfxParamPropMax)) d.high=value;
    if (!strcmp(key,kOfxPropLabel)) d.label=value;
}
int main(int argc,char **argv) {
    bool full=argc==2 && !strcmp(argv[1],"--full");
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
    printf("effect\tid\ttype\texplicit_default%s\n",full?"\tparent\tmin\tmax\tlabel":"");
    const char *names[]={"Light","Studio","Lab","Lens","LookDev","Negative","Print","Diffusion","NegativeSpace"};
    const char *suffixes[]={".light","",".lab",".lens",".lookdev",".negative",".print",".diffusion",".negative_space"};
    static_assert(std::size(names)==std::size(suffixes));
    if (OfxGetNumberOfPlugins()!=std::size(names)) return 1;
    for(int i=0;i<OfxGetNumberOfPlugins();++i) {
        auto *plugin=OfxGetPlugin(i);
        if (!plugin || !plugin->mainEntry || !plugin->pluginIdentifier ||
            std::string("com.filmlab.ofx")+suffixes[i]!=plugin->pluginIdentifier) return 1;
        descriptors.clear();
        // Use each exported entry so the preset wrapper and stage-specific depth match the host.
        auto status=plugin->mainEntry(kOfxImageEffectActionDescribeInContext,nullptr,nullptr,nullptr);
        if(status!=kOfxStatOK || descriptors.empty()) return 1;
        for(const auto &entry:descriptors) {
            const auto &d=entry.second;
            printf("%s\t%s\t%s\t%s",names[i],entry.first.c_str(),entry.second.type.c_str(),entry.second.value.c_str());
            if(full)printf("\t%s\t%s\t%s\t%s",d.parent.c_str(),d.low.c_str(),d.high.c_str(),d.label.c_str());
            puts("");
        }
    }
}
