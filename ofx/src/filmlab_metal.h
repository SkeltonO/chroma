#pragma once

namespace filmlab {
// Synchronous. kernel holds 2*radius+1 normalized weights. On failure the
// input remains intact so the caller can perform the identical CPU pass.
bool metalBlur(float *data, int h, int w, const float *kernel, int radius);

// GPU halation: threshold-based per-channel bloom. Mathematically equivalent
// to filmlab::halation() in ofx/src/filmlab_core.h. On failure the caller
// falls back to the CPU implementation. Uses persistent pipeline state and
// buffer pool for reuse across frames.
bool gpuHalation(float *rgb, int h, int w, float amount, float threshold,
                 float radius, bool mono, const float *weights,
                 const float *spread);

// GPU diffusion: optical diffusion blur mixed back into image.
// Mathematically equivalent to the diffusion block in filmlab::finishFrame().
// On failure the caller falls back to the CPU implementation.
bool gpuDiffusion(float *rgb, int h, int w, float amount, float radius,
                  bool mono);

// GPU MTF: luminance-based modulation transfer function.
// Mathematically equivalent to filmlab::applyMtf() in ofx/src/filmlab_core.h.
// On failure the caller falls back to the CPU implementation.
bool gpuMtf(float *rgb, int h, int w, float acutance, float softness,
            float radius);
}
