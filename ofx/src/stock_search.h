// Search is transient. Only the original stock selectors carry grade state.
static std::string stockWords(const char *text) {
    std::string out;
    for (unsigned char c : std::string(text ? text : "")) {
        if (c>='A' && c<='Z') c+='a'-'A';
        if ((c>='a' && c<='z') || (c>='0' && c<='9')) out+=char(c);
        else if (!out.empty() && out.back()!=' ') out+=' ';
    }
    if (!out.empty() && out.back()==' ') out.pop_back();
    return out;
}

static bool matchesStock(const std::string &words, const std::string &label) {
    size_t start=0;
    while (start<words.size()) {
        const auto end=words.find(' ',start);
        if (label.find(words.substr(start,end-start))==std::string::npos) return false;
        if (end==std::string::npos) break;
        start=end+1;
    }
    return true;
}

#ifdef CHROMA_MOCK_HOST
static std::filesystem::path testStockFolder;
#endif
static std::filesystem::path stockFolder() {
#ifdef CHROMA_MOCK_HOST
    return testStockFolder;
#else
    const char *home=std::getenv(
#ifdef _WIN32
        "USERPROFILE"
#else
        "HOME"
#endif
    );
    if (!home || !*home) return {};
    return std::filesystem::u8path(home)/".filmlab"/"presets"/".stock-browser";
#endif
}

static bool markStock(const StockInfo &entry,bool favourite) {
    namespace fs=std::filesystem;
    const auto folder=stockFolder();
    if (folder.empty()) return false;
    std::error_code ec;
    fs::create_directories(folder,ec);
    if (ec) return false;
    const auto path=folder/(std::string(entry.key)+(favourite ? ".star" : ".recent"));
    if (fs::is_symlink(path,ec)) return false;
    if (favourite && fs::is_regular_file(path,ec)) return fs::remove(path,ec);
    std::ofstream file(path,std::ios::app);
    if (!file) return false;
    file.close();
    fs::last_write_time(path,fs::file_time_type::clock::now(),ec);
    return !ec;
}

static constexpr const char *stockFamilies[]={"All families","Cine","Old Cine","Photo","B&W","Reversal","Process"};

// The host owns the saved indices. Filtered menus are disposable views of
// those indices and do not participate in animation or preset snapshots.
static constexpr const char *familyViews[]={"","stockViewCine","stockViewArchive","stockViewPhoto","stockViewBW","stockViewReversal","stockViewProcess"};
static constexpr const char *familyLabels[]={"All families","Motion picture negative","Historical cinema","Photographic","Black and white","Reversal","Process (dye transfer)"};
static std::vector<int> familyIndices(int family) {
    std::vector<int> indices;
    if (family<=0 || family>=int(std::size(stockFamilies))) return indices;
    const std::string prefix=std::string(stockFamilies[family])+" · ";
    for (int n=0;n<int(std::size(kNegativeMenu));++n)
        if (!std::strncmp(kNegativeMenu[n],prefix.c_str(),prefix.size())) indices.push_back(n);
    return indices;
}

static void syncFamilyView(OfxParamSetHandle set, FilmStage stage) {
    if (!getParam(set,familyViews[1])) return;
    const int family=intOf(set,"stockFamily",0), active=intOf(set,P_NEG_STOCK,2);
    const int families = int(std::size(familyViews)) - (stage != FilmStage::Combined);
    for (int f=0; f<families; ++f) {
        const auto id=f ? familyViews[f] : P_NEG_STOCK;
        auto h=getParam(set,id);
        OfxPropertySetHandle props=nullptr;
        if (!h || gParam->paramGetPropertySet(h,&props)!=kOfxStatOK || !props) continue;
        gProp->propSetInt(props,kOfxParamPropSecret,0,f!=family);
        if (f && f==family) {
            const auto indices=familyIndices(f);
            const auto it=std::find(indices.begin(),indices.end(),active);
            const int selected=it==indices.end() ? 0 : int(it-indices.begin())+1;
            if (intOf(set,id,0)!=selected) setIfExists(set,id,selected);
        }
    }
}

