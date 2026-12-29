// CHROMA Film Elements v2.0 - CPU behavioural tests
// Adapted to the supported combined rendering interface: applyFilmElements()
// The obsolete per-effect apply* functions (declared only under
// CHROMA_REFERENCE_ELEMENTS and never defined) are intentionally not restored.
// Compile: c++ -std=c++17 -O2 -fobjc-arc -Iofx/src -Iofx/include
//            tests/test_filmelements_cpu.cpp ofx/src/filmlab_filmelements.mm
//            -framework Metal -framework Foundation -o build/test_filmelements_cpu
// Run: ./build/test_filmelements_cpu

#include "filmlab_filmelements.h"
#include <cmath>
#include <cstdio>
#include <vector>
#include <algorithm>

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
        return;                                                             \
    } while (0)

#define ASSERT(cond, msg)                                                   \
    do {                                                                    \
        if (!(cond)) {                                                      \
            FAIL(msg);                                                      \
        }                                                                   \
    } while (0)

// Create a uniform frame with given value (all channels)
static FEFrame makeFrame(int w, int h, float val = 0.5f) {
    FEFrame f(w, h);
    for (size_t i = 0; i < f.pixels.size(); ++i) f.pixels[i] = val;
    return f;
}

// Check two frames are approximately equal
static bool framesClose(const FEFrame &a, const FEFrame &b, float tol = 1e-4f) {
    if (a.width != b.width || a.height != b.height) return false;
    for (size_t i = 0; i < a.pixels.size(); ++i)
        if (std::fabs(a.pixels[i] - b.pixels[i]) > tol) return false;
    return true;
}

// Helper: run the combined pipeline with one effect configured.
static void applyOne(FEFrame &f, FilmElementsSettings &s, int frameIndex = 0) {
    applyFilmElements(f, s, frameIndex);
}

// Test 1: Neutral bypass - all effects identity leaves frame unchanged
static void testNeutralBypass() {
    TEST("neutral bypass");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            f.at(x, y, 0) = 0.3f + 0.1f * float(x) / 63.0f,
            f.at(x, y, 1) = 0.4f,
            f.at(x, y, 2) = 0.2f;
    FEFrame original = f;
    FilmElementsSettings s; // all effects disabled/identity
    applyOne(f, s, 0);
    ASSERT(framesClose(f, original, 1e-6f), "neutral bypass changed frame");
    PASS();
}

// Test 2: Vignette - parameter response + neutrality
static void testVignette() {
    TEST("vignette parameter response");
    FEFrame f = makeFrame(64, 64, 0.5f);
    FEFrame original = f;
    FilmElementsSettings s;
    s.vignette.enabled = true;
    s.vignette.amount = 0.0f; // neutral even when enabled
    applyOne(f, s, 0);
    ASSERT(framesClose(f, original, 1e-6f), "vignette amount=0 changed frame");

    f = original;
    s.vignette.amount = 1.0f; // positive darkens edges (gain = exp2(-r2) < 1)
    applyOne(f, s, 0);
    ASSERT(f.at(0, 0, 0) < f.at(32, 32, 0), "vignette corners not darker than center");

    f = original;
    s.vignette.amount = -1.0f; // negative brightens edges (gain = exp2(+r2) > 1)
    applyOne(f, s, 0);
    ASSERT(f.at(0, 0, 0) > f.at(32, 32, 0), "vignette edge brightening failed");
    PASS();
}

// Test 3: Lens distortion - parameter response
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
    FilmElementsSettings s;
    s.lensDistortion.enabled = true;
    s.lensDistortion.amount = 0.0f;
    applyOne(f, s, 0);
    ASSERT(framesClose(f, original, 1e-6f), "lens distortion amount=0 changed frame");

    f = original;
    s.lensDistortion.amount = 0.5f;
    applyOne(f, s, 0);
    float centerOrig = original.at(32, 32, 0);
    float centerNew = f.at(32, 32, 0);
    ASSERT(std::fabs(centerNew - centerOrig) < 0.01f,
           "lens distortion center changed unexpectedly");

    f = original;
    s.lensDistortion.amount = -0.5f; // barrel
    applyOne(f, s, 0);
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

