#pragma once
#include "filmlab_core.h"
#include "filmlab_rows.h"
#include "filmlab_filmelements.h"
namespace filmlab {
#include "element_math.h"

// OFX supplies frame coordinates, including on fractional-rate timelines.
// Preserve the authored field at zero. The unsigned permutation is bijective
// over 32-bit frame indices, independent of render order, tiles and FPS.
inline int frameSeed(int base, double time) {
    const double f = std::fmod(std::floor(time), 4294967296.);
    unsigned int x = static_cast<unsigned int>(static_cast<long long>(f));
    x ^= x >> 16; x *= 0x7feb352du;
    x ^= x >> 15; x *= 0x846ca68bu;
    x ^= x >> 16;
    x ^= static_cast<unsigned int>(base);
    return x <= 0x7fffffffu ? int(x) : -1 - int(~x);
}

inline void animateGrain(Params &p, double time) {
    if (p.grain>0) p.seed=frameSeed(p.seed,time);
    if (!p.textureSync && p.prtGrain>0) p.prtSeed=frameSeed(p.prtSeed,time);
}

// Evaluate transport once per frame, independent of seek/render order.
inline ElementFrame prepareElements(const filmlab_filmelements::FilmElementsSettings &s,
                                    double time,double fps,bool freezeGrain=false) {
    ElementFrame e{};
    const auto &g=s.gateWeave;
    const auto &f=s.flicker;
    const auto &r=s.reframe;
    double seconds=time/fps;
    double phase=seconds*6.283185307179586*g.frequency+s.seed;
    float jitter=g.enabled?g.amount:0;
    float angle=(r.enabled?r.rotation:0)+jitter*.012f*std::sin(phase*.71);
    e.cosine=std::cos(angle*.01745329252f);
    e.sine=std::sin(angle*.01745329252f);
    e.zoom=r.enabled?r.scale:1.f;
    e.tx=(r.enabled?r.centreX:0)+jitter*(.72*std::sin(phase)+.28*std::sin(phase*2.31))/3840;
    e.ty=(r.enabled?r.centreY:0)+jitter*(.58*std::cos(phase*.93)+.42*std::sin(phase*1.71))/2160;
    e.ca=s.chromaticAberration.enabled?s.chromaticAberration.amount:0;
    e.direction=s.chromaticAberration.direction;
    e.lens=s.lensDistortion.enabled?s.lensDistortion.amount:0;
    e.edge=s.edgeBlur.enabled?s.edgeBlur.amount:0;
    e.radius=s.edgeBlur.radius;
    e.vignette=s.vignette.enabled?s.vignette.amount:0;
    e.vigCentreX=s.vignette.radialCentreX;e.vigCentreY=s.vignette.radialCentreY;
    e.vigRadius=s.vignette.radius;e.vigFeather=s.vignette.radialFeather;
    e.vigAspect=s.vignette.aspect;
    e.border=s.vignetteEdge.enabled?s.vignetteEdge.amount:0;
    phase=seconds*6.283185307179586*f.frequency+s.seed;
    e.light=f.enabled?std::exp2(f.amount*(.75*std::sin(phase)+.25*std::sin(phase*1.79))):1;
    e.spots=s.dirtSpots.enabled?s.dirtSpots.density:0;
    e.hair=s.dirtAndHair.enabled?s.dirtAndHair.density:0;
    e.size=s.dirtSpots.size;
    e.opacity=s.dirtSpots.contrast;
    e.seed=s.seed+31*int(std::fmod(std::floor(time/s.persistence),1000000.));
    if(s.grain.enabled) {
        e.grainAmount=s.grain.amount;
        e.grainSize=s.grain.size;
        e.grainDensity=s.grain.density;
        e.grainCorr=s.grain.correlation;
        e.grainSeed=freezeGrain ? s.grain.seed : frameSeed(s.grain.seed,time);
    }
    return e;
}
inline void applyElements(std::vector<float> &rgb,int w,int h,const ElementFrame &e) {
    std::vector<float> dest(rgb.size());
    auto pass=[&](int start,int end) {
        for(int y=start;y<end;++y) for(int x=0;x<w;++x)
            elementPixel(rgb.data(),dest.data(),w,h,x,y,e);
    };
    runRows(w,h,pass);
    rgb.swap(dest);
}
}