static void defineStockSearch(OfxParamSetHandle set,FilmStage stage) {
    const int families=int(std::size(stockFamilies)) - (stage!=FilmStage::Combined);
    const char *parent="filmBrowser";
    OfxPropertySetHandle family=nullptr;
    if (gParam->paramDefine(set,kOfxParamTypeChoice,"stockFamily",&family)==kOfxStatOK && family) {
        gProp->propSetString(family,kOfxParamPropParent,0,stage==FilmStage::Print ? parent : stageParent(stage,P_NEG_STOCK));
        gProp->propSetString(family,kOfxPropLabel,0,"Film family");
        gProp->propSetInt(family,kOfxParamPropDefault,0,0);
        gProp->propSetInt(family,kOfxParamPropAnimates,0,0);
        gProp->propSetInt(family,kOfxParamPropPersistant,0,0);
        gProp->propSetInt(family,kOfxParamPropEvaluateOnChange,0,0);
        for (int i=0;i<families;++i)
            gProp->propSetString(family,kOfxParamPropChoiceOption,i,familyLabels[i]);
    }
    if (stage!=FilmStage::Print) {
        for (int f=1;f<families;++f) {
            OfxPropertySetHandle h=nullptr;
            if (gParam->paramDefine(set,kOfxParamTypeChoice,familyViews[f],&h)!=kOfxStatOK || !h) continue;
            gProp->propSetString(h,kOfxParamPropParent,0,stageParent(stage,P_NEG_STOCK));
            gProp->propSetString(h,kOfxPropLabel,0,"Film stock");
            gProp->propSetInt(h,kOfxParamPropDefault,0,0);
            gProp->propSetInt(h,kOfxParamPropSecret,0,1);
            for (auto key : {kOfxParamPropAnimates,kOfxParamPropPersistant,kOfxParamPropEvaluateOnChange})
                gProp->propSetInt(h,key,0,0);
            gProp->propSetString(h,kOfxParamPropChoiceOption,0,"Select stock…");
            int row=1;
            for (int n : familyIndices(f)) {
                const auto label=std::strstr(kNegativeMenu[n]," · ")+std::strlen(" · ");
                gProp->propSetString(h,kOfxParamPropChoiceOption,row++,label);
            }
        }
    }
    const bool deep=gDepth>0;
    if (deep) {
        for (auto id : {"stockMaker","stockScope"}) {
            OfxPropertySetHandle h=nullptr;
            if (gParam->paramDefine(set,kOfxParamTypeChoice,id,&h)!=kOfxStatOK || !h) continue;
            const bool maker=!strcmp(id,"stockMaker");
            gProp->propSetString(h,kOfxParamPropParent,0,parent);
            gProp->propSetString(h,kOfxPropLabel,0,maker ? "Manufacturer" : "Collection");
            gProp->propSetInt(h,kOfxParamPropDefault,0,0);
            for (auto key : {kOfxParamPropAnimates,kOfxParamPropPersistant,kOfxParamPropEvaluateOnChange})
                gProp->propSetInt(h,key,0,0);
            int i=0;
            if (maker) {
                for (auto label : {"All manufacturers","Kodak / Eastman","Fujifilm","Ilford","CineStill","Other labels"})
                    gProp->propSetString(h,kOfxParamPropChoiceOption,i++,label);
            } else {
                for (auto label : {"Catalogue","Favourites","Recent"})
                    gProp->propSetString(h,kOfxParamPropChoiceOption,i++,label);
            }
        }
    }
    for (const char *id : {"stockQuery","stockCandidate","stockEvidence","stockBrowseNeg","stockFindNeg","stockBrowsePrint","stockFindPrint","stockStar","stockClear","stockResult"}) {
        const bool neg=!strcmp(id,"stockFindNeg"), print=!strcmp(id,"stockFindPrint");

        const bool query=!strcmp(id,"stockQuery"), result=!strcmp(id,"stockResult");
        const bool candidate=!strcmp(id,"stockCandidate"), evidence=!strcmp(id,"stockEvidence");
        if (!deep && !(query || neg || print || result)) continue;
        const bool button=!(candidate || evidence || query || result);
        OfxPropertySetHandle props=nullptr;
        if (gParam->paramDefine(set,button ? kOfxParamTypePushButton : kOfxParamTypeString,id,&props)!=kOfxStatOK || !props) continue;
        gProp->propSetString(props,kOfxParamPropParent,0,result ? stageParent(stage,stage==FilmStage::Print ? P_PRINT_STOCK : P_NEG_STOCK) : parent);
        const char *label=neg ? (stage==FilmStage::Print ? "Set matching negative" : "Apply negative") :
            print ? (stage==FilmStage::Negative ? "Set matching print" : "Apply print") :
            query ? "Name or code" : result ? "Active pair" : candidate ? "Selection" : evidence ? "Profile" :
            !strcmp(id,"stockBrowseNeg") ? "Next negative" : !strcmp(id,"stockBrowsePrint") ? "Next print" :
            !strcmp(id,"stockStar") ? "Toggle favourite" : "Clear filters";
        gProp->propSetString(props,kOfxPropLabel,0,label);
        gProp->propSetString(props,kOfxParamPropHint,0,deep ?
            "Browse cycles without grading. Apply commits the shown stock or the next search hit. Filters never alter saved values." :
            "Enter a stock name or code. Apply cycles matching stocks.");
        gProp->propSetInt(props,kOfxParamPropAnimates,0,0);
        gProp->propSetInt(props,kOfxParamPropPersistant,0,0);
        gProp->propSetInt(props,kOfxParamPropEvaluateOnChange,0,0);
        if (!button) gProp->propSetString(props,kOfxParamPropDefault,0,"");
        if (candidate || result || evidence) gProp->propSetString(props,kOfxParamPropStringMode,0,kOfxParamStringIsLabel);
    }
}