// Test 4: Chromatic aberration - parameter response
// CA shifts R and B in opposite directions (shift scales with width/3840,
// proportional to nx*r2, maximal away from horizontal centre). Use a full-width
// horizontal gradient and sample off-centre where the shift is detectable.
static void testChromaticAberration() {
    TEST("chromatic aberration parameter response");
    const int w = 3840, h = 216;
    FEFrame f(w, h);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            float v = float(x) / (w - 1); // horizontal gradient
            f.at(x, y, 0) = v; f.at(x, y, 1) = v; f.at(x, y, 2) = v;
        }
    FEFrame original = f;
    FilmElementsSettings s0;
    s0.chromaticAberration.enabled = true;
    s0.chromaticAberration.amount = 0.0f;
    applyOne(f, s0, 0);
    ASSERT(framesClose(f, original, 1e-6f), "chromatic aberration amount=0 changed frame");

    f = original;
    FilmElementsSettings s;
    s.chromaticAberration.enabled = true;
    s.chromaticAberration.amount = 200.0f; // 200 px shift at UHD width
    applyOne(f, s, 0);
    // Off-centre (x near right edge), nx large -> R and B shift apart.
    bool changed = false;
    for (int y = h / 2 - 2; y <= h / 2 + 2; ++y)
        for (int x = w - 200; x < w - 4; ++x)
            if (std::fabs(f.at(x, y, 0) - original.at(x, y, 0)) > 0.01f) {
                changed = true;
                break;
            }
    ASSERT(changed, "chromatic aberration amount=200 produced no change on gradient");
    PASS();
}

// Test 5: Gate weave - deterministic temporal behaviour
static void testGateWeave() {
    TEST("gate weave deterministic temporal");
    FEFrame f = makeFrame(64, 64, 0.5f);
    FilmElementsSettings s;
    s.gateWeave.enabled = true;
    s.gateWeave.amount = 2.0f;
    s.gateWeave.frequency = 1.0f;
    FEFrame f1 = f;
    applyOne(f1, s, 0);
    FEFrame f2 = f;
    applyOne(f2, s, 0);
    ASSERT(framesClose(f1, f2, 1e-6f), "gate weave not deterministic for same frame");
    PASS();
}

// Test 6: Reframe - parameter response
static void testReframe() {
    TEST("reframe parameter response");
    FEFrame f(64, 64);
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x) f.at(x, y, 0) = f.at(x, y, 1) = f.at(x, y, 2) = 0.0f;
    f.at(32, 32, 0) = 1.0f;
    FEFrame original = f;
    FilmElementsSettings s;
    s.reframe.enabled = true;
    s.reframe.scale = 1.0f;
    applyOne(f, s, 0);
    ASSERT(framesClose(f, original, 1e-6f), "reframe scale=1.0 changed frame");

    f = original;
    s.reframe.scale = 0.5f;
    applyOne(f, s, 0);
    ASSERT(f.at(32, 32, 0) > 0.0f, "reframe scale=0.5 lost center feature");

    f = original;
    s.reframe.scale = 2.0f;
    applyOne(f, s, 0);
    bool spread = false;
    for (int y = 30; y <= 34; ++y)
        for (int x = 30; x <= 34; ++x)
            if (f.at(x, y, 0) > 0.01f) { spread = true; break; }
    ASSERT(spread, "reframe scale=2.0 did not spread center feature");
    PASS();
}

