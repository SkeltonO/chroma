#pragma once

namespace filmlab {
// Synchronous. kernel holds 2*radius+1 normalized weights. On failure the
// input remains intact so the caller can perform the identical CPU pass.
bool metalBlur(float *data, int h, int w, const float *kernel, int radius);
}
