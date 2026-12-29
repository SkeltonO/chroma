#pragma once
#include <fstream>
#include <filesystem>

namespace personal {
struct Item {
    std::string label, curves;
    int stock;
    double exposure, power;
};
inline std::vector<Item> read() {
    std::vector<Item> items;
    const char *home = std::getenv(
#ifdef _WIN32
        "USERPROFILE"
#else
        "HOME"
#endif
    );
    if (!home || !*home) return items;
    const auto file=std::filesystem::u8path(home)/".filmlab"/"presets"/".ofx-menu";
    std::error_code ec;
    if (!std::filesystem::is_regular_file(file,ec) || std::filesystem::file_size(file,ec)>16777216) return items;
    std::ifstream input(file);
    std::string line;
    while (std::getline(input,line)) {
        if (line.size()>32768) continue;
        std::istringstream row(line);
        row.imbue(std::locale::classic());
        std::string name,key;
        Item v{};
        if (!std::getline(row,name,'\t') || name.empty() || name.size()>64 ||
            name.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ._-")!=std::string::npos ||
            !(row>>key>>v.exposure>>v.power) || !std::isfinite(v.exposure) || !std::isfinite(v.power) ||
            std::abs(v.exposure)>4 || std::abs(v.power)>2 || !std::getline(row>>std::ws,v.curves)) continue;
        filmlab::Params check{};
        if (!readMasterCurves(v.curves.c_str(),check)) continue;
        while(v.stock<kStockCount && key!=kStockKeys[v.stock]) ++v.stock;
        if (v.stock==kStockCount) continue;
        v.label="My presets - "+name;
        items.push_back(std::move(v));
    }
    return items;
}

inline void apply(OfxParamSetHandle set, int index, FilmStage stage, bool locks = false) {
    OfxPropertySetHandle props=nullptr;
    char *label=nullptr;
    auto menu=getParam(set,P_PRESET);
    if(!menu || gParam->paramGetPropertySet(menu,&props)!=kOfxStatOK || !props ||
       gProp->propGetString(props,kOfxParamPropChoiceOption,index,&label)!=kOfxStatOK || !label) return;
    const std::string selected(label);
    for(const auto &v:read()) if(v.label==selected) {
        auto curves=getParam(set,P_MASTER_CURVES);
        if(!curves) return;
        if(stage!=FilmStage::Print) {
            if (!locks || !intOf(set,"factoryStockLock",0)) {
                setIfExists(set,P_NEG_STOCK,kStockMenus[v.stock][0]);
                if (stage==FilmStage::Combined) syncStockMode(set,kStockMenus[v.stock][0]);
            }
            setIfExists(set,P_EXPOSURE,v.exposure);
        }
        if(stage!=FilmStage::Negative) {
            if (!locks || !intOf(set,"factoryPrintLock",0)) setIfExists(set,P_PRINT_STOCK,kStockMenus[v.stock][1]);
            setIfExists(set,P_PRPOWER,v.power);
        }
        if (!locks || !intOf(set,"factoryTrimLock",0)) gParam->paramSetValue(curves,v.curves.c_str());
        break;
    }
    // Personal entries are commands. Never persist a changing menu position.
    gParam->paramSetValue(menu,0);
}
}

namespace personal {
// Resolve can cache choice labels. Update the launching instance when supported.
inline void refresh(OfxParamSetHandle set) {
    if(!gProp->propSetStringN) return;
    auto menu=getParam(set,P_PRESET);
    OfxPropertySetHandle props=nullptr;
    if(!menu || gParam->paramGetPropertySet(menu,&props)!=kOfxStatOK || !props) return;
    std::vector<std::string> labels;
    for(int i=0;i<kPresetCount;++i) {
        char *label=nullptr;
        if(gProp->propGetString(props,kOfxParamPropChoiceOption,i,&label)!=kOfxStatOK || !label) return;
        labels.emplace_back(label);
    }
    for(const auto &item:read()) labels.push_back(item.label);
    // Film Elements commands follow the personal entries. Preserve their
    // labels through dynamic catalogue refresh without changing legacy slots.
    int oldCount=0;
    if(gProp->propGetDimension(props,kOfxParamPropChoiceOption,&oldCount)!=kOfxStatOK) return;
    for(int i=kPresetCount;i<oldCount;++i) {
        char *label=nullptr;
        if(gProp->propGetString(props,kOfxParamPropChoiceOption,i,&label)!=kOfxStatOK || !label) return;
        if(!strncmp(label,"Film Elements / ",16)) labels.emplace_back(label);
    }
    std::vector<const char *> pointers;
    for(const auto &label:labels) pointers.push_back(label.c_str());
    // Retain the authored prefix in each menu. A refresh can run on the
    // editor thread, so derive the offset from this instance, not gDepth.
    int hiddenCount=0, visibleCount=0;
    auto visible=getParam(set,"factoryLook");
    OfxPropertySetHandle target=nullptr;
    if (!visible || gParam->paramGetPropertySet(visible,&target)!=kOfxStatOK || !target ||
        gProp->propGetDimension(props,kOfxParamPropChoiceOption,&hiddenCount)!=kOfxStatOK ||
        gProp->propGetDimension(target,kOfxParamPropChoiceOption,&visibleCount)!=kOfxStatOK ||
        hiddenCount<kPresetCount || visibleCount<hiddenCount) return;
    std::vector<std::string> prefix;
    for(int i=0;i<visibleCount-hiddenCount+kPresetCount;++i) {
        char *label=nullptr;
        if(gProp->propGetString(target,kOfxParamPropChoiceOption,i,&label)!=kOfxStatOK || !label) return;
        prefix.emplace_back(label);
    }
    std::vector<const char *> display;
    for(const auto &label:prefix) display.push_back(label.c_str());
    display.insert(display.end(),pointers.begin()+kPresetCount,pointers.end());
    if (gProp->propSetStringN(props,kOfxParamPropChoiceOption,int(pointers.size()),pointers.data())==kOfxStatOK)
        gProp->propSetStringN(target,kOfxParamPropChoiceOption,int(display.size()),display.data());
}
}
