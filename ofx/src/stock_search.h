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

static int findStock(const char *query,const char *const *menu,int count,int current,const std::string &family) {
    const auto words=stockWords(query);
    if (count<=0 || (words.empty() && family.empty())) return -1;
    for (int step=1;step<=count;++step) {
        int i=(std::clamp(current,0,count-1)+count+step)%count;
        std::string raw=menu[i];
        if (!family.empty() && raw.substr(0,raw.find(" · "))!=family) continue;
        if (words.empty()) return i;
        auto label=stockWords(menu[i]);
        size_t start=0;
        while (start<words.size()) {
            auto end=words.find(' ',start);
            if (label.find(words.substr(start,end-start))==std::string::npos) break;
            if (end==std::string::npos) return i;
            start=end+1;
        }
    }
    return -1;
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
    for (const char *id : {"stockQuery","stockFindNeg","stockFindPrint","stockResult"}) {
        const bool neg=!strcmp(id,"stockFindNeg"), print=!strcmp(id,"stockFindPrint");

        OfxPropertySetHandle props=nullptr;
        if (gParam->paramDefine(set,neg||print ? kOfxParamTypePushButton : kOfxParamTypeString,id,&props)!=kOfxStatOK || !props) continue;
        gProp->propSetString(props,kOfxParamPropParent,0,parent);
        gProp->propSetString(props,kOfxPropLabel,0,neg ? (stage==FilmStage::Print ? "Set matching negative" : "Apply next negative") :
            print ? (stage==FilmStage::Negative ? "Set matching print" : "Apply next print") :
            !strcmp(id,"stockQuery") ? "Name or code" : "Match");
        gProp->propSetString(props,kOfxParamPropHint,0,"Enter a family, stock name or code. Repeated clicks cycle matching stocks. Try Vision3, 5207 or Portra.");
        gProp->propSetInt(props,kOfxParamPropAnimates,0,0);
        gProp->propSetInt(props,kOfxParamPropPersistant,0,0);
        gProp->propSetInt(props,kOfxParamPropEvaluateOnChange,0,0);
        if (!neg && !print) gProp->propSetString(props,kOfxParamPropDefault,0,"");
        if (!strcmp(id,"stockResult")) gProp->propSetInt(props,kOfxParamPropEnabled,0,0);
    }
}

static bool searchStock(OfxParamSetHandle set,bool print) {
    const char *id=print ? P_PRINT_STOCK : P_NEG_STOCK;
    const auto menu=print ? kPrintMenu : kNegativeMenu;
    const int count=print ? std::size(kPrintMenu) : std::size(kNegativeMenu);
    char *query=nullptr;
    auto input=getParam(set,"stockQuery");
    if (!input || gParam->paramGetValue(input,&query)!=kOfxStatOK) return false;
    int n=intOf(set,P_NEG_STOCK,2);
    bool fixed=print && n>=0 && n<int(std::size(kCanPrint)) && !kCanPrint[n];
    int filter=intOf(set,"stockFamily",0);
    const char *family=filter>0 && filter<int(std::size(stockFamilies)) ? stockFamilies[filter] : "";
    int index=fixed ? -1 : findStock(query,menu,count,intOf(set,id,0),print ? "" : family);
    if (index>=0) { setIfExists(set,id,index); return true; }
    if (auto result=getParam(set,"stockResult"))
        gParam->paramSetValue(result,fixed ? "Still film has a fixed finish" :
            "No match. Try a name or code.");
    return false;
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
