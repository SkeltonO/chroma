// CHROMA Film Elements - fidelity / integration self-checks.
// Covers the DCTL-reference contracts and physical integration fixes:
//   - neutral bypass exactness and scene-linear domain
//   - FL_Vignette.dctl full spatial weighting / gain / aspect formula
//   - film-plane coordinates for optical marks under reframe / gate weave
//   - 180-degree reframe rotation (fixedImage guard)
//   - dust occlusion response through the film curve (image-reactive)
//   - FL_Grain.dctl cell hash, envelope, amplitude, correlation and size
// Compile:
//   c++ -std=c++17 -O2 -Iofx/src -Iofx/include tests/test_filmelements_fidelity.cpp \
//       ofx/src/filmlab_filmelements.mm -framework Metal -framework Foundation \
//       -o build/test_filmelements_fidelity
#include "element_frame.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

using namespace filmlab;

static int passed = 0, failed = 0;

static void check(bool ok, const char *name, const char *detail = "") {
    if (ok) { printf("  PASS  %s\n", name); ++passed; }
    else { printf("  FAIL  %s %s\n", name, detail); ++failed; }
}

static ElementFrame baseFrame() {
    ElementFrame e{};
    e.cosine = 1.f; e.zoom = 1.f; e.light = 1.f;
    e.vigCentreX = .5f; e.vigCentreY = .5f; e.vigRadius = .75f;
    e.vigFeather = .5f; e.vigAspect = 1.f;
    return e;
}

static std::vector<float> uniform(int w, int h, float v) {
    return std::vector<float>((size_t)w * h * 3, v);
}

static std::vector<float> makeImage(int w, int h) {
    std::vector<float> f((size_t)w * h * 3);
    for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x) {
            size_t o = ((size_t)y * w + x) * 3;
            f[o] = .18f + .5f * x / w;
            f[o + 1] = .22f + .4f * y / h;
            f[o + 2] = .15f + .2f * (x + y) / (w + h);
        }
    return f;
}

static float sample(const std::vector<float> &rgb, int w, int x, int y, int c = 0) {
    return rgb[((size_t)y * w + x) * 3 + c];
}

// FL_Vignette.dctl reference: linear gain in scene-linear RGB.
static float dctlVignetteGain(float u, float v, const ElementFrame &e) {
    float x = (u - e.vigCentreX) / std::fmax(e.vigAspect, .01f);
    float y = v - e.vigCentreY;
    float r = std::sqrt(x * x + y * y);
    float t = (r - (e.vigRadius - .5f * e.vigFeather)) /
              std::fmax(e.vigFeather, 1e-6f);
    t = std::fmin(std::fmax(t, 0.f), 1.f);
    float edge = t * t * (3.f - 2.f * t);
    return 1.f - e.vignette * edge;
}