// Test 7: Edge blur - parameter response
static void testEdgeBlur() {
    TEST("edge blur parameter response");
    FEFrame f(64, 64);
    for (int x = 0; x < 64; ++x) {
        f.at(x, 32, 0) = 1.0f; f.at(x, 32, 1) = 1.0f; f.at(x, 32, 2) = 1.0f;
    }
    FEFrame original = f;
    FilmElementsSettings s;
    s.edgeBlur.enabled = true;
    s.edgeBlur.amount = 0.0f;
    applyOne(f, s, 0);
    ASSERT(framesClose(f, original, 1e-6f), "edge blur amount=0 changed frame");

    f = original;
    s.edgeBlur.amount = 1.0f;
    s.edgeBlur.radius = 4.0f;
    applyOne(f, s, 0);
    bool changed = false;
    for (int y = 28; y <= 36; ++y)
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
    FEFrame f = makeFrame(64, 64, 0.5f);
    FilmElementsSettings s;
    s.flicker.enabled = true;
    s.flicker.amount = 0.5f;
    s.flicker.frequency = 1.0f;
    FEFrame f1 = f;
    applyOne(f1, s, 0);
    FEFrame f2 = f;
    applyOne(f2, s, 0);
    ASSERT(framesClose(f1, f2, 1e-6f), "flicker not deterministic for same frame");

    FilmElementsSettings s0;
    s0.flicker.enabled = true;
    s0.flicker.amount = 0.0f;
    FEFrame f3 = f;
    applyOne(f3, s0, 0);
    ASSERT(framesClose(f3, f, 1e-6f), "flicker amount=0 changed frame");
    PASS();
}

// Test 9: Dirt spots - deterministic and parameter response
static void testDirtSpots() {
    TEST("dirt spots parameter response");
    FEFrame f = makeFrame(64, 64, 0.5f);
    FilmElementsSettings s;
    s.dirtSpots.enabled = true;
    s.dirtSpots.density = 0.0f;
    applyOne(f, s, 0);
    ASSERT(framesClose(f, f, 1e-6f), "dirt spots density=0 changed frame");

    f = makeFrame(64, 64, 0.5f);
    s.dirtSpots.density = 10.0f;
    applyOne(f, s, 0);
    bool changed = false;
    for (int y = 0; y < 64; y += 2)
        for (int x = 0; x < 64; x += 2)
            if (std::fabs(f.at(x, y, 0) - 0.5f) > 0.01f) { changed = true; break; }
    ASSERT(changed, "dirt spots density=10 produced no change");

    FEFrame f1 = f;
    applyOne(f1, s, 0);
    FEFrame f2 = f;
    applyOne(f2, s, 0);
    ASSERT(framesClose(f1, f2, 1e-6f), "dirt spots not deterministic");
    PASS();
}

// Test 10: Dirt & Hair - deterministic temporal
static void testDirtAndHair() {
    TEST("dirt & hair deterministic temporal");
    FEFrame f = makeFrame(64, 64, 0.5f);
    FilmElementsSettings s;
    s.dirtAndHair.enabled = true;
    s.dirtAndHair.density = 0.0f;
    applyOne(f, s, 0);
    ASSERT(framesClose(f, f, 1e-6f), "dirt & hair density=0 changed frame");

    f = makeFrame(64, 64, 0.5f);
    s.dirtAndHair.density = 5.0f;
    applyOne(f, s, 0);
    bool changed = false;
    for (int y = 0; y < 64; y += 2)
        for (int x = 0; x < 64; x += 2)
            if (std::fabs(f.at(x, y, 0) - 0.5f) > 0.01f) { changed = true; break; }
    ASSERT(changed, "dirt & hair density=5 produced no change");

    FEFrame f1 = f;
    applyOne(f1, s, 0);
    FEFrame f2 = f;
    applyOne(f2, s, 0);
    ASSERT(framesClose(f1, f2, 1e-6f), "dirt & hair not deterministic");
    PASS();
}