static std::string stockText(OfxParamSetHandle set,const char *id) {
    auto h=getParam(set,id);
    char *value=nullptr;
    return h && gParam->paramGetValue(h,&value)==kOfxStatOK && value ? value : "";
}

static void stockMessage(OfxParamSetHandle set,const std::string &message) {
    auto h=getParam(set,"stockCandidate");
    if (!h) h=getParam(set,"stockResult");
    if (h) gParam->paramSetValue(h,message.c_str());
    if (auto e=getParam(set,"stockEvidence")) gParam->paramSetValue(e,"");
}

static std::string stockName(const char *raw) {
    const char *sep=std::strstr(raw," · ");
    return sep ? sep+std::strlen(" · ") : raw;
}

static int stockMaker(const std::string &label) {
    if (label.find("kodak")!=std::string::npos || label.find("eastman")!=std::string::npos) return 1;
    if (label.find("fuji")!=std::string::npos) return 2;
    if (label.find("ilford")!=std::string::npos) return 3;
    if (label.find("cinestill")!=std::string::npos) return 4;
    return 5;
}

// List access stays on UI callbacks. Browsing never writes grade parameters.
static bool searchStock(OfxParamSetHandle set,bool print,bool browse,bool star,bool first=false) {
    namespace fs=std::filesystem;
    const char *id=print ? P_PRINT_STOCK : P_NEG_STOCK;
    const auto menu=print ? kPrintMenu : kNegativeMenu;
    const auto info=print ? kPrintInfo : kNegativeInfo;
    const int count=print ? std::size(kPrintMenu) :
        getParam(set,"stockViewProcess") ? std::size(kNegativeMenu) : kProcessThreeStripIdx;
    const auto words=stockWords(stockText(set,"stockQuery").c_str());
    const int n=intOf(set,P_NEG_STOCK,2);
    if (print && n>=0 && n<int(std::size(kCanPrint)) && !kCanPrint[n]) {
        stockMessage(set,"Fixed finish");
        return false;
    }
    const int filter=intOf(set,"stockFamily",0), maker=intOf(set,"stockMaker",0), scope=intOf(set,"stockScope",0);
    const auto folder=stockFolder();
    auto pending=stockText(set,"stockCandidate");
    if (pending.rfind("P · ",0)!=0 && pending.rfind("N · ",0)!=0) pending.clear();
    const std::string prefix=print ? "P · " : "N · ";
    if (!browse && !pending.empty() && pending.rfind(prefix,0)!=0) {
        stockMessage(set,"Choose the stage first.");
        return false;
    }
    auto description=[&](int i) { return prefix+stockName(menu[i]); };
    int cursor=intOf(set,id,0), chosen=-1;
    std::vector<std::pair<fs::file_time_type,int>> hits;
    for (int i=0;i<count;++i) {
        std::string raw=menu[i];
        if (!print && filter>0 && filter<int(std::size(stockFamilies)) && raw.substr(0,raw.find(" · "))!=stockFamilies[filter]) continue;
        const auto label=stockWords((raw+" "+info[i].search).c_str());
        if ((maker && maker!=stockMaker(label)) || !matchesStock(words,label)) continue;
        fs::file_time_type time{};
        if (scope) {
            std::error_code ec;
            if (folder.empty()) continue;
            time=fs::last_write_time(folder/(std::string(info[i].key)+(scope==1 ? ".star" : ".recent")),ec);
            if (ec) continue;
        }
        hits.emplace_back(time,i);
        if (pending==description(i)) chosen=i;
    }
    if (scope==2) std::stable_sort(hits.begin(),hits.end(),[](auto a,auto b){return a.first>b.first;});
    if (hits.empty()) { stockMessage(set,"No match. Clear filters."); return false; }
    if (star) {
        if (chosen<0) { stockMessage(set,"Browse a stock first."); return false; }
        if (!markStock(info[chosen],true)) stockMessage(set,"Could not save favourite.");
        else if (auto h=getParam(set,"stockResult")) {
            std::error_code ec;
            bool saved=fs::exists(folder/(std::string(info[chosen].key)+".star"),ec);
            const auto active=stockText(set,"stockResult");
            const std::string status=active.substr(0,active.find(" [Favourite"))+
                (saved ? " [Favourite added]" : " [Favourite removed]");
            gParam->paramSetValue(h,status.c_str());
        }
        return false;
    }
    if (browse || chosen<0) {
        if (!browse && (!pending.empty() || (words.empty() && !filter && !scope && !maker))) {
            stockMessage(set,"Choose a stock first."); return false;
        }
        if (chosen>=0) cursor=chosen;
        auto it=std::find_if(hits.begin(),hits.end(),[&](auto item){return item.second==cursor;});
        if (first || it==hits.end() || (scope==2 && chosen<0) || ++it==hits.end()) it=hits.begin();
        chosen=it->second;
    }
    if (browse) {
        stockMessage(set,description(chosen));
        const auto position=std::find_if(hits.begin(),hits.end(),[&](auto h){return h.second==chosen;});
        const auto detail=std::to_string(1+(position-hits.begin()))+" / "+std::to_string(hits.size())+
            " · "+info[chosen].evidence;
        if (auto e=getParam(set,"stockEvidence")) gParam->paramSetValue(e,detail.c_str());
        return false;
    }
    setIfExists(set,id,chosen);
    if (getParam(set,"stockCandidate")) stockMessage(set,"");
    markStock(info[chosen],false);
    return true;
}

