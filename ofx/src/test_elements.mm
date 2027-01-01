#include "metal_pixel.h"
#include "element_frame.h"
#include <cstdio>
#include <cassert>
using namespace filmlab;
using namespace filmlab_filmelements;

static void check(int n,int w,int h) {
    FilmElementsSettings s;
    auto p=defaultParams();
    p.grain=0;p.naturalV1=1;p.naturalShoulder=.35f;p.skinBalance=.72f;p.shadowDetail=.65f;
    auto &stock=kStocks[0];
    auto cal=calibrate(stock,1,0);
    bool all=n==14;
    auto active=[&](int j){return n==j || all;};
    s.chromaticAberration.enabled=active(1);s.chromaticAberration.amount=14;s.chromaticAberration.direction=.7f;
    s.dirtAndHair.enabled=active(2);s.dirtAndHair.density=.85f;
    s.dirtSpots.enabled=active(3);s.dirtSpots.density=.8f;s.dirtSpots.size=3;
    s.edgeBlur.enabled=active(4);s.edgeBlur.amount=1;s.edgeBlur.radius=8;
    s.flicker.enabled=active(5);s.flicker.amount=.35f;
    s.gateWeave.enabled=active(6);s.gateWeave.amount=30;
    if(active(7))p.grain=.35f;
    CapturePass pass{active(8)?.36f:0.f,.4f,4.f,true};
    s.lensDistortion.enabled=active(9);s.lensDistortion.amount=-.28f;
    if(active(10))p.mtfSoftness=.5f;
    s.reframe.enabled=active(11);s.reframe.rotation=17;s.reframe.scale=.75f;s.reframe.centreY=.05f;
    s.vignetteEdge.enabled=active(12);s.vignetteEdge.amount=2;
    s.vignette.enabled=active(13);s.vignette.amount=1;
    if(n==15)p.lightResponse=1;
    s.grain.enabled=active(16);s.grain.amount=.8f;s.grain.size=1.6f;
    s.grain.density=.8f;s.grain.correlation=.65f;s.grain.seed=3;
    if(all){p.textureSync=0;p.diffusionAmount=.12f;p.diffusionRadius=8;p.prtHalationAmount=.23f;p.prtMtfSoftness=.15f;}
    auto e=prepareElements(s,15,24);
    if(!s.identity()) pass.elements=&e;
    std::vector<float> src(3*w*h);
    for(int i=0;i<int(src.size());++i)src[i]=float(i*67%241-20)/155.f;
    auto a=src,b=src,c=src,base=src;
    auto clean=defaultParams();clean.naturalV1=1;clean.naturalShoulder=.35f;clean.skinBalance=.72f;clean.shadowDetail=.65f;clean.grain=0;
    assert(metalFrame(base.data(),w,h,0,0,stock,cal,clean,false));
    auto render=[&](std::vector<float> &v) {assert(metalFrame(v.data(),w,h,0,0,stock,cal,p,false,pass));};
    render(a);
    auto mapped=pass;
    int calls=0;
    mapped.decode=[&](float *data){++calls;std::copy(src.begin(),src.end(),data);return true;};
    mapped.output=[&](const float *data){++calls;assert(std::equal(a.begin(),a.end(),data));};
    assert(metalFrame(nullptr,w,h,0,0,stock,cal,p,false,mapped) && calls==2);
    mapped.decode=[](float*){return false;};
    assert(!metalFrame(nullptr,w,h,0,0,stock,cal,p,false,mapped) && calls==2);
    if(pass.elements) applyElements(b,w,h,e);
    halation(b,h,w,pass.amount,pass.threshold,pass.radius,false,p.halationWeights,p.negSpread);
    applyMtf(b,h,w,p.mtfAcutance,p.mtfSoftness,p.mtfRadius);
    for(int i=0;i<w*h;++i) {
        auto q=&b[i*3];renderPixel(stock,cal,p,q[0],q[1],q[2],i%w,i/w,q);
    }
    finishFrame(b,h,w,p,stock,nullptr,false);
    float err=0,delta=0;
    for(size_t i=0;i<a.size();++i) {
        assert(std::isfinite(a[i]) && std::isfinite(b[i]));
        err=std::max(err,fabsf(a[i]-b[i]));delta=std::max(delta,fabsf(a[i]-base[i]));
    }
    printf("effect %d %dx%d max_error %.8g delta %.8g\n",n,w,h,err,delta);fflush(stdout);
    assert(err<=5.e-4f);
    if(w>1) assert(n==0?delta==0:delta>0);
    if(n==2 || n==3 || n==5 || n==6 || all) {
        e=prepareElements(s,22,24);render(c);if(w>1)assert(a!=c);
        e=prepareElements(s,15,24);c=src;render(c);assert(a==c);
    }
}
// Exercise all three grain sources on a completely still input. Freeze is
// intentionally independent of transport, flicker and contamination.
static void temporal(int mode) {
    constexpr int w=192,h=96;
    auto &stock=kStocks[0];auto cal=calibrate(stock,1,0);
    std::vector<float> src(w*h*3);
    for(int i=0;i<w*h;++i)for(int c=0;c<3;c++)src[i*3+c]=.1f+.4f*(i%w/(w/3));
    auto frame=[&](double t,bool freeze=false) {
        auto p=defaultParams();p.textureSync=0;
        p.grain=mode==0?.4f:0;p.prtGrain=mode==1?.4f:0;
        p.seed=5;p.prtSeed=17;
        if(!freeze)animateGrain(p,t);
        FilmElementsSettings s;s.grain.enabled=mode==2;
        s.grain.amount=.4f;s.grain.size=.8f;s.grain.density=1;s.grain.correlation=.65f;s.grain.seed=5;
        auto e=prepareElements(s,t,24000./1001,freeze);
        CapturePass pass{0,.4f,4.f,true};if(mode==2)pass.elements=&e;
        auto out=src;
        assert(metalFrame(out.data(),w,h,0,0,stock,cal,p,false,pass));
        if(t==24){
            auto ref=src;
            if(mode==2)applyElements(ref,w,h,e);
            for(int i=0;i<w*h;i++){
                auto q=ref.data()+3*i;
                renderPixel(stock,cal,p,q[0],q[1],q[2],i%w,i/w,q);
            }
            finishFrame(ref,h,w,p,stock,nullptr,false);
            float err=0;
            for(size_t i=0;i<ref.size();++i)err=std::max(err,fabsf(ref[i]-out[i]));
            printf("grain source %d CPU/Metal max %.9g\n",mode,err);assert(err<=5e-4f);
        }
        return out;
    };
    auto first=frame(0),prev=first;
    double low=1,high=0;
    for(int i=1;i<120;i++){
        auto next=frame(i);
        double ss=0;
        for(size_t j=0;j<next.size();j++){double d=next[j]-prev[j];ss+=d*d;}
        double rms=sqrt(ss/next.size());assert(rms>0 && next!=first);
        low=std::min(low,rms);high=std::max(high,rms);
        if(i==1||i==2||i==12||i==24||i==48||i==72||i==119)
            assert(next==frame(i+.25));
        prev=next;
    }
    assert(first==frame(0) && first==frame(119,true));
    assert(frame(-1)!=first && frame(-1)==frame(-.5));
    assert(frame(86400)!=first && frame(86400)==frame(86400.75));
    printf("source %d adjacent RMS %.9g..%.9g\n",mode,low,high);
}

int main(){
    for(int mode=0;mode<3;mode++)temporal(mode);
    for(int i=0;i<=16;++i)check(i,257,149);
    check(14,1,1);check(14,641,359);
}
