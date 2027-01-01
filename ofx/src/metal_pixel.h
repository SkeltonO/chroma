#pragma once
#include <functional>
#include "filmlab_core.h"
namespace filmlab {
bool metalPixels(float *, int width, int height, int x, int y, const FilmStock &,
                 const Calibration &, const Params &, bool finish = false, bool display = false);

struct ElementFrame;
struct CapturePass {
    float amount=0, threshold=0, radius=0;
    bool active=false;
    const ElementFrame *elements=nullptr;
    // Synchronous callbacks. The pool owns storage until the writer returns.
    std::function<bool(float*)> decode;
    std::function<void(const float*)> output;
};
// Receives decoded frame pixels. Failure leaves host memory unchanged.
bool metalFrame(float *, int width, int height, int x, int y, const FilmStock &,
                const Calibration &, const Params &, bool display, CapturePass capture = {});

// Fuse projection and encoding only when there is no intervening spatial pass.
inline bool canProjectOnMetal(const Params &p) {
    return (p.processingMode == 0 || p.processingMode == kModePrintDevelopedDensity) &&
           p.digitalContrast == 1.f && p.diffusionAmount <= 0.f &&
           (p.textureSync || (p.prtHalationAmount <= 0.f && p.prtMtfAcutance == 0.f &&
                              p.prtMtfSoftness == 0.f));
}
}
