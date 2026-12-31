#pragma once
#include <fstream>
#include <iomanip>
#include <filesystem>
#include <chrono>

namespace filmlab_presets {
static constexpr const char *saveID="filmPresetSave", *loadID="filmPresetLoad";

#include "filmlab_preset_state.h"

inline void describe(OfxParamSetHandle set,int index) {
    OfxPropertySetHandle group=nullptr;
    if (gParam->paramDefine(set,kOfxParamTypeGroup,"filmPresetGroup",&group)!=kOfxStatOK || !group) return;
    gProp->propSetString(group,kOfxPropLabel,0,"Preset files");
    gProp->propSetInt(group,kOfxParamPropGroupOpen,0,0);
    auto control=[&](const char *id,const char *label,const char *type) {
        OfxPropertySetHandle p=nullptr;
        if (gParam->paramDefine(set,type,id,&p)!=kOfxStatOK || !p) return;
        gProp->propSetString(p,kOfxPropLabel,0,label);
        gProp->propSetString(p,kOfxParamPropParent,0,"filmPresetGroup");
        gProp->propSetInt(p,kOfxParamPropEvaluateOnChange,0,0);
        if (!strcmp(type,kOfxParamTypeString)) {
            gProp->propSetString(p,kOfxParamPropDefault,0,"");
            gProp->propSetInt(p,kOfxParamPropAnimates,0,0);
            gProp->propSetString(p,kOfxParamPropStringMode,0,kOfxParamStringIsFilePath);
            gProp->propSetInt(p,kOfxParamPropStringFilePathExists,0,0);
            gProp->propSetString(p,kOfxParamPropHint,0,
                "Choose a file name. Save replaces its .flpreset with this effect's current values. "
                "Where available, LUT export uses the same name with .cube.");
        }
    };
    control("filmPresetFile","File",kOfxParamTypeString);
    control(saveID,"Save preset",kOfxParamTypePushButton);
    control(loadID,"Load preset",kOfxParamTypePushButton);
    std::vector<const char *> children={"filmPresetFile",saveID,loadID};
    if (index!=3 && index!=7) {
        filmlab_cube::define(set);
        children.push_back(filmlab_cube::button);
    }
    addPage(set,"filmPresetPage","Preset files",children);
}

inline FilmStage stageFor(int index) {
    return index==5 ? FilmStage::Negative : index==6 ? FilmStage::Print : FilmStage::Combined;
}

// OFX v1 has no enumeration API. Use the same descriptors as the inspector.
inline std::vector<const char *> names(int index) {
    std::vector<const char *> ids;
    if (index==3) {
        ids={"lensPreset","lensEncoding"};
        for (auto &c : filmlab_lens::kControls) ids.push_back(c.name);
    } else if (index==7) {
        ids={"diffusionPreset","diffusionEncoding"};
        for (auto &c : filmlab_diffusion::kControls) ids.push_back(c.name);
    } else if (index==4) {
        ids={"lookPreset","lookEncoding","lookAmount","lookPlot"};
        for (auto &preview : filmlab_lookdev_ofx::previews) ids.push_back(preview.id);
        for (auto &m : filmlab_lookdev_ofx::modules) {
            ids.push_back(m.enabled);
            for (auto &c : m.controls) ids.push_back(c.name);
        }
    } else {
        ids={::P_MASTER_CURVES};
        if(index==0) ids.push_back("lightResponseV2");
        if(index==1 || index==2) {
            ids.push_back("feEnabled");
            for(auto c:elements::controls) ids.push_back(c.id);
        }
        if (index==1 || index==2)
            ids.insert(ids.end(),{"factoryLook","factoryMode","factoryIntensity",
                                  "factoryStockLock","factoryPrintLock","factoryTrimLock","factoryTextureLock","factoryModified"});
        // Split transfer parameters for Negative (5) and Print (6)
        // splitProcess is already in powergrade presets, so don't add it again
        if (index==5 || index==6) {
            ids.push_back("splitTransferMode");
        }
        for (auto &page : stagePages(stageFor(index)))
            for (auto id : page.controls) if (strcmp(id,::P_RESET_TRIMS) && strcmp(id,::P_REFERENCE)) ids.push_back(id);
    }
    return ids;
}

struct Value {
    const char *id;
    OfxParamHandle handle;
    char type;
    double number=0, lo=0, hi=1;
    std::string text;
    bool apply() const {
        if (type=='s') return gParam->paramSetValue(handle,text.c_str())==kOfxStatOK;
        if (type=='d') return gParam->paramSetValue(handle,number)==kOfxStatOK;
        return gParam->paramSetValue(handle,int(number))==kOfxStatOK;
    }
};

inline bool transferDefault(const char *id, double &number) {
    if (id==::P_SPLIT_PROCESS) { number=0; return true; }
    if (std::find(std::begin(transferIds),std::end(transferIds),id)!=std::end(transferIds)) {
        number=id==::P_TRANSFER_CHROMA ? 1 : 0;
        return true;
    }
    // Legacy printDensityTrim (single) -> map to all three array components
    if (!strcmp(id,::P_PDTRIM)) {
        // This is handled in the loader by setting all three components
        return false; // Handled specially in loader
    }
    // Advanced transfer controls (T1/T12/T13)
    if (!strcmp(id,::P_RECORD_SEPARATION) ||
        !strcmp(id,::P_DYE_PURITY) ||
        !strcmp(id,::P_DENSITY_SATURATION) ||
        !strcmp(id,::P_SHADOW_SEPARATION) ||
        !strcmp(id,::P_HIGHLIGHT_COMPRESSION) ||
        !strcmp(id,::P_NEUTRAL_LOCK) ||
        !strcmp(id,::P_PRINT_DENSITY_TRIM_R) ||
        !strcmp(id,::P_PRINT_DENSITY_TRIM_G) ||
        !strcmp(id,::P_PRINT_DENSITY_TRIM_B) ||
        !strcmp(id,::P_GAMUT_CONTAIN)) { number=0.0; return true; }
    if (!strcmp(id,::P_RECORD_CONTRAST_R) ||
        !strcmp(id,::P_RECORD_CONTRAST_G) ||
        !strcmp(id,::P_RECORD_CONTRAST_B)) { number=1.0; return true; }
    return false;
}

inline bool snapshot(OfxParamSetHandle set,int index,std::vector<Value> &values) {
    for (const auto id : names(index)) {
        OfxParamHandle h=nullptr;
        if (gParam->paramGetHandle(set,id,&h,nullptr)!=kOfxStatOK || !h) continue;
        OfxPropertySetHandle p=nullptr;
        char *type=nullptr;
        if (gParam->paramGetPropertySet(h,&p)!=kOfxStatOK || !p ||
            gProp->propGetString(p,kOfxParamPropType,0,&type)!=kOfxStatOK || !type) return false;
        Value v{id,h,'i'};
        if (!strcmp(type,kOfxParamTypeString)) {
            v.type='s';
            char *s=nullptr;
            if (gParam->paramGetValue(h,&s)!=kOfxStatOK) return false;
            if (s) v.text=s;
        } else if (!strcmp(type,kOfxParamTypeDouble)) {
            v.type='d';
            if (gParam->paramGetValue(h,&v.number)!=kOfxStatOK ||
                gProp->propGetDouble(p,kOfxParamPropMin,0,&v.lo)!=kOfxStatOK ||
                gProp->propGetDouble(p,kOfxParamPropMax,0,&v.hi)!=kOfxStatOK) return false;
        } else {
            int n=0,lo=0,hi=1;
            if (!strcmp(type,kOfxParamTypeChoice)) {
                if (gProp->propGetDimension(p,kOfxParamPropChoiceOption,&hi)!=kOfxStatOK) return false;
                --hi;
            } else if (!strcmp(type,kOfxParamTypeInteger)) {
                if (gProp->propGetInt(p,kOfxParamPropMin,0,&lo)!=kOfxStatOK ||
                    gProp->propGetInt(p,kOfxParamPropMax,0,&hi)!=kOfxStatOK) return false;
            } else if (strcmp(type,kOfxParamTypeBoolean)) continue;
            if (gParam->paramGetValue(h,&n)!=kOfxStatOK) return false;
            v.number=n; v.lo=lo; v.hi=hi;
        }
        values.push_back(v);
    }
    return !values.empty();
}

// Older Look Development files have no Tetra block. Restore its full
// identity when loading one over a previously adjusted node.
inline bool tetraDefault(const char *id, double &number) {
    if (!strcmp(id,"lookEnableTetra")) { number=1; return true; }
    if (strncmp(id,"lookTetra",9)) return false;
    filmlab::LookDevParams defaults;
    for (const auto &c : filmlab_lookdev_ofx::modules[10].controls) {
        if (!strcmp(id,c.name)) { number=c.value(defaults); return true; }
    }
    return false;
}

inline bool elementDefault(const char *id,double &initial) {
    if(!strcmp(id,"lightResponseV2") || !strcmp(id,"feEnabled")) { initial=0; return true; }
    if(strncmp(id,"fe",2)) return false;
    for(auto c:elements::controls) if(!strcmp(id,c.id)) {initial=c.def;return true;}
    return false;
}

inline bool transfer(const std::string &file,int index,bool save,OfxParamSetHandle set) {
    namespace fs=std::filesystem;
    std::vector<Value> original;
    if (file.empty() || !snapshot(set,index,original)) return false;
    fprintf(stderr, "DEBUG transfer: save=%d, index=%d, file=%s, original.size=%zu\n", save, index, file.c_str(), original.size());
    const auto target=fs::u8path(file);
    if (save) {
        auto tmp=target;
        tmp+=".tmp-"+std::to_string(std::chrono::steady_clock::now().time_since_epoch().count());
        std::ofstream out(tmp,std::ios::binary);
        if (!out) return false;
        out.imbue(std::locale::classic());
        // Keep legacy saves readable by previous builds. Natural v1 adds one
        // required switch, so older readers must reject enabled looks.
        const bool natural=std::any_of(original.begin(),original.end(),[](const Value &v) {
            return !strcmp(v.id,::P_NATURAL) && v.number!=0;
        });
        const bool preserve=std::any_of(original.begin(),original.end(),[](const Value &v) {
            return !strcmp(v.id,::P_PRESERVE_NEGATIVES) && v.number!=0;
        });
        const bool tetra=index==4 && std::any_of(original.begin(),original.end(),[](const Value &v) {
            double initial;
            return tetraDefault(v.id,initial) && v.number!=initial;
        });
        const bool adjustedTransfer=std::any_of(original.begin(),original.end(),[](const Value &v) {
            double initial;
            return transferDefault(v.id,initial) && v.number!=initial;
        });
        const bool extended=std::any_of(original.begin(),original.end(),[](const Value &v) {
            double initial;
            return elementDefault(v.id,initial) && v.number!=initial;
        });
        const bool isV1 = !extended && !tetra && !preserve && !natural;
        out<<(extended ? "CHROMAPreset5 " : tetra ? "CHROMAPreset4 " : preserve ? "CHROMAPreset3 " : natural ? "CHROMAPreset2 " : "CHROMAPreset1 ")<<index<<'\n'<<std::setprecision(17);
        for (const auto &v : original) {
            double initial;
            if (!extended && elementDefault(v.id,initial)) continue;
            if (index==4 && !tetra && tetraDefault(v.id,initial)) continue;
            if (index==1 && !strcmp(v.id,::P_PDTRIM) && v.number==0) continue;
            if (!extended && !preserve && !strcmp(v.id,::P_PRESERVE_NEGATIVES)) continue;
            if (!extended && !preserve && !natural && !strcmp(v.id,::P_NATURAL)) continue;
            // Don't save photochemical controls (T14) in v1 presets
            if (isV1 && (
                !strcmp(v.id,::P_NEG_RESPONSE_R) || !strcmp(v.id,::P_NEG_RESPONSE_G) || !strcmp(v.id,::P_NEG_RESPONSE_B) ||
                !strcmp(v.id,::P_PRT_RESPONSE_R) || !strcmp(v.id,::P_PRT_RESPONSE_G) || !strcmp(v.id,::P_PRT_RESPONSE_B) ||
                !strcmp(v.id,::P_COLOUR_COMPRESSION) || !strcmp(v.id,::P_EXP_DEP_SAT) ||
                !strcmp(v.id,::P_HL_CROSSOVER_R) || !strcmp(v.id,::P_HL_CROSSOVER_G) || !strcmp(v.id,::P_HL_CROSSOVER_B) ||
                !strcmp(v.id,::P_SH_CROSSOVER_R) || !strcmp(v.id,::P_SH_CROSSOVER_G) || !strcmp(v.id,::P_SH_CROSSOVER_B) ||
                !strcmp(v.id,::P_HL_RESPONSE) || !strcmp(v.id,::P_SH_RESPONSE) ||
                !strcmp(v.id,::P_TONAL_PIVOT) || !strcmp(v.id,::P_TONAL_CONTRAST)
            )) continue;
            out<<v.id<<' '<<v.type<<' ';
            if (v.type=='s') out<<std::quoted(v.text);
            else out<<v.number;
            out<<'\n';
        }
        out.close();
        std::error_code error;
        if (out) fs::rename(tmp,target,error);
        if (out && !error) return true;
        fs::remove(tmp,error);
        return false;
    }
    if (!fs::is_regular_file(target) || fs::file_size(target)>1024*1024) return false;
    std::ifstream in(target,std::ios::binary);
    in.imbue(std::locale::classic());
    std::string token;
    int effect=-1;
    if (!(in>>token>>effect) || effect!=index) return false;
    const bool v1=token=="CHROMAPreset1";
    const bool v5=token=="CHROMAPreset5";
    const bool v3=v5 || token=="CHROMAPreset3";
    const bool v4=token=="CHROMAPreset4" && index==4;
    if (v3 && (index<0 || index>2)) return false;
    if (!v1 && !v3 && !v4 && (token!="CHROMAPreset2" || (index>2 && index!=5 && index!=6))) return false;
    // Visual group order may change. Validate by stable ID before applying.
    auto loaded=original;
    std::vector<bool> seen(loaded.size());
    size_t transferCount=0;
    fprintf(stderr, "DEBUG load start: v1=%d v3=%d v4=%d v5=%d index=%d loaded.size=%zu\n", v1, v3, v4, v5, index, loaded.size());
    while (in>>token) {
        fprintf(stderr, "DEBUG load read param: %s\n", token.c_str());
        auto pos=std::find_if(loaded.begin(),loaded.end(),[&](const Value &v){return token==v.id;});
        if (pos==loaded.end()) {
            fprintf(stderr, "DEBUG load: param NOT FOUND in loaded: %s\n", token.c_str());
            return false;
        }
        if (seen[pos-loaded.begin()]) {
            fprintf(stderr, "DEBUG load: param DUPLICATE: %s\n", token.c_str());
            return false;
        }
        seen[pos-loaded.begin()]=true;
        auto &v=*pos;
        double initial;
        if (transferDefault(v.id,initial)) ++transferCount;
        // Photochemical controls (T14) allowed in v2+ presets (not v1)
        const bool photochemical = (!strcmp(v.id,::P_NEG_RESPONSE_R) || !strcmp(v.id,::P_NEG_RESPONSE_G) || !strcmp(v.id,::P_NEG_RESPONSE_B) ||
            !strcmp(v.id,::P_PRT_RESPONSE_R) || !strcmp(v.id,::P_PRT_RESPONSE_G) || !strcmp(v.id,::P_PRT_RESPONSE_B) ||
            !strcmp(v.id,::P_COLOUR_COMPRESSION) || !strcmp(v.id,::P_EXP_DEP_SAT) ||
            !strcmp(v.id,::P_HL_CROSSOVER_R) || !strcmp(v.id,::P_HL_CROSSOVER_G) || !strcmp(v.id,::P_HL_CROSSOVER_B) ||
            !strcmp(v.id,::P_SH_CROSSOVER_R) || !strcmp(v.id,::P_SH_CROSSOVER_G) || !strcmp(v.id,::P_SH_CROSSOVER_B) ||
            !strcmp(v.id,::P_HL_RESPONSE) || !strcmp(v.id,::P_SH_RESPONSE) ||
            !strcmp(v.id,::P_TONAL_PIVOT) || !strcmp(v.id,::P_TONAL_CONTRAST));
        
        if (v1 && photochemical) {
            fprintf(stderr, "DEBUG load: photochemical param in v1: %s\n", token.c_str());
            return false;
        }
        if (!v5 && elementDefault(v.id,initial)) {
            fprintf(stderr, "DEBUG load: elementDefault param in non-v5: %s\n", token.c_str());
            return false;
        }
        if (index==4 && !v4 && tetraDefault(v.id,initial)) {
            fprintf(stderr, "DEBUG load: tetraDefault param in non-v4: %s\n", token.c_str());
            return false;
        }
        if ((v1 && token==::P_NATURAL) || (!v3 && token==::P_PRESERVE_NEGATIVES)) {
            fprintf(stderr, "DEBUG load: forbidden param: %s (v1=%d v3=%d)\n", token.c_str(), v1, v3);
            return false;
        }
        char type;
        if (!(in>>type) || type!=v.type) {
            fprintf(stderr, "DEBUG load: type mismatch for %s: expected %c\n", token.c_str(), v.type);
            return false;
        }
        if (type=='s') {
            if (!(in>>std::quoted(v.text)) || v.text.find('\0')!=std::string::npos) return false;
        } else if (!(in>>v.number) || !std::isfinite(v.number) || v.number<v.lo || v.number>v.hi ||
                   (type=='i' && v.number!=std::trunc(v.number))) {
            fprintf(stderr, "DEBUG load: value invalid for %s: %f\n", token.c_str(), v.number);
            return false;
        }
    }
    // Older files have no transfer block. A partial block indicates a damaged save.
    // Basic transfer controls (5) + advanced transfer controls (13) for Studio/Lab (index 1, 2)
    size_t expectedTransfer = std::size(transferIds);
    if (index==1 || index==2) expectedTransfer += 13;  // advanced: recordSeparation, recordContrast[3], dyePurity, densitySaturation, shadowSeparation, highlightCompression, neutralLock, printDensityTrim[3], gamutContain
    if (index==5) expectedTransfer = 4;  // Negative: no transferChroma
    if (index==6) expectedTransfer = 3;  // Print: only transferDensity, transferChroma, (splitProcess)
    fprintf(stderr, "DEBUG load: eof=%d, transferCount=%zu, expectedTransfer=%zu\n", in.eof(), transferCount, expectedTransfer);
    // Backward compatibility: allow transfer count mismatch (newer code reading older presets)
    if (!in.eof() && transferCount && transferCount < expectedTransfer) {
        fprintf(stderr, "DEBUG load: transfer count mismatch (older preset), using defaults for missing params\n");
    } else if (!in.eof() || (transferCount && transferCount > expectedTransfer + 5)) {
        fprintf(stderr, "DEBUG load: EOF or transfer count mismatch\n");
        return false;
    }
    for (size_t i=0;i<loaded.size();++i) {
        if (seen[i]) continue;
        auto &v=loaded[i];
        fprintf(stderr, "DEBUG load unseen: %s = %f\n", v.id, v.number);
        if (transferDefault(v.id,v.number)) {
            fprintf(stderr, "  -> transferDefault\n");
            continue;
        }
        if (!strcmp(v.id,::P_FREEZE_GRAIN)) { v.number=0; fprintf(stderr, "  -> FREEZE_GRAIN\n"); continue; }
        if (!v5 && elementDefault(v.id,v.number)) {
            fprintf(stderr, "  -> elementDefault\n");
            continue;
        }
        if (index==4 && v1 && tetraDefault(v.id,v.number)) {
            fprintf(stderr, "  -> tetraDefault\n");
            continue;
        }
        // v2+ presets can have naturalV1; v1 presets zero it
        if (v1 && !strcmp(v.id,::P_NATURAL)) { v.number=0; fprintf(stderr, "  -> v1 NATURAL zero\n"); }
        else if (!v3 && !strcmp(v.id,::P_PRESERVE_NEGATIVES)) { v.number=0; fprintf(stderr, "  -> PRESERVE_NEGATIVES zero\n"); }
        else if (!strcmp(v.id,"factoryPrintLock") || !strcmp(v.id,"factoryTrimLock")) { v.number=0; fprintf(stderr, "  -> factory lock zero\n"); }
        else if (index==1 && !strcmp(v.id,::P_PDTRIM)) { v.number=0; fprintf(stderr, "  -> PDTRIM zero\n"); }
        else if (index==0 && !strcmp(v.id,::P_MIDEXP)) { v.number=.18; fprintf(stderr, "  -> MIDEXP\n"); }
        else if (index==0 && !strcmp(v.id,::P_CHREXP)) { v.number=.08; fprintf(stderr, "  -> CHREXP\n"); }
        else if (index==0 && !strcmp(v.id,::P_NAT_SHOULDER)) { v.number=0; fprintf(stderr, "  -> NAT_SHOULDER zero\n"); }
        else if (!v1 && !strcmp(v.id,::P_NATURAL)) { fprintf(stderr, "  -> v2+ NATURAL keep\n"); }
        // Photochemical controls (T14) - allowed in v2+ presets (not v1)
        else if (!v1 && (
            !strcmp(v.id,::P_NEG_RESPONSE_R) || !strcmp(v.id,::P_NEG_RESPONSE_G) || !strcmp(v.id,::P_NEG_RESPONSE_B) ||
            !strcmp(v.id,::P_PRT_RESPONSE_R) || !strcmp(v.id,::P_PRT_RESPONSE_G) || !strcmp(v.id,::P_PRT_RESPONSE_B) ||
            !strcmp(v.id,::P_COLOUR_COMPRESSION) || !strcmp(v.id,::P_EXP_DEP_SAT) ||
            !strcmp(v.id,::P_HL_CROSSOVER_R) || !strcmp(v.id,::P_HL_CROSSOVER_G) || !strcmp(v.id,::P_HL_CROSSOVER_B) ||
            !strcmp(v.id,::P_SH_CROSSOVER_R) || !strcmp(v.id,::P_SH_CROSSOVER_G) || !strcmp(v.id,::P_SH_CROSSOVER_B) ||
            !strcmp(v.id,::P_HL_RESPONSE) || !strcmp(v.id,::P_SH_RESPONSE) ||
            !strcmp(v.id,::P_TONAL_PIVOT) || !strcmp(v.id,::P_TONAL_CONTRAST)
        )) { fprintf(stderr, "  -> photochemical (v2+)\n"); }
        // v1 presets: photochemical controls not saved, silently use defaults
        else if (v1 && (
            !strcmp(v.id,::P_NEG_RESPONSE_R) || !strcmp(v.id,::P_NEG_RESPONSE_G) || !strcmp(v.id,::P_NEG_RESPONSE_B) ||
            !strcmp(v.id,::P_PRT_RESPONSE_R) || !strcmp(v.id,::P_PRT_RESPONSE_G) || !strcmp(v.id,::P_PRT_RESPONSE_B) ||
            !strcmp(v.id,::P_COLOUR_COMPRESSION) || !strcmp(v.id,::P_EXP_DEP_SAT) ||
            !strcmp(v.id,::P_HL_CROSSOVER_R) || !strcmp(v.id,::P_HL_CROSSOVER_G) || !strcmp(v.id,::P_HL_CROSSOVER_B) ||
            !strcmp(v.id,::P_SH_CROSSOVER_R) || !strcmp(v.id,::P_SH_CROSSOVER_G) || !strcmp(v.id,::P_SH_CROSSOVER_B) ||
            !strcmp(v.id,::P_HL_RESPONSE) || !strcmp(v.id,::P_SH_RESPONSE) ||
            !strcmp(v.id,::P_TONAL_PIVOT) || !strcmp(v.id,::P_TONAL_CONTRAST)
        )) { fprintf(stderr, "  -> photochemical (v1 default)\n"); }
        // Advanced transfer parameters (T1/T12/T13) - backward compatible
        else if (!strcmp(v.id,::P_RECORD_SEPARATION) ||
                 !strcmp(v.id,::P_RECORD_CONTRAST_R) || !strcmp(v.id,::P_RECORD_CONTRAST_G) || !strcmp(v.id,::P_RECORD_CONTRAST_B) ||
                 !strcmp(v.id,::P_DYE_PURITY) || !strcmp(v.id,::P_DENSITY_SATURATION) ||
                 !strcmp(v.id,::P_SHADOW_SEPARATION) || !strcmp(v.id,::P_COLOUR_COMPRESSION) ||
                 !strcmp(v.id,::P_NEUTRAL_LOCK) || !strcmp(v.id,::P_GAMUT_CONTAIN) ||
                 !strcmp(v.id,::P_PRINT_DENSITY_TRIM_R) || !strcmp(v.id,::P_PRINT_DENSITY_TRIM_G) || !strcmp(v.id,::P_PRINT_DENSITY_TRIM_B)) {
            fprintf(stderr, "  -> advanced transfer (v2+)\n");
        }
        // Legacy printDensityTrim (single) -> map to array
        else if (!strcmp(v.id,::P_PDTRIM)) {
            fprintf(stderr, "  -> legacy PDTRIM -> array\n");
            // Apply to all three printDensityTrim components
            const double val = v.number;
            for (const char *id : {::P_PRINT_DENSITY_TRIM_R, ::P_PRINT_DENSITY_TRIM_G, ::P_PRINT_DENSITY_TRIM_B}) {
                OfxParamHandle h=nullptr;
                if (gParam->paramGetHandle(set,id,&h,nullptr)==kOfxStatOK && h) {
                    gParam->paramSetValue(h,val);
                }
            }
        }
        // Split processing mode parameter
        else if (!strcmp(v.id,::P_SPLIT_PROCESS)) {
            fprintf(stderr, "  -> splitProcess\n");
        }
        // New advanced transfer parameters not in old presets -> silently use defaults
        else if (!strcmp(v.id,::P_RECORD_SEPARATION) ||
                 !strcmp(v.id,::P_RECORD_CONTRAST_R) || !strcmp(v.id,::P_RECORD_CONTRAST_G) || !strcmp(v.id,::P_RECORD_CONTRAST_B) ||
                 !strcmp(v.id,::P_DYE_PURITY) || !strcmp(v.id,::P_DENSITY_SATURATION) ||
                 !strcmp(v.id,::P_SHADOW_SEPARATION) || !strcmp(v.id,::P_COLOUR_COMPRESSION) ||
                 !strcmp(v.id,::P_NEUTRAL_LOCK) || !strcmp(v.id,::P_GAMUT_CONTAIN) ||
                 !strcmp(v.id,::P_PRINT_DENSITY_TRIM_R) || !strcmp(v.id,::P_PRINT_DENSITY_TRIM_G) || !strcmp(v.id,::P_PRINT_DENSITY_TRIM_B)) {
            fprintf(stderr, "  -> advanced transfer (default)\n");
        }
        else {
            fprintf(stderr, "  -> FAIL: no handler for %s\n", v.id);
            return false;
        }
    }
    const bool grouped=gParam->paramEditBegin && gParam->paramEditEnd &&
        gParam->paramEditBegin(set,"Load CHROMA preset")==kOfxStatOK;
    bool ok=true;
    for (size_t i=0;i<loaded.size();++i) {
        if (loaded[i].apply()) continue;
        ok=false;
        while (i>0) original[--i].apply();
        break;
    }
    if (grouped) gParam->paramEditEnd(set);
    return ok;
}

template<int Index, auto Entry>
static OfxStatus entry(const char *action,const void *handle,OfxPropertySetHandle in,OfxPropertySetHandle out) {
    try {
        if (action && in && !strcmp(action,kOfxActionInstanceChanged)) {
            char *id=nullptr,*reason=nullptr;
            if (gProp && gProp->propGetString(in,kOfxPropName,0,&id)==kOfxStatOK && id &&
                (!strcmp(id,saveID) || !strcmp(id,loadID))) {
                const bool save=!strcmp(id,saveID);
                if (gProp->propGetString(in,kOfxPropChangeReason,0,&reason)!=kOfxStatOK ||
                    !reason || strcmp(reason,kOfxChangeUserEdited)) return kOfxStatReplyDefault;
                OfxParamSetHandle set=nullptr;
                if (gEffect->getParamSet((OfxImageEffectHandle)handle,&set)!=kOfxStatOK || !set) return kOfxStatFailed;
                if (!save) setPresetLoading(true);
                bool result = transfer(path(set),Index,save,set);
                if (!save) setPresetLoading(false);
                if (!result) return kOfxStatFailed;
                if (!save && (Index<3 || Index==5 || Index==6)) refreshControls(set,stageFor(Index));
                return kOfxStatOK;
            }
        }
        auto status=Entry(action,handle,in,out);
        if (status==kOfxStatOK && action && !strcmp(action,kOfxImageEffectActionDescribeInContext)) {
            OfxParamSetHandle set=nullptr;
            if (gEffect->getParamSet((OfxImageEffectHandle)handle,&set)==kOfxStatOK && set) describe(set,Index);
        }
        return status;
    } catch (...) { return kOfxStatFailed; }
}
}
