// Menu order is persisted by OFX. Append only. Apply through ordinary controls.
struct FactoryLook {
    const char *name;
    int preset;
    double contrast, saturation, grain, halation, diffusion, bleach, warmth, shoulder, shadows, density;
};
static constexpr FactoryLook factoryLooks[] = {
#include "factory_rows.inc"
};
static void defineFactory(OfxParamSetHandle set) {
    OfxPropertySetHandle group=nullptr;
    if (gParam->paramDefine(set,kOfxParamTypeGroup,"factoryGroup",&group)==kOfxStatOK && group) {
        gProp->propSetString(group,kOfxPropLabel,0,"Factory Looks & Presets");
        gProp->propSetInt(group,kOfxParamPropGroupOpen,0,0);
    }
    std::vector<const char*> labels{"Manual"};
    for (auto &look : factoryLooks) labels.push_back(look.name);
    defineChoice(set,"factoryLook","Factory look",int(labels.size()),labels.data());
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
    for (auto id : {"factoryLook","factoryMode","factoryIntensity","factoryStockLock","factoryPrintLock","factoryTrimLock","factoryTextureLock","factoryModified"}) {
        auto h=getParam(set,id);
        if (h && gParam->paramGetPropertySet(h,&props)==kOfxStatOK && props) {
            gProp->propSetString(props,kOfxParamPropParent,0,"factoryGroup");
            gProp->propSetInt(props,kOfxParamPropAnimates,0,0);
            if (!strcmp(id,"factoryModified")) gProp->propSetInt(props,kOfxParamPropEnabled,0,0);
        }
    }
}
static bool factoryChange(OfxParamSetHandle set,const char *name) {
    int choice=intOf(set,"factoryLook",0);
    bool reset=!strcmp(name,"factoryReset");
    bool apply=reset || !strcmp(name,"factoryLook") || !strcmp(name,"factoryMode") || !strcmp(name,"factoryIntensity");
    if (choice<=0 || choice>int(std::size(factoryLooks))) {
        if (apply) setIfExists(set,"factoryModified",0);
        return apply;
    }
    if (!apply) {
        if (strncmp(name,"factory",7) && getParam(set,name)) setIfExists(set,"factoryModified",1);
        return false;
    }
    const auto &l=factoryLooks[choice-1];
    if (l.preset<=0 || l.preset>=kPresetCount) return true;
    int stock=kPresets[l.preset].stockIndex;
    if (stock<0 || stock>=kStockCount) return true;
    bool grouped=gParam->paramEditBegin && gParam->paramEditEnd &&
                 gParam->paramEditBegin(set,"Apply factory look")==kOfxStatOK;
    if (reset) setIfExists(set,"factoryIntensity",1);
    double t=reset ? 1. : std::clamp(double(valueOf(set,"factoryIntensity",1)),0.,1.);
    if (!intOf(set,"factoryMode",0) && !intOf(set,"factoryStockLock",0)) {
        setIfExists(set,P_NEG_STOCK,kStockMenus[stock][0]);
        syncStockMode(set,kStockMenus[stock][0]);
        if (!intOf(set,"factoryPrintLock",0)) setIfExists(set,P_PRINT_STOCK,kStockMenus[stock][1]);
        setIfExists(set,P_NATURAL,1);
    }
    if (!intOf(set,"factoryTrimLock",0)) {
        setIfExists(set,P_CONTRAST,std::pow(l.contrast,t));
        setIfExists(set,P_PRINT_SAT,1+t*(l.saturation-1));
        setIfExists(set,P_BLEACH,t*l.bleach);
        setIfExists(set,P_PR_R,t*l.warmth);
        setIfExists(set,P_PR_G,0);
        setIfExists(set,P_PR_B,-t*l.warmth);
        setIfExists(set,P_NAT_SHOULDER,t*l.shoulder);
        setIfExists(set,P_SHADOW_DETAIL,t*l.shadows);
        setIfExists(set,P_PDTRIM,t*l.density);
    }
    if (!intOf(set,"factoryTextureLock",0)) {
        setIfExists(set,P_GR_ON,t*l.grain>0);
        setIfExists(set,P_GR_AMT,t*l.grain);
        setIfExists(set,P_HAL_ON,t*l.halation>0);
        setIfExists(set,P_HAL_AMT,t*l.halation);
        setIfExists(set,P_DIFF_AMT,t*l.diffusion);
        if (intOf(set,P_TEX_SYNC,1)) mirrorTextures(set);
    }
    setIfExists(set,"factoryModified",0);
    if (grouped) gParam->paramEditEnd(set);
    return true;
}
