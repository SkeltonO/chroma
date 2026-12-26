// c++ -std=c++17 -O2 -Iofx/src tools/split_probe.cpp -o build/split_probe
// Native CPU, 250D / 2383. All comparisons precede the timeline transfer.
// Keep the colour branch separate: the Print node only receives densities.
#include "filmlab_core.h"
#include <algorithm>
#include <cmath>
#include <vector>
#include <cstdio>
#include <cstdlib>

namespace {
using namespace filmlab;
using Frame = std::vector<float>;
constexpr int W = 23, H = 17;
const auto &stock = kStocks[kStockPairs[2][0]];

float difference(const Frame &a, const Frame &b) {
    float peak = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        if (!std::isfinite(a[i]) || !std::isfinite(b[i])) {
            std::fprintf(stderr, "Nonfinite channel at index %zu\n", i);
            std::exit(2);
        }
        peak = std::max(peak, std::abs(a[i]-b[i]));
    }
    return peak;
}

Frame chart() {
    Frame rgb(W*H*3);
    for (int y=0; y<H; ++y) for (int x=0; x<W; ++x) {
        const int i = (y*W+x)*3;
        rgb[i] = x < 5 ? -.15f : .012f*x;
        rgb[i+1] = y < 9 ? .02f : .35f;
        rgb[i+2] = (x+y)%2 ? .15f : .05f;
    }
    rgb[(H/2*W+W/2)*3] = 12;
    return rgb;
}

// Match the order used by the native OFX CPU wrapper on linear input.
Frame render(Frame rgb, const Params &p, const Calibration &cal, Frame *source = nullptr) {
    if (p.processingMode != kModePrintDevelopedDensity) {
        halation(rgb,H,W,.25f,.3f,3.f,false,p.halationWeights,p.negSpread);
        halation(rgb,H,W,.15f,.4f,5.f,false,p.lightWrapColour);
        applyMtf(rgb,H,W,p.mtfAcutance*p.mtfPressure,p.mtfSoftness*p.mtfPressure,p.mtfRadius);
    }
    for (int y=0; y<H; ++y) for (int x=0; x<W; ++x) {
        const int i = (y*W+x)*3;
        renderPixel(stock,cal,p,rgb[i],rgb[i+1],rgb[i+2],x+37,y+11,
                    &rgb[i],source ? &(*source)[i] : nullptr);
    }
    finishFrame(rgb,H,W,p,stock,source,false);
    return rgb;
}

bool probe(int natural, int spectral, int sync, int extended) {
    auto p = defaultParams();
    p.naturalV1 = natural;
    p.extendedOutput = extended;
    p.spectral = spectral;
    p.textureSync = sync;
    p.push = .75f;
    p.contrast = 1.2f;
    p.filmFilter[1] = .8f;
    p.wb[2] = 1.15f;
    p.exposure = .65f;
    p.grain = .4f;
    p.mtfAcutance = .28f;
    p.lightWrapColour[0] = 1.f;
    p.lightWrapColour[1] = .5f;
    p.lightWrapColour[2] = .25f;
    p.diffusionAmount = .2f;
    p.diffusionRadius = 3.f;
    p.prtGrain = .3f;
    p.prtHalationThreshold = .03f;
    p.prtHalationAmount = .3f;
    p.prtHalationRadius = 2.f;
    p.prtMtfAcutance = .3f;
    p.prtMtfRadius = 2.f;

    const auto input = chart();
    const auto cal = calibrate(stock,p.contrast,p.push);
    auto neg = p, print = p;
    neg.processingMode = kModeDevelopedDensity;
    print.processingMode = kModePrintDevelopedDensity;
    const auto full = render(input,p,cal);
    const auto density = render(input,neg,cal);
    const auto pair = render(density,print,cal);
    // A Print instance with independent negative-side calibration.
    auto defaultPrint = print;
    defaultPrint.contrast = 1.f;
    defaultPrint.push = 0.f;
    const auto independent = render(density,defaultPrint,
                                    calibrate(stock,defaultPrint.contrast,defaultPrint.push));
    auto dryPrint = print;
    dryPrint.prtHalationAmount = dryPrint.prtMtfAcutance = dryPrint.prtGrain = 0;
    const float texture = difference(pair,render(density,dryPrint,cal));
    const float split = difference(full,pair);
    const float drift = difference(full,independent);
    float mix = 0, gap = 0;
    for (float amount : {0.f,.25f,.5f,.75f}) {
        p.amount = neg.amount = print.amount = amount;
        Frame source(input.size()), expected(input.size());
        const auto combined = render(input,p,cal,&source);
        const auto isolated = render(render(input,neg,cal),print,cal);
        if (difference(isolated,pair) != 0) return false;
        for (size_t i=0; i<source.size(); ++i) {
            float v = (1-amount)*source[i] + amount*isolated[i];
            expected[i] = extended ? v : std::clamp(v,0.f,1.f);
        }
        mix = std::max(mix,difference(expected,combined));
        if (amount == .5f) gap = difference(isolated,combined);
    }
    std::printf("%d,%d,%d,%d,%.9g,%.9g,%.9g,%.9g,%.9g\n",
                natural,spectral,sync,extended,split,mix,gap,texture,drift);
    return split <= 1e-6f && mix <= 1e-6f && gap > 1e-4f &&
           (sync ? texture == 0 : texture > 1e-5f) && (!spectral || drift <= 1e-6f);
}
} // namespace

int main() {
    std::puts("natural,spectral,sync,extended,split_peak,branched_mix_peak,unbranched_half_gap,print_texture_delta,independent_calibration_delta");
    bool ok = true;
    for (int n : {0,1}) for (int s : {0,1}) for (int t : {0,1}) for (int e : {0,1})
        ok &= probe(n,s,t,e);
    return ok ? 0 : 1;
}
