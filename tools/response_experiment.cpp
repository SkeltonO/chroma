// Offline only. c++ -O2 -std=c++17 -Iofx/src tools/response_experiment.cpp -o build/resume/response_experiment
// Probe one possible control law, not approved ranges or calibration. No host wiring.
#include "filmlab_core.h"
#include <array>
#include <cmath>
#include <cstdio>

namespace {
using RGB = std::array<float,3>;
using namespace filmlab;
struct Lab { double l, c, h; };

// Only measure bounded Natural display output in linear Rec.709, before OETF.
Lab oklab(const RGB &q) {
    const double r=q[0], g=q[1], b=q[2];
    const double l=std::cbrt(.4122214708*r + .5363325363*g + .0514459929*b);
    const double m=std::cbrt(.2119034982*r + .6806995451*g + .1073969566*b);
    const double s=std::cbrt(.0883024619*r + .2817188376*g + .6299787005*b);
    const double a=1.9779984951*l - 2.4285922050*m + .4505937099*s;
    const double bb=.0259040371*l + .7827717662*m - .8086757660*s;
    return {.2104542553*l+.793617785*m-.0040720468*s,
            std::hypot(a,bb),std::atan2(bb,a)*57.29577951308232};
}

double luma(const RGB &q) { return .2126*q[0] + .7152*q[1] + .0722*q[2]; }

struct Mode { const char *name; double resistance; bool densityAware, soften; };
// Unrestricted deliberately retains the unresisted projection control. Baseline
// uses the same extrapolated 2..4 range for comparison outside the current UI.
constexpr Mode modes[] = {{"baseline",0,false,false},{"perceptual_only",4,false,false},
                          {"density_no_soft_fit",4,true,false},
                          {"photographic",4,true,true},{"extended",1,true,true},
                          {"unrestricted",0,true,false}};

// Relative negative density in OD units, centred once in both RGB and DNS.
// A one-OD departure is the half-response point of this trial weight.
double densityWeight(const RGB &density, const Calibration &cal, bool spectral) {
    double squares=0;
    for (int c=0;c<3;++c) {
        double d=density[c]-(spectral ? 0 : cal.midDensity[c]);
        squares+=d*d;
    }
    return squares/(3+squares);
}

// Modulate the existing projection control only. At and below unity keep the
// original path. Above unity the derivative is 1/sqrt(1+k*x), always positive.
// C=0.10 is an experimental Oklab pivot. More density departure increases
// resistance without adding a second gamut transform or altering exposure.
double response(double sat, Mode mode, double chroma, double density) {
    if (sat<=1 || mode.resistance==0) return sat;
    const double k=mode.resistance*chroma/(chroma+.10)*(1+(mode.densityAware ? density : 0));
    const double x=sat-1;
    return 1+2*x/(1+std::sqrt(1+k*x));
}

// With the neutral Natural skin and shadow trims, display chroma moves along
// a constant-Y ray. Estimate the remaining gain before it hits the unit cube.
// A pixel on the boundary already has no room at fixed hue and luminance.
double roomAtUnity(const RGB &q) {
    const double y=luma(q);
    double room=INFINITY;
    for (const double v : q) {
        if (v>y) room=std::min(room,(1-v)/(v-y));
        if (v<y) room=std::min(room,v/(y-v));
    }
    return room;
}

// Trial soft approach to that boundary for resisted modes. Unrestricted
// retains existing display handling. Keep the unbounded creative gain separate.
double displayGain(double gain, Mode mode, double room) {
    if (gain<=1 || !mode.soften || room<=0) return gain;
    const double x=gain-1;
    return 1+x/(1+x/room);
}

struct Stats {
    int matched=0;
    double matchedSat=0;
    int samples=0, huePairs=0, eligible=0, flat=0, withRoom=0, flatWithRoom=0;
    double outside=0, maxY=0, maxL=0, maxHue=0, maxStep=0, minSlope=1, gain=0, neutral=0;
};

RGB project(RGB q, Params p, float saturation) {
    p.printSaturation=saturation;
    projectPixel(q.data(),p);
    return q;
}

double span(const RGB &q) {
    return *std::max_element(q.begin(),q.end())-*std::min_element(q.begin(),q.end());
}
} // namespace

