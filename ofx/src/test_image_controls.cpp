#include <cassert>
#include <cstdio>
#include "filmlab_ofx.cpp"

static void splitSelection() {
    for (float saturation : {0.f, .4f, 1.f, 1.8f})
    for (float rotation : {0.f, 71.f})
    for (float invert : {0.f, 1.f})
    for (float amount : {-1.f, .5f, 1.f}) {
        filmlab::LookDevParams p;
        p.saturation = saturation;
        p.rotation = rotation;
        p.split = .8f;
        p.splitMask = amount;
        p.splitInvert = invert;
        float grade[] = {1,0,0};
        filmlab::applyLookDev(grade,p);
        p.splitHighlight = 1;
        float mask[] = {1,0,0};
        filmlab::applyLookDev(mask,p);
        assert(mask[0] == mask[1] && mask[1] == mask[2]);
        assert(mask[0] >= 0 && mask[0] <= 1);
        if (!saturation && amount == 1) assert(std::abs(mask[0]-invert) < 2e-6f);
        // A manually weighted, unmasked split must reproduce the grade.
        p.splitHighlight = p.splitMask = p.splitInvert = 0;
        p.split *= mask[0];
        float reference[] = {1,0,0};
        filmlab::applyLookDev(reference,p);
        for (int c=0;c<3;++c) assert(std::abs(reference[c]-grade[c]) < 2e-6f);
    }
}

static void diffusion() {
    using namespace filmlab_diffusion;
    Frame input(129,129), output(1,1);
    for (auto &v : input.pixels) v = {0,0,0,1};
    input.at(64,64) = {8,8,8,1};
    Settings p;
    p.amount = 1;
    p.radius = 4;
    p.emphasis = 0;
    applyDiffusion(input,output,p);
    double energy = 0, variance = 0;
    for (int y=0;y<129;++y) for (int x=0;x<129;++x) {
        const float v = output.at(x,y)[0];
        assert(v >= 0 && std::abs(v-output.at(y,x)[0]) < 1e-6f);
        energy += v;
        variance += v*(x-64)*(x-64);
    }
    assert(std::abs(energy/8-1) < 1e-5);
    std::printf("Diffusion energy ratio %.8f, sigma %.5f px\n",energy/8,std::sqrt(variance/energy));
    for (int y=0;y<129;++y) for (int x=0;x<129;++x) {
        const float v = x >= 64 + (y-64)*.125f ? 1 : 0;
        input.at(x,y) = {v,v,v,1};
    }
    applyDiffusion(input,output,p);
    for (int y=16;y<113;++y) {
        for (int x=1;x<129;++x) assert(output.at(x,y)[0]+1e-6f >= output.at(x-1,y)[0]);
        const int edge = 64 + (y-64)/8;
        assert(output.at(edge-2,y)[0] > 0 && output.at(edge+2,y)[0] < 1);
    }
}

static void grain() {
    using namespace filmlab;
    constexpr int n = 512*512;
    double sum=0, square=0, next=0, channel=0;
    for (int y=0;y<512;++y) for (int x=0;x<512;++x) {
        auto sample = [&](int seed,int dx,int dy) {
            return grainSample(x,y,seed,1.f,dx,dy)*kNoiseScale;
        };
        const double v = sample(42,0,0);
        sum += v;
        square += v*v;
        next += v*sample(43,0,0);
        channel += v*sample(42,7919,104729);
    }
    std::printf("Grain mean %.6f, E[x²] %.6f, seed product %.6f, channel product %.6f\n",
                sum/n,square/n,next/n,channel/n);
    assert(std::abs(sum/n)<.01 && std::abs(square/n-1)<.01);
    assert(std::abs(next/n)<.01 && std::abs(channel/n)<.01);
}

int main() {
    splitSelection();
    diffusion();
    grain();
}
