// Numerical checks for the shared FNWS maths (filmlab_fnws.h).
// Compiled and run by ofx/build.sh; no host is required.

#include <cassert>
#include <cmath>
#include <cstdio>

#include "filmlab_fnws.h"

static bool near(float a, float b, double tol) {
    return std::fabs((double)a - (double)b) <= tol * std::max(1.0, std::fabs((double)b));
}

static void encodeDecode() {
    // middle grey maps to 0.0
    assert(std::fabs(fnws::encode(0.18f)) < 1e-6f);
    assert(std::fabs((double)fnws::encode(1.0f) - 2.473931188) < 1e-5);
    assert(std::fabs((double)fnws::encode(0.09f) + 1.0) < 1e-5);

    // finite at zero and on the negative linear branch, with no clamping
    for (float x : {0.0f, -0.001f, -0.5f, -10.0f, 0.02f, 0.18f, 1.0f, 100.0f}) {
        const float y = fnws::encode(x);
        assert(std::isfinite(y));
        const float back = fnws::decode(y);
        assert(std::isfinite(back));
        if (!near(back, x, 5e-6)) {
            std::printf("roundtrip %.9g -> %.9g -> %.9g\n", x, y, back);
            assert(false);
        }
    }

    // toe continuity in value and slope
    const double left = (double)fnws::encode(fnws::kToe - 1e-4) ;
    const double mid = (double)fnws::encode(fnws::kToe);
    const double right = (double)fnws::encode(fnws::kToe + 1e-4);
    (void)left; (void)mid; (void)right;
    const double atToeLog = std::log2(fnws::kToe / fnws::kMiddleGrey);
    assert(std::fabs(atToeLog - fnws::kToeFnws) < 1e-12);
    const double slopeLeft = ((double)fnws::encode(fnws::kToe) -
                              (double)fnws::encode((float)(fnws::kToe - 1e-4))) / 1e-4;
    const double slopeRight = ((double)fnws::encode((float)(fnws::kToe + 1e-4)) -
                               (double)fnws::encode(fnws::kToe)) / 1e-4;
    assert(std::fabs(slopeLeft - fnws::kToeSlope) / fnws::kToeSlope < 0.01);
    assert(std::fabs(slopeRight - fnws::kToeSlope) / fnws::kToeSlope < 0.01);

    // monotonic encoding (non-decreasing, strictly above the toe)
    float prev = fnws::encode(-1.0f);
    for (int i = 0; i <= 20000; ++i) {
        const float x = -1.0f + i * 0.0005f;
        const float y = fnws::encode(x);
        assert(y >= prev - 1e-6f);
        if (x > 0.03f && y <= prev) assert(false);
        prev = y;
    }
}

static void densityContract() {
    for (float y : {-2.0f, -0.5f, -0.01f, 0.0f, 0.01f, 0.5f, 2.0f}) {
        assert(fnws::density(y, 0.0f) == y);          // neutral identity
    }
    for (float amount : {-0.9f, -0.5f, 0.25f, 1.0f, 2.0f}) {
        assert(fnws::density(0.0f, amount) == 0.0f);  // zero-preserving
        for (float y : {-3.0f, -1.0f, -0.25f, 0.25f, 1.0f, 3.0f}) {
            const float p = fnws::density(y, amount);
            const float n = fnws::density(-y, amount);
            assert(std::fabs((double)p + (double)n) < 2e-6);  // odd
            const double a = (double)amount;
            const double k = a > 0.0 ? a : -a;
            const double expected_d = a > 0.0
                ? std::asinh((double)y * k) / std::asinh(k)
                : std::sinh((double)y * std::asinh(k)) / k;
            assert(near(p, (float)expected_d, 1e-6));
            assert(std::isfinite(p));
        }
        float last = -1e9f;
        for (int i = -1000; i <= 1000; ++i) {
            const float y = i * 0.01f;
            const float d = fnws::density(y, amount);
            assert(d >= last - 1e-6f);                // monotonic
            last = d;
        }
    }
}

static void contrastAndColour() {
    for (float g : {0.5f, 1.0f, 1.5f}) {
        for (float y : {-2.0f, -0.3f, 0.3f, 2.0f}) {
            assert(std::fabs((double)fnws::contrast(y, g) +
                             (double)fnws::contrast(-y, g)) < 1e-5);
            if (g == 1.0f) assert(fnws::contrast(y, g) == y);
        }
    }
    // neutral is preserved exactly by hue rotation and saturation
    for (float v : {0.0f, 0.18f, 0.75f, 3.0f}) {
        float h[3] = {v, v, v};
        fnws::hueRotate(h, 71.0f);
        assert(h[0] == v && h[1] == v && h[2] == v);
        float s[3] = {v, v, v};
        fnws::saturate(s, 0.3f);
        assert(s[0] == v && s[1] == v && s[2] == v);
    }
    // hue rotation is invertible and keeps the luminance axis
    float colour[3] = {0.8f, 0.3f, 0.1f};
    const double Y0 = fnws::luma(colour);
    float rotated[3] = {colour[0], colour[1], colour[2]};
    fnws::hueRotate(rotated, 71.0f);
    assert(std::fabs(fnws::luma(rotated) - Y0) < 1e-5);
    fnws::hueRotate(rotated, -71.0f);
    for (int c = 0; c < 3; ++c) assert(std::fabs(rotated[c] - colour[c]) < 2e-5);
    // saturation scales chroma and is neutral at 1, neutral-colour at 0
    float s0[3] = {colour[0], colour[1], colour[2]};
    fnws::saturate(s0, 1.0f);
    assert(s0[0] == colour[0] && s0[1] == colour[1] && s0[2] == colour[2]);
    fnws::saturate(s0, 0.0f);
    assert(std::fabs(s0[0] - s0[1]) < 1e-6f && std::fabs(s0[1] - s0[2]) < 1e-6f);
}