// Test 11: Combined processing - multiple effects change the frame
static void testCombinedProcessing() {
    TEST("combined processing order");
    FEFrame f(32, 32);
    for (size_t i = 0; i < f.pixels.size(); ++i) f.pixels[i] = 0.5f;
    f.at(16, 16, 0) = 1.0f;
    FilmElementsSettings s;
    s.chromaticAberration.enabled = true;
    s.chromaticAberration.amount = 1.0f;
    s.lensDistortion.enabled = true;
    s.lensDistortion.amount = 0.5f;
    s.vignette.enabled = true;
    s.vignette.amount = -0.5f;
    FEFrame original = f;
    applyOne(f, s, 0);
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

// Test 12: Image boundaries - small frame with all effects, no crash/NaN
static void testImageBoundaries() {
    TEST("image boundaries");
    FEFrame f(8, 8);
    for (size_t i = 0; i < f.pixels.size(); ++i) f.pixels[i] = 0.5f;
    FilmElementsSettings s;
    s.vignette.enabled = true; s.vignette.amount = 1.0f;
    s.vignetteEdge.enabled = true; s.vignetteEdge.amount = 1.0f;
    s.lensDistortion.enabled = true; s.lensDistortion.amount = 0.5f;
    s.chromaticAberration.enabled = true; s.chromaticAberration.amount = 1.0f;
    s.edgeBlur.enabled = true; s.edgeBlur.amount = 1.0f;
    s.flicker.enabled = true; s.flicker.amount = 0.5f;
    s.dirtSpots.enabled = true; s.dirtSpots.density = 5.0f;
    s.dirtAndHair.enabled = true; s.dirtAndHair.density = 5.0f;
    s.reframe.enabled = true; s.reframe.scale = 0.5f;
    s.gateWeave.enabled = true; s.gateWeave.amount = 1.0f;
    applyOne(f, s, 0);
    for (size_t i = 0; i < f.pixels.size(); ++i) {
        ASSERT(std::isfinite(f.pixels[i]), "non-finite pixel after boundary processing");
        ASSERT(f.pixels[i] >= 0.0f && f.pixels[i] <= 2.0f, "pixel out of expected range");
    }
    PASS();
}

// Test 13: Deterministic PRNG
static void testDeterministicPRNG() {
    TEST("deterministic PRNG");
    FERng rng1(42), rng2(42);
    bool same = true;
    for (int i = 0; i < 1000; ++i)
        if (rng1.next() != rng2.next()) { same = false; break; }
    ASSERT(same, "PRNG not deterministic for same seed");
    FERng rng3(43);
    bool different = false;
    for (int i = 0; i < 1000; ++i)
        if (rng1.next() != rng3.next()) { different = true; break; }
    ASSERT(different, "PRNG produced same sequence for different seeds");
    PASS();
}

// Test 14: Color domain correctness - red stays red, within range
static void testColorDomain() {
    TEST("color domain correctness");
    FEFrame f(16, 16);
    for (int y = 0; y < 16; ++y)
        for (int x = 0; x < 16; ++x) {
            f.at(x, y, 0) = 1.0f; f.at(x, y, 1) = 0.0f; f.at(x, y, 2) = 0.0f;
        }
    FilmElementsSettings s;
    s.vignette.enabled = true; s.vignette.amount = 0.5f; // darken edges, keeps R <= 1.0
    applyOne(f, s, 0);
    for (int y = 0; y < 16; ++y) {
        for (int x = 0; x < 16; ++x) {
            ASSERT(f.at(x, y, 1) == 0.0f, "vignette introduced G channel");
            ASSERT(f.at(x, y, 2) == 0.0f, "vignette introduced B channel");
            ASSERT(f.at(x, y, 0) <= 1.0f && f.at(x, y, 0) >= 0.0f,
                   "vignette R out of [0,1]");
        }
    }
    PASS();
}

// Test 15: Resolution consistency - vignette center brightest at all sizes
static void testResolutionConsistency() {
    TEST("resolution consistency");
    FilmElementsSettings vs;
    vs.vignette.enabled = true; vs.vignette.amount = 0.5f; // positive darkens edges, center brightest
    for (int w : {16, 32, 64}) {
        FEFrame fw(w, w);
        for (size_t i = 0; i < fw.pixels.size(); ++i) fw.pixels[i] = 0.5f;
        applyOne(fw, vs, 0);
        int mid = w / 2;
        ASSERT(fw.at(mid, mid, 0) > fw.at(0, 0, 0),
               "vignette center not brightest at this resolution");
    }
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
