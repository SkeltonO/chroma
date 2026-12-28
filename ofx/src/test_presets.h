// Mock the OFX descriptor and current-value suites, including typed varargs.
#include <map>
namespace preset_test {
struct Param {
    std::string type, text, parent;
    double value=0, lo=0, hi=1;
    int choices=0;
    bool secret=false;
    std::vector<std::string> labels;
};
static std::map<std::string,Param> fields;
static OfxStatus read(OfxParamHandle handle,...) {
    auto &p=*reinterpret_cast<Param *>(handle);
    va_list a;
    va_start(a,handle);
    if (p.type==kOfxParamTypeString) *va_arg(a,char **)=p.text.data();
    else if (p.type==kOfxParamTypeDouble) *va_arg(a,double *)=p.value;
    else *va_arg(a,int *)=int(p.value);
    va_end(a);
    return kOfxStatOK;
}
static OfxStatus write(OfxParamHandle handle,...) {
    auto &p=*reinterpret_cast<Param *>(handle);
    va_list a;
    va_start(a,handle);
    if (p.type==kOfxParamTypeString) p.text=va_arg(a,const char *);
    else if (p.type==kOfxParamTypeDouble) p.value=va_arg(a,double);
    else p.value=va_arg(a,int);
    va_end(a);
    return kOfxStatOK;
}
static void roundTrip() {
    gParam->paramDefine=[](OfxParamSetHandle,const char *type,const char *id,OfxPropertySetHandle *out) {
        assert(!fields.count(id));
        fields[id].type=type;
        *out=(OfxPropertySetHandle)&fields[id];
        return kOfxStatOK;
    };
    gParam->paramGetHandle=[](OfxParamSetHandle,const char *id,OfxParamHandle *out,OfxPropertySetHandle *) {
        *out=fields.count(id) ? (OfxParamHandle)&fields[id] : nullptr;
        return *out ? kOfxStatOK : kOfxStatFailed;
    };
    gParam->paramGetPropertySet=[](OfxParamHandle h,OfxPropertySetHandle *out) {
        *out=(OfxPropertySetHandle)h;
        return kOfxStatOK;
    };
    gParam->paramGetValue=read;
    gParam->paramSetValue=write;
    gProp->propSetString=[](OfxPropertySetHandle h,const char *key,int i,const char *label) {
        if (!strcmp(key,kOfxParamPropParent)) reinterpret_cast<Param *>(h)->parent=label;
        if (!strcmp(key,kOfxParamPropChoiceOption)) {
            auto &param=*reinterpret_cast<Param *>(h);
            param.choices=i+1;
            param.labels.emplace_back(label);
        }
        return kOfxStatOK;
    };
    gProp->propSetDouble=[](OfxPropertySetHandle h,const char *key,int,double v) {
        auto &p=*reinterpret_cast<Param *>(h);
        if (!strcmp(key,kOfxParamPropMin)) p.lo=v;
        if (!strcmp(key,kOfxParamPropMax)) p.hi=v;
        return kOfxStatOK;
    };
    gProp->propSetInt=[](OfxPropertySetHandle h,const char *key,int i,int v) {
        if (!strcmp(key,kOfxParamPropSecret)) reinterpret_cast<Param *>(h)->secret = v != 0;
        return gProp->propSetDouble(h,key,i,v);
    };
    gProp->propGetString=[](OfxPropertySetHandle h,const char *key,int i,char **out) {
        if (!strcmp(key,kOfxParamPropChoiceOption)) { *out=reinterpret_cast<Param *>(h)->labels.at(i).data(); return kOfxStatOK; }
        if (!strcmp(key,kOfxParamPropType)) *out=reinterpret_cast<Param *>(h)->type.data();
        else if (!strcmp(key,kOfxPropName)) *out=const_cast<char *>(changed);
        else *out=const_cast<char *>(kOfxChangeUserEdited);
        return kOfxStatOK;
    };
    gProp->propGetDimension=[](OfxPropertySetHandle h,const char *,int *out) {
        *out=reinterpret_cast<Param *>(h)->choices;
        return kOfxStatOK;
    };
    gProp->propGetDouble=[](OfxPropertySetHandle h,const char *key,int,double *out) {
        auto &p=*reinterpret_cast<Param *>(h);
        *out=!strcmp(key,kOfxParamPropMin) ? p.lo : p.hi;
        return kOfxStatOK;
    };
    gProp->propGetInt=[](OfxPropertySetHandle h,const char *key,int i,int *out) {
        double value;
        gProp->propGetDouble(h,key,i,&value);
        *out=int(value);
        return kOfxStatOK;
    };
    const auto file="build/preset-test-"+std::to_string(std::chrono::steady_clock::now().time_since_epoch().count())+".flpreset";
    for (int i=0;i<OfxGetNumberOfPlugins();++i) {
        fields.clear();
        auto entry=OfxGetPlugin(i)->mainEntry;
        assert(entry(kOfxImageEffectActionDescribeInContext,nullptr,nullptr,nullptr)==kOfxStatOK);
        const auto &group = fields.at("filmPresetGroup");
        assert(group.type == kOfxParamTypeGroup && !group.secret);
        for (auto id : {"filmPresetFile", "filmPresetSave", "filmPresetLoad"}) {
            const auto &control = fields.at(id);
            assert(control.parent == "filmPresetGroup" && !control.secret);
        }
        assert(bool(fields.count("exportFilmCube"))==(i!=3 && i!=7));
        const bool film=i<3 || i==5 || i==6;
        const char *selector = film ? P_PRESET : i==3 ? "lensPreset" :
                               i==4 ? "lookPreset" : i==7 ? "diffusionPreset" : nullptr;
        for (auto id : {P_PRESET, "lensPreset", "lookPreset", "diffusionPreset"}) {
            const bool present = selector && !strcmp(id, selector);
            assert(bool(fields.count(id)) == present);
            if (present) assert(fields.at(id).secret && fields.at(id).choices > 1);
        }
        if (fields.count("factoryLook")) assert(!fields.at("factoryLook").secret);

        assert(bool(fields.count(P_NATURAL))==film);
        fields["filmPresetFile"].text=file;
        std::set<std::string> ids;
        for (auto id : filmlab_presets::names(i)) ids.insert(id);
        for (auto &[id,p] : fields) {
            if (p.type==kOfxParamTypeDouble || p.type==kOfxParamTypeChoice ||
                p.type==kOfxParamTypeInteger || p.type==kOfxParamTypeBoolean) {
                if (id=="stock") continue; // migration sentinel
                if (!ids.count(id)) std::fprintf(stderr,"missing %s in effect %d\n",id.c_str(),i);
                assert(ids.count(id));
                p.value=p.type==kOfxParamTypeChoice ? p.choices-1 : p.hi;
            }
            if (id==P_MASTER_CURVES) p.text="FL1 0.1 0.2";
        }
        auto button=[&](const char *name) {
            changed=name;
            return entry(kOfxActionInstanceChanged,nullptr,(OfxPropertySetHandle)&fields,nullptr);
        };
        if (i<3 && std::getenv("FILMLAB_TEST_PERSONAL_MENU")) {
            auto &menu=fields.at(P_PRESET);
            assert(menu.labels.at(kPresetCount)=="My presets - Sample");
            menu.value=kPresetCount;
            assert(button(P_PRESET)==kOfxStatOK);
            assert(menu.value==0);
            assert(fields.at(P_EXPOSURE).value==.75);
            assert(fields.at(P_PRPOWER).value==-.25);
            assert(fields.at(P_MASTER_CURVES).text.find("FL2 ")==0);
        }
        assert(button("filmPresetSave")==kOfxStatOK);
        auto saved=fields;
        for (auto &[id,p] : fields) if (ids.count(id)) { p.value=0; p.text.clear(); }
        assert(button("filmPresetLoad")==kOfxStatOK);
        for (auto &[id,p] : fields) if (ids.count(id)) {
            assert(p.value==saved.at(id).value && p.text==saved.at(id).text);
        }
        if (film) {
            assert(fields.at(P_NATURAL).value==1);
            std::string version;
            std::ifstream(file)>>version;
            if (fields.count(P_PRESERVE_NEGATIVES)) {
                assert(version=="CHROMAPreset3");
                fields.at(P_PRESERVE_NEGATIVES).value=0;
                assert(button("filmPresetSave")==kOfxStatOK);
                std::ifstream(file)>>version;
                fields.at(P_PRESERVE_NEGATIVES).value=1;
                assert(button("filmPresetLoad")==kOfxStatOK);
                assert(fields.at(P_PRESERVE_NEGATIVES).value==0);
            }
            assert(version=="CHROMAPreset2");
            fields.at(P_NATURAL).value=0;
            assert(button("filmPresetSave")==kOfxStatOK);
            std::ifstream(file)>>version;
            assert(version=="CHROMAPreset1");
            fields.at(P_NATURAL).value=1;
            assert(button("filmPresetLoad")==kOfxStatOK);
            assert(fields.at(P_NATURAL).value==0);
        }
        std::ofstream(file,std::ios::app)<<"invalid";
        assert(button("filmPresetLoad")==kOfxStatFailed);
        std::filesystem::remove(file);
    }
}
}
