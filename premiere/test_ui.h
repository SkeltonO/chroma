#pragma once
#include "AE_EffectSuites.h"
#include <cstdio>
static PF_ParamUtilsSuite3 ui{};
static PF_ParamDef *uiFields;
static bool acquireUI(const char* name,int32 version,const void** suite){
    if(strcmp(name,kPFParamUtilsSuite))return false;
    assert(version==kPFParamUtilsSuiteVersion3);
    ui.PF_UpdateParamUI=[](PF_ProgPtr,PF_ParamIndex i,const PF_ParamDef *copy)->PF_Err{
        uiFields[i].ui_flags=copy->ui_flags;
        return 0;
    };
    *suite=&ui;
    return true;
}
template<class Entry> void checkProcess(Entry entry,PF_InData &in,PF_OutData &out,
                                      PF_ParamDef **p,int process,int first,int stock){
    auto update=[&]{
        uiFields=p[0];
        assert(!entry(PF_Cmd_UPDATE_PARAMS_UI,&in,&out,p,nullptr,nullptr));
    };
    auto active=[&](int i){return !(p[i]->ui_flags&PF_PUI_DISABLED);};
    auto &menu=p[process]->u.pd;
    assert(menu.value==1 && menu.num_choices==5);
    for(int mode:{1,2,3,4,5,1}){
        menu.value=mode;
        update();
        assert(active(stock)==(mode==1));
        for(int j=0;j<5;j++){
            const int index = first + j;
            const bool expected = mode > 1 && (j != 2 || mode == 3 || mode == 5);
            const bool actual = active(index);
            if (actual != expected) {
                fprintf(stderr,
                    "UI FAIL: mode=%d j=%d index=%d "
                    "expected=%d actual=%d\n",
                    mode, j, index,
                    int(expected), int(actual));
                fprintf(stderr,
                    "  param[%d]: id=%ld type=%d ui_flags=0x%x name='%s'\n",
                    index, p[index]->uu.id, p[index]->param_type,
                    p[index]->ui_flags,
                    p[index]->PF_DEF_NAME[0] ? p[index]->PF_DEF_NAME : "(null)");
            }
            assert(actual == expected);
        }
    }
}