static void transformIdentity() {
    fnws::Params neutral;
    // default sRGB -> sRGB is an identity on neutral controls
    for (float v : {0.0f, 0.05f, 0.18f, 0.46f, 0.8f, 1.0f}) {
        float rgb[3] = {v, v, v};
        fnws::transform(rgb, neutral);
        for (int c = 0; c < 3; ++c) assert(near(rgb[c], v, 3e-5));
    }
    const float sRgb[][3] = {{0.8f, 0.3f, 0.1f}, {0.12f, 0.73f, 0.28f}, {0.02f, 0.44f, 0.9f}};
    for (const auto &sample : sRgb) {
        float rgb[3] = {sample[0], sample[1], sample[2]};
        fnws::transform(rgb, neutral);
        for (int c = 0; c < 3; ++c) assert(near(rgb[c], sample[c], 3e-5));
    }

    // scene-linear Rec.709 -> linear Rec.709 is an identity on neutral controls
    fnws::Params linear;
    linear.input = 1;
    linear.output = 1;
    const float lin[][3] = {{0.18f, 0.18f, 0.18f}, {0.4f, 0.2f, 0.05f},
                            {1.0f, 1.0f, 1.0f}, {4.0f, 2.0f, 0.45f},
                            {-0.1f, -0.02f, -0.3f}};
    for (const auto &sample : lin) {
        float rgb[3] = {sample[0], sample[1], sample[2]};
        fnws::transform(rgb, linear);
        for (int c = 0; c < 3; ++c) assert(near(rgb[c], sample[c], 5e-5));
    }
}

static void responses() {
    fnws::Params p;
    p.input = 1;
    p.output = 1;
    // +1 stop doubles linear light, -1 halves it
    {
        float a[3] = {0.18f, 0.18f, 0.18f}, b[3] = {0.18f, 0.18f, 0.18f};
        p.exposure = 1.0f;
        fnws::transform(a, p);
        p.exposure = -1.0f;
        fnws::transform(b, p);
        for (int c = 0; c < 3; ++c) {
            assert(near(a[c], 0.36f, 2e-4));
            assert(near(b[c], 0.09f, 2e-4));
        }
    }
    // balance is a scene-linear RGB gain before encoding. The gains act on DWG
    // channels, so the output is mixed back to Rec.709 normally.
    {
        p.exposure = 0.0f;
        p.balance[0] = 2.0f; p.balance[1] = 0.5f; p.balance[2] = 1.0f;
        float a[3] = {0.18f, 0.18f, 0.18f};
        fnws::transform(a, p);
        const float dwg[3] = {0.36f, 0.09f, 0.18f};
        float expected[3];
        for (int c = 0; c < 3; ++c)
            expected[c] = (float)(fnws::kDwgToR709[c][0] * dwg[0] +
                                  fnws::kDwgToR709[c][1] * dwg[1] +
                                  fnws::kDwgToR709[c][2] * dwg[2]);
        for (int c = 0; c < 3; ++c) assert(near(a[c], expected[c], 2e-4));
        p.balance[0] = p.balance[1] = p.balance[2] = 1.0f;
    }
    // printer light adds stops per channel in FNWS (DWG channels); printer power
    // subtracts one global stop. Both are checked through the output matrix.
    {
        p.printerLight[0] = 1.0f;
        float a[3] = {0.18f, 0.18f, 0.18f};
        fnws::transform(a, p);
        const float dwg[3] = {0.36f, 0.18f, 0.18f};
        float expected[3];
        for (int c = 0; c < 3; ++c)
            expected[c] = (float)(fnws::kDwgToR709[c][0] * dwg[0] +
                                  fnws::kDwgToR709[c][1] * dwg[1] +
                                  fnws::kDwgToR709[c][2] * dwg[2]);
        for (int c = 0; c < 3; ++c) assert(near(a[c], expected[c], 2e-4));
        p.printerLight[0] = 0.0f;
        p.printerPower = 1.0f;
        float b[3] = {0.18f, 0.18f, 0.18f};
        fnws::transform(b, p);
        for (int c = 0; c < 3; ++c) assert(near(b[c], 0.09f, 2e-4));
        p.printerPower = 0.0f;
    }
    // contrast acts as a slope around FNWS zero
    {
        p.contrast = 2.0f;
        float a[3] = {0.36f, 0.36f, 0.36f};  // +1 stop above grey
        fnws::transform(a, p);
        for (int c = 0; c < 3; ++c) assert(near(a[c], 0.72f, 3e-4));
        p.contrast = 1.0f;
    }
    // a 2D point operation stays finite for the DI and ACEScct inputs
    for (int input : {2, 3}) {
        p.input = input;
        p.output = 0;
        float a[3] = {0.4f, 0.4f, 0.4f};
        fnws::transform(a, p);
        for (int c = 0; c < 3; ++c) assert(std::isfinite(a[c]));
    }
}

int main() {
    encodeDecode();
    densityContract();
    contrastAndColour();
    transformIdentity();
    responses();
    std::printf("FNWS checks passed\n");
    return 0;
}
