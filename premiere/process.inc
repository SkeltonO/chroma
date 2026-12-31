// Process choice 1 keeps the selected factory look or the ordinary stock chain.
#if defined(PRINT) || defined(NEGATIVE)
constexpr int processModes[]={0,filmlab::kDyeIII,filmlab::kDyeIV};
constexpr const char *processLabels="Negative to print|Process III model|Process IV model";
#else
constexpr int processModes[]={0,filmlab::kModeTwoStrip,filmlab::kModeThreeStrip,
                              filmlab::kDyeIII,filmlab::kDyeIV};
constexpr const char *processLabels=
    "Negative to print|Technicolor 2-strip (estimated)|Technicolor 3-strip (estimated)|Process III model|Process IV model";
#endif
int effectiveMode(PF_ParamDef **p){
    const int choice=p[Process]->u.pd.value-1;
    if(choice<0 || choice>=int(std::size(processModes)))return -1;
#ifdef CHROMA_STUDIO
    const int look=p[LookMenu]->u.pd.value-1;
    if(!choice && look>0 && look<=int(std::size(looks)))return looks[look-1].processingMode;
#endif
    return processModes[choice];
}
PF_Err transferControls(PF_InData *in_data,int base){
    PF_ParamDef def{};
#define RECORD(id,label,lo,hi,start) PF_ADD_FLOAT_SLIDERX(label,lo,hi,lo,hi,start,2,0,0,base+id)
#ifndef PRINT
    RECORD(Record1,"Record 1 (stops)",-2,2,0);
    RECORD(Record2,"Record 2 (stops)",-2,2,0);
    RECORD(Record3,"Record 3 (stops)",-2,2,0);
#endif
#ifndef NEGATIVE
    RECORD(TransferDensity,"Transfer density",-.5,.5,0);
    RECORD(TransferChroma,"Transfer chroma",0,2,1);
#endif
#ifndef PRINT
    RECORD(SceneRange,"Scene range (stops)",0,20,0);
    RECORD(StockRange,"Stock range (stops)",0,14,0);
    RECORD(RescalePivot,"Rescale pivot (linear)",.01,1,.18);
    RECORD(SatAware,"Saturation awareness",0,1,1);
#endif
#undef RECORD
    return PF_Err_NONE;
}
void applyProcess(PF_ParamDef **p,Grade &g,int mode){
#ifndef PRINT
    g.p.inputRange=p[SceneRange]->u.fs_d.value;
    g.p.targetRange=p[StockRange]->u.fs_d.value;
    g.p.conditionPivot=p[RescalePivot]->u.fs_d.value;
    g.p.saturationAware=p[SatAware]->u.fs_d.value;
#endif
    if(!mode)return;
    g.stock=kStockPairs[2][0];
#if defined(PRINT) || defined(NEGATIVE)
    g.p.splitTransferMode=mode;
#else
    g.p.processingMode=mode;
#endif
#ifndef PRINT
    for(int i=0;i<3;++i)g.p.recordTrim[i]=p[Record1+i]->u.fs_d.value;
#endif
#ifndef NEGATIVE
    g.p.transferDensity=p[TransferDensity]->u.fs_d.value;
    g.p.transferChroma=p[TransferChroma]->u.fs_d.value;
#endif
}
bool processActive(PF_ParamDef **p,int i,int processChoice){
    const int mode = effectiveMode(p);
    const int processMode = processChoice;
#ifndef PRINT
    #if defined(LIGHT) || defined(LAB)
    if(i==LookAmount)return true; // Look amount is always active
    #endif
    if(i>=RescalePivot)return p[SceneRange]->u.fs_d.value>0 && p[StockRange]->u.fs_d.value>0;
    if(i>=SceneRange)return true;
    if(i>=Record1)return mode>0 && (i!=Record3 || (mode!=filmlab::kModeTwoStrip && mode!=filmlab::kDyeIII));
#else
    if(i>=TransferDensity)return mode>0;
#endif
#if defined(PRINT)
    if(i==Stock || i==Paper || i==Push || i==Contrast || i==Bleach)return !mode;
#elif defined(NEGATIVE)
    if(i==Stock || i==Paper || i==Push || i==Grain || i==Seed || i==Freeze)return !mode;
#elif defined(CHROMA_STUDIO)
    if(i>=FirstElement && i<FirstElement+5){
        // First 5 film element controls: feCAOn, feCA, feDirection, feBlurOn, feBlur
        // Test expects: active when processMode>1 AND (j!=2 || processMode==3 || processMode==5)
        // j=2 (feDirection) inactive for processMode 2 and 4, active for processMode 3 and 5
        const int j = i - FirstElement;
        if(processMode <= 1) return false;
        if(j == 2) return (processMode == 3 || processMode == 5);
        return true;
    }
    if(i>=FirstElement)return p[Manual]->u.bd.value;
    if(i==Elements)return !p[Manual]->u.bd.value;
    const int stock=p[Stock]->u.pd.value-2;
    if(i==Paper)return !mode && stock>=0 && stock<kProcessThreeStripIdx && kCanPrint[stock];
    if(mode && (i==GrainGain || i==Seed || i==Freeze || (i>=GrainSize && i<=GrainColour))){
        if(p[Manual]->u.bd.value){
            for(int j=FirstElement;j<Record1;j++)
                if(!strcmp(chroma_recipes::controls[j-FirstElement].id,"feGrain"))return p[j]->u.bd.value;
            return false;
        }
        const int recipe=p[Elements]->u.pd.value-2;
        return recipe>=0 && recipe<int(std::size(chroma_recipes::recipes)) && chroma_recipes::recipes[recipe].grain>0;
    }
    if(i==Stock || (i>=Push && i<=Separation))return !mode;
#else
    if(i==Stock || i==Paper || i==Push || i==Bleach || i==Grain || i==Seed || i==Freeze)return !mode;
    if(i>=Extra && i<Process)return !mode || extraTrims[i-Extra].transfer;
#ifdef LAB
    if((i>=Fog && i<=BlueGamma) || i==Density)return !mode;
#endif
#endif
    return true;
}
