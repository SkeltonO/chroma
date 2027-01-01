#include <string>
#include "frame.h"
#include <cassert>
#include <cstdio>
#include <set>
using namespace chroma::premiere;
int main(){
    // Same 1e-4 round-trip bound as test_controls.cpp. Tone operations
    // use linear grey even when the transported middle code differs.
    float worst=0;
    for(int n=0;n<6;n++){
        chroma::ColourContext ctx{chroma::BufferSpace(n)};
        for(int step=-6;step<=4;++step){
            const float code=ctx.encodedGrey(float(step));
            float v[]={code,code,code};
            ctx.decode(v);
            for(float c:v)worst=std::max(worst,std::abs(c-std::ldexp(.18f,step)));
        }
    }
    printf("six encodings grey sweep max abs %.9g\n",worst);
    assert(worst<1e-4f);
    constexpr int w=65,h=33,pitch=w+3;
    constexpr ptrdiff_t stride=pitch*sizeof(BGRA);
    std::vector<BGRA> src(pitch*h),out(src.size());
    std::vector<float> linear(w*h*3);
    for(int y=0;y<h;y++)for(int x=0;x<w;x++){
        float u=(x-8)/40.f,a=(y%3)*.5f;
        auto &p=src[(h-y-1)*pitch+x];
        p={u,.32f,.68f,a};
        auto q=linear.data()+3*(y*w+x);
        q[0]=p.r;q[1]=p.g;q[2]=p.b;
    }
    Settings s;
    auto render=[&](Clock t,bool freeze=false,bool bypass=false){
        assert(process(src.data()+(h-1)*pitch,-stride,out.data(),stride,w,h,
                       Alpha::straight,t,s,freeze,bypass));
        for(int y=0;y<h;y++)assert(out[y*pitch+w].a==-1);
        return std::string((char*)out.data(),out.size()*sizeof(BGRA));
    };
    for(auto &p:out)p.a=-1;
    auto neutral=render({0,0,0});
    for(int y=0;y<h;y++)assert(!memcmp(&out[y*pitch],&src[(h-1-y)*pitch],w*sizeof(BGRA)));
    s.grain.enabled=true;s.grain.amount=.25f;s.grain.seed=37;
    assert(render({0,0,0},false,true)==neutral);
    const auto zero=render({0,1,24});
    assert(zero!=neutral);
    for(auto rate:{24000,24,25,30000,30,50,60}){
        int step=rate>1000?1001:1;
        std::set<std::string> seen;
        for(int i=119;i>=0;--i){
            Clock t{int64_t(i)*step,step,rate};
            auto a=render(t);
            assert(seen.insert(a).second);
            auto ref=linear;
            filmlab::applyElements(ref,w,h,filmlab::prepareElements(s,i,double(rate)/step,false));
            for(int y=0;y<h;y++)for(int x=0;x<w;x++){
                auto q=ref.data()+3*(y*w+x);
                const BGRA expected{q[2],q[1],q[0],src[(h-y-1)*pitch+x].a};
                assert(!memcmp(&expected,&out[y*pitch+x],sizeof expected));
            }
            assert(render(t,true)==zero && render(t)==a);
        }
    }
    assert(render({-1,1001,24000})==render({-1001,1001,24000}));
    assert(render({-1,1001,24000})!=zero);
    assert(!process(src.data(),stride,out.data(),stride,w,h,Alpha::straight,{0,0,24},s,false));
    assert(!process(src.data(),1,out.data(),stride,w,h,Alpha::straight,{0,1,24},s,false));
    BGRA p{.25f,.125f,.375f,.5f},q{.5f,.25f,.75f,1.f};
    for(auto *v:{&p,&q})assert(process(v,16,v,16,1,1,Alpha::associated,{0,1,24},s,false));
    assert(p.a==.5f && p.r*2==q.r && p.g*2==q.g && p.b*2==q.b);
    puts("7 rates x 120 frames: exact shared CPU match, freeze, restore, reverse, alpha and strides passed");
}
