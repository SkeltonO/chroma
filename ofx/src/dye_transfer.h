#pragma once
#include <algorithm>
#include <cmath>

namespace chroma {
namespace dye_detail {
// Opt-in model. Input is decoded linear Rec.709, output is relative linear
// print transmittance. Process III: two separations and two transfer matrices.
// Process IV: green separation plus red / blue bipack and three matrices.
// Documented architecture: filmcolors.org/timeline-entry/1300/ and /1301/.
// US2387914A describes matrix-to-blank transfer. No measured historical dye
// spectra or filter curves are implied. RGB inputs cannot recover metamerism.
//
// Capture weights are the existing CHROMA estimates. Record slopes, capacity,
// uptake and band absorptions below are creative approximations. Derived:
// each row sums to unity, process white divides out uniform film support/fog,
// and middle grey fixes the offset of the bounded log-exposure curve.
template<class T>
inline T relief(T logExposure,T slope,T capacity) {
    constexpr T greyDensity=T(0.7447274948966939); // -log10(.18)
    return capacity/(T(1)+(capacity/greyDensity-T(1))*std::exp(slope*logExposure));
}

template<class T>
inline void printRecords(T *v,bool two) {
    const T dye[]={v[0],v[1],two?T(0):v[2]};
    // Two effective bands per output channel, equal white-normalised weights.
    // Sum optical densities first, then integrate transmitted light. This is
    // a six-band surrogate, not a CIE observer or recovered spectral negative.
    constexpr T absorptions[2][6][3]={
        {{T(.91),T(.071),T(.019)},{T(.984),T(.011),T(.005)},
         {T(.078),T(.896),T(.026)},{T(.016),T(.936),T(.048)},
         {T(.028),T(.091),T(.881)},{T(.008),T(.033),T(.959)}},
        {{T(.90),T(.10),0},{T(.98),T(.02),0},
         {T(.39),T(.61),0},{T(.21),T(.79),0},
         {T(.16),T(.84),0},{T(.08),T(.92),0}}
    };
    T band[6];
    for(int k=0;k<6;++k){
        const T d=absorptions[two][k][0]*dye[0]+absorptions[two][k][1]*dye[1]+absorptions[two][k][2]*dye[2];
        band[k]=std::exp(T(-2.302585092994045684)*d);
    }
    for(int c=0;c<3;++c)v[c]=(band[2*c]+band[2*c+1])*T(.5);
}
template<class T>
inline void developRecords(T *v,bool two,T contrast,T red=T(1),T green=T(1),T blue=T(1)) {
    const T r=v[0], g=v[1], b=v[2];
    T record[3]{};
    if(two){
        record[0]=T(.80)*r+T(.19)*g+T(.01)*b;
        record[1]=T(.02)*r+T(.62)*g+T(.36)*b;
    }else{
        record[0]=T(.945)*r+T(.05)*g+T(.005)*b;
        record[1]=T(.035)*r+T(.935)*g+T(.03)*b;
        record[2]=T(.01)*r+T(.065)*g+T(.925)*b;
    }
    record[0]*=red; record[1]*=green; record[2]*=blue;
    // The timing reference uses only the captured records. In particular,
    // the two-record process must not leak a third colour through luminance.
    const T mean=two ? T(.30)*record[0]+T(.70)*record[1] :
                       T(.21)*record[0]+T(.72)*record[1]+T(.07)*record[2];
    const T gain=std::clamp(contrast,T(.05),T(8));
    const T reference=gain*(std::log(std::max(mean,T(1e-10)))-T(-1.7147984280919266));
    const T neutral=relief(reference,T(.91),T(2.65));
    T dye[3]{};
    // Match each record to the neutral aim at the same exposure. Subtract
    // before adding the aim to retain neutral tracking through toe/shoulder.
    const T slopes[]={T(.89),two?T(.95):T(.93),T(.86)};
    const T caps[]={T(2.62),T(2.72),T(2.52)};
    for(int i=0;i<(two?2:3);++i){
        const T capacity=caps[i];
        const T d=relief(gain*(std::log(std::max(record[i],T(1e-10)))-T(-1.7147984280919266)),slopes[i],capacity);
        const T balance=relief(reference,slopes[i],capacity);
        dye[i]=std::clamp(neutral+(d-balance),T(0),T(2.75));
    }
    for(int c=0;c<3;++c)v[c]=dye[c];
}

template<class T>
inline void transfer(T *v,bool two,T contrast,T red=T(1),T green=T(1),T blue=T(1)) {
    developRecords(v,two,contrast,red,green,blue);
    printRecords(v,two);
}
} // namespace dye_detail

using dye_detail::developRecords;
using dye_detail::printRecords;
inline void dyeTransfer(float *rgb,bool two,float contrast,float red=1,float green=1,float blue=1) {
    dye_detail::transfer(rgb,two,contrast,red,green,blue);
}
} // namespace chroma
