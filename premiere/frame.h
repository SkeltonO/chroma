#pragma once
#include "element_frame.h"
#include "colour_context.h"
#include <cstdint>
#include <cstring>
#include <limits>

namespace chroma::premiere {
struct BGRA { float b,g,r,a; };
static_assert(sizeof(BGRA)==16);
enum class Alpha { straight, associated };
struct Clock {
    int64_t ticks, step, rate;
    // Use exact division even on negative preroll. step is nominal frame
    // duration, never the direction or interval between render requests.
    bool sample(double &frame, double &fps) const {
        if (step<=0 || rate<=0) return false;
        auto index=ticks/step - (ticks%step<0);
        if (index<INT32_MIN || index>INT32_MAX) return false;
        frame=double(index);
        fps=double(rate)/step;
        return true;
    }
};
using Settings=filmlab_filmelements::FilmElementsSettings;

// Full frame, first logical row, independent signed byte strides. Input and
// output must be disjoint or identical views. No implicit transfer function.
// Caller supplies pixels in the Film Elements processing domain.
template<class Pass>
inline bool convert(const void *src, ptrdiff_t inStride, void *dst, ptrdiff_t outStride,
                    int w,int h, Alpha alpha, Clock clock, bool bypass, ColourContext context, Pass pass,
                    std::vector<float> *coverage=nullptr) {
    if (!src || !dst || w<=0 || h<=0 || w>INT32_MAX/3/h ||
        (src==dst && inStride!=outStride)) return false;
    const ptrdiff_t bytes=ptrdiff_t(w)*sizeof(BGRA);
    auto valid=[&](ptrdiff_t s){
        auto limit=(PTRDIFF_MAX-bytes)/std::max(1,h-1);
        return s>=-limit && s<=limit && (s>=bytes || s<=-bytes);
    };
    if(!valid(inStride)||!valid(outStride))return false;
    auto input=[&](int y){return static_cast<const char*>(src)+y*inStride;};
    auto output=[&](int y){return static_cast<char*>(dst)+y*outStride;};
    if(bypass){
        if(src!=dst) for(int y=0;y<h;++y) std::memcpy(output(y),input(y),bytes);
        return true;
    }
    double frame,fps;
    if(!clock.sample(frame,fps))return false;

    std::vector<float> rgb(size_t(w)*h*3);
    if(coverage)coverage->resize(size_t(w)*h);
    auto read=[&](int first,int end){
        for(int y=first;y<end;++y)for(int x=0;x<w;++x){
            BGRA p;
            std::memcpy(&p,input(y)+x*sizeof p,sizeof p);
            if(coverage)(*coverage)[y*w+x]=p.a;
            auto *q=rgb.data()+3*(y*w+x);
            q[0]=p.r;q[1]=p.g;q[2]=p.b;
            if(alpha==Alpha::associated)
                for(int c=0;c<3;++c)q[c]=p.a>0?q[c]/p.a:0;
            context.decode(q);
        }
    };
    filmlab::runRows(w,h,read);
    pass(rgb,frame,fps);
    auto write=[&](int first,int end){
        for(int y=first;y<end;++y)for(int x=0;x<w;++x){
            BGRA p;
            std::memcpy(&p,input(y)+x*sizeof p,sizeof p);
            if(coverage)p.a=(*coverage)[y*w+x];
            float a=alpha==Alpha::associated?p.a:1.f;
            float *q=rgb.data()+3*(y*w+x);
            context.encode(q);
            p.r=q[0]*a;p.g=q[1]*a;p.b=q[2]*a;
            std::memcpy(output(y)+x*sizeof p,&p,sizeof p);
        }
    };
    filmlab::runRows(w,h,write);
    return true;
}
inline bool process(const void *src, ptrdiff_t inStride, void *dst, ptrdiff_t outStride,
                    int w,int h, Alpha alpha, Clock clock, const Settings &settings,
                    bool freeze, bool bypass=false, ColourContext context={BufferSpace::Linear709}) {
    if(settings.persistence<1)return false;
    return convert(src,inStride,dst,outStride,w,h,alpha,clock,bypass||settings.identity(),context,
        [&](auto &rgb,double frame,double fps){
            filmlab::applyElements(rgb,w,h,filmlab::prepareElements(settings,frame,fps,freeze));
        });
}
}
