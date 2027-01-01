#pragma once
#include "filmlab_core.h"

namespace chroma {
// Names describe the supplied buffer, not the camera or monitor. Scene values
// are converted to the existing linear Rec.709 working basis exactly once.
enum class BufferSpace { Linear709, SRGB, ACEScctAP1, IntermediateDWG, ACES2065, Gamma24 };
struct ColourContext {
    BufferSpace space;
    static constexpr float middleGrey = .18f;
    static void decodeFilmInput(float *v,int transfer,bool signedCamera){
        if(transfer==9)filmlab::decodeWorking(v,7);
        else if(signedCamera && transfer>=filmlab::kFirstCameraSpace &&
                transfer<filmlab::kFirstCameraSpace+filmlab::kCameraSpaceCount)
            filmlab::decodeCameraSpace(v,v,transfer,true);
        else filmlab::decodeTransfer(v,v,3,transfer);
    }
    void decode(float *v) const {
        switch(space){
        case BufferSpace::Linear709: break;
        case BufferSpace::SRGB: filmlab::srgbToLinear(v,v,3);break;
        case BufferSpace::ACEScctAP1: filmlab::decodeWorking(v,5);break;
        case BufferSpace::IntermediateDWG: filmlab::decodeWorking(v,6);break;
        case BufferSpace::ACES2065: filmlab::decodeWorking(v,7);break;
        case BufferSpace::Gamma24:
            for(int i=0;i<3;++i)v[i]=copysignf(powf(fabsf(v[i]),2.4f),v[i]);
        }
    }
    void encode(float *v) const {
        switch(space){
        case BufferSpace::Linear709: break;
        case BufferSpace::SRGB: filmlab::linearToSrgb(v,v,3);break;
        case BufferSpace::ACEScctAP1: filmlab::encodeWorking(v,5);break;
        case BufferSpace::IntermediateDWG: filmlab::encodeWorking(v,6);break;
        case BufferSpace::ACES2065: filmlab::encodeWorking(v,7);break;
        case BufferSpace::Gamma24:
            for(int i=0;i<3;++i)v[i]=copysignf(powf(fabsf(v[i]),1.f/2.4f),v[i]);
        }
    }
    float encodedGrey(float stops=0) const {
        float g=middleGrey*exp2f(stops),v[]={g,g,g};
        encode(v);
        return v[1];
    }
};
enum class State { Active, Disabled, Locked, Hidden };
constexpr State availability(bool relevant,bool locked,bool enabled){
    return !relevant?State::Hidden:locked?State::Locked:enabled?State::Active:State::Disabled;
}
}
