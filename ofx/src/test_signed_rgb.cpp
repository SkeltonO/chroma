// Signed RGB round-trip through decodeCameraSpace (acescct decode + wide-gamut
// camera matrix). Verifies the P0 signed-input fix at the input-decode stage:
// a negative camera value survives the signed path and is clamped to zero in
// the legacy path; an all-positive signal is unaffected by the flag.
//
// Compile:
//   clang++ -std=c++17 -I ofx/include -I ofx/src ofx/src/test_signed_rgb.cpp -o test_signed_rgb
//
#include <cmath>
#include <cstdio>

#include "filmlab_core.h"

int main() {
    using namespace filmlab;

    // One negative channel, two mid-grey channels. kFirstCameraSpace uses the
    // acescct transfer and the first wide-gamut camera matrix.
    const float in[] = {-0.1f, 0.5f, 0.5f};
    float legacy[3], signedRgb[3];

    decodeCameraSpace(in, legacy, kFirstCameraSpace);          // signedInput = false
    decodeCameraSpace(in, signedRgb, kFirstCameraSpace, true); // signedInput = true

    // Legacy clamps negative input to 0 before the acescct decode.
    if (legacy[0] != 0.0f) {
        std::fprintf(stderr,
                     "FAIL: legacy did not clamp negative input (got %g)\n",
                     legacy[0]);
        return 1;
    }
    // Signed preserves the negative through the acescct decode + camera matrix.
    if (signedRgb[0] >= 0.0f) {
        std::fprintf(stderr,
                     "FAIL: signed path did not preserve negative (got %g)\n",
                     signedRgb[0]);
        return 1;
    }
    // An all-positive signal is unchanged by the signed flag (no false
    // divergence for ordinary, nonnegative camera data).
    const float pos[] = {0.5f, 0.5f, 0.5f};
    float a[3], b[3];
    decodeCameraSpace(pos, a, kFirstCameraSpace);
    decodeCameraSpace(pos, b, kFirstCameraSpace, true);
    for (int c = 0; c < 3; ++c) {
        if (std::fabs(a[c] - b[c]) > 1e-6f) {
            std::fprintf(stderr,
                         "FAIL: signed flag altered a positive-only signal\n");
            return 1;
        }
    }

    std::printf(
        "PASS: signed RGB preserved through acescct decode + camera matrix; "
        "legacy clamps negative input to 0\n");
    return 0;
}
