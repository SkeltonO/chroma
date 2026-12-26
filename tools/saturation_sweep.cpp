// c++ -std=c++17 -O2 -Iofx/src tools/saturation_sweep.cpp -o build/saturation_sweep
// 250D / 2383, full mix, colour stages only. Input is scene-linear RGB.
#include "filmlab_core.h"
#include <cstdio>
#include <cmath>

int main() {
    using namespace filmlab;
    const auto &stock = kStocks[kStockPairs[2][0]];
    const float patches[][3] = {{0,0,0},{.18f,.18f,.18f},{1,1,1},{.5f,.25f,.12f},
        {.15f,.05f,.025f},{1,0,0},{0,1,0},{0,0,1},{-.5f,1.5f,0},{16,-4,32},{64,64,64}};
    puts("natural,spectral,samples,split_peak,linear_luma_peak,display_luma_peak");
    for (int natural : {0,1}) for (int spectral : {0,1}) {
        int count = 0;
        float splitPeak = 0, linearPeak = 0, displayPeak = 0;
        for (float push : {-3.f,0.f,3.f}) for (float trim : {-.4f,0.f,.4f}) {
            auto p = defaultParams();
            p.naturalV1 = natural;
            p.spectral = spectral;
            p.push = push;
            p.printDensityTrim = trim;
            auto cal = calibrate(stock,p.contrast,push,p.devFog,trim);
            for (float ev : {-4.f,0.f,4.f}) for (float coupling : {0.f,1.f,2.f})
            for (float light : {13.f,25.f,37.f}) {
                p.exposure = ev;
                p.saturation = coupling;
                for (auto &point : p.printerPoints) point = light;
                auto neg = p, print = p;
                neg.processingMode = kModeDevelopedDensity;
                print.processingMode = kModePrintDevelopedDensity;
                for (const auto &rgb : patches) {
                    float direct[3], density[3], split[3];
                    renderPixel(stock,cal,p,rgb[0],rgb[1],rgb[2],0,0,direct);
                    renderPixel(stock,cal,neg,rgb[0],rgb[1],rgb[2],0,0,density);
                    renderPixel(stock,cal,print,density[0],density[1],density[2],0,0,split);
                    for (int i=0;i<3;++i) {
                        if (!std::isfinite(direct[i]) || !std::isfinite(split[i]) ||
                            !std::isfinite(density[i])) return 2;
                        splitPeak = fmaxf(splitPeak,fabsf(direct[i]-split[i]));
                    }
                    for (int extended : {0,1}) {
                        auto projectedY = [&](float sat) {
                            auto view = p;
                            view.extendedOutput = extended;
                            view.printSaturation = sat;
                            float q[] = {direct[0],direct[1],direct[2]};
                            projectPixel(q,view);
                            return .2126f*q[0]+.7152f*q[1]+.0722f*q[2];
                        };
                        float base = projectedY(1);
                        for (float sat : {0.f,.5f,1.f,1.5f,2.f}) {
                            float delta = fabsf(projectedY(sat)-base);
                            if (!std::isfinite(delta)) return 3;
                            auto &peak = extended ? linearPeak : displayPeak;
                            peak = fmaxf(peak,delta);
                            ++count;
                        }
                    }
                }
            }
        }
        printf("%d,%d,%d,%.9g,%.9g,%.9g\n",natural,spectral,count,splitPeak,linearPeak,displayPeak);
        if (splitPeak > 1e-5f || linearPeak > 1e-5f) return 1;
    }
}
