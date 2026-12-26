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

static constexpr const char *stockFamilies[]={"All families","Cine","Old Cine","Photo","B&W","Reversal"};

static void defineStockSearch(OfxParamSetHandle set,FilmStage stage) {
    const char *parent=stageParent(stage,stage==FilmStage::Print ? P_PRINT_STOCK : P_NEG_STOCK);
    OfxPropertySetHandle family=nullptr;
    if (gParam->paramDefine(set,kOfxParamTypeChoice,"stockFamily",&family)==kOfxStatOK && family) {
        gProp->propSetString(family,kOfxParamPropParent,0,parent);
        gProp->propSetString(family,kOfxPropLabel,0,"Search family");
        gProp->propSetInt(family,kOfxParamPropDefault,0,0);
        gProp->propSetInt(family,kOfxParamPropAnimates,0,0);
        gProp->propSetInt(family,kOfxParamPropPersistant,0,0);
        gProp->propSetInt(family,kOfxParamPropEvaluateOnChange,0,0);
        for (int i=0;i<int(std::size(stockFamilies));++i)
            gProp->propSetString(family,kOfxParamPropChoiceOption,i,stockFamilies[i]);
    }
    const bool deep=gDepth>0;
    if (deep) {
        for (auto id : {"stockMaker","stockScope"}) {
            OfxPropertySetHandle h=nullptr;
            if (gParam->paramDefine(set,kOfxParamTypeChoice,id,&h)!=kOfxStatOK || !h) continue;
            const bool maker=!strcmp(id,"stockMaker");
            gProp->propSetString(h,kOfxParamPropParent,0,parent);
            gProp->propSetString(h,kOfxPropLabel,0,maker ? "Manufacturer filter" : "Browse");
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
    for (const char *id : {"stockQuery","stockBrowseNeg","stockBrowsePrint","stockCandidate","stockStar","stockClear","stockFindNeg","stockFindPrint","stockResult"}) {
        const bool neg=!strcmp(id,"stockFindNeg"), print=!strcmp(id,"stockFindPrint");

        const bool query=!strcmp(id,"stockQuery"), result=!strcmp(id,"stockResult");
        const bool candidate=!strcmp(id,"stockCandidate");
        if (!deep && !(query || neg || print || result)) continue;
        const bool button=!(candidate || query || result);
        OfxPropertySetHandle props=nullptr;
        if (gParam->paramDefine(set,button ? kOfxParamTypePushButton : kOfxParamTypeString,id,&props)!=kOfxStatOK || !props) continue;
        gProp->propSetString(props,kOfxParamPropParent,0,parent);
        const char *label=neg ? (stage==FilmStage::Print ? "Set matching negative" : "Apply negative") :
            print ? (stage==FilmStage::Negative ? "Set matching print" : "Apply print") :
            query ? "Name, code or alias" : result ? "Active pair" : candidate ? "Preview selection" :
            !strcmp(id,"stockBrowseNeg") ? "Browse negatives" : !strcmp(id,"stockBrowsePrint") ? "Browse prints" :
            !strcmp(id,"stockStar") ? "Toggle favourite" : "Clear filters";
        gProp->propSetString(props,kOfxPropLabel,0,label);
        gProp->propSetString(props,kOfxParamPropHint,0,deep ?
            "Browse cycles without grading. Apply commits the shown stock or the next search hit. Filters never alter saved values." :
            "Enter a stock name or code. Apply cycles matching stocks.");
        gProp->propSetInt(props,kOfxParamPropAnimates,0,0);
        gProp->propSetInt(props,kOfxParamPropPersistant,0,0);
        gProp->propSetInt(props,kOfxParamPropEvaluateOnChange,0,0);
        if (!button) gProp->propSetString(props,kOfxParamPropDefault,0,"");
        if (candidate || result) gProp->propSetInt(props,kOfxParamPropEnabled,0,0);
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
}

static int stockMaker(const std::string &label) {
    if (label.find("kodak")!=std::string::npos || label.find("eastman")!=std::string::npos) return 1;
    if (label.find("fuji")!=std::string::npos) return 2;
    if (label.find("ilford")!=std::string::npos) return 3;
    if (label.find("cinestill")!=std::string::npos) return 4;
    return 5;
}

// Only explicit button actions touch the filesystem. No render-thread work.
static bool searchStock(OfxParamSetHandle set,bool print,bool browse,bool star) {
    namespace fs=std::filesystem;
    const char *id=print ? P_PRINT_STOCK : P_NEG_STOCK;
    const auto menu=print ? kPrintMenu : kNegativeMenu;
    const auto info=print ? kPrintInfo : kNegativeInfo;
    const int count=print ? std::size(kPrintMenu) : std::size(kNegativeMenu);
    const auto words=stockWords(stockText(set,"stockQuery").c_str());
    const int n=intOf(set,P_NEG_STOCK,2);
    if (print && n>=0 && n<int(std::size(kCanPrint)) && !kCanPrint[n]) {
        stockMessage(set,"Fixed finish. Choose a cinema negative first.");
        return false;
    }
    const int filter=intOf(set,"stockFamily",0), maker=intOf(set,"stockMaker",0), scope=intOf(set,"stockScope",0);
    const auto folder=stockFolder();
    auto pending=stockText(set,"stockCandidate");
    if (pending.rfind("Print | ",0)!=0 && pending.rfind("Negative | ",0)!=0) pending.clear();
    const std::string prefix=print ? "Print | " : "Negative | ";
    if (!browse && !pending.empty() && pending.rfind(prefix,0)!=0) {
        stockMessage(set,"Browse the desired stage before applying.");
        return false;
    }
    auto description=[&](int i) { return prefix+menu[i]+" | "+info[i].evidence; };
    int cursor=intOf(set,id,0), chosen=-1;
    std::vector<std::pair<fs::file_time_type,int>> hits;
    for (int i=0;i<count;++i) {
        std::string raw=menu[i];
        if (filter>0 && filter<int(std::size(stockFamilies)) && raw.substr(0,raw.find(" · "))!=stockFamilies[filter]) continue;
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
    if (hits.empty()) { stockMessage(set,"No match. Clear filters or try another code."); return false; }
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
            stockMessage(set,"Browse a stock or enter a search first."); return false;
        }
        if (chosen>=0) cursor=chosen;
        auto it=std::find_if(hits.begin(),hits.end(),[&](auto item){return item.second==cursor;});
        if (it==hits.end() || (scope==2 && chosen<0) || ++it==hits.end()) it=hits.begin();
        chosen=it->second;
    }
    if (browse) { stockMessage(set,description(chosen)); return false; }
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
    std::string pair=std::string(kNegativeMenu[n])+" / "+(kCanPrint[n] ? kPrintMenu[p] : "Fixed finish");
    gParam->paramSetValue(result,pair.c_str());
}
