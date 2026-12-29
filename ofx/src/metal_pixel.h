#pragma once
#include "filmlab_core.h"
namespace filmlab {
bool metalPixels(float *, int width, int height, int x, int y, const FilmStock &,
                 const Calibration &, const Params &, bool finish = false, bool display = false);

// FinishFrame on GPU: projectPixel + blend + linearToSrgb per pixel.
// Runs after metalPixels(fuse=false) to keep the tail of the pipeline on GPU.
// Falls back to CPU finishFrame() if Metal is unavailable or parameters
// are unsupported (chromaExpansion, naturalV1).
bool metalFinishFrame(float *, int width, int height, const Params &,
                      const float *source = nullptr, bool display = false);

// Fuse projection and encoding only when there is no intervening spatial pass.
inline bool canProjectOnMetal(const Params &p) {
    return (p.processingMode == 0 || p.processingMode == kModePrintDevelopedDensity) &&
           p.digitalContrast == 1.f && p.diffusionAmount <= 0.f &&
           (p.textureSync || (p.prtHalationAmount <= 0.f && p.prtMtfAcutance == 0.f &&
                              p.prtMtfSoftness == 0.f));
}
}
