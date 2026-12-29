// CHROMA Film Elements v2.0 - CPU behavioural tests
// Compile: c++ -std=c++17 -O2 -DCHROMA_REFERENCE_ELEMENTS -Iofx/src tests/test_filmelements_cpu.cpp tests/elements_reference.cpp -o build/test_filmelements_cpu
// Run: ./build/test_filmelements_cpu

#include "filmlab_filmelements.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <algorithm>
#include <iostream>

using namespace filmlab_filmelements;

static int tests_passed = 0;
static int tests_failed = 0;

#define TEST(name)                                                          \
    do {                                                                    \
        printf("  TEST: %s ... ", #name);                                   \
        fflush(stdout);                                                     \
    } while (0)

#define PASS()                                                              \
    do {                                                                    \
        printf("PASS\n");                                                   \
        ++tests_passed;                                                     \
    } while (0)

#define FAIL(msg)                                                           \
    do {                                                                    \
        printf("FAIL: %s\n", msg);                                          \
        ++tests_failed;                                                     \
    } while (0)

#define ASSERT(cond, msg)                                                   \
    do {                                                                    \
        if (!(cond)) {                                                      \
            FAIL(msg);                                                      \
            return;                                                         \
        }                                                                   \
    } while (0)

// Create a uniform frame with given value
static FEFrame makeFrame(int w, int h, float val = 0.5f) {
    FEFrame f(w, h);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = val;
    return f;
}

// Check two frames are approximately equal
static bool framesClose(const FEFrame& a, const FEFrame& b, float tol = 1e-4f) {
    if (a.width != b.width || a.height != b.height) return false;
    for (int y = 0; y < a.height; ++y)
        for (int x = 0; x < a.width; ++x)
            for (int c = 0; c < 3; ++c)
                if (std::fabs(a.at(x, y, c) - b.at(x, y, c)) > tol)
                    return false;
    return true;
}

// Test 1: Neutral bypass - all effects with amount=0 must leave frame unchanged
static void testNeutralBypass() {
    TEST("neutral bypass");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = 0.3f + 0.1f * float(x) / 63.0f,
            f.at(x, y, 1) = 0.4f,
            f.at(x, y, 2) = 0.2f;
    FEFrame original = f;

    VignetteSettings v;
    VignetteEdgeSettings ve;
    LensDistortionSettings ld;
    ChromaticAberrationSettings ca;
    EdgeBlurSettings eb;
    FlickerSettings fk;
    DirtSpotsSettings ds;
    DirtAndHairSettings da;

    applyVignette(f, v);
    applyVignetteEdge(f, ve);
    applyLensDistortion(f, ld, FERng(1));
    applyChromaticAberration(f, ca, FERng(1));
    applyGateWeave(f, GateWeaveSettings{}, 0, FERng(1));
    applyReframe(f, ReframeSettings{});
    applyFlicker(f, fk, 0, FERng(1));
    applyDirtSpots(f, ds, FERng(1));
    applyDirtAndHair(f, da, 0, FERng(1));
    applyEdgeBlur(f, eb);

    ASSERT(framesClose(f, original, 1e-6f), "neutral bypass changed frame");
    PASS();
}

// Test 2: Vignette - parameter response
static void testVignette() {
    TEST("vignette parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;
    FEFrame original = f;

    VignetteSettings s;
    s.enabled = true;
    s.amount = 0.0f;
    applyVignette(f, s);
    ASSERT(framesClose(f, original, 1e-6f), "vignette amount=0 changed frame");

    f = original;
    s.amount = -1.0f;  // darken edges
    applyVignette(f, s);
    ASSERT(f.at(0, 0, 0) < f.at(32, 32, 0), "vignette corners not darker than center");

    f = original;
    s.amount = 1.0f;  // brighten edges
    applyVignette(f, s);
    ASSERT(f.at(0, 0, 0) > f.at(32, 32, 0), "vignette edge brightening failed");

    PASS();
}

// Test 3: Lens Distortion - parameter response
static void testLensDistortion() {
    TEST("lens distortion parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x) {
            f.at(x, y, 0) = float(x) / 63.0f;
            f.at(x, y, 1) = float(y) / 63.0f;
            f.at(x, y, 2) = 0.5f;
        }
    FEFrame original = f;

    LensDistortionSettings s;
    s.enabled = true;
    s.amount = 0.0f;
    applyLensDistortion(f, s, FERng(1));
    ASSERT(framesClose(f, original, 1e-6f), "lens distortion amount=0 changed frame");

    f = original;
    s.amount = 0.5f;
    applyLensDistortion(f, s, FERng(1));
    float centerOrig = original.at(32, 32, 0);
    float centerNew = f.at(32, 32, 0);
    ASSERT(std::fabs(centerNew - centerOrig) < 0.01f,
           "lens distortion center changed unexpectedly");

    f = original;
    s.amount = -0.5f;  // barrel
    applyLensDistortion(f, s, FERng(1));
    bool changed = false;
    for (int y = 0; y < 64; y += 8)
        for (int x = 0; x < 64; x += 8)
            if (std::fabs(f.at(x, y, 0) - original.at(x, y, 0)) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "lens distortion amount=-0.5f produced no change");

    PASS();
}

// Test 4: Chromatic Aberration - parameter response
static void testChromaticAberration() {
    TEST("chromatic aberration parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x) {
            f.at(x, y, 0) = float(x) / 63.0f;
            f.at(x, y, 1) = float(y) / 63.0f;
            f.at(x, y, 2) = 0.0f;
        }
    FEFrame original = f;

    ChromaticAberrationSettings s;
    s.enabled = true;
    s.amount = 0.0f;
    applyChromaticAberration(f, s, FERng(1));
    ASSERT(framesClose(f, original, 1e-6f), "chromatic aberration amount=0 changed frame");

    f = original;
    s.amount = 2.0f;
    applyChromaticAberration(f, s, FERng(1));
    bool changed = false;
    for (int y = 0; y < 64; y += 4)
        for (int x = 0; x < 64; x += 4)
            if (std::fabs(f.at(x, y, 0) - original.at(x, y, 0)) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "chromatic aberration amount=2.0 produced no change");

    PASS();
}

// Test 5: Gate Weave - deterministic temporal behaviour
static void testGateWeave() {
    TEST("gate weave deterministic temporal");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;
    FEFrame original = f;

    GateWeaveSettings gs;
    gs.enabled = true;
    gs.amount = 2.0f;
    gs.frequency = 1.0f;

    FEFrame f1 = f;
    applyGateWeave(f1, gs, 0, FERng(42));
    FEFrame f2 = f;
    applyGateWeave(f2, gs, 0, FERng(42));
    ASSERT(framesClose(f1, f2, 1e-6f), "gate weave not deterministic for same frame");

    PASS();
}

// Test 6: Reframe - parameter response
static void testReframe() {
    TEST("reframe parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.0f;
    f.at(32, 32, 0) = 1.0f;
    f.at(32, 32, 1) = 0.0f;
    f.at(32, 32, 2) = 0.0f;
    FEFrame original = f;

    ReframeSettings rs;
    rs.enabled = true;
    rs.scale = 1.0f;
    applyReframe(f, rs);
    ASSERT(framesClose(f, original, 1e-6f), "reframe scale=1.0 changed frame");

    f = original;
    rs.scale = 0.5f;
    applyReframe(f, rs);
    ASSERT(f.at(32, 32, 0) > 0.5f, "reframe scale=0.5 lost center feature");

    f = original;
    rs.scale = 2.0f;
    applyReframe(f, rs);
    ASSERT(f.at(33, 32, 0) > 0.01f, "reframe scale=2.0 did not spread center feature");

    PASS();
}

// Test 7: Edge Blur - parameter response
static void testEdgeBlur() {
    TEST("edge blur parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.0f;
    for (int x = 0; x < 64; ++x) {
        f.at(x, 32, 0) = 1.0f;
        f.at(x, 32, 1) = 1.0f;
        f.at(x, 32, 2) = 1.0f;
    }
    FEFrame original = f;

    EdgeBlurSettings es;
    es.enabled = true;
    es.amount = 0.0f;
    applyEdgeBlur(f, es);
    ASSERT(framesClose(f, original, 1e-6f), "edge blur amount=0 changed frame");

    f = original;
    es.amount = 1.0f;
    es.radius = 4.0f;
    applyEdgeBlur(f, es);
    bool changed = false;
    for (int y = 28; y <= 36; y++)
        for (int x = 0; x < 64; x += 4)
            if (std::fabs(f.at(x, y, 0) - original.at(x, y, 0)) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "edge blur amount=1.0 produced no blur");

    PASS();
}

// Test 8: Flicker - deterministic temporal behaviour
static void testFlicker() {
    TEST("flicker deterministic temporal");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;
    FEFrame original = f;

    FlickerSettings fs;
    fs.enabled = true;
    fs.amount = 0.5f;
    fs.frequency = 1.0f;

    FEFrame f1 = f;
    applyFlicker(f1, fs, 0, FERng(42));
    FEFrame f2 = f;
    applyFlicker(f2, fs, 0, FERng(42));
    ASSERT(framesClose(f1, f2, 1e-6f), "flicker not deterministic for same frame");

    FlickerSettings fs0;
    fs0.enabled = true;
    fs0.amount = 0.0f;
    FEFrame f3 = f;
    applyFlicker(f3, fs0, 0, FERng(42));
    ASSERT(framesClose(f3, original, 1e-6f), "flicker amount=0 changed frame");

    PASS();
}

// Test 10: Dirt Spots - deterministic and parameter response
static void testDirtSpots() {
    TEST("dirt spots parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;
    FEFrame original = f;

    DirtSpotsSettings ds;
    ds.enabled = true;
    ds.density = 0.0f;
    applyDirtSpots(f, ds, FERng(1));
    ASSERT(framesClose(f, original, 1e-6f), "dirt spots density=0 changed frame");

    f = original;
    ds.density = 10.0f;
    applyDirtSpots(f, ds, FERng(42));
    bool changed = false;
    for (int y = 0; y < 64; y += 2)
        for (int x = 0; x < 64; x += 2)
            if (std::fabs(f.at(x, y, 0) - 0.5f) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "dirt spots density=10 produced no change");

    FEFrame f1 = f;
    applyDirtSpots(f1, ds, FERng(42));
    FEFrame f2 = f;
    applyDirtSpots(f2, ds, FERng(42));
    ASSERT(framesClose(f1, f2, 1e-6f), "dirt spots not deterministic");

    PASS();
}

// Test 11: Dirt & Hair - deterministic temporal
static void testDirtAndHair() {
    TEST("dirt & hair deterministic temporal");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;
    FEFrame original = f;

    DirtAndHairSettings da;
    da.enabled = true;
    da.density = 0.0f;
    applyDirtAndHair(f, da, 0, FERng(1));
    ASSERT(framesClose(f, original, 1e-6f), "dirt & hair density=0 changed frame");

    f = original;
    da.density = 5.0f;
    applyDirtAndHair(f, da, 0, FERng(42));
    bool changed = false;
    for (int y = 0; y < 64; y += 2)
        for (int x = 0; x < 64; x += 2)
            if (std::fabs(f.at(x, y, 0) - 0.5f) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "dirt & hair density=5 produced no change");

    FEFrame f1 = f;
    applyDirtAndHair(f1, da, 0, FERng(42));
    FEFrame f2 = f;
    applyDirtAndHair(f2, da, 0, FERng(42));
    ASSERT(framesClose(f1, f2, 1e-6f), "dirt & hair not deterministic");

    PASS();
}

// Test 12: Combined processing order
static void testCombinedProcessing() {
    TEST("combined processing order");
    FEFrame f(32, 32);
    for (int y = 0; y < 32; ++y)
        for (int x = 0; x < 32; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;
    f.at(16, 16, 0) = 1.0f;

    FilmElementsSettings ses;
    ses.chromaticAberration.enabled = true;
    ses.chromaticAberration.amount = 1.0f;
    ses.lensDistortion.enabled = true;
    ses.lensDistortion.amount = 0.5f;
    ses.vignette.enabled = true;
    ses.vignette.amount = -0.5f;

    FEFrame original = f;
    applyFilmElements(f, ses, 0);

    bool changed = false;
    for (int y = 0; y < 32; y += 2)
        for (int x = 0; x < 32; x += 2)
            if (std::fabs(f.at(x, y, 0) - original.at(x, y, 0)) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "combined processing produced no change");

    PASS();
}

// Test 13: Image boundaries
static void testImageBoundaries() {
    TEST("image boundaries");
    FEFrame f(8, 8);
    for (int y = 0; y < 8; ++y)
        for (int x = 0; x < 8; ++x)
            f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.5f;

    VignetteSettings v; v.enabled = true; v.amount = 1.0f;
    applyVignette(f, v);

    VignetteEdgeSettings ve; ve.enabled = true; ve.amount = 1.0f;
    applyVignetteEdge(f, ve);

    LensDistortionSettings ld; ld.enabled = true; ld.amount = 0.5f;
    applyLensDistortion(f, ld, FERng(1));

    ChromaticAberrationSettings ca; ca.enabled = true; ca.amount = 1.0f;
    applyChromaticAberration(f, ca, FERng(1));

    EdgeBlurSettings eb; eb.enabled = true; eb.amount = 1.0f;
    applyEdgeBlur(f, eb);

    FlickerSettings fs; fs.enabled = true; fs.amount = 0.5f;
    applyFlicker(f, fs, 0, FERng(42));

    DirtSpotsSettings ds; ds.enabled = true; ds.density = 5.0f;
    applyDirtSpots(f, ds, FERng(1));

    DirtAndHairSettings da; da.enabled = true; da.density = 5.0f;
    applyDirtAndHair(f, da, 0, FERng(42));

    ReframeSettings rs; rs.enabled = true; rs.scale = 0.5f;
    applyReframe(f, rs);

    GateWeaveSettings gw; gw.enabled = true; gw.amount = 1.0f;
    applyGateWeave(f, gw, 0, FERng(42));

    PASS();
}

// Test 15: Deterministic PRNG
static void testDeterministicPRNG() {
    TEST("deterministic PRNG");
    FERng rng1(42);
    FERng rng2(42);
    bool same = true;
    for (int i = 0; i < 1000; ++i)
        if (rng1.next() != rng2.next()) {
            same = false;
            break;
        }
    ASSERT(same, "PRNG not deterministic for same seed");

    FERng rng3(43);
    bool different = false;
    for (int i = 0; i < 1000; ++i)
        if (rng1.next() != rng3.next()) {
            different = true;
            break;
        }
    ASSERT(different, "PRNG produced same sequence for different seeds");

    PASS();
}

// Test 16: Color domain correctness
static void testColorDomain() {
    TEST("color domain correctness");
    FEFrame f(16, 16);
    for (int y = 0; y < 16; ++y)
        for (int x = 0; x < 16; ++x) {
            f.at(x, y, 0) = 1.0f;
            f.at(x, y, 1) = 0.0f;
            f.at(x, y, 2) = 0.0f;
        }
    FEFrame original = f;

    VignetteSettings v;
    v.enabled = true;
    v.amount = -0.5f;  // darken edges, keeps R <= 1.0
    applyVignette(f, v);

    for (int y = 0; y < 16; ++y) {
        for (int x = 0; x < 16; ++x) {
            ASSERT(f.at(x, y, 1) == 0.0f, "vignette introduced G channel");
            ASSERT(f.at(x, y, 2) == 0.0f, "vignette introduced B channel");
            ASSERT(f.at(x, y, 0) <= 1.0f, "vignette R exceeded 1.0");
            ASSERT(f.at(x, y, 0) >= 0.0f, "vignette R went negative");
        }
    }

    PASS();
}

// Test 17: Resolution consistency
static void testResolutionConsistency() {
    TEST("resolution consistency");
    VignetteSettings vs;
    vs.enabled = true;
    vs.amount = -0.5f;

    FEFrame f16(16, 16);
    FEFrame f32(32, 32);
    FEFrame f64(64, 64);
    for (int y = 0; y < 16; ++y)
        for (int x = 0; x < 16; ++x)
            f16.at(x, y, 0) = f16.at(x, y, 1) = f16.at(x, y, 2) = 0.5f;
    for (int y = 0; y < 32; ++y)
        for (int x = 0; x < 32; ++x)
            f32.at(x, y, 0) = f32.at(x, y, 1) = f32.at(x, y, 2) = 0.5f;
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f64.at(x, y, 0) = f64.at(x, y, 1) = f64.at(x, y, 2) = 0.5f;

    applyVignette(f16, vs);
    applyVignette(f32, vs);
    applyVignette(f64, vs);

    ASSERT(f16.at(8, 8, 0) > f16.at(0, 0, 0), "16px vignette center not brightest");
    ASSERT(f32.at(16, 16, 0) > f32.at(0, 0, 0), "32px vignette center not brightest");
    ASSERT(f64.at(32, 32, 0) > f64.at(0, 0, 0), "64px vignette center not brightest");

    PASS();
}

int main() {
    printf("CHROMA Film Elements v2.0 - CPU Behavioural Tests\n");
    printf("==================================================\n\n");

    testNeutralBypass();
    testVignette();
    testLensDistortion();
    testChromaticAberration();
    testGateWeave();
    testReframe();
    testEdgeBlur();
    testFlicker();
    testDirtSpots();
    testDirtAndHair();
    testCombinedProcessing();
    testImageBoundaries();
    testDeterministicPRNG();
    testColorDomain();
    testResolutionConsistency();

    printf("\n==================================================\n");
    printf("Results: %d passed, %d failed\n", tests_passed, tests_failed);

    if (tests_failed > 0) return 1;
    return 0;
}
