with open("/Users/osamazassir/PROJECTS/Plugins/filmlab/premiere/stage.inc", "r") as f:
    content = f.read()

old = \"\"\"

PF_Err updateParamsUI(PF_InData *in, PF_OutData *out, PF_ParamDef **params) {
    auto *sp = in->pica_basicP;
    const void *suite = nullptr;
    if (!sp || sp->AcquireSuite(kPFParamUtilsSuite, kPFParamUtilsSuiteVersion3, &suite))
        return PF_Err_NONE;
    auto *ui = static_cast<const PF_ParamUtilsSuite3 *>(suite);
    const int processChoice = params[Process]->u.pd.value;
    for (int i = 1; i < Count; ++i) {
        bool active = processActive(params, i, processChoice);
        bool visible = true;
        auto copy = *params[i];
        if (active) copy.ui_flags &= 0xFFFFFFFEu;
        else copy.ui_flags |= 1u;
        if (!visible) copy.ui_flags |= 2u;
        else copy.ui_flags &= 0xFFFFFFFDu;
        if (copy.ui_flags != params[i]->ui_flags)
            ui->PF_UpdateParamUI(in->effect_ref, i, &copy);
    }
    sp->ReleaseSuite(kPFParamUtilsSuite, kPFParamUtilsSuiteVersion3);
    return PF_Err_NONE;
}
\"\"\"

new = \"\"\"

#if defined(LIGHT) || defined(LAB) || defined(NEGATIVE) || defined(PRINT)
PF_Err updateParamsUI(PF_InData *in, PF_OutData *out, PF_ParamDef **params) {
    auto *sp = in->pica_basicP;
    const void *suite = nullptr;
    if (!sp || sp->AcquireSuite(kPFParamUtilsSuite, kPFParamUtilsSuiteVersion3, &suite))
        return PF_Err_NONE;
    auto *ui = static_cast<const PF_ParamUtilsSuite3 *>(suite);
    const int processChoice = params[Process]->u.pd.value;
    for (int i = 1; i < Count; ++i) {
        bool active = processActive(params, i, processChoice);
        bool visible = true;
        auto copy = *params[i];
        if (active) copy.ui_flags &= 0xFFFFFFFEu;
        else copy.ui_flags |= 1u;
        if (!visible) copy.ui_flags |= 2u;
        else copy.ui_flags &= 0xFFFFFFFDu;
        if (copy.ui_flags != params[i]->ui_flags)
            ui->PF_UpdateParamUI(in->effect_ref, i, &copy);
    }
    sp->ReleaseSuite(kPFParamUtilsSuite, kPFParamUtilsSuiteVersion3);
    return PF_Err_NONE;
}
#endif
\"\"\"

content = content.replace(old, new)

with open("/Users/osamazassir/PROJECTS/Plugins/filmlab/premiere/stage.inc", "w") as f:
    f.write(content)
print("Done")
