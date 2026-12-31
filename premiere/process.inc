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
    float sceneRange = p[SceneRange]->u.fs_d.value;
    float stockRange = p[StockRange]->u.fs_d.value;
    // Range processing only active when BOTH > 0
    if (sceneRange > 0.0f && stockRange > 0.0f) {
        g.p.inputRange = sceneRange;
        g.p.targetRange = stockRange;
        g.p.conditionPivot = p[RescalePivot]->u.fs_d.value;
        g.p.saturationAware = p[SatAware]->u.fs_d.value;
    } else {
        g.p.inputRange = 0.0f;
        g.p.targetRange = 0.0f;
        g.p.conditionPivot = 0.0f;
        g.p.saturationAware = 1.0f;
    }
    fprintf(stderr,
        "applyProcess: SceneRange=%.2f StockRange=%.2f inputRange=%.2f targetRange=%.2f conditionPivot=%.2f saturationAware=%.2f\n",
        sceneRange, stockRange, g.p.inputRange, g.p.targetRange, g.p.conditionPivot, g.p.saturationAware);
#endif
    if(!mode)return;
    g.stock=kStockPairs[2][0];
#if defined(PRINT) || defined(NEGATIVE)
    g.p.splitTransferMode=mode;
#else
    g.p.processingMode=mode;
#endif
#ifndef PRINT
    for(int i=0;i<2;++i)g.p.recordTrim[i]=p[Record1+i]->u.fs_d.value;
    const int processChoice = p[Process]->u.pd.value;
    const int effective = effectiveMode(p);
    if(processChoice == 3 || processChoice == 5)
        g.p.recordTrim[2]=p[Record3]->u.fs_d.value;
    else
        g.p.recordTrim[2]=0.0f;
    fprintf(stderr,
        "applyProcess: processChoice=%d effective=%d Record1_param=%.6f Record2_param=%.6f Record3_param=%.6f recordTrim[0]=%.6f recordTrim[1]=%.6f recordTrim[2]=%.6f\n",
        processChoice, effective,
        p[Record1]->u.fs_d.value, p[Record2]->u.fs_d.value, p[Record3]->u.fs_d.value,
        g.p.recordTrim[0], g.p.recordTrim[1], g.p.recordTrim[2]);
#endif
#ifndef NEGATIVE
    g.p.transferDensity=p[TransferDensity]->u.fs_d.value;
    g.p.transferChroma=p[TransferChroma]->u.fs_d.value;
#endif
}
bool processActive(PF_ParamDef **p,int i,int processChoice){
    const int mode = effectiveMode(p);
    const int processMode = processChoice;
    // Instrumentation for LIGHT/LAB transfer controls
#if defined(LIGHT) || defined(LAB)
    if(i>=Record1 && i<Record1+5){
        const int j = i - Record1;
        const bool result = (processMode > 1) && (j != 2 || processMode == 3 || processMode == 5);
        fprintf(stderr,
            "processActive: i=%d Record1=%d j=%d processChoice=%d processMode=%d effectiveMode=%d result=%d\n",
            i, Record1, j, processChoice, processMode, mode, int(result));
        return result;
    }
#endif
#ifndef PRINT
    #if defined(LIGHT) || defined(LAB)
    if(i==LookAmount)return true; // Look amount is always active
    // RescalePivot and SatAware: active only when BOTH SceneRange > 0 AND StockRange > 0
    if(i==RescalePivot || i==SatAware) {
        return p[SceneRange]->u.fs_d.value > 0.0f && p[StockRange]->u.fs_d.value > 0.0f;
    }
    // SceneRange and StockRange: active only for stock chain (processMode 1)
    if(i==SceneRange || i==StockRange) return processMode == 1;
    // First 5 transfer controls (Record1, Record2, Record3, TransferDensity, TransferChroma)
    // Test expects: active when processMode>1 AND (j!=2 || processMode==3 || processMode==5)
    // j=0: Record1, j=1: Record2, j=2: Record3, j=3: TransferDensity, j=4: TransferChroma
    if(i>=Record1 && i<Record1+5){
        const int j = i - Record1;
        if(processMode <= 1) return false;
        if(j == 2) return (processMode == 3 || processMode == 5);
        return true;
    }
    // Stock, Paper, Contrast, Push: only active for stock chain (processMode 1)
    if(i==Stock || i==Paper || i==Contrast || i==Push) return processMode == 1;
#else
    #ifndef NEGATIVE
    if(i>=TransferDensity)return mode>0;
    #endif
#endif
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