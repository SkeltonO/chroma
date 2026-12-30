// Menu order is persisted by OFX. Append only. Apply through ordinary controls.
struct FactoryLook {
    const char *name;
    int preset;
    double contrast, saturation, grain, halation, diffusion, bleach, warmth, shoulder, shadows, density;
    int processingMode=0;
};
static constexpr FactoryLook factoryLooks[] = {
#include "factory_rows.inc"
};
// Schema 1. Keep every previous factory index, then append the exact legacy
// order. Personal entries are commands and are never saved as positional IDs.
static bool factoryUserEdit(OfxPropertySetHandle in) {
    char *reason = nullptr;
    return in && gProp->propGetString(in, kOfxPropChangeReason, 0, &reason) == kOfxStatOK &&
           reason && !strcmp(reason, kOfxChangeUserEdited);
}

// Preserve persisted slots 1..32 (looks), 33..61 (workflows). New looks
// follow these fixed slots, before transient personal and element commands.
static constexpr int originalLooks = 32;
static constexpr int originalWorkflows = 29;
static_assert(kPresetCount == originalWorkflows + 1, "Append new workflows after the saved menu");
static int factoryRecipeIndex(int slot) {
    if (slot <= originalLooks) return slot;
    if (slot <= originalLooks + originalWorkflows) return 0;
    return slot - originalWorkflows;
}

static int workflowIndex(OfxParamSetHandle set, bool deep) {
    const int slot = intOf(set, "factoryLook", 0);
    if (!deep) return slot;
    if (slot <= originalLooks + originalWorkflows) return slot - originalLooks;
    return slot - originalWorkflows <= int(std::size(factoryLooks)) ? 0 : slot - int(std::size(factoryLooks));
}

static void factoryAvailability(OfxParamSetHandle set, bool creative) {
    for (auto id : {"factoryMode", "factoryIntensity", "factoryReset"}) {
        OfxPropertySetHandle props = nullptr;
        auto h = getParam(set, id);
        if (h && gParam->paramGetPropertySet(h, &props) == kOfxStatOK && props)
            gProp->propSetInt(props, kOfxParamPropEnabled, 0, creative);
    }
}

