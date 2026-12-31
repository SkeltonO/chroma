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
static OfxStatus readAtTime(OfxParamHandle handle, OfxTime time,...) {
    auto &p=*reinterpret_cast<Param *>(handle);
    va_list args;
    va_start(args,time);
    if (p.type==kOfxParamTypeDouble) *va_arg(args,double *)=p.value;
    else *va_arg(args,int *)=int(p.value);
    va_end(args);
    return kOfxStatOK;
}

template<class Button>
static void tetraPresets(const std::string &file, Button button) {
    using namespace filmlab_lookdev_ofx;
    const auto initial=fields;
    auto version=[&](const char *expected) {
        assert(button("filmPresetSave")==kOfxStatOK);
        std::ifstream stream(file);
        std::string header;
        std::getline(stream,header);
        assert(header==expected);
        return std::string(std::istreambuf_iterator<char>(stream),{});
    };
    const auto &tetra=modules[10];
    assert(!strcmp(tetra.enabled,"lookEnableTetra"));
    const auto edited=version("CHROMAPreset4 4");
    assert(edited.find("lookTetraRED_G d 2\n")!=std::string::npos);
    fields.at(tetra.enabled).value=0;
    assert(button(tetra.reset)==kOfxStatOK);
    assert(fields.at(tetra.enabled).value==1);
    const auto legacy=version("CHROMAPreset1 4");
    assert(legacy.find("lookTetra")==std::string::npos);
    assert(legacy.find(tetra.enabled)==std::string::npos);

    fields=initial;
    fields.at(tetra.enabled).value=0;
    assert(button("filmPresetLoad")==kOfxStatOK);
    Params defaults;
    assert(fields.at(tetra.enabled).value==1);
    for (const auto &c : tetra.controls) assert(fields.at(c.name).value==c.value(defaults));

    // Reject incomplete v4 and mislabelled v1 files without applying any values.
    for (int v : {1,4}) {
        std::ofstream invalid(file);
        invalid<<"CHROMAPreset"<<v<<" 4\n"<<(v==1 ? edited : legacy);
        invalid.close();
        fields.at("lookTetraRED_G").value=-.375;
        assert(button("filmPresetLoad")==kOfxStatFailed);
        assert(fields.at("lookTetraRED_G").value==-.375);
    }
    fields.at("lookTetraRED_G").value=0;

    // A disabled block is a saved user choice, even with identity coefficients.
    fields.at(tetra.enabled).value=0;
    version("CHROMAPreset4 4");
    fields.at(tetra.enabled).value=1;
    assert(button("filmPresetLoad")==kOfxStatOK);
    assert(fields.at(tetra.enabled).value==0);

    // Exercise actual OFX sampling, including the enable switch and global mix.
    for (const auto &m : modules) fields.at(m.enabled).value=0;
    fields.at("lookEncoding").value=0;
    fields.at("lookAmount").value=.5;
    fields.at("lookTetraRED_G").value=.5;
    version("CHROMAPreset4 4");
    assert(button(tetra.reset)==kOfxStatOK);
    assert(button("filmPresetLoad")==kOfxStatOK);
    assert(fields.at(tetra.enabled).value==0 && fields.at("lookTetraRED_G").value==.5);
    const auto previous=gParam->paramGetValueAtTime;
    gParam->paramGetValueAtTime=readAtTime;
    auto cube=std::filesystem::path(file).replace_extension(".cube");
    for (int enabled : {0,1}) {
        fields.at(tetra.enabled).value=enabled;
        auto in=reinterpret_cast<OfxPropertySetHandle>(&fields.at("lookAmount"));
        assert(filmlab_lookdev_ofx::render(nullptr,in,true)==kOfxStatOK);
        std::ifstream stream(cube);
        std::string line;
        std::getline(stream,line);
        std::getline(stream,line);
        float red,green,blue;
        for (int x=0;x<filmlab_cube::edge;++x) assert(stream>>red>>green>>blue);
        assert(red==1 && green==enabled*.25f && blue==0);
        stream.close();
        std::filesystem::remove(cube);
    }
    gParam->paramGetValueAtTime=previous;
    fields=initial;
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
    testStockFolder=file+".browser";
    assert(std::filesystem::create_directory(testStockFolder));
    for (int i=0;i<OfxGetNumberOfPlugins();++i) {
        fields.clear();
        auto entry=OfxGetPlugin(i)->mainEntry;
        assert(entry(kOfxImageEffectActionDescribeInContext,nullptr,nullptr,nullptr)==kOfxStatOK);
        assert(fields.count("filmPresetFile") && fields.count("filmPresetSave") && fields.count("filmPresetLoad"));
        assert(bool(fields.count("exportFilmCube"))==(i!=3 && i!=7));
        const bool film=i<3 || i==5 || i==6;
        const char *selector = film ? P_PRESET : i==3 ? "lensPreset" :
                               i==4 ? "lookPreset" : i==7 ? "diffusionPreset" : nullptr;
        for (auto id : {P_PRESET, "lensPreset", "lookPreset", "diffusionPreset"}) {
            const bool present = selector && !strcmp(id, selector);
            assert(bool(fields.count(id)) == present);
            if (present) assert(fields.at(id).secret && fields.at(id).choices > 1);
        }
        assert(!fields.count("filmApplyGroup") && !fields.count("filmApply1"));
        assert(bool(fields.count("factoryGroup")) == bool(selector));
        assert(bool(fields.count("factoryLook")) == bool(selector));
        for (const auto &[name, field] : fields)
            if (name.rfind("factory", 0) == 0 && name != "factoryGroup")
                assert(field.parent == "factoryGroup");
        const bool deep = i == 1 || i == 2;
        assert(bool(fields.count(P_SPLIT_PROCESS))==(i==5 || i==6));
        for (auto id:transferIds) {
            const bool print=id==P_TRANSFER_CHROMA || id==P_TRANSFER_DENSITY;
            assert(bool(fields.count(id))==(deep || i==(print ? 6 : 5)));
        }
        const int offset = deep ? int(std::size(factoryLooks)) : 0;
        if (selector) {
            const auto &menu = fields.at("factoryLook");
            assert(!menu.secret && menu.choices == fields.at(selector).choices + offset);
            assert(menu.labels.at(0) == "Manual");
        }

        assert(bool(fields.count(P_NATURAL))==film);
        fields["filmPresetFile"].text=file;
        std::set<std::string> ids;
        for (auto id : filmlab_presets::names(i)) ids.insert(id);
        for (auto &[id,p] : fields) {
            if (p.type==kOfxParamTypeDouble || p.type==kOfxParamTypeChoice ||
                p.type==kOfxParamTypeInteger || p.type==kOfxParamTypeBoolean) {
                if (id=="factoryLook" && !deep) continue; // transient selector, legacy choice remains serialized
                if (id.rfind("stockView",0)==0 || id=="stock" || id=="stockFamily" || id=="stockMaker" || id=="stockScope") continue; // migration and transient filters
                // splitProcess is loaded from powergrade presets for indices 5/6, not saved via names()
                if ((i==5 || i==6) && id==P_SPLIT_PROCESS) continue;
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
        if (i==5 || i==6) {
            const auto saved=fields;
            assert(fields.at(P_SPLIT_PROCESS).choices==3);
            const auto path=i==5 ? "powergrades/split/F01-Negative.flpreset" : "powergrades/split/F01-Print.flpreset";
            auto set = (OfxParamSetHandle)&fields;
            assert(filmlab_presets::transfer(path,i,false,set));
            assert(fields.at(P_SPLIT_PROCESS).value==0);
            for (auto id:transferIds) if (fields.count(id))
                assert(fields.at(id).value==(id==P_TRANSFER_CHROMA ? 1 : 0));
            for (int mode:{1,2,0}) {
                fields.at(P_SPLIT_PROCESS).value=mode;
                assert(button(P_SPLIT_PROCESS)==kOfxStatOK);
                assert(fields.at(i==5 ? P_NEG_STOCK : P_PRINT_STOCK).secret==(mode!=0));
                assert(fields.at(i==5 ? P_PUSH : P_PRPOWER).secret==(mode!=0));
                assert(fields.at(i==5 ? P_PRINT_STOCK : P_NEG_STOCK).secret);
                if (i==5) {
                    assert(!fields.at(P_CONTRAST).secret && !fields.at(P_EXPOSURE).secret);
                    assert(fields.at(recordIds[0]).secret==(mode==0));
                    assert(fields.at(recordIds[2]).secret==(mode!=2));
                } else {
                    assert(fields.at(P_TRANSFER_DENSITY).secret==(mode==0));
                    assert(fields.at(P_TRANSFER_CHROMA).secret==(mode==0));
                }
            }
            fields=saved;
        }
        // Exercise every destination through the same callbacks as a host.
        if (selector) {
            const auto saved = fields;
            if (deep) {
                for (auto id : {"factoryStockLock","factoryPrintLock","factoryTextureLock","factoryTrimLock"})
                    fields.at(id).value=0;
            }
            const auto initial = fields;
            const auto labels = fields.at(selector).labels;
            if (deep) {
                fields.at(P_GR_ON).value=1;
                fields.at(P_GR_AMT).value=.37;
                fields.at("feScale").value=0;
                for (auto &recipe:elements::recipes) {
                    auto label=std::find(labels.begin(),labels.end(),recipe.name);
                    assert(label!=labels.end());
                    auto before=fields;
                    fields.at("factoryLook").value=offset+int(label-labels.begin());
                    assert(button("factoryLook")==kOfxStatOK);
                    assert(fields.at("feEnabled").value==1);
                    for(auto id:{P_SKIN_BALANCE,P_NAT_SHOULDER,P_SHADOW_DETAIL,P_PRG_AMT,P_PRG_ON})
                        assert(fields.at(id).value==before.at(id).value);
                    for(auto pair:std::initializer_list<std::pair<const char*,double>>{
                        {"feCA",recipe.ca},{"feBlur",recipe.soft},{"feVignette",recipe.falloff},
                        {"feFlicker",recipe.flicker},{"feWeave",recipe.gate},{"feDust",recipe.dust},{"feHair",recipe.hair}}) {
                        assert(fields.at(pair.first).value==pair.second);
                        assert(fields.at(std::string(pair.first)+"On").value==(pair.second!=0));
                    }
                    if(recipe.grain==0) {
                        for(auto id:{P_GR_ON,P_GR_AMT,P_GR_SIZE,"feScale"})
                            assert(fields.at(id).value==before.at(id).value);
                    } else assert(fields.at(P_GR_AMT).value==recipe.grain);
                    assert(fields.at("feGrain").value==(recipe.grain>0));
                    assert(fields.at("feHalo").value==(recipe.halo>0));
                    assert(fields.at(P_HAL_ON).value==(recipe.halo>0));
                    assert(fields.at(P_HAL_AMT).value==recipe.halo);
                    assert(fields.at(P_MTF_S).value==recipe.mtf);
                    const auto recipeState=fields;
                    fields.at("feCA").value=-8;
                    fields.at("feLensOn").value=1;
                    fields.at("factoryLook").value=offset+int(label-labels.begin());
                    assert(button("factoryLook")==kOfxStatOK);
                    for(auto c:elements::controls) assert(fields.at(c.id).value==recipeState.at(c.id).value);
                    assert(button("filmPresetSave")==kOfxStatOK);
                    fields.at("feEnabled").value=0;
                    assert(button("feEnabled")==kOfxStatOK);
                    assert(fields.at("feEnabled").value==0);
                    for(auto c:elements::controls) fields.at(c.id).value=c.def;
                    assert(button("filmPresetLoad")==kOfxStatOK);
                    assert(fields.at("feEnabled").value==1);
                    for(auto c:elements::controls)
                        assert(std::abs(fields.at(c.id).value-recipeState.at(c.id).value)<1e-6);
                }
                fields=initial;
            }
            std::ofstream mapping;
            if (const char *path = std::getenv("CHROMA_ROUTE_MAP"))
                mapping.open(path, i == 0 ? std::ios::trunc : std::ios::app);
            for (int n = 1; n < int(labels.size()); ++n) {
                const int destination = (deep && n < kPresetCount ? 32 : offset) + n;
                assert(fields.at("factoryLook").labels.at(destination).find(labels[n]) != std::string::npos);
                fields = initial;
                fields.at(selector).value = n;
                button(selector);
                const auto legacy = fields;
                fields = initial;
                fields.at("factoryLook").value = destination;
                button("factoryLook");
                for (const auto &[key, expected] : legacy) {
                    if (key == "factoryLook" || key == "factoryModified") continue;
                    const auto &actual = fields.at(key);
                    if (actual.value != expected.value || actual.text != expected.text) {
                        std::fprintf(stderr, "route mismatch %d %s %s\n", i, labels[n].c_str(), key.c_str());
                        assert(false);
                    }
                }
                if (mapping) mapping << i << '\t' << selector << '\t' << n << '\t'
                    << labels[n] << '\t' << destination << '\t'
                    << (film ? (n >= kPresetCount ? "personal" : "workflow") : "effect") << '\n';
            }
            if (deep) {
                fields = initial;
                for (auto id : {"factoryStockLock","factoryPrintLock","factoryTextureLock","factoryTrimLock"})
                    fields.at(id).value=1;
                fields.at("factoryLook").value=33;
                assert(button("factoryLook")==kOfxStatOK);
                for (auto id : {P_NEG_STOCK,P_PRINT_STOCK,P_GR_AMT,P_HAL_AMT,P_CONTRAST,P_BLEACH})
                    assert(fields.at(id).value==initial.at(id).value);
                fields.at("factoryLook").value=0;
                const auto old=fields.at(P_CONTRAST).value;
                assert(button("factoryLook")==kOfxStatOK && fields.at(P_CONTRAST).value==old);
            }
            fields = saved;
            changed = nullptr;
        } else assert(!fields.count("filmApply1"));
        assert(bool(fields.count(P_REFERENCE)) == (i < 3));
        if (i==4) tetraPresets(file,button);
        if (film) {
            const auto initial=fields;
            if (fields.count("stockViewCine")) {
                std::set<int> mapped;
                for (int f=1;f<fields.at("stockFamily").choices;++f) {
                    const auto indices=familyIndices(f);
                    fields.at("stockFamily").value=f;
                    const auto prior=fields.at(P_NEG_STOCK).value;
                    assert(button("stockFamily")==kOfxStatOK && fields.at(P_NEG_STOCK).value==prior);
                    assert(fields.at(familyViews[f]).choices==int(indices.size())+1);
                    for (int n:indices) assert(mapped.insert(n).second);
                    fields.at(familyViews[f]).value=1;
                    assert(button(familyViews[f])==kOfxStatOK && fields.at(P_NEG_STOCK).value==indices.front());
                }
                assert(mapped.size()==size_t(fields.at(P_NEG_STOCK).choices));
                assert(bool(fields.count("stockViewProcess"))==(i<3));
                if (i<3) {
                    fields.at("stockViewProcess").value=2;
                    assert(button("stockViewProcess")==kOfxStatOK);
                    assert(fields.at(P_NEG_STOCK).value==kProcessTwoStripIdx);
                    if (i>0) {
                        assert(fields.at(P_MODE).value==5);
                        for (int mode:{6,7,5,4}) {
                            fields.at(P_MODE).value=mode;
                            assert(button(P_MODE)==kOfxStatOK);
                            for (auto id:transferIds) {
                                assert(fields.at(id).parent=="filmCamera");
                                // Record 3 hidden for TwoStrip (choice 5) and Process III (choice 6), matching Premiere
                                assert(fields.at(id).secret==(id==recordIds[2] && (mode==5 || mode==6)));
                            }
                        }
                        fields.at(P_MODE).value=4;
                        assert(button(P_MODE)==kOfxStatOK);
                        assert(fields.at(P_NEG_STOCK).value==kProcessThreeStripIdx);
                        fields.at(P_NEG_STOCK).value=2;
                        assert(button(P_NEG_STOCK)==kOfxStatOK && fields.at(P_MODE).value==0);
                        for (auto id:transferIds) assert(fields.at(id).secret);
                        fields.at(P_NEG_STOCK).value=kProcessTwoStripIdx;
                        assert(button(P_NEG_STOCK)==kOfxStatOK && fields.at(P_MODE).value==5);
                        fields.at(P_PRESET).value=1;
                        assert(button(P_PRESET)==kOfxStatOK);
                        assert(fields.at(P_MODE).value==0);
                    }
                }
                fields=initial;
            }
            if (i!=0) {
                fields.at("stockQuery").text="technicolor 2 strip";
                assert(button("stockBrowseNeg")==kOfxStatOK);
                if (i<3) {
                    assert(fields.at("stockCandidate").text.find("2-strip")!=std::string::npos);
                    assert(button("stockFindNeg")==kOfxStatOK && fields.at(P_MODE).value==5);
                    assert(fields.at(P_NEG_STOCK).value==kProcessTwoStripIdx);
                } else assert(fields.at("stockCandidate").text.find("No match")==0);
                assert(button("stockClear")==kOfxStatOK);
                fields.at("stockQuery").text="8673";
                const auto neg=fields.at(P_NEG_STOCK).value, prt=fields.at(P_PRINT_STOCK).value;
                assert(button("stockBrowseNeg")==kOfxStatOK);
                assert(fields.at("stockCandidate").text.find("Eterna")!=std::string::npos);
                assert(fields.at(P_NEG_STOCK).value==neg && fields.at(P_PRINT_STOCK).value==prt);
                assert(button("stockFindNeg")==kOfxStatOK && fields.at(P_NEG_STOCK).value==5);
                assert(button("stockClear")==kOfxStatOK);
                fields.at("stockScope").value=2;
                assert(button("stockBrowseNeg")==kOfxStatOK);
                assert(fields.at("stockCandidate").text.find("Eterna")!=std::string::npos);
                assert(button("stockStar")==kOfxStatOK);
                fields.at("stockScope").value=1;
                assert(button("stockBrowseNeg")==kOfxStatOK);
                assert(fields.at("stockCandidate").text.find("Eterna")!=std::string::npos);
                assert(button("stockStar")==kOfxStatOK);
                assert(button("stockBrowseNeg")==kOfxStatOK && fields.at("stockCandidate").text.find("No match")==0);
                fields.at("stockScope").value=0;
                fields.at("stockQuery").text="8673";
                fields.at("stockMaker").value=1;
                assert(button("stockBrowseNeg")==kOfxStatOK);
                assert(fields.at("stockCandidate").text.find("No match")==0);
                assert(button("stockClear")==kOfxStatOK && fields.at("stockQuery").text.empty());
                assert(fields.at(P_NEG_STOCK).value==5 && fields.at(P_PRINT_STOCK).value==prt);
            }
            const bool print=fields.count(P_PRG_SIZE);
            const char *selector=i==0 ? P_GAUGE : P_TEX_FORMAT;
            assert(fields.at(selector).choices==9);
            for (int j=1;j<9;++j) {
                fields.at(selector).value=j;
                assert(button(selector)==kOfxStatOK);
                if (fields.count(P_GR_SIZE)) assert(fields.at(P_GR_SIZE).value==gauges[j].size);
                if (print) assert(fields.at(P_PRH_RAD).value==gauges[j].radius);
            }
            fields.at(selector).value=0;
            assert(button(selector)==kOfxStatOK);
            assert(fields.at(print ? P_PRG_SIZE : P_GR_SIZE).value==gauges[8].size);
            fields.at("stockFamily").value=0;
            fields.at("stockQuery").text="5207";
            assert(button("stockFindNeg")==kOfxStatOK && fields.at(P_NEG_STOCK).value==2);
            fields.at("stockQuery").text="2393";
            assert(button("stockFindPrint")==kOfxStatOK && fields.at(P_PRINT_STOCK).value==1);
            fields=initial;
        }
        if (i < 3) {
            auto before = fields;
            fields.at("stockFamily").value=3;
            fields.at("stockQuery").text="portra 400";
            assert(button("stockFindNeg")==kOfxStatOK && !kCanPrint[int(fields.at(P_NEG_STOCK).value)]);
            fields.at("stockFamily").value=0;
            fields.at("stockQuery").text="5207";
            assert(button("stockFindNeg")==kOfxStatOK && fields.at(P_NEG_STOCK).value==2);
            fields.at("stockQuery").text="2393";
            assert(button("stockFindPrint")==kOfxStatOK && fields.at(P_PRINT_STOCK).value==1);
            fields.at("stockQuery").text="nonexistent";
            assert(button("stockFindNeg")==kOfxStatOK && fields.at(P_NEG_STOCK).value==2);
            fields.at("stockQuery").text="vision3";
            assert(button("stockFindNeg")==kOfxStatOK && fields.at(P_NEG_STOCK).value==3);
            assert(button(P_REFERENCE)==kOfxStatOK);
            assert(fields.at(P_NEG_STOCK).value == 2 && fields.at(P_PRINT_STOCK).value == 0);
            assert(fields.at(P_LINEAR).value == 5 && fields.at(P_OUTPUT).value == 3);
            assert(fields.at(P_COMP).value == -1.10 && fields.at(P_CONTRAST).value == 1.25);
            assert(fields.at(P_PRINT_SAT).value == .83 && fields.at(P_NAT_SHOULDER).value == .23);
            assert(fields.at(P_GR_AMT).value == before.at(P_GR_AMT).value);
            assert(fields.at(P_HAL_ON).value == 0 && fields.at(P_PP_G).value == 25);
            fields = before;
        }
        if (i==1 || i==2) {
            auto before=fields;
            for (int mode : {4,5}) {
                const std::string prefix=mode==4 ? "powergrades/three-strip/Three" : "powergrades/two-strip/Two";
                const auto path=prefix+"-strip-"+(i==1 ? "Studio" : "Lab")+".flpreset";
                for (auto id:transferIds) fields.at(id).value=.23;
                auto set = (OfxParamSetHandle)&fields;
                assert(filmlab_presets::transfer(path,i,false,set));
                for (auto id:transferIds) assert(fields.at(id).value==(id==P_TRANSFER_CHROMA ? 1 : 0));
                assert(fields.at(P_MODE).value==mode);
                assert(fields.at(P_NEG_STOCK).value==(mode==4 ? 2 : kProcessTwoStripIdx));
                assert(fields.at(P_LINEAR).value==5 && fields.at(P_OUTPUT).value==4);
                fields=before;
            }
            fields.at("factoryMode").value=fields.at("factoryStockLock").value=0;
            fields.at("factoryPrintLock").value=fields.at("factoryTrimLock").value=1;
            fields.at("factoryLook").value=1;
            fields.at(P_PRINT_STOCK).value=2;
            fields.at(P_CONTRAST).value=.93;
            assert(button("factoryLook")==kOfxStatOK);
            assert(fields.at(P_PRINT_STOCK).value==2 && fields.at(P_CONTRAST).value==.93);
            fields.at("factoryPrintLock").value=fields.at("factoryTrimLock").value=0;
            fields.at("factoryTextureLock").value=0;
            for (size_t j=0;j<std::size(factoryLooks);++j) {
                const auto &look=factoryLooks[j];
                fields.at("factoryLook").value=j+1+(j>=32 ? 29 : 0);
                fields.at("factoryIntensity").value=.5;
                assert(button("factoryLook")==kOfxStatOK);
                if (look.processingMode) assert(fields.at(P_MODE).value==look.processingMode-2);
                assert(std::abs(fields.at(P_CONTRAST).value-std::sqrt(look.contrast))<1e-6);
                assert(fields.at(P_NEG_STOCK).value==kStockMenus[kPresets[look.preset].stockIndex][0]);
                assert(fields.at(P_GR_AMT).value==look.grain*.5);
                assert(fields.at(P_PDTRIM).value==look.density*.5);
                const auto contrast = fields.at(P_CONTRAST).value;
                fields.at(P_EXPOSURE).value = .8;
                assert(button(P_EXPOSURE)==kOfxStatOK);
                assert(fields.at("factoryModified").value==0);
                fields.at(P_CONTRAST).value = contrast + .07;
                assert(button(P_CONTRAST)==kOfxStatOK);
                assert(fields.at("factoryModified").value==1);
                fields.at(P_CONTRAST).value = contrast;
                assert(button(P_CONTRAST)==kOfxStatOK);
                assert(fields.at("factoryModified").value==0);
                assert(button("factoryReset")==kOfxStatOK);
                assert(fields.at("factoryModified").value==0 && fields.at(P_GR_AMT).value==look.grain);
                assert(fields.at(P_PDTRIM).value==look.density);
            }
            fields.at("factoryMode").value=1;
            fields.at("factoryTextureLock").value=1;
            fields.at(P_NEG_STOCK).value=2;
            fields.at(P_GR_AMT).value=.68;
            fields.at("factoryIntensity").value=0;
            assert(button("factoryIntensity")==kOfxStatOK);
            assert(fields.at(P_NEG_STOCK).value==2 && fields.at(P_GR_AMT).value==.68);
            assert(fields.at(P_CONTRAST).value==1);
            fields=before;
        }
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
        if (i<3) {
            std::string extendedHeader;
            std::ifstream(file)>>extendedHeader;
            assert(extendedHeader=="CHROMAPreset5");
            const auto extended=fields;
            fields.at(i?"feEnabled":"lightResponseV2").value=0;
            assert(button("filmPresetLoad")==kOfxStatOK);
            for(auto &[id,field]:fields) {
                double initial;
                if(filmlab_presets::elementDefault(id.c_str(),initial)) {
                    assert(field.value==extended.at(id).value);
                    field.value=initial;
                }
            }
            assert(button("filmPresetSave")==kOfxStatOK);
            fields.at(i?"feEnabled":"lightResponseV2").value=1;
            // Reproduce the previous schema without the new controls, in reverse order.
            std::ifstream prior(file);
            std::string header,line;
            std::getline(prior,header);
            std::vector<std::string> rows;
            while (std::getline(prior,line)) {
                std::string id=line.substr(0,line.find(' '));
                if (id=="factoryPrintLock" || id=="factoryTrimLock" || (i==1 && id==P_PDTRIM) ||
                    (i==0 && (id==P_MIDEXP || id==P_CHREXP || id==P_NAT_SHOULDER))) continue;
                rows.push_back(line);
            }
            prior.close();
            std::ofstream legacy(file);
            legacy<<header<<'\n';
            for (auto row=rows.rbegin();row!=rows.rend();++row) legacy<<*row<<'\n';
            legacy.close();
            assert(button("filmPresetLoad")==kOfxStatOK);
            assert(fields.at(i?"feEnabled":"lightResponseV2").value==0);
            if (i==1) assert(fields.at(P_PDTRIM).value==0);
            if (i==0) assert(fields.at(P_MIDEXP).value==.18 && fields.at(P_CHREXP).value==.08);
            else assert(fields.at("factoryPrintLock").value==0 && fields.at("factoryTrimLock").value==0);
            assert(button("filmPresetSave")==kOfxStatOK);
        }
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
    std::filesystem::remove_all(testStockFolder);
}
}
