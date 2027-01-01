// Headless OFX checks for parameter sampling and UI actions.
#define CHROMA_MOCK_HOST
#include "filmlab_ofx.cpp"
#include <cassert>
#include <set>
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
static OfxStatus readChoice(OfxParamHandle h, ...) {
    va_list args;
    va_start(args, h);
    *va_arg(args, int *) = *reinterpret_cast<int *>(h);
    va_end(args);
    return kOfxStatOK;
}
static OfxStatus assignChoice(OfxParamHandle h, ...) {
    va_list args;
    va_start(args, h);
    *reinterpret_cast<int *>(h) = va_arg(args, int);
    va_end(args);
    return kOfxStatOK;
}
static void testWorkingSpaces() {
    using filmlab_lens::opticalWorkingMode;
    static_assert(opticalWorkingMode(0) == 0 && opticalWorkingMode(1) == 1);
    static_assert(opticalWorkingMode(-1) == 0 && opticalWorkingMode(5) == 0);
    for (int index = 2; index <= 4; ++index) {
        const int mode = opticalWorkingMode(index);
        assert(mode == index + 3);
        float rgb[] = {1.5f, .18f, -.05f};
        filmlab::encodeWorking(rgb, mode);
        assert(rgb[0] != 1.5f);
        filmlab::decodeWorking(rgb, mode);
        assert(std::abs(rgb[0]-1.5f) < 1e-4f);
        assert(std::abs(rgb[1]-.18f) < 1e-4f);
        assert(std::abs(rgb[2]+.05f) < 1e-4f);
    }
}

#include "test_presets.h"

struct GrainRouteValue { const char *id; bool integer; double d; int i; };
static GrainRouteValue grainRouteValues[] = {
    {"feCAOn", true, 0, 0}, {"feBlurOn", true, 0, 0}, {"feLensOn", true, 0, 0},
    {"feVignetteOn", true, 0, 0}, {"feBorderOn", true, 0, 0},
    {"feWeaveOn", true, 0, 0}, {"feFlickerOn", true, 0, 0},
    {"feReframeOn", true, 0, 0}, {"feDustOn", true, 0, 0},
    {"feHairOn", true, 0, 0},
    {"feGrain", true, 0, 0}, {P_GR_ON, true, 0, 0},
    {P_GR_AMT, false, .2, 0}, {P_GR_SIZE, false, .8, 0},
    {P_GR_DENS, false, 1, 0}, {P_GRAINCOL, false, .35, 0},
    {P_SEED, true, 0, 0}, {"feSeed", false, 1, 0},
};
static GrainRouteValue *findGrainRouteValue(const char *id) {
    for (auto &v : grainRouteValues) if (!strcmp(v.id, id)) return &v;
    return nullptr;
}
static OfxStatus readGrainRouteValue(OfxParamHandle h, ...) {
    auto *v = reinterpret_cast<GrainRouteValue *>(h);
    va_list a;
    va_start(a, h);
    if (v->integer) *va_arg(a, int *) = v->i;
    else *va_arg(a, double *) = v->d;
    va_end(a);
    return kOfxStatOK;
}
static void testGrainRouting() {
    OfxParameterSuiteV1 ps{};
    ps.paramGetHandle = [](OfxParamSetHandle, const char *id, OfxParamHandle *out,
                           OfxPropertySetHandle *) {
        GrainRouteValue *v = findGrainRouteValue(id);
        *out = (OfxParamHandle)v;
        return v ? kOfxStatOK : kOfxStatFailed;
    };
    ps.paramGetValue = readGrainRouteValue;
    auto *savedParam = gParam;
    gParam = &ps;
    activeRender = {};
    auto set = (OfxParamSetHandle)&grainRouteValues;
    for (int feEnabled : {0, 1})
        for (int feGrain : {0, 1})
            for (int negOn : {0, 1})
                for (int prtOn : {0, 1}) {
                    findGrainRouteValue("feGrain")->i = feGrain;
                    findGrainRouteValue(P_GR_ON)->i = negOn;
                    auto p = filmlab::defaultParams();
                    p.grain = negOn ? .2f : 0.f;
                    p.prtGrain = prtOn ? .2f : 0.f;
                    const float grain = p.grain, prtGrain = p.prtGrain;
                    if (feEnabled) {
                        const auto settings = elements::read(set);
                        assert(settings.grain.enabled == bool(feGrain && negOn));
                        routeElementGrain(p, settings);
                        assert(p.grain == (settings.grain.enabled ? 0.f : grain));
                        assert(p.prtGrain == prtGrain);
                    } else {
                        assert(p.grain == grain && p.prtGrain == prtGrain);
                    }
                }
    gParam = savedParam;
}

