#pragma once
#include "frame.h"
#include "element_recipes.h"
#include "metal_pixel.h"
#include <string>
namespace chroma::premiere {
struct Look {
    const char *name;
    int preset;
    double contrast,saturation,grain,halation,diffusion,bleach,warmth,shoulder,shadows,density;
    int processingMode=0;
};
inline constexpr Look looks[]={
#include "factory_rows.inc"
};
template<class Rows> std::string menu(const Rows &list){
    std::string names="None";
    for(const auto &item:list){names+='|';names+=item.name;}
    return names;
}
struct Grade {
    filmlab::Params p=filmlab::defaultParams();
    int stock=kStockPairs[2][0];
    float halo=0;
    Settings elements;
    bool freeze=false;
    Grade(){
        p.naturalV1=1;p.skinBalance=.72f;p.naturalShoulder=.35f;p.shadowDetail=.65f;
        p.extendedOutput=1;p.grain=.2f;
    }
    void look(const Look &l){
        stock=kPresets[l.preset].stockIndex;
        p.contrast=l.contrast;p.printSaturation=l.saturation;p.grain=l.grain;
        halo=l.halation;p.diffusionAmount=l.diffusion;p.bleach=l.bleach;
        p.printer[0]=l.warmth;p.printer[2]=-l.warmth;
        p.naturalShoulder=l.shoulder;p.shadowDetail=l.shadows;
        p.printDensityTrim[0]=float(l.density);
        p.printDensityTrim[1]=float(l.density);
        p.printDensityTrim[2]=float(l.density);
    }
    void recipe(const chroma_recipes::Recipe &r,int w){
        auto &s=elements;
        s.chromaticAberration.enabled=r.ca!=0;s.chromaticAberration.amount=r.ca;
        s.chromaticAberration.direction=strstr(r.name,"Anamorphic")?.7f:0.f;
        s.edgeBlur.enabled=r.soft!=0;s.edgeBlur.amount=r.soft;s.edgeBlur.radius=2;
        s.vignette.enabled=r.falloff!=0;s.vignette.amount=r.falloff;
        s.vignette.radius=.75f;s.vignette.radialFeather=.5f;
        s.gateWeave.enabled=r.gate!=0;s.gateWeave.amount=r.gate;s.gateWeave.frequency=1.7f;
        s.flicker.enabled=r.flicker!=0;s.flicker.amount=r.flicker;s.flicker.frequency=3;
        s.dirtSpots.enabled=r.dust!=0;s.dirtSpots.density=r.dust;s.dirtSpots.size=1;s.dirtSpots.contrast=.65f;
        s.dirtAndHair.enabled=r.hair!=0;s.dirtAndHair.density=r.hair;
        if(r.grain>0){
            s.grain={float(r.grain),.8f*w/3840.f,1,.65f,p.seed,true};
            p.grain=0;
        }
        halo=r.halo;p.mtfSoftness=r.mtf;
    }
    void render(std::vector<float>& rgb,int w,int h,double frame,double fps)const{
        using namespace filmlab;
        auto params=p;
        if(!freeze)animateGrain(params,frame);
        const auto &film=kStocks[stock];
        const auto cal=calibrate(film,p.contrast,p.push,p.devFog,p.printDensityTrim[0],
                                 p.layerGamma,p.layerDmax,p.layerSpeed,p.developerCompetition,
                                 p.negToeScale,p.negShoulderScale,p.negDminOffset,
                                 p.prtToeScale,p.prtShoulderScale,p.prtDminOffset);
        if(film.monochrome && p.processingMode!=kModePrintDevelopedDensity)for(size_t i=0;i<rgb.size();i+=3)foldMono(film,rgb.data()+i);
        const bool active=!elements.identity();
        const auto prepared=active?prepareElements(elements,frame,fps,freeze):ElementFrame{};
        constexpr float threshold=.55f,radius=9.f;
#ifdef CHROMA_PREMIERE_METAL
        // Keep capture and grading on one device. A failed submission leaves rgb intact.
        if(size_t(w)*h>=65536){
            if(film.monochrome)for(auto &weight:params.halationWeights)weight=1.f;
            CapturePass capture{halo,threshold,radius,true,active?&prepared:nullptr};
            if(metalFrame(rgb.data(),w,h,0,0,film,cal,params,false,capture))return;
        }
#endif
        if(active)applyElements(rgb,w,h,prepared);
        if(halo>0)halation(rgb,h,w,halo,threshold,radius,film.monochrome,film.monochrome?nullptr:p.halationWeights);
        if(p.mtfSoftness>0)applyMtf(rgb,h,w,0,p.mtfSoftness,p.mtfRadius);
        auto rows=[&](int y0,int y1){
            for(int y=y0;y<y1;y++)for(int x=0;x<w;x++){
                auto q=rgb.data()+3*(y*w+x);
                renderPixel(film,cal,params,q[0],q[1],q[2],x,y,q,nullptr);
            }
        };
        runRows(w,h,rows);
        finishFrame(rgb,h,w,params,film,nullptr,false);
    }
};
}