// Read both saved selectors without changing either stage or the preset schema.
static void showStockPair(OfxParamSetHandle set) {
    auto result=getParam(set,"stockResult");
    if (!result) return;
    int n=intOf(set,P_NEG_STOCK,2), p=intOf(set,P_PRINT_STOCK,0);
    if (n<0 || n>=int(std::size(kNegativeMenu)) || p<0 || p>=int(std::size(kPrintMenu))) return;
    auto shortName=[](const char *raw) {
        auto name=stockName(raw);
        for (const char *brand : {"Kodak Vision3 ","Kodak Vision Color ","Kodak Vision Premier ","Kodak ","Fuji "})
            if (name.rfind(brand,0)==0) return name.substr(std::strlen(brand));
        return name;
    };
    const int split=splitProcess(intOf(set,P_SPLIT_PROCESS,0));
    const int mode=split ? split : combinedMode(intOf(set,P_MODE,0),n);
    std::string pair=(mode==filmlab::kDyeIII ? "Process III / Two records / Six-band model" :
                      mode==filmlab::kDyeIV ? "Process IV / Three records / Six-band model" :
                      mode==filmlab::kModeThreeStrip ? "Technicolor 3-strip (estimated) / Dye transfer" :
                      mode==filmlab::kModeTwoStrip ? "Technicolor 2-strip (estimated) / Dye transfer" :
                      shortName(kNegativeMenu[n])+" / "+(kCanPrint[n] ? shortName(kPrintMenu[p]) : "Fixed finish"));
    gParam->paramSetValue(result,pair.c_str());
}