int main() {
    {
        using namespace filmlab;
        auto p=defaultParams();
        p.processingMode=combinedMode(8,2);
        assert(p.processingMode==kModeTechnicolorDRT && combinedMode(6,2)==kDyeIII);
        const auto &stock=kStocks[0];
        auto cal=calibrate(stock,p.contrast,p.push);
        float previous=-1;
        for(float level:{0.f,.18f,.45f,.7f,.9f,2.f}){
            float out[3];
            renderPixel(stock,cal,p,level,level,level,0,0,out);
            assert(std::isfinite(out[0]) && out[0]>=previous && out[0]<=1.00001f);
            assert(fabsf(out[0]-out[1])<1e-5f && fabsf(out[1]-out[2])<1e-5f);
            if(level==.18f)assert(fabsf(out[0]-level)<1e-5f);
            previous=out[0];
        }
    }
    {
        using namespace filmlab;
        auto p = defaultParams();
        p.processingMode = combinedMode(5, kProcessTwoStripIdx);
        assert(p.processingMode == kModeTwoStrip);
        const auto &stock = kStocks[kStockPairs[2][0]];
        auto cal = calibrate(stock, 1.f);
        p.extendedOutput = true;
        auto scene = [&](float level, float exposure, float amount) {
            p.exposure = exposure;
            p.amount = amount;
            std::vector<float> q(3), src(3);
            renderPixel(stock, cal, p, level, level, level, 0, 0, q.data(), src.data());
            finishFrame(q, 1, 1, p, stock, &src, false);
            return q[0];
        };
        // A stop is equivalent to doubling the input before separation.
        assert(fabsf(scene(.18f, 1.f, 1.f) - scene(.36f, 0.f, 1.f)) < 2e-6f);
        float full = scene(.36f, 0.f, 1.f);
        assert(scene(.36f, 0.f, 0.f) == .36f);
        assert(fabsf(scene(.36f, 0.f, .5f) - (.36f + full) * .5f) < 2e-6f);
        p.contrast = 1.4f;
        assert(scene(.36f, 0.f, 1.f) > full);
    }
    for (int depth : {0, 1, 2}) {
        gDepth = depth;
        assert(!strcmp(stageParent(FilmStage::Combined, P_PRESET),
                       depth ? "factoryGroup" : "filmCamera"));
        assert(strcmp(stageParent(FilmStage::Negative, P_PRESET), "factoryGroup"));
        assert(strcmp(stageParent(FilmStage::Print, P_PRESET), "factoryGroup"));
    }
    gDepth = 1;
    testWorkingSpaces();
    {
        // Frozen at 7c68622. Linear warm skin proxy through the default pair
        // and Natural display, without spatial effects or output encoding.
        const float expected[][3] = {
            {0.00660854205f,0.00423639221f,0.00358800101f},
            {0.0308466889f,0.0132804019f,0.00829067547f},
            {0.165290937f,0.066270411f,0.0369617343f},
            {0.532078028f,0.229953542f,0.1285519f},
            {0.798731804f,0.429216921f,0.255288601f},
            {0.790912688f,0.654652894f,0.505506217f},
        };
        const float natural[][3] = {
            {0.0133592431f,0.00867554173f,0.00720409164f},
            {0.0436454713f,0.0190560929f,0.0114963995f},
            {0.170211136f,0.0690106452f,0.0373162553f},
            {0.526697874f,0.228771284f,0.126208171f},
            {0.774578273f,0.411567807f,0.250964642f},
            {0.742883444f,0.61211437f,0.475628167f},
        };
        auto p=filmlab::defaultParams();
        p.naturalV1=1;
        const auto &stock=kStocks[kStockPairs[2][0]];
        const auto cal=filmlab::calibrate(stock,1,0);
        int i=0;
        for (float v : {.018f,.06f,.18f,.42f,.8f,2.f}) {
            float q[3];
            filmlab::renderPixel(stock,cal,p,v,v*.52f,v*.34f,0,0,q);
            filmlab::projectPixel(q,p);
            for (int c=0;c<3;++c) assert(std::abs(q[c]-expected[i][c])<2e-5f);
            auto trimmed=p;
            trimmed.skinBalance=.72f;
            trimmed.shadowDetail=.65f;
            trimmed.naturalShoulder=.35f;
            filmlab::renderPixel(stock,cal,trimmed,v,v*.52f,v*.34f,0,0,q);
            filmlab::projectPixel(q,trimmed);
            for (int c=0;c<3;++c) assert(std::abs(q[c]-natural[i][c])<2e-5f);
            ++i;
        }
        p.processingMode=filmlab::kModeTwoStrip;
        for (float contrast : {.4f,1.f,2.f}) {
            p.contrast=contrast;
            float prev=-1;
            for (int step=-24;step<=24;++step) {
                float v=.18f*exp2f(float(step)),q[3];
                filmlab::renderPixel(stock,cal,p,v,v,v,0,0,q);
                for (float channel:q) assert(std::isfinite(channel) && std::abs(channel-q[0])<2e-6f);
                assert(q[0]>=prev && q[0]<=1.f);
                if (!step) assert(std::abs(q[0]-.18f)<1e-5f);
                prev=q[0];
            }
        }
    }
    {
        auto p = filmlab::defaultParams();
        assert(p.naturalShoulder == 0.f && p.skinBalance == 0.f && p.shadowDetail == 0.f);
        for (float v : {.002f, .02f, .18f, .6f, 1.2f}) {
            float a[] = {v, .52f*v, .49f*v}, b[] = {v, .52f*v, .49f*v};
            filmlab::naturalDisplay(a, 0.f, 0.f, 0.f);
            filmlab::naturalDisplay(b, 0.f, 1.f, 0.f);
            auto luma = [](float *q){return .2126f*q[0]+.7152f*q[1]+.0722f*q[2];};
            assert(fabsf(luma(a)-luma(b)) < 1e-6f);
            assert(b[1]-b[2] > a[1]-a[2]);
        }
        float last = -1.f;
        for (int i=0; i<=4096; ++i) {
            float v = i/4096.f, q[] = {v,v,v};
            filmlab::naturalDisplay(q, .35f, 1.f, 1.f);
            assert(q[0] > last && q[0] == q[1] && q[1] == q[2]);
            if (!i) assert(q[0] == 0.f);
            if (v>0.f && v<.16f) assert(q[0]>v);
            last = q[0];
        }
        for (int natural : {0, 1}) for (int extended : {0, 1}) {
            p.naturalV1 = natural;
            p.extendedOutput = extended;
            float prev = 0.f;
            for (int i = 1; i <= 1024; ++i) {
                float v = i / 128.f;
                float a[] = {v, v, v}, b[] = {v, v, v};
                p.naturalShoulder = 0.f;
                filmlab::projectPixel(a, p);
                p.naturalShoulder = 1.f;
                filmlab::projectPixel(b, p);
                if (natural && !extended && v > .18f) assert(b[0] < a[0]);
                else assert(b[0] == a[0]);
                assert(b[0] >= prev && b[0] == b[1] && b[1] == b[2]);
                prev = b[0];
            }
        }
    }
    {
        auto p = filmlab::defaultParams();
        std::string code = "FL1 ";
        for (int i = 0; i < 54; ++i) code += i == 4 ? "0.25 " : "0 ";
        assert(!readMasterCurves("FL1 0", p));
        assert(!readMasterCurves(("FL1 2 " + code).c_str(), p));
        assert(!readMasterCurves((code + "0").c_str(), p));
        auto extended = "FL2 " + code.substr(4);
        for (int j=0;j<36;++j) extended += j%9==0 ? ".25 " : "0 ";
        assert(readMasterCurves(extended.c_str(),p) && p.responseMask==15);
        for (int j=0;j<4;++j) {
            float patch[3]={.5f,.5f,.5f};
            filmlab::stockResponse(p,j,patch);
            assert(patch[0]==.625f && patch[1]==.5f && patch[2]==.5f);
        }
        assert(!readMasterCurves((extended+"1").c_str(),p) && !p.responseMask);
        assert(readMasterCurves(code.c_str(), p) && !p.responseMask);
        assert(filmlab::masterDensity(p, 0, 0, 6, 1) == 1.25f);
        assert(filmlab::masterDensity(p, 0, .75f, 6, 1) == 1.125f);
        assert(filmlab::masterDensity(p, 45, 12, 3, 1) == 1.f);
        auto cal = filmlab::calibrate(kStocks[0], 1.f, 0.f);
        float before[3], after[3];
        for (int dns : {0, 1}) {
            p.spectral = dns;
            p.masterCurves = 0;
            filmlab::renderPixel(kStocks[0], cal, p, .18f,.18f,.18f,0,0,before);
            p.masterCurves = 1;
            filmlab::renderPixel(kStocks[0], cal, p, .18f,.18f,.18f,0,0,after);
            assert(std::abs(after[0]-before[0]) > .001f);
        }
    }
    for (auto stage : {FilmStage::Combined, FilmStage::Negative, FilmStage::Print}) {
        for (auto id : {P_NEG_STOCK, P_PRINT_STOCK}) {
            assert(stageParent(stage, id));
            for (const auto &page : stagePages(stage)) assert(std::strcmp(page.name, id));
        }
    }
    for (int i = 0; i < kStockCount; ++i) {
        const auto &menu = kStockMenus[i];
        int pair = kStockPairs[menu[0]][menu[1]];
        assert(pair >= 0 && pair < kStockCount);
        assert(!std::strcmp(kStocks[i].label, kStocks[pair].label));
    }
    {
        using namespace filmlab_lookdev_ofx;
        for (int mode=1; mode<=6; ++mode)
            for (float x : {0.f,.18f,.5f,1.f})
                for (float v : curveSample(x,mode,Params{})) assert(std::isfinite(v));
        for (int encoding : {2,3,4})
            for (float v : {-.01f,0.f,.18f,1.f,3.f})
                assert(std::abs(decodeLog(encodeLog(v,encoding),encoding)-v)<1e-5f);
        Params p;
        for (float x : {0.f,.2f,.5f,.8f,1.f})
            assert(std::abs(curveSample(x,2,p)[0]-x)<1e-6f);
        p.chromaSat[2]=0;
        auto grey=curveSample(0,4,p,1);
        auto pastel=curveSample(0,4,p,.2f);
        assert(std::abs(grey[0]-grey[1])<1e-6f && pastel[0]>pastel[1]);
        p={};
        p.satAxis[0]=.8f;
        p.satOn[0]=0;
        filmlab::prepareLookDev(p);
        assert(p.hueSat[0]==0 && p.hueSat[3]==0);
        p={};
        p.highlightMask[2]=1;
        p.hueMask=1;
        float dark[]={.001f,.001f,.001f};
        filmlab::applyLookDev(dark,p);
        assert(dark[0]==0);
        p.invert[2]=1;
        filmlab::applyLookDev(dark,p);
        assert(dark[0]==1);
        p={};
        p.contrast=2;
        p.preserveColor=0;
        float patch[]={.36f,.18f,.09f};
        filmlab::applyLookDev(patch,p);
        assert(std::abs(patch[0]-.72f)<1e-6f && std::abs(patch[2]-.045f)<1e-6f);
        p={};
        p.densityAxis[0]=1;
        filmlab::prepareLookDev(p);
        float red[]={1,0,0}, cyan[]={0,1,1};
        filmlab::applyLookDev(red,p);
        filmlab::applyLookDev(cyan,p);
        assert(red[0]==.5f && cyan[1]==2.f);
        assert(filmlab::lookRange(1,0)==0 && filmlab::lookRange(-1,0)==1);
        p={};
        p.split=.8f;
        p.neutralWidth=1.f;
        float neutral[]={.18f,.18f,.18f};
        filmlab::applyLookDev(neutral,p);
        assert(neutral[0]==.18f && neutral[1]==neutral[2]);

        // Contour parity: control IDs, labels, order and neutral defaults.
        auto findModule=[](const char *group)->const Module& {
            for (const auto &m : modules) if (!std::strcmp(m.group,group)) return m;
            assert(false);
            return modules[0];
        };
        Params defaults;
        assert(defaults.splitCurveStart==0.f && defaults.splitCurveEnd==1.f);
        assert(defaults.splitFloorDiverge==0.f && defaults.splitPeakDiverge==0.f);
        assert(defaults.splitInvert==0.f && defaults.splitHighlight==0.f);
        assert(defaults.splitSatGain==1.f && defaults.splitSatPivot==.5f &&
               defaults.splitSatLoHi==.5f);
        {
            const auto &split=findModule("lookGroupSplit");
            const char *ids[] = {"lookSplit","lookShadowHue","lookHighlightHue",
                "lookSplitBias","lookSplitBalance","lookLowSubtract","lookHighSubtract",
                "lookNeutralWidth","lookSplitWidth","lookSplitCurveStart","lookSplitCurveEnd",
                "lookSplitFloorDiverge","lookSplitPeakDiverge","lookSplitMask",
                "lookSplitInvert","lookSplitHighlight"};
            const char *labels[] = {"Split Strength","Shadow Hue","Highlight Hue",
                "Lo vs Hi Strength","Pivot","Subtractive Lo","Subtractive Hi",
                "Neutral Segment Width","Transition (stops)","Curve Start","Curve End",
                "Floor Divergence","Peak Divergence","Sat Mask","Invert Sat Mask",
                "Show Mask"};
            assert(split.controls.size()==std::size(ids));
            for (size_t i=0;i<split.controls.size();++i) {
                assert(!std::strcmp(split.controls[i].name,ids[i]));
                assert(!std::strcmp(split.controls[i].label,labels[i]));
            }
            const auto &splitSat=findModule("lookGroupSplitSat");
            const char *splitSatIds[] = {"lookSplitSatStrength","lookSplitSatPivot",
                "lookSplitSatLoHi","lookLowSat","lookMidSat","lookHighSat"};
            const char *splitSatLabels[] = {"Strength","Pivot","Lo vs Hi",
                "Shadows","Midtones","Highlights"};
            assert(splitSat.controls.size()==std::size(splitSatIds));
            for (size_t i=0;i<splitSat.controls.size();++i) {
                assert(!std::strcmp(splitSat.controls[i].name,splitSatIds[i]));
                assert(!std::strcmp(splitSat.controls[i].label,splitSatLabels[i]));
            }
            const auto &density=findModule("lookGroupDensity");
            assert(!std::strcmp(density.controls[0].name,"lookDensity"));
            assert(!std::strcmp(density.controls[0].label,"Density"));
            assert(!std::strcmp(density.controls[1].label,"Red vs Cyan"));
            assert(!std::strcmp(density.controls[2].label,"Green vs Magenta"));
            assert(!std::strcmp(density.controls[3].label,"Blue vs Yellow"));
            assert(!std::strcmp(density.controls[4].name,"lookFocus"));
            assert(!std::strcmp(density.controls[5].name,"lookDensityOn0"));
            assert(!std::strcmp(density.controls[5].label,"Enable Red/Cyan Density"));
            assert(!std::strcmp(density.controls[6].label,"Enable Green/Magenta Density"));
            assert(!std::strcmp(density.controls[7].label,"Enable Blue/Yellow Density"));
        }
        bool showSat=false, showHue=false;
        for (const auto &preview : previews) {
            if (!std::strcmp(preview.id,"lookShowSat")) {
                showSat=true; assert(!std::strcmp(preview.label,"Show Sat Curve"));
            }
            if (!std::strcmp(preview.id,"lookShowHue")) {
                showHue=true; assert(!std::strcmp(preview.label,"Show Hue Curve"));
            }
        }
        assert(showSat && showHue);
        {
            float identity[]={.12f,.73f,.28f}, original[]={.12f,.73f,.28f};
            filmlab::applyLookDev(identity,defaults);
            for (int c=0;c<3;++c) assert(identity[c]==original[c]);
        }
        {
            const auto &tetra=findModule("lookGroupTetra");
            assert(tetra.controls.size()==33);
            assert(!std::strcmp(tetra.enabled,"lookEnableTetra"));
            assert(!std::strcmp(tetra.reset,"lookResetTetra"));
            for (const auto &c : tetra.controls) {
                const std::string id=c.name;
                const bool one=id=="lookTetraAMOUNT" || id=="lookTetraMAT_RR" ||
                               id=="lookTetraMAT_GG" || id=="lookTetraMAT_BB";
                assert(c.value(defaults)==(one ? 1.f : 0.f));
            }
            Params grade;
            float wide[]={-1.f,.5f,16.f};
            filmlab::applyLookDev(wide,grade);
            assert(wide[0]==-1.f && wide[1]==.5f && wide[2]==16.f);
            grade.tetra.RED_G=.5f;
            grade.tetra.MAT_BR=-.25f;
            for (float mix : {0.f,.5f,1.f}) for (float amount : {0.f,.5f,1.f,2.f}) {
                grade.mix=mix;
                grade.tetra.AMOUNT=amount;
                float red[]={1.f,0.f,0.f};
                filmlab::applyLookDev(red,grade);
                assert(red[0]==1.f && red[1]==.5f*amount*mix && red[2]==-.25f*amount*mix);
            }
        }
        // Curve Start/End bound the split window; divergence and mask flags alter it.
        Params splitParams;
        splitParams.split=.8f;
        float splitDark[]={.05f,.05f,.05f}, darkStart[]={.05f,.05f,.05f};
        filmlab::applyLookDev(splitDark,splitParams);
        Params bounded=splitParams; bounded.splitCurveStart=.5f;
        filmlab::applyLookDev(darkStart,bounded);
        assert(std::abs(splitDark[0]-darkStart[0])>1e-4f);
        float bright[]={.8f,.8f,.8f}, brightEnd[]={.8f,.8f,.8f};
        filmlab::applyLookDev(bright,splitParams);
        bounded=splitParams; bounded.splitCurveEnd=.5f;
        filmlab::applyLookDev(brightEnd,bounded);
        assert(std::abs(bright[0]-brightEnd[0])>1e-4f);
        float darkFloor[]={.05f,.05f,.05f}, brightPeak[]={.8f,.8f,.8f};
        Params floorParams=splitParams; floorParams.splitFloorDiverge=.5f;
        filmlab::applyLookDev(darkFloor,floorParams);
        assert(std::abs(darkFloor[0]-splitDark[0])>1e-4f);
        Params peakParams=splitParams; peakParams.splitPeakDiverge=.5f;
        filmlab::applyLookDev(brightPeak,peakParams);
        assert(std::abs(brightPeak[0]-bright[0])>1e-4f);
        Params maskParams; maskParams.split=.8f; maskParams.splitMask=.5f;
        float colored[]={.8f,.4f,.4f}, inverted[]={.8f,.4f,.4f};
        filmlab::applyLookDev(colored,maskParams);
        Params invertParams=maskParams; invertParams.splitInvert=1;
        filmlab::applyLookDev(inverted,invertParams);
        assert(std::abs(colored[0]-inverted[0])>1e-4f);
        float highlighted[]={.8f,.4f,.4f};
        Params highlightParams=maskParams; highlightParams.splitHighlight=1;
        filmlab::applyLookDev(highlighted,highlightParams);
        assert(highlighted[0]==highlighted[1] && highlighted[1]==highlighted[2]);
        // Split Saturation Strength, Pivot and Lo vs Hi.
        Params lowParams; lowParams.lowSat=1.5f;
        float satFull[]={.10f,.04f,.01f}, satOff[]={.10f,.04f,.01f};
        filmlab::applyLookDev(satFull,lowParams);
        Params noStrength=lowParams; noStrength.splitSatGain=0;
        filmlab::applyLookDev(satOff,noStrength);
        assert(std::abs(satFull[0]-satOff[0])>1e-4f);
        Params baseSat; baseSat.lowSat=1.5f; baseSat.highSat=.5f;
        float satA[]={.36f,.18f,.09f}, satB[]={.36f,.18f,.09f};
        filmlab::applyLookDev(satA,baseSat);
        Params pivotSat=baseSat; pivotSat.splitSatPivot=.8f;
        filmlab::applyLookDev(satB,pivotSat);
        assert(std::abs(satA[0]-satB[0])>1e-4f);
        float loA[]={.08f,.03f,.01f}, loB[]={.08f,.03f,.01f};
        filmlab::applyLookDev(loA,baseSat);
        Params loParams=baseSat; loParams.splitSatLoHi=.1f;
        filmlab::applyLookDev(loB,loParams);
        assert(std::abs(loA[0]-loB[0])>1e-4f);
    }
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
    props.propSetString=[](OfxPropertySetHandle,const char*,int,const char*){return kOfxStatOK;};
    props.propSetInt=[](OfxPropertySetHandle h,const char*key,int,int v){
        if(!strcmp(key,kOfxImageEffectFrameVarying))*reinterpret_cast<int*>(h)=v;
        return kOfxStatOK;
    };
    for(auto stage:{FilmStage::Combined,FilmStage::Negative,FilmStage::Print,FilmStage::NegativeSpace}){
        int flag=0;
        assert(commonEntry(kOfxImageEffectActionGetClipPreferences,nullptr,nullptr,
                           reinterpret_cast<OfxPropertySetHandle>(&flag),stage)==kOfxStatOK);
        assert(flag==(stage!=FilmStage::NegativeSpace));
    }
    // Resolve shares one namespace for groups, pages and parameter IDs.
    static std::set<std::string> names;
    effect.clipDefine = [](OfxImageEffectHandle, const char *, OfxPropertySetHandle *out) {
        *out = (OfxPropertySetHandle)&names;
        return kOfxStatOK;
    };
    effect.getParamSet = [](OfxImageEffectHandle, OfxParamSetHandle *out) {
        *out = (OfxParamSetHandle)&names;
        return kOfxStatOK;
    };
    static std::set<std::string> hidden;
    static std::string defining;
    params.paramDefine = [](OfxParamSetHandle, const char *, const char *id, OfxPropertySetHandle *out) {
        defining = id;
        assert(names.insert(id).second);
        *out = (OfxPropertySetHandle)&names;
        return kOfxStatOK;
    };
    params.paramGetHandle = [](OfxParamSetHandle, const char *id, OfxParamHandle *out, OfxPropertySetHandle *) {
        *out = names.count(id) ? (OfxParamHandle)&names : nullptr;
        return *out ? kOfxStatOK : kOfxStatFailed;
    };
    params.paramGetPropertySet = [](OfxParamHandle, OfxPropertySetHandle *) { return kOfxStatFailed; };
    props.propSetString = [](OfxPropertySetHandle, const char *key, int, const char *value) {
        if (!strcmp(key, kOfxParamPropParent)) assert(names.count(value));
        return kOfxStatOK;
    };
    static double midDefault, chromaDefault;
    props.propSetDouble = [](OfxPropertySetHandle, const char *key, int, double value) {
        if (!strcmp(key, kOfxParamPropDefault)) {
            if (defining == P_CONTRAST || defining == P_SATURATION || defining == P_PRINT_SAT)
                assert(value == 1.0);
            if (defining == P_PP_R || defining == P_PP_G || defining == P_PP_B)
                assert(value == 25.0);
            if (defining == P_MIDEXP) midDefault = value;
            if (defining == P_CHREXP) chromaDefault = value;
        }
        return kOfxStatOK;
    };
    props.propSetInt = [](OfxPropertySetHandle, const char *key, int, int value) {
        if (!strcmp(key,kOfxParamPropSecret) && value) hidden.insert(defining);
        if (!strcmp(key,kOfxParamPropDefault)) {
            const bool split = describeStage == FilmStage::Negative || describeStage == FilmStage::Print;
            if (defining == P_NEG_STOCK) assert(value == (split ? 3 : 2));
            if (defining == P_PRINT_STOCK) assert(value == 0);
            if (defining == P_HAL_ON || defining == P_PRH_ON) assert(value == int(split));
            if (defining == P_LINEAR) assert(value == (split ? 0 : 5));
            if (defining == P_OUTPUT) assert(value == (split ? 0 : 3));
            if (defining == P_NATURAL) assert(value == int(!split));
        }
        return kOfxStatOK;
    };
    for (int depth : {0, 1, 2, 3, 4}) {
        gDepth = std::min(depth, 2);
        names.clear();
        hidden.clear();
        midDefault = chromaDefault = -1.0;
        auto stage = depth == 3 ? FilmStage::Negative : depth == 4 ? FilmStage::Print : FilmStage::Combined;
        assert(describeInContext(nullptr, stage) == kOfxStatOK);
        if (stage == FilmStage::Negative) assert(midDefault == 0.18);
        if (stage == FilmStage::Print) assert(chromaDefault == 0.08);
        if (depth <= 2) {
            assert(names.count(P_MIDEXP) && names.count(P_CHREXP));
            assert(midDefault == 0.0 && chromaDefault == 0.0);
        }
        assert(names.count(P_PRESET) && hidden.count(P_PRESET));
        assert(bool(hidden.count(P_NEG_STOCK)) == (stage == FilmStage::Print));
        assert(bool(hidden.count(P_PRINT_STOCK)) == (stage == FilmStage::Negative));
        assert(names.count(P_NEG_STOCK) && names.count(P_PRINT_STOCK));
        for (auto id : {P_RESET_TRIMS, P_NATURAL, P_DNS, P_HALO_GAIN, P_REACH, P_GRAIN_GAIN, P_UHD})
            assert(names.count(id) && !hidden.count(id));
        assert(bool(names.count(P_PRINT_PUSH)) == (stage != FilmStage::Negative));
        assert(bool(names.count(P_CHART)) == (stage != FilmStage::Print));
        if (depth > 0) {
            for (auto id : {P_NEG_MIX_R,P_NEG_SPREAD_G,P_NEG_INTERACTION_B})
                assert(bool(names.count(id)) == (stage != FilmStage::Print));
            for (auto id : {P_PRINT_MIX_R,P_PRINT_SPREAD_G,P_PRINT_INTERACTION_B})
                assert(bool(names.count(id)) == (stage != FilmStage::Negative));
            assert(names.count(P_MTF_PRESSURE));
        }
    }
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
    {
        const int savedDepth = gDepth;
        const auto cal = filmlab::calibrate(kStocks[0], 1.f);
        for (int depth : {0, 1, 2}) {
            gDepth = depth;
            auto film = initialFilmParams(set);
            assert(film.tonalContrast == 1.f);
            for (int i = 0; i < 3; ++i)
                assert(film.negResponse[i] == 1.f && film.prtResponse[i] == 1.f);
            for (int natural : {0, 1}) {
                film.naturalV1 = natural;
                float dark[3], bright[3];
                filmlab::renderPixel(kStocks[0], cal, film, .01f,.01f,.01f,0,0,dark);
                filmlab::renderPixel(kStocks[0], cal, film, .9f,.9f,.9f,0,0,bright);
                for (int i = 0; i < 3; ++i) assert(bright[i] > dark[i] + .1f);
            }
        }
        auto savedHandle = params.paramGetHandle;
        params.paramGetHandle = [](OfxParamSetHandle, const char *id, OfxParamHandle *h, OfxPropertySetHandle *) {
            static double zero = 0., response = 1.25;
            *h = !strcmp(id, P_TONAL_CONTRAST) ? (OfxParamHandle)&zero :
                 !strcmp(id, P_NEG_RESPONSE_B) ? (OfxParamHandle)&response : nullptr;
            return *h ? kOfxStatOK : kOfxStatFailed;
        };
        for (int depth : {1, 2}) {
            gDepth = depth;
            const auto film = initialFilmParams(set);
            assert(film.tonalContrast == 0.f && film.negResponse[2] == 1.25f);
            assert(film.negResponse[0] == 1.f && film.prtResponse[2] == 1.f);
        }
        params.paramGetHandle = savedHandle;
        gDepth = savedDepth;
    }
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
    // Missing Lab controls must not trigger a host lookup on Light or Studio.
    static int labLookups = 0, grainLookups = 0;
    const int savedDepth = gDepth;
    params.paramGetHandle = [](OfxParamSetHandle, const char *id, OfxParamHandle *h, OfxPropertySetHandle *) {
        if (!strcmp(id, P_GR_DENS)) ++grainLookups;
        if (!strcmp(id, P_HAL_WG)) ++labLookups;
        *h = nullptr;
        return kOfxStatFailed;
    };
    for (gDepth = 0; gDepth <= 2; ++gDepth) {
        assert(labValueOf((OfxParamSetHandle)&names, P_HAL_WG, 0.55f) == 0.55f);
        assert(labLookups == (gDepth == 2 ? 1 : 0));
        refreshControls((OfxParamSetHandle)&names, FilmStage::Combined, P_GR_ON);
        assert(grainLookups == (gDepth == 2 ? 1 : 0));
    }
    gDepth = savedDepth;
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

    static int negative, print, legacy;
    params.paramGetHandle = [](OfxParamSetHandle, const char *id, OfxParamHandle *out, OfxPropertySetHandle *) {
        *out = (OfxParamHandle)(!strcmp(id, P_NEG_STOCK) ? &negative :
                                !strcmp(id, P_PRINT_STOCK) ? &print :
                                !strcmp(id, "stock") ? &legacy : nullptr);
        return *out ? kOfxStatOK : kOfxStatFailed;
    };
    props.propGetString = [](OfxPropertySetHandle, const char *key, int, char **value) {
        assert(!strcmp(key, kOfxParamPropType));
        *value = const_cast<char *>(kOfxParamTypeChoice);
        return kOfxStatOK;
    };
    props.propSetInt = [](OfxPropertySetHandle, const char *, int, int) { return kOfxStatOK; };
    params.paramSetValue = assignChoice;
    params.paramGetValue = readChoice;
    for (int i = 0; i < kLegacyCount; ++i) {
        legacy = i;
        assert(commonEntry(kOfxActionCreateInstance, nullptr, nullptr, nullptr) == kOfxStatOK);
        assert(legacy == kLegacyCount);
        assert(!strcmp(kStocks[selectedStock(set)].label, kStocks[i].label));
    }
    for (negative = -1; negative <= int(std::size(kNegativeMenu)); ++negative)
        for (print = -1; print <= int(std::size(kPrintMenu)); ++print) {
            int index = selectedStock(set);
            assert(index >= 0 && index < kStockCount);
            assert(index == kStockPairs[negative < 0 || negative >= int(std::size(kNegativeMenu)) ? 3 : negative]
                                       [print < 0 || print >= int(std::size(kPrintMenu)) ? 0 : print]);
            // A Print node keeps a still finish regardless of the print index.
            assert(selectedStock(set, FilmStage::Print) == index);
        }
    static int negChoice, prtChoice, prtEnabled;
    params.paramGetHandle = [](OfxParamSetHandle, const char *id, OfxParamHandle *out, OfxPropertySetHandle *) {
        *out = (OfxParamHandle)(!strcmp(id, P_NEG_STOCK) ? &negChoice :
                                !strcmp(id, P_PRINT_STOCK) ? &prtChoice : nullptr);
        return *out ? kOfxStatOK : kOfxStatFailed;
    };
    params.paramGetPropertySet = [](OfxParamHandle h, OfxPropertySetHandle *out) {
        *out = (OfxPropertySetHandle)(h == (OfxParamHandle)&prtChoice ? &prtEnabled : &negChoice);
        return kOfxStatOK;
    };
    params.paramGetValue = readChoice;
    props.propSetInt = [](OfxPropertySetHandle h, const char *key, int, int v) {
        if (!strcmp(key, kOfxParamPropEnabled)) *reinterpret_cast<int *>(h) = v;
        return kOfxStatOK;
    };
    negChoice = kCinemaCount; prtChoice = 0; prtEnabled = -1;
    refreshControls(set, FilmStage::Combined, nullptr);
    assert(prtEnabled == 0);
    negChoice = 3; prtEnabled = -1;
    refreshControls(set, FilmStage::Print, P_NEG_STOCK);
    assert(prtEnabled == 1);
    negChoice = kCinemaCount + 10; prtEnabled = -1;
    refreshControls(set, FilmStage::Print, P_PRINT_STOCK);
    assert(prtEnabled == 0);
    negChoice = 138;  // Saved Eastman 5294 index precedes the Fuji fixed finishes.
    refreshControls(set, FilmStage::Combined, P_NEG_STOCK);
    assert(prtEnabled == 1);
    assert(!strcmp(kStockKeys[kStockPairs[negChoice][0]], "eastman_5294_400t@kodak_2383"));
    testGrainRouting();
    preset_test::roundTrip();
}
