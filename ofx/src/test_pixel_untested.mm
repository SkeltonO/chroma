#include "metal_pixel.h"
#include "filmlab_rows.h"
#include <chrono>
#include <cstdio>
#include <cmath>
#include <vector>
#include <cstring>
using namespace filmlab;
using Clock = std::chrono::steady_clock;

int main() {
    // Compile before measuring the warm frame path.
    auto warmParams = defaultParams();
    auto warmCal = calibrate(kStocks[0], 1.f, 0.f);
    float warm[3] = {};
    if (!metalPixels(warm, 1, 1, 0, 0, kStocks[0], warmCal, warmParams)) return 2;

    // Run the untested configurations with correct mode mapping from test_pixel.mm:
    // mode = test==17 ? kDyeIII : test==18 ? kDyeIV : test >= 15 ? kModeTwoStrip : test >= 13 ? kModeThreeStrip : test >= 10 || test == 6 || test == 7 ? 0 : test >= 8 ? test - 4 : test;
    // spectral = test >= 7 && test != 10 && test != 12 && test != 14
    struct TestConfig { int w, h, test; const char* desc; };
    TestConfig configs[] = {
        {127, 81, 14, "127x81 test=14 (ThreeStrip naturalV1 no-spectral)"},
        {127, 81, 16, "127x81 test=16 (TwoStrip naturalV1 spectral)"},
        {3840, 2160, 14, "3840x2160 test=14 (ThreeStrip naturalV1 no-spectral)"},
        {3840, 2160, 16, "3840x2160 test=16 (TwoStrip naturalV1 spectral)"},
        {127, 81, 17, "127x81 test=17 (DyeIII)"},
        {127, 81, 18, "127x81 test=18 (DyeIV)"},
    };
    
    int overallResult = 0;
    for (auto cfg : configs) {
        int w = cfg.w, h = cfg.h, test = cfg.test;
        // Compute mode exactly as test_pixel.mm does
        int mode;
        if (test == 17) mode = kDyeIII;
        else if (test == 18) mode = kDyeIV;
        else if (test >= 15) mode = kModeTwoStrip;
        else if (test >= 13) mode = kModeThreeStrip;
        else if (test >= 10 || test == 6 || test == 7) mode = 0;
        else if (test >= 8) mode = test - 4;
        else mode = test;
        
        const auto &s = kStocks[0];
        auto p = defaultParams();
        p.processingMode = mode;
        if (w == 127) {
            p.masterCurves = 1;
            p.responseMask = 15;
            for (int j=0;j<36;++j) p.response[j] = .001f*(j%5-2);
            for (int i = 0; i < 54; ++i) p.knots[i] = .015f * (i%7 - 3);
        }
        p.naturalV1 = test == 10 || test == 11 || test == 14 || test == 16;
        if (test == 10) { p.naturalShoulder = .75f; p.skinBalance = .8f; p.shadowDetail = .7f; }
        // Spectral condition from test_pixel.mm
        if (test >= 7 && test != 10 && test != 12 && test != 14) {
            p.spectral = 1;
            p.dyeSeparation = .7f;
            p.extendedOutput = w == 127 && test != 11;
            if (p.extendedOutput && mode == 0) p.amount = .6f;
            p.negMix[2] = -.45f;
            p.printMix[0] = .1f;
            p.negInteraction[0] = .15f;
            p.printInteraction[1] = -.1f;
            p.printPush = .25f;
        }
        // For ThreeStrip/TwoStrip on 127, add recordTrim settings
        if (test >= 13 && w == 127) {
            p.recordTrim[0]=.3f; p.recordTrim[1]=-.2f; p.recordTrim[2]=.4f;
            p.transferDensity=.09f; p.transferChroma=1.12f;
        }
        p.grain = .23f;
        p.prtGrain = .14f;
        p.textureSync = 0;
        auto cal = calibrate(s, p.contrast, p.push);
        std::vector<float> a(size_t(w)*h*3);
        for (size_t i=0;i<a.size();++i) a[i]=(i*37%1021)/800.f;
        if (p.naturalV1 || p.preserveNegatives) for (float &v : a) v = 3.f*v-.3f;
        auto b=a;
        std::vector<float> source;
        if (test == 6 || p.amount < 1.f) {
            p.amount = .45f;
            p.grainSize = 1.7f;
            p.prtGrainSize = .45f;
            p.printSaturation = 1.25f;
            p.projectorPower = exp2f(-.5f);
            source.resize(a.size());
        }
        const bool fuse = canProjectOnMetal(p);
        const bool display = mode == 0 && !p.extendedOutput;
        auto start=Clock::now();
        bool ok = metalPixels(a.data(),w,h,-5,8,s,cal,p,fuse,display);
        auto mid=Clock::now();
        if (!ok) {
            printf("%s: metalPixels returned false\n", cfg.desc);
            overallResult = 2;
            continue;
        }
        auto pass=[&](int lo,int hi){
            for(int y=lo;y<hi;y++) for(int x=0;x<w;x++){
                auto q=&b[(y*w+x)*3];
                renderPixel(s,cal,p,q[0],q[1],q[2],x-5,y+8,q,source.empty() ? nullptr : &source[(y*w+x)*3]);
            }
        };
        runRows(w,h,pass);
        if (fuse) finishFrame(b,h,w,p,s,source.empty() ? nullptr : &source,display);
        auto end=Clock::now();
        float err=0;
        int firstNonFiniteIdx = -1;
        for(size_t i=0;i<a.size();i++){
            if(!std::isfinite(a[i])) {
                firstNonFiniteIdx = i;
                break;
            }
            err=std::max(err,std::abs(a[i]-b[i]));
        }
        using Ms=std::chrono::duration<double,std::milli>;
        printf("%s: mode=%d spectral=%d natural=%d preserve=%d CPU=%.2f Metal=%.2f ms max_error=%.8g first_nonfinite=%d\n",
               cfg.desc, mode, p.spectral, p.naturalV1, p.preserveNegatives, Ms(end-mid).count(), Ms(mid-start).count(), err, firstNonFiniteIdx);
        if(firstNonFiniteIdx >= 0) {
            int y = firstNonFiniteIdx / (w*3);
            int x = (firstNonFiniteIdx % (w*3)) / 3;
            int c = firstNonFiniteIdx % 3;
            printf("  *** NON-FINITE at pixel (%d,%d) channel %d value=%f\n", x, y, c, a[firstNonFiniteIdx]);
            overallResult = 3;
        }
        if(err>5e-4f) {
            printf("  *** HIGH ERROR (>5e-4): %.8g\n", err);
            if (overallResult == 0) overallResult = 1;
        }
    }
    return overallResult;
}
