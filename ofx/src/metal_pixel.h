#pragma once
#include "filmlab_core.h"
namespace filmlab {
bool metalPixels(float *, int width, int height, int x, int y, const FilmStock &,
                 const Calibration &, const Params &, bool finish = false, bool display = false);

// Fuse projection and encoding only when there is no intervening spatial pass.
inline bool canProjectOnMetal(const Params &p) {
    return (p.processingMode == 0 || p.processingMode == kModePrintDevelopedDensity) &&
           p.amount >= 1.f && p.digitalContrast == 1.f && p.diffusionAmount <= 0.f &&
           (p.textureSync || (p.prtHalationAmount <= 0.f && p.prtMtfAcutance == 0.f &&
                              p.prtMtfSoftness == 0.f));
}
}