int main() {
    using namespace filmlab;
    const RGB patches[]={{0,0,0},{.18f,.18f,.18f},{1,1,1},{.5f,.25f,.12f},
        {.15f,.05f,.025f},{1,0,0},{0,1,0},{0,0,1},{-.5f,1.5f,0},{16,-4,32},{64,64,64}};
    const auto &stock=kStocks[kStockPairs[2][0]];
    puts("spectral,mode,samples,neutral_span_max,outside_cube_max,y_drift_max,L_drift_max,hue_drift_deg_max,"
         "hue_step_deg_max,hue_pairs,min_control_slope,eligible,flat_last_step,room_ge_5pct,flat_with_room,mean_C_gain_at_4,reached_C_plus_01,mean_sat_to_C_plus_01");
    for (int spectral : {0,1}) for (const auto &mode : modes) {
        Stats stats;
        // The film chain can introduce a cast, so inject neutral ramps at projection too.
        for (float y : {-.1f,0.f,1e-7f,.18f,1.f,64.f}) {
            auto p=defaultParams();
            p.naturalV1=1;
            p.spectral=spectral;
            for (int i=0;i<=400;++i) {
                const auto q=project({y,y,y},p,response(i/100.,mode,0,.5));
                stats.neutral=std::max(stats.neutral,span(q));
            }
        }
        for (float push : {-3.f,0.f,3.f}) for (float trim : {-.4f,0.f,.4f}) {
            auto p=defaultParams();
            p.naturalV1=1;
            p.spectral=spectral;
            p.push=push;
            p.printDensityTrim=trim;
            const auto cal=calibrate(stock,p.contrast,push,p.devFog,trim);
            for (float ev : {-4.f,0.f,4.f}) for (float coupling : {0.f,1.f,2.f})
            for (float light : {13.f,25.f,37.f}) {
                p.exposure=ev;
                p.saturation=coupling;
                for (auto &point : p.printerPoints) point=light;
                auto neg=p;
                neg.processingMode=kModeDevelopedDensity;
                for (const auto &rgb : patches) {
                    RGB density{}, raw{};
                    renderPixel(stock,cal,neg,rgb[0],rgb[1],rgb[2],0,0,density.data());
                    printDevelopedDensity(stock,cal,p,density.data(),0,0,raw.data());
                    const auto base=project(raw,p,1);
                    const auto lab=oklab(base);
                    const double room=roomAtUnity(base);
                    const auto weight=densityWeight(density,cal,spectral);
                    double previousGain=0;
                    Lab prev{};
                    bool reached=false;
                    for (int i=0;i<=400;++i) {
                        const float gain=response(i/100.,mode,lab.c,weight);
                        if (!std::isfinite(gain) || (i && gain<=previousGain)) return 1;
                        if (i) stats.minSlope=std::min(stats.minSlope,100*(gain-previousGain));
                        previousGain=gain;
                        const auto q=project(raw,p,displayGain(gain,mode,room));
                        for (double v : q) {
                            if (!std::isfinite(v)) return 2;
                            stats.outside=std::max(stats.outside,std::max(-v,v-1));
                        }
                        if (i==100 && q!=base) return 3;
                        // A stock may tint grey. Check projected neutrals and zero saturation
                        // separately from the stock's intended response to neutral input.
                        if (!i || span(raw)==0) stats.neutral=std::max(stats.neutral,span(q));
                        const auto now=oklab(q);
                        stats.maxY=std::max(stats.maxY,std::abs(luma(q)-luma(base)));
                        stats.maxL=std::max(stats.maxL,std::abs(now.l-lab.l));
                        if (now.c>=.01 && lab.c>=.01)
                            stats.maxHue=std::max(stats.maxHue,std::abs(std::remainder(now.h-lab.h,360.)));
                        if (now.c>=.01 && prev.c>=.01) {
                            ++stats.huePairs;
                            stats.maxStep=std::max(stats.maxStep,std::abs(std::remainder(now.h-prev.h,360.)));
                        }
                        // First slider value reaching a common chroma increment.
                        // Compare coverage too, since some trajectories cannot reach it.
                        if (i>100 && !reached && lab.c>=.01 && now.c>=lab.c+.01) {
                            ++stats.matched;
                            stats.matchedSat+=i/100.;
                            reached=true;
                        }
                        if (i==400 && lab.c>=.01) {
                            ++stats.eligible;
                            stats.gain+=now.c-lab.c;
                            const bool flat=std::abs(now.c-prev.c)<1e-6;
                            if (flat) ++stats.flat;
                            if (room>=.05) {
                                ++stats.withRoom;
                                if (flat) ++stats.flatWithRoom;
                            }
                        }
                        prev=now;
                        ++stats.samples;
                    }
                }
            }
        }
        if (!stats.matched || !stats.eligible || !stats.huePairs || stats.outside>1e-6 || stats.neutral>1e-6 || stats.maxY>2e-6) return 4;
        printf("%d,%s,%d,%.9g,%.9g,%.9g,%.9g,%.9g,%.9g,%d,%.9g,%d,%d,%d,%d,%.9g,%d,%.9g\n",
               spectral,mode.name,stats.samples,stats.neutral,stats.outside,stats.maxY,stats.maxL,
               stats.maxHue,stats.maxStep,stats.huePairs,stats.minSlope,stats.eligible,
               stats.flat,stats.withRoom,stats.flatWithRoom,stats.gain/stats.eligible,
               stats.matched,stats.matchedSat/stats.matched);
    }
}
