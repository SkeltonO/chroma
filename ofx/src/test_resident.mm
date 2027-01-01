#include "metal_pixel.h"
#include <cstdio>
#include <future>
using namespace filmlab;

static int compare(int test) {
    int w=127,h=83;
    std::vector<float> a(w*h*3);
    for(int i=0;i<int(a.size());++i) a[i]=float((i*83)%1301-90)/401;
    auto b=a;
    auto p=defaultParams();
    const auto &stock=kStocks[test%3];
    auto cal=calibrate(stock,1,0);
    p.naturalV1=test%2;
    p.naturalShoulder=.35f;p.skinBalance=.72f;p.shadowDetail=.65f;
    p.textureSync=test==4;
    p.prtHalationAmount=.17f;p.prtHalationThreshold=.25f;p.prtHalationRadius=3;
    p.prtMtfAcutance=.2f;p.prtMtfSoftness=.06f;
    p.diffusionAmount=.24f;p.diffusionRadius=5;
    p.printSpread[1]=test==1?.4f:0;
    p.chromaExpansion=.12f;p.outputBlack=.01f;p.blueYellow=.05f;
    p.grain=.13f;p.mtfAcutance=.3f;p.mtfSoftness=.1f;
    p.lightWrapAmount=.06f;p.lightWrapRadius=4;
    if(test==1) p.amount=.4f;
    if(test==2) p.amount=0.f;
    std::vector<float> source(b.size());
    bool display=test%3!=1;
    if(!metalFrame(a.data(),w,h,3,7,stock,cal,p,display,{.12f,.45f,5,true}))return 2;
    halation(b,h,w,.12f,.45f,5,stock.monochrome,p.halationWeights,p.negSpread);
    halation(b,h,w,p.lightWrapAmount,p.lightWrapThreshold,p.lightWrapRadius,stock.monochrome,p.lightWrapColour);
    applyMtf(b,h,w,p.mtfAcutance,p.mtfSoftness,p.mtfRadius);
    for(int i=0;i<w*h;i++) {
        float *q=b.data()+i*3;
        renderPixel(stock,cal,p,q[0],q[1],q[2],i%w+3,i/w+7,q,source.data()+i*3);
    }
    finishFrame(b,h,w,p,stock,&source,display);
    float e=0;
    for(size_t i=0;i<a.size();i++) {
        if(!std::isfinite(a[i]) || !std::isfinite(b[i]))return 3;
        e=std::max(e,fabsf(a[i]-b[i]));
    }
    printf("resident %d max error %.8g\n",test,e);
    p.processingMode=1;
    auto orig=a;
    if(metalFrame(a.data(),w,h,0,0,stock,cal,p,true)||a!=orig)return 4;
    return e>5e-4f;
}
int main(){
    int failed=0;
    for(int i=0;i<6;i+=2){
        auto job=std::async(std::launch::async,compare,i);
        failed|=compare(i+1);
        failed|=job.get();
    }
    return failed;
}
