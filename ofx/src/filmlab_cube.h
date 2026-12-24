#pragma once
#include <cstdio>
#include <iomanip>
#include <memory>

namespace filmlab_cube {
constexpr int edge = 33;
constexpr char button[] = "exportFilmCube";

inline void define(OfxParamSetHandle set) {
    OfxPropertySetHandle props = nullptr;
    if (gParam->paramDefine(set, kOfxParamTypePushButton, button, &props) != kOfxStatOK || !props) return;
    gProp->propSetString(props,kOfxParamPropParent,0,"filmPresetGroup");
    gProp->propSetString(props,kOfxPropLabel,0,"Export 33³ LUT");
    gProp->propSetString(props,kOfxParamPropHint,0,
        "Choose a new preset path. Saves a sibling .cube without grain, spatial effects or previews. Existing files are kept.");
    gProp->propSetInt(props,kOfxParamPropEvaluateOnChange,0,0);
}

inline bool requested(OfxPropertySetHandle in) {
    char *id=nullptr, *reason=nullptr;
    return in && gProp->propGetString(in,kOfxPropName,0,&id)==kOfxStatOK && id && !strcmp(id,button)
        && gProp->propGetString(in,kOfxPropChangeReason,0,&reason)==kOfxStatOK &&
        reason && !strcmp(reason,kOfxChangeUserEdited);
}

inline std::vector<float> grid() {
    std::vector<float> v;
    v.reserve(3*edge*edge*edge);
    for (int b=0;b<edge;++b) for (int g=0;g<edge;++g) for (int r=0;r<edge;++r)
        for (int x : {r,g,b}) v.push_back(float(x)/(edge-1));
    return v;
}

inline OfxStatus write(const std::string &base,const std::vector<float> &v, int density=0) {
    if (base.empty() || v.size()!=3*edge*edge*edge) return kOfxStatFailed;
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out << "TITLE \"CHROMA colour only\"\nLUT_3D_SIZE " << edge << "\n" << std::fixed << std::setprecision(9);
    if (density) out << "LUT_3D_INPUT_RANGE " << (density==2 ? "-4.0" : "0.0") << " 4.0\n";
    for (size_t i=0;i<v.size();++i) {
        if (!std::isfinite(v[i])) return kOfxStatFailed;
        out << v[i] << (i%3==2 ? '\n' : ' ');
    }
    const auto data=out.str();
    const auto path=base+".cube";
    FILE *file=std::fopen(path.c_str(),"wbx");
    if (!file) return kOfxStatFailed;
    const bool ok=std::fwrite(data.data(),1,data.size(),file)==data.size();
    if (std::fclose(file) || !ok) {
        std::remove(path.c_str());
        return kOfxStatFailed;
    }
    return kOfxStatOK;
}

inline void decode(float *rgb,int transfer,bool signedCamera) {
    if (transfer==9) filmlab::decodeWorking(rgb,7);
    else if (signedCamera && transfer>=filmlab::kFirstCameraSpace &&
             transfer<filmlab::kFirstCameraSpace+filmlab::kCameraSpaceCount)
        filmlab::decodeCameraSpace(rgb,rgb,transfer,true);
    else filmlab::decodeTransfer(rgb,rgb,3,transfer,signedCamera);
}

inline OfxStatus film(const std::string &base, const FilmStock &stock, const filmlab::Calibration &cal,
                      filmlab::Params p, FilmStage stage, int transfer, int output, bool linear) {
    if (base.empty()) return kOfxStatFailed;
    p.grain=p.prtGrain=p.diffusionAmount=p.prtHalationAmount=p.prtMtfAcutance=p.prtMtfSoftness=0;
    auto v=grid();
    const int density = stage==FilmStage::Print ? (p.spectral ? 2 : 1) : 0;
    if (density) for (float &channel : v) channel = density==2 ? 8*channel-4 : 4*channel;
    const bool blend=stage==FilmStage::Combined && p.amount<1 && p.processingMode!=1;
    std::vector<float> source(blend ? v.size() : 0);
    for (size_t i=0;i<v.size();i+=3) {
        float *q=v.data()+i;
        if (stage!=FilmStage::Print) {
            decode(q,transfer,p.spectral || p.naturalV1 || p.preserveNegatives);
            filmlab::foldMono(stock,q);
        }
        filmlab::renderPixel(stock,cal,p,q[0],q[1],q[2],0,0,q,blend ? source.data()+i : nullptr);
    }
    filmlab::finishFrame(v,edge,edge*edge,p,stock,blend ? &source : nullptr,!linear);
    if (stage!=FilmStage::Negative && output>=3 && output<=6) {
        for (size_t i=0;i<v.size();i+=3) {
            float *q=v.data()+i;
            if (output==6) filmlab::encodeWorking(q,7);
            else {
                float encoded[3];
                filmlab::encodeTimeline(q,encoded,output);
                std::copy_n(encoded,3,q);
            }
        }
    }
    return write(base,v,density);
}
}
