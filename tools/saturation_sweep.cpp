// c++ -std=c++17 -O2 -Iofx/src tools/saturation_sweep.cpp -o build/saturation_sweep
// 250D / 2383, full mix, colour stages only. Input is scene-linear RGB.
#include "filmlab_core.h"
#include <cstdio>
#include <cmath>
#include <cstring>

// --details scans each 0.01 UI step. Hue is a diagnostic in signed Oklab,
// not a perceptual validation of extended RGB. Ignore near-neutral pairs.
struct Sample {
    float saturation, y;
    double hue, chroma;
};

static Sample measure(float sat, const float *q) {
    const double r = q[0], g = q[1], b = q[2];
    const double l = std::cbrt(.4122214708*r + .5363325363*g + .0514459929*b);
    const double m = std::cbrt(.2119034982*r + .6806995451*g + .1073969566*b);
    const double s = std::cbrt(.0883024619*r + .2817188376*g + .6299787005*b);
    const double a = 1.9779984951*l - 2.4285922050*m + .4505937099*s;
    const double bb = .0259040371*l + .7827717662*m - .8086757660*s;
    return {sat, .2126f*q[0]+.7152f*q[1]+.0722f*q[2],
            std::atan2(bb,a)*57.29577951308232, std::hypot(a,bb)};
}

struct Peak {
    int pairs = 0;
    double delta = -1;
    const float *rgb = nullptr;
    float push, trim, ev, coupling, light;
    Sample from{}, to{};

    void report(int natural, int spectral, int extended, const char *metric) const {
        printf("%d,%d,%d,%s,%d,%.9g,%.5g,%.5g,%.5g,%.5g,%.5g,%.5g,%.5g,%.5g,"
               "%.2f,%.2f,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g\n",
               natural,spectral,extended,metric,pairs,delta,rgb[0],rgb[1],rgb[2],
               push,trim,ev,coupling,light,from.saturation,to.saturation,
               from.y,to.y,from.hue,to.hue,from.chroma,to.chroma);
    }
};

int main(int argc, char **argv) {
    const bool details = argc == 2 && !std::strcmp(argv[1],"--details");
    if (argc != 1 && !details) {
        fprintf(stderr,"usage: %s [--details]\n",argv[0]);
        return 64;
    }
    using namespace filmlab;
    const auto &stock = kStocks[kStockPairs[2][0]];
    const float patches[][3] = {{0,0,0},{.18f,.18f,.18f},{1,1,1},{.5f,.25f,.12f},
        {.15f,.05f,.025f},{1,0,0},{0,1,0},{0,0,1},{-.5f,1.5f,0},{16,-4,32},{64,64,64}};
    if (details) puts("natural,spectral,extended,metric,pairs,peak,r,g,b,push,trim,ev,coupling,"
                      "printer_points,sat_from,sat_to,y_from,y_to,hue_from,hue_to,chroma_from,chroma_to");
    else puts("natural,spectral,samples,split_peak,linear_luma_peak,display_luma_peak");
    for (int natural : {0,1}) for (int spectral : {0,1}) {
        Peak luma[2]{}, hue[2]{};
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
                        auto project = [&](float sat) {
                            auto view = p;
                            view.extendedOutput = extended;
                            view.printSaturation = sat;
                            float q[] = {direct[0],direct[1],direct[2]};
                            projectPixel(q,view);
                            return measure(sat,q);
                        };
                        auto record = [&](Peak &peak, double delta, Sample from, Sample to) {
                            ++peak.pairs;
                            if (delta > peak.delta)
                                peak = {peak.pairs,delta,rgb,push,trim,ev,coupling,light,from,to};
                        };
                        const auto base = project(1);
                        Sample prev{};
                        for (int i=0; i<=200; i+=details ? 1 : 50) {
                            const auto curr = project(i/100.f);
                            float delta = fabsf(curr.y-base.y);
                            if (details) {
                                record(luma[extended],delta,base,curr);
                                if (prev.chroma >= .01 && curr.chroma >= .01) {
                                    double step = std::abs(std::remainder(curr.hue-prev.hue,360.));
                                    record(hue[extended],step,prev,curr);
                                }
                                prev = curr;
                            }
                            if (!std::isfinite(delta)) return 3;
                            auto &peak = extended ? linearPeak : displayPeak;
                            peak = fmaxf(peak,delta);
                            ++count;
                        }
                    }
                }
            }
        }
        if (details) {
            for (int extended : {0,1}) {
                if (!hue[extended].pairs) return 4;
                luma[extended].report(natural,spectral,extended,"luma_vs_unity");
                hue[extended].report(natural,spectral,extended,"hue_step_deg");
            }
        } else printf("%d,%d,%d,%.9g,%.9g,%.9g\n",natural,spectral,count,splitPeak,linearPeak,displayPeak);
        if (splitPeak > 1e-5f || linearPeak > 1e-5f) return 1;
    }
}