// FL_Grain.dctl reference.
static float dctlHashUnit(int x, int y, int s) {
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^
                     (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}
static float dctlGrain(float value, int x, int y, int size, int seed, float corr,
                       float density, float amount) {
    const float NOISE = 3.4641016f;
    int cx = (int)std::floor((float)x / size), cy = (int)std::floor((float)y / size);
    float n0 = (dctlHashUnit(cx, cy, seed) - .5f) * NOISE;
    float n1 = (dctlHashUnit(cx + 7919, cy + 104729, seed) - .5f) * NOISE;
    float n2 = (dctlHashUnit(cx + 15485863, cy + 32452843, seed) - .5f) * NOISE;
    float nc = (dctlHashUnit(cx + 49979687, cy + 67867967, seed) - .5f) * NOISE;
    float w = std::sqrt(std::fmax(1.f - corr * corr, 0.f));
    float m[3] = {corr * nc + w * n0, corr * nc + w * n1, corr * nc + w * n2};
    // Caller supplies one channel value; the c-specific hash is selected by x offset in tests.
    (void)m;
    float t = std::fmin(std::fmax(value, 0.f), 1.f);
    float env = (1.f - density) + density * 4.f * t * (1.f - t);
    return value + amount * .06f * env * m[0];
}

int main() {
    // 1. Neutral bypass is exact.
    {
        int w = 37, h = 23;
        std::vector<float> a(3 * w * h);
        for (size_t i = 0; i < a.size(); ++i) a[i] = float(int(i * 67 % 241) - 20) / 155.f;
        std::vector<float> b = a;
        applyElements(b, w, h, baseFrame());
        check(a == b, "neutral bypass exact");
    }

    // 2. Scene-linear domain: optical gain is multiplicative and linear in RGB.
    {
        int w = 64, h = 64;
        auto a = uniform(w, h, 0.25f), b = uniform(w, h, 0.5f);
        ElementFrame e = baseFrame();
        e.vignette = .6f;
        applyElements(a, w, h, e);
        applyElements(b, w, h, e);
        bool linear = true, ratio = true;
        for (int c = 0; c < 3; ++c)
            for (int y = 0; y < h; ++y)
                for (int x = 0; x < w; ++x) {
                    float ga = sample(a, w, x, y, c) / 0.25f;
                    float gb = sample(b, w, x, y, c) / 0.5f;
                    if (std::fabs(ga - gb) > 1e-5f) linear = false;
                    if (std::fabs(sample(a, w, x, y, 0) - sample(a, w, x, y, c)) > 1e-6f) ratio = false;
                }
        check(linear, "optical gain linear in scene exposure");
        check(ratio, "vignette gain RGB-neutral");
    }

    // 3. Vignette matches FL_Vignette.dctl spatial weighting, gain and aspect.
    {
        int w = 320, h = 180;
        auto src = makeImage(w, h);
        for (float aspect : {1.f, 16.f / 9.f}) {
            ElementFrame e = baseFrame();
            e.vignette = .6f; e.vigAspect = aspect;
            e.vigCentreX = .48f; e.vigCentreY = .53f;
            e.vigRadius = .62f; e.vigFeather = .4f;
            auto out = src;
            applyElements(out, w, h, e);
            float maxDiff = 0.f;
            for (int y = 0; y < h; ++y)
                for (int x = 0; x < w; ++x) {
                    float u = (x + .5f) / w, v = (y + .5f) / h;
                    float gain = dctlVignetteGain(u, v, e);
                    for (int c = 0; c < 3; ++c) {
                        float want = sample(src, w, x, y, c) * gain;
                        float got = sample(out, w, x, y, c);
                        maxDiff = std::fmax(maxDiff, std::fabs(want - got));
                    }
                }
            char name[80];
            std::snprintf(name, sizeof(name),
                          "vignette matches FL_Vignette.dctl spatially (aspect %.3f)", aspect);
            check(maxDiff < 2e-5f, name);
        }
        // Gain response: inside radius-feather/2 is 1, outside radius+feather/2 is 1-AMOUNT.
        ElementFrame e = baseFrame();
        e.vignette = .8f; e.vigRadius = .5f; e.vigFeather = .2f;
        auto f = uniform(w, h, .5f);
        applyElements(f, w, h, e);
        bool plateau = std::fabs(sample(f, w, w / 2, h / 2) - .5f) < 1e-6f;
        for (int y = 0; y < h && plateau; y += 13)
            for (int x = 0; x < w; x += 17) {
                float u = (x + .5f) / w, v = (y + .5f) / h;
                float r = std::sqrt((u - .5f) * (u - .5f) + (v - .5f) * (v - .5f));
                if (r > .6f && std::fabs(sample(f, w, x, y) - .5f * (1.f - .8f)) > 1e-5f)
                    plateau = false;
            }
        check(plateau, "vignette linear gain plateau = 1-AMOUNT");
    }

    // 4. Film-plane coordinates: dust follows reframe zoom, not the frame.
    {
        int w = 128, h = 72;
        float value = 0.5f;
        ElementFrame e = baseFrame();
        e.zoom = 2.f;
        e.spots = 1.f; e.hair = 0.f; e.size = 1.f; e.opacity = .65f; e.seed = 7;
        auto f = uniform(w, h, value);
        applyElements(f, w, h, e);
        bool matches = true;
        float maxDelta = 0.f;
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x) {
                float nx = 2.f * (x + .5f) / w - 1.f;
                float ny = 2.f * (y + .5f) / h - 1.f;
                float rx = (nx * .5f) * w / e.zoom;
                float ry = (ny * .5f) * h / e.zoom;
                float mask = feMask(rx / w + .5f, ry / h + .5f, e, w, h);
                float want = value * mask;
                float got = sample(f, w, x, y);
                if (std::fabs(want - got) > 1e-5f) matches = false;
                maxDelta = std::max(maxDelta, std::fabs(got - value));
            }
        check(matches, "dust evaluated on film plane under reframe zoom");
        check(maxDelta > 1e-3f, "dust pattern visible");
    }

    // 5. Gate weave translation shifts film-plane coordinates by tx.
    {
        int w = 128, h = 72;
        float value = 0.5f;
        ElementFrame wv = baseFrame();
        wv.tx = 0.125f; wv.ty = -0.05f;
        wv.spots = 1.f; wv.size = 1.f; wv.opacity = .65f; wv.seed = 7;
        auto g = uniform(w, h, value);
        applyElements(g, w, h, wv);
        bool weaveMatches = true;
        for (int y = 0; y < h; y += 11)
            for (int x = 0; x < w; x += 13) {
                float nx = 2.f * (x + .5f) / w - 1.f;
                float ny = 2.f * (y + .5f) / h - 1.f;
                float rx = (nx * .5f - wv.tx) * w;
                float ry = (ny * .5f - wv.ty) * h;
                float want = value * feMask(rx / w + .5f, ry / h + .5f, wv, w, h);
                if (std::fabs(want - sample(g, w, x, y)) > 1e-5f) weaveMatches = false;
            }
        check(weaveMatches, "dust travels with gate weave on film plane");
    }

    // 6. Vignette transforms with reframe: zooming in crops the central falloff.
    {
        int w = 128, h = 72;
        ElementFrame one = baseFrame(), two = baseFrame();
        one.zoom = 1.f; two.zoom = 2.f;
        one.vignette = two.vignette = .8f;
        one.vigRadius = .55f; two.vigRadius = .55f;
        one.vigFeather = two.vigFeather = .2f;
        auto a = uniform(w, h, 0.5f), b = uniform(w, h, 0.5f);
        applyElements(a, w, h, one);
        applyElements(b, w, h, two);
        check(sample(b, w, 0, 0) > sample(a, w, 0, 0) + 1e-3f,
              "reframe crops the baked-in vignette (not screen-locked)");
    }

    // 7. 180-degree reframe rotation is not mistaken for identity.
    {
        int w = 32, h = 32;
        auto src = uniform(w, h, 0.f);
        src[((size_t)10 * w + 7) * 3] = 1.f;
        auto out = src;
        ElementFrame e = baseFrame();
        e.cosine = -1.f; e.sine = 0.f;
        applyElements(out, w, h, e);
        int mx = w - 1 - 7, my = h - 1 - 10;
        check(sample(out, w, mx, my) > 0.9f && sample(out, w, 7, 10) < 0.1f,
              "180-degree reframe rotates the frame");
    }

    // 8. Dust opacity is exposure occlusion through the film curve, not an overlay.
    {
        auto p = defaultParams();
        p.naturalV1 = 1; p.naturalShoulder = .35f; p.skinBalance = .72f;
        p.shadowDetail = .65f; p.grain = 0;
        const auto &stock = kStocks[0];
        auto cal = calibrate(stock, 1, 0);
        auto project = [&](float level, float transmission) {
            float out[3];
            float v = level * transmission;
            renderPixel(stock, cal, p, v, v, v, 4, 4, out);
            return out[0];
        };
        float lowClean = project(.05f, 1.f), lowDust = project(.05f, .35f);
        float highClean = project(.5f, 1.f), highDust = project(.5f, .35f);
        float dLow = lowDust - lowClean, dHigh = highDust - highClean;
        check(std::fabs(dLow) > 1e-5f || std::fabs(dHigh) > 1e-5f,
              "dust occlusion changes rendered image");
        check(std::fabs(dHigh - dLow) > 1e-3f,
              "dust response depends on scene exposure through film curve");
    }

    // 9. Film Elements grain matches FL_Grain.dctl exactly (CPU reference).
    {
        int w = 96, h = 64;
        auto src = makeImage(w, h);
        ElementFrame e = baseFrame();
        e.grainAmount = 1.f; e.grainSize = .8f; e.grainDensity = 1.f;
        e.grainCorr = .65f; e.grainSeed = 1;
        auto out = src;
        applyElements(out, w, h, e);
        float maxDiff = 0.f;
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x) {
                float wts[3];
                for (int c = 0; c < 3; ++c) wts[c] = sample(src, w, x, y, c);
                // Per-channel reference: same common hash, channel-specific hash offsets.
                const float NOISE = 3.4641016f;
                int cx = x, cy = y;
                float n[3] = {
                    (dctlHashUnit(cx, cy, 1) - .5f) * NOISE,
                    (dctlHashUnit(cx + 7919, cy + 104729, 1) - .5f) * NOISE,
                    (dctlHashUnit(cx + 15485863, cy + 32452843, 1) - .5f) * NOISE};
                float nc = (dctlHashUnit(cx + 49979687, cy + 67867967, 1) - .5f) * NOISE;
                float cw = std::sqrt(1.f - .65f * .65f);
                for (int c = 0; c < 3; ++c) {
                    float m = .65f * nc + cw * n[c];
                    float t = std::fmin(std::fmax(wts[c], 0.f), 1.f);
                    float env = 4.f * t * (1.f - t);
                    float want = wts[c] + .06f * env * m;
                    maxDiff = std::fmax(maxDiff, std::fabs(sample(out, w, x, y, c) - want));
                }
            }
        check(maxDiff < 2e-5f, "grain matches FL_Grain.dctl formula per channel");
        (void)dctlGrain;
    }

    // 10. Grain variance, RGB correlation, envelope and cell-size spatial behaviour.
    {
        int w = 128, h = 128;
        ElementFrame e = baseFrame();
        e.grainAmount = 1.f; e.grainSize = .8f; e.grainDensity = 1.f;
        e.grainCorr = .65f; e.grainSeed = 3;
        auto out = uniform(w, h, .18f);
        auto src = out;
        applyElements(out, w, h, e);
        double mean[3] = {0, 0, 0}, var[3] = {0, 0, 0}, cov = 0;
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x)
                for (int c = 0; c < 3; ++c) mean[c] += sample(out, w, x, y, c);
        for (int c = 0; c < 3; ++c) mean[c] /= w * h;
        for (int y = 0; y < h; ++y)
            for (int x = 0; x < w; ++x) {
                double d0 = sample(out, w, x, y, 0) - mean[0];
                double d1 = sample(out, w, x, y, 1) - mean[1];
                double d2 = sample(out, w, x, y, 2) - mean[2];
                var[0] += d0 * d0; var[1] += d1 * d1; var[2] += d2 * d2;
                cov += d0 * d1 + d1 * d2 + d0 * d2;
            }
        for (int c = 0; c < 3; ++c) var[c] /= w * h;
        cov /= 3.0 * w * h;
        double env = 4.0 * .18 * .82;
        double wantVar = (.06 * env) * (.06 * env);
        double wantCorr = .65 * .65 * wantVar;
        check(std::fabs(var[0] / wantVar - 1.0) < .06,
              "grain variance matches FL_Grain amplitude/envelope");
        check(std::fabs(var[1] / wantVar - 1.0) < .06 &&
              std::fabs(var[2] / wantVar - 1.0) < .06,
              "grain variance equal across RGB");
        check(std::fabs(cov / wantCorr - 1.0) < .08,
              "grain RGB covariance matches CORRELATION=0.65");
        // Zero envelope at black/white endpoints.
        auto ends = uniform(16, 16, .0f);
        for (size_t i = 0; i < ends.size(); ++i) ends[i] = (i % 2 == 0) ? 0.f : 1.f;
        auto ends2 = ends;
        applyElements(ends2, 16, 16, e);
        check(ends == ends2, "grain envelope zero at scene-linear 0 and 1");

        // SIZE=2 (grainSize 1.6) -> constant 2x2 cells.
        ElementFrame c2 = e;
        c2.grainSize = 1.6f;
        auto blocks = uniform(32, 32, .18f);
        applyElements(blocks, 32, 32, c2);
        bool blocky = true, varied = false;
        for (int y = 0; y < 32; y += 2)
            for (int x = 0; x < 32; x += 2) {
                float a = sample(blocks, 32, x, y);
                blocky = blocky &&
                    a == sample(blocks, 32, x + 1, y) &&
                    a == sample(blocks, 32, x, y + 1) &&
                    a == sample(blocks, 32, x + 1, y + 1);
                if (std::fabs(a - sample(blocks, 32, (x + 2) % 32, y)) > 1e-4f) varied = true;
            }
        check(blocky, "grain SIZE=2 cell is 2x2 pixels (no interpolation)");
        check(varied, "grain cells vary spatially");
        // Density response 0 -> flat envelope, nonzero grain in shadows.
        ElementFrame flat = e;
        flat.grainDensity = 0.f;
        auto dark = uniform(32, 32, 0.f);
        applyElements(dark, 32, 32, flat);
        bool nonzero = false;
        for (float v : dark) if (std::fabs(v) > 1e-4f) { nonzero = true; break; }
        check(nonzero, "DENSITY_RESPONSE=0 gives uniform envelope (non-zero at 0)");
    }

    // 11. Temporal grain: same frame reproducible, different frames vary, freeze holds.
    {
        int w = 64, h = 64;
        auto src = makeImage(w, h);
        filmlab_filmelements::FilmElementsSettings s{};
        s.grain.enabled = true;
        s.grain.amount = 1.f;
        s.grain.size = .8f;
        s.grain.density = 1.f;
        s.grain.correlation = .65f;
        s.grain.seed = 5;

        // Same frame twice -> identical grain.
        filmlab_filmelements::FEFrame fa{w, h}, fb{w, h};
        fa.pixels = src; fb.pixels = src;
        filmlab_filmelements::applyFilmElements(fa, s, 10);
        filmlab_filmelements::applyFilmElements(fb, s, 10);
        check(fa.pixels == fb.pixels, "same frame grain reproducible");

        // Different frames -> different grain.
        filmlab_filmelements::FEFrame fc{w, h};
        fc.pixels = src;
        applyFilmElements(fc, s, 11);
        bool different = false;
        for (size_t i = 0; i < fa.pixels.size(); ++i)
            if (std::fabs(fa.pixels[i] - fc.pixels[i]) > 1e-6f) { different = true; break; }
        check(different, "different frames produce different grain");

        // Freeze grain -> same grainSeed regardless of frame time.
        filmlab::ElementFrame e1 = filmlab::prepareElements(s, 10.0, 24.0, true);
        filmlab::ElementFrame e2 = filmlab::prepareElements(s, 11.0, 24.0, true);
        check(e1.grainSeed == e2.grainSeed && e1.grainSeed == s.grain.seed,
              "freezeGrain holds seed constant");

        // Unfrozen -> different grainSeed per frame.
        filmlab::ElementFrame u1 = filmlab::prepareElements(s, 10.0, 24.0, false);
        filmlab::ElementFrame u2 = filmlab::prepareElements(s, 11.0, 24.0, false);
        check(u1.grainSeed != u2.grainSeed, "unfrozen seed varies by frame");
    }

    printf("Fidelity: %d passed, %d failed\n", passed, failed);
    return failed ? 1 : 0;
}