static void defineFactory(OfxParamSetHandle set, const char *legacy, int count,
                          const char *const *options) {
    const bool film = !strcmp(legacy, P_PRESET);
    const bool deep = film && describeStage == FilmStage::Combined && gDepth > 0;
    OfxPropertySetHandle group=nullptr;
    if (gParam->paramDefine(set,kOfxParamTypeGroup,"factoryGroup",&group)==kOfxStatOK && group) {
        gProp->propSetString(group,kOfxPropLabel,0,"Factory Looks & Presets");
        gProp->propSetInt(group,kOfxParamPropGroupOpen,0,0);
    }
    OfxPropertySetHandle menu = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypeChoice, "factoryLook", &menu) != kOfxStatOK || !menu) return;
    gProp->propSetString(menu, kOfxPropLabel, 0, "Factory look");
    gProp->propSetString(menu, kOfxParamPropParent, 0, "factoryGroup");
    gProp->propSetInt(menu, kOfxParamPropDefault, 0, 0);
    gProp->propSetInt(menu, kOfxParamPropAnimates, 0, 0);
    gProp->propSetString(menu, kOfxParamPropChoiceOption, 0, "Manual");
    int slot = 1;
    if (deep) for (int j=0; j<originalLooks; ++j)
        gProp->propSetString(menu, kOfxParamPropChoiceOption, slot++, factoryLooks[j].name);
    for (int i = 1; i <= count; ++i) {
        if (deep && i == kPresetCount)
            for (int j=originalLooks; j<int(std::size(factoryLooks)); ++j)
                gProp->propSetString(menu, kOfxParamPropChoiceOption, slot++, factoryLooks[j].name);
        if (i == count) break;
        std::string label = film && i >= kPresetCount ? options[i] :
            std::string(film ? "Workflow / " : "Effect / ") + options[i];
        gProp->propSetString(menu, kOfxParamPropChoiceOption, slot++, label.c_str());
    }
    if (!deep) {
        addPage(set, "pageFactory", "Factory Looks & Presets", {"factoryLook"});
        return;
    }
    const char *modes[]={"Fixed","Creative Only"};
    defineChoice(set,"factoryMode","Apply mode",2,modes);
    defineDouble(set,"factoryIntensity","Creative intensity",1,0,1,.01);
    defineBool(set,"factoryStockLock","Lock stocks and profile",0);
    defineBool(set,"factoryPrintLock","Lock print",0);
    defineBool(set,"factoryTrimLock","Lock colour trims",0);
    defineBool(set,"factoryTextureLock","Lock texture",0);
    defineBool(set,"factoryModified","Modified",0);
    OfxPropertySetHandle props=nullptr;
    if (gParam->paramDefine(set,kOfxParamTypePushButton,"factoryReset",&props)==kOfxStatOK && props) {
        gProp->propSetString(props,kOfxPropLabel,0,"Reset to factory");
        gProp->propSetString(props,kOfxParamPropParent,0,"factoryGroup");
    }
}
static bool factoryChange(OfxParamSetHandle set,const char *name) {
    int choice=factoryRecipeIndex(intOf(set,"factoryLook",0));
    bool reset=!strcmp(name,"factoryReset");
    bool apply=reset || !strcmp(name,"factoryLook") || !strcmp(name,"factoryMode") || !strcmp(name,"factoryIntensity");
    if (apply) factoryAvailability(set, choice>0 && choice<=int(std::size(factoryLooks)));
    if (choice<=0 || choice>int(std::size(factoryLooks))) {
        if (apply) setIfExists(set,"factoryModified",0);
        return apply;
    }
    const auto &l=factoryLooks[choice-1];
    if (l.preset<=0 || l.preset>=kPresetCount) return true;
    int stock=kPresets[l.preset].stockIndex;
    if (stock<0 || stock>=kStockCount) return true;
    if (!apply && !strncmp(name, "factory", 7)) return false;
    bool grouped=apply && gParam->paramEditBegin && gParam->paramEditEnd &&
                 gParam->paramEditBegin(set,"Apply factory look")==kOfxStatOK;
    if (reset) setIfExists(set,"factoryIntensity",1);
    double t=reset ? 1. : std::clamp(double(valueOf(set,"factoryIntensity",1)),0.,1.);
    bool modified = false;
    auto check = [&](const char *id, double expected, bool discrete = false) {
        if (apply) setIfExists(set, id, expected);
        else {
            const double actual = discrete ? intOf(set, id, 0) : valueOf(set, id, 0);
            modified |= std::abs(actual - expected) > 1e-5;
        }
    };
    if (!intOf(set,"factoryMode",0)) {
        if (!intOf(set,"factoryStockLock",0)) {
            check(P_NEG_STOCK,kStockMenus[stock][0],true);
            if (l.processingMode) check(P_MODE,l.processingMode == 8 ? 6 : 7,true);
            else if (apply) syncStockMode(set,kStockMenus[stock][0]);
            check(P_NATURAL,1,true);
        }
        if (!intOf(set,"factoryPrintLock",0)) check(P_PRINT_STOCK,kStockMenus[stock][1],true);
    }
    if (!intOf(set,"factoryTrimLock",0)) {
        check(P_CONTRAST,std::pow(l.contrast,t));
        check(P_PRINT_SAT,1+t*(l.saturation-1));
        check(P_BLEACH,t*l.bleach);
        check(P_PR_R,t*l.warmth);
        check(P_PR_G,0);
        check(P_PR_B,-t*l.warmth);
        check(P_NAT_SHOULDER,t*l.shoulder);
        check(P_SHADOW_DETAIL,t*l.shadows);
        check(P_PDTRIM,t*l.density);
    }
    if (!intOf(set,"factoryTextureLock",0)) {
        check(P_GR_ON,t*l.grain>0,true);
        if (apply || t*l.grain>0) check(P_GR_AMT,t*l.grain);
        check(P_HAL_ON,t*l.halation>0,true);
        if (apply || t*l.halation>0) check(P_HAL_AMT,t*l.halation);
        check(P_DIFF_AMT,t*l.diffusion);
        if (apply && intOf(set,P_TEX_SYNC,1)) mirrorTextures(set);
    }
    if (apply || intOf(set,"factoryModified",0) != int(modified))
        setIfExists(set,"factoryModified",modified);
    if (grouped) gParam->paramEditEnd(set);
    return apply;
}
