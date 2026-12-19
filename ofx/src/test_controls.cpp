// Headless OFX checks for parameter sampling and UI actions.
#include "filmlab_ofx.cpp"
#include <cassert>
#include <cstdarg>

static double points[3] = {24, 26, 28};
static const char *changed = nullptr;
static int gang = 1;

static OfxStatus timed(OfxParamHandle handle, OfxTime time, ...) {
    va_list args;
    va_start(args, time);
    if (handle == (OfxParamHandle)&gang) *va_arg(args, int *) = int(time);
    else *va_arg(args, double *) = time;
    va_end(args);
    return kOfxStatOK;
}
static OfxStatus current(OfxParamHandle handle, ...) {
    va_list args;
    va_start(args, handle);
    if (handle == (OfxParamHandle)&gang) *va_arg(args, int *) = gang;
    else *va_arg(args, double *) = *reinterpret_cast<double *>(handle);
    va_end(args);
    return kOfxStatOK;
}
static OfxStatus assign(OfxParamHandle handle, ...) {
    va_list args;
    va_start(args, handle);
    *reinterpret_cast<double *>(handle) = va_arg(args, double);
    va_end(args);
    return kOfxStatOK;
}
int main() {
    // Output transforms run after projection, before alpha premultiplication.
    const float samples[][3] = {{0,0,0}, {.001f,.002f,.003f}, {.18f,.18f,.18f},
                                {.12f,.73f,.28f}, {2.f,.3f,.01f}};
    for (const auto &rgb : samples) {
        float encoded[3], decoded[3];
        filmlab::encodeTimeline(rgb, encoded, 3);
        for (int c=0; c<3; ++c)
            assert(fabsf(powf(encoded[c], 2.4f)-rgb[c]) < 1.e-5f);
        for (int mode : {4, 5}) {
            filmlab::encodeTimeline(rgb, encoded, mode);
            filmlab::decodeTransfer(encoded, decoded, 3, mode == 4 ? 5 : 4);
            for (int c=0; c<3; ++c)
                assert(fabsf(decoded[c]-rgb[c]) < 1.e-5f);
        }
    }
    OfxParameterSuiteV1 params{};
    OfxImageEffectSuiteV1 effect{};
    OfxPropertySuiteV1 props{};
    gParam = &params;
    gEffect = &effect;
    gProp = &props;
    params.paramGetHandle = [](OfxParamSetHandle, const char *name, OfxParamHandle *h, OfxPropertySetHandle *) {
        *h = nullptr;
        int i = 0;
        for (auto id : {P_PP_R, P_PP_G, P_PP_B}) {
            if (!strcmp(name,id)) *h = (OfxParamHandle)&points[i];
            ++i;
        }
        if (!strcmp(name,P_GANG)) *h = (OfxParamHandle)&gang;
        return *h ? kOfxStatOK : kOfxStatFailed;
    };
    params.paramGetPropertySet = [](OfxParamHandle, OfxPropertySetHandle *) { return kOfxStatFailed; };
    params.paramGetValueAtTime = timed;
    params.paramGetValue = current;
    params.paramSetValue = assign;
    props.propGetString = [](OfxPropertySetHandle, const char *, int, char **out) {
        *out = const_cast<char *>(changed);
        return kOfxStatOK;
    };
    effect.getParamSet = [](OfxImageEffectHandle, OfxParamSetHandle *out) {
        *out = (OfxParamSetHandle)&points;
        return kOfxStatOK;
    };
    auto set = (OfxParamSetHandle)&points;
    activeRender = {set,FilmStage::Combined,12.5};
    assert(valueOf(set,P_PP_R,0) == 12.5f && intOf(set,P_GANG,0) == 12);
    activeRender = {};
    int i = 0;
    for (auto id : {P_PP_R, P_PP_G, P_PP_B}) {
        changed = id;
        points[i] = 30+i;
        commonEntry(kOfxActionInstanceChanged,nullptr,nullptr,nullptr);
        for (double v : points) assert(v == 30+i);
        ++i;
    }
    gang = 0;
    points[2] = 20;
    commonEntry(kOfxActionInstanceChanged,nullptr,nullptr,nullptr);
    assert(points[0] == 32 && points[1] == 32);
    assert(!strcmp(stageParent(FilmStage::Combined,P_LINEAR), "filmCamera"));
    assert(!strcmp(stageParent(FilmStage::Combined,P_OUTPUT), "filmPrint"));
    assert(!strcmp(stageParent(FilmStage::Combined,P_GR_AMT), "filmGrain"));
    static int enabled = -1;
    params.paramGetHandle = [](OfxParamSetHandle, const char *name, OfxParamHandle *h, OfxPropertySetHandle *) {
        *h = nullptr;
        if (!strcmp(name,P_GR_ON)) *h = (OfxParamHandle)&gang;
        if (!strcmp(name,P_GR_AMT)) *h = (OfxParamHandle)&enabled;
        return *h ? kOfxStatOK : kOfxStatFailed;
    };
    params.paramGetPropertySet = [](OfxParamHandle h, OfxPropertySetHandle *out) {
        *out = (OfxPropertySetHandle)h;
        return kOfxStatOK;
    };
    props.propSetInt = [](OfxPropertySetHandle h, const char *key, int, int v) {
        assert(!strcmp(key,kOfxParamPropEnabled));
        *reinterpret_cast<int *>(h) = v;
        return kOfxStatOK;
    };
    commonEntry(kOfxActionCreateInstance,nullptr,nullptr,nullptr);
    assert(enabled == 0);
    gang = 1;
    changed = P_GR_ON;
    commonEntry(kOfxActionInstanceChanged,nullptr,nullptr,nullptr);
    assert(enabled == 1);
    double fine = 0, coarse = 0;
    for (int x = 0; x < 1024; ++x) {
        auto sample = [](int i,float size){ return filmlab::grainSample(i,3,0,size,0,0); };
        assert(sample(x,.8f) == filmlab::hash2(x,3,0)-.5f);
        fine += fabs(sample(x,.8f)-sample(x+1,.8f));
        coarse += fabs(sample(x,3.f)-sample(x+1,3.f));
    }
    assert(coarse < fine);
}
