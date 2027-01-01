#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

// CHROMA Film Elements v2.0 — shared infrastructure.
//
// This module implements the thirteen Film Elements capabilities as independent,
// GPU-compatible processing stages. All effects are neutral (disabled) by
// default and preserve existing image appearance when their amount is zero.
//
// Effects are grouped into four processing domains:
//
//   A. Optical geometry:    Chromatic Aberration, Lens Distortion,
//                            Gate Weave, Reframe
//   B. Spatial processing:  Edge Blur
//   C. Procedural/temporal: Dirt & Hair, Dirt Spots, Flicker
//   D. Optical shading:     Vignette, Vignette Edge
//
// Existing CHROMA capabilities (Grain, Halation, MTF) are NOT reimplemented
// here — they already exist in ofx/src/filmlab_core.h and ofx/src/filmlab_metal.mm.
//
namespace filmlab_filmelements {

// ---------------------------------------------------------------------------
// Deterministic PRNG
//
// Hash-based PCG-style generator. Seed is frame-indexed for temporal stability
// but deterministic for scrubbing/seeking. No external dependencies.
// ---------------------------------------------------------------------------

struct FERng {
    uint64_t state;
    uint64_t inc;

    explicit FERng(uint64_t seed) : state(0), inc(seed + 1) {
        state += 0x9E3779B97F4A7C15ULL + inc;
        state = (state ^ (state >> 29)) * 0xBF58476D1CE4E5B9ULL;
        state = (state ^ (state >> 29)) * 0x94D049BB133111EBULL;
        state = state ^ (state >> 29);
        inc += state;
    }

    uint32_t next() {
        state += inc;
        state = (state ^ (state >> 29)) * 0xBF58476D1CE4E5B9ULL;
        state = (state ^ (state >> 29)) * 0x94D049BB133111EBULL;
        return (uint32_t)((state ^ (state >> 29)) >> 12);
    }

    float unit() { return next() * (1.0f / 4294967296.0f); }
    float bilateral() { return unit() * 2.0f - 1.0f; }
};

// ---------------------------------------------------------------------------
// Frame buffer wrapper (mirrors filmlab_lens::Frame pattern)
// ---------------------------------------------------------------------------

struct FEFrame {
    int width, height;
    std::vector<float> pixels;  // interleaved RGB, size = width*height*3

    FEFrame(int w, int h) : width(w), height(h),
        pixels(static_cast<size_t>(w) * h * 3) {}

    float& at(int x, int y, int c) {
        return pixels[static_cast<size_t>(y) * width * 3 +
                      static_cast<size_t>(x) * 3 + c];
    }
    const float& at(int x, int y, int c) const {
        return pixels[static_cast<size_t>(y) * width * 3 +
                      static_cast<size_t>(x) * 3 + c];
    }

    float luminance(int x, int y) const {
        const float r = at(x, y, 0), g = at(x, y, 1), b = at(x, y, 2);
        return 0.2126f * r + 0.7152f * g + 0.0722f * b;
    }

    // Bilinear sample with clamp-to-edge
    void sample(float fx, float fy, float& r, float& g, float& b) const {
        fx = std::min(std::max(fx, 0.0f), static_cast<float>(width - 1));
        fy = std::min(std::max(fy, 0.0f), static_cast<float>(height - 1));
        const int x0 = static_cast<int>(fx), y0 = static_cast<int>(fy);
        const int x1 = std::min(x0 + 1, width - 1);
        const int y1 = std::min(y0 + 1, height - 1);
        const float tx = fx - x0, ty = fy - y0;
        for (int c = 0; c < 3; ++c) {
            const float v00 = at(x0, y0, c);
            const float v01 = at(x1, y0, c);
            const float v10 = at(x0, y1, c);
            const float v11 = at(x1, y1, c);
            const float v0 = v00 * (1.0f - tx) + v01 * tx;
            const float v1 = v10 * (1.0f - tx) + v11 * tx;
            if (c == 0) r = v0 * (1.0f - ty) + v1 * ty;
            else if (c == 1) g = v0 * (1.0f - ty) + v1 * ty;
            else b = v0 * (1.0f - ty) + v1 * ty;
        }
    }
};

// ---------------------------------------------------------------------------
// Base parameters shared by all effects
// ---------------------------------------------------------------------------

struct FEParams {
    float amount = 0.0f;   // 0 = neutral, 1 = full effect
    float mix = 1.0f;      // blend of effect over source
    int seed = 1;          // random seed for procedural effects
    bool enabled = false;  // master enable switch

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

// ---------------------------------------------------------------------------
// Effect-specific Settings
// ---------------------------------------------------------------------------

// A. Optical geometry

struct ChromaticAberrationSettings {
    float direction = 0;
    float amount = 0.0f;     // shift amount in pixels at frame edge
    float radius = 1.0f;     // radial falloff (0=edge, 1=center)
    float mix = 1.0f;        // blend of effect over source
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

struct LensDistortionSettings {
    float amount = 0.0f;     // distortion strength (-1 barrel, +1 pincushion)
    float centreX = 0.0f;    // optical centre offset (-1 to 1)
    float centreY = 0.0f;
    float crop = 1.0f;       // auto-fit crop compensation
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

struct GateWeaveSettings {
    float amount = 0.0f;     // jitter amount in pixels
    float frequency = 1.0f;  // cycles per second
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

struct ReframeSettings {
    float rotation = 0;
    float scale = 1.0f;      // resize factor
    float centreX = 0.0f;    // anchor offset (-1 to 1)
    float centreY = 0.0f;
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || (rotation == 0 && scale == 1.0f && centreX == 0.0f && centreY == 0.0f);
    }
};

// B. Spatial processing

struct EdgeBlurSettings {
    float amount = 0.0f;     // blur strength at edges
    float radius = 8.0f;     // blur radius in pixels
    float threshold = 0.5f;  // edge threshold (linear)
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

// C. Procedural / temporal

struct FlickerSettings {
    float amount = 0.0f;     // intensity modulation depth
    float frequency = 1.0f;  // cycles per second
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

struct DirtSpotsSettings {
    float density = 0.0f;    // spots per 1000 pixels
    float size = 2.0f;       // spot radius in pixels
    float contrast = 1.0f;   // spot contrast
    int seed = 1;
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || density == 0.0f;
    }
};

struct DirtAndHairSettings {
    float density = 0.0f;    // particles per 1000 pixels
    float size = 1.0f;       // particle size in pixels
    float speed = 1.0f;      // animation speed (frames per second)
    int seed = 1;
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || density == 0.0f;
    }
};

// D. Optical shading

struct VignetteSettings {
    float amount = 0.0f;     // FL_Vignette AMOUNT (0..1 linear gain at edge)
    float centreX = 0.0f;    // legacy offset fields, retained for source/save layout
    float centreY = 0.0f;
    float roundness = 1.0f;
    float feather = 0.5f;
    float radialCentreX = 0.5f; // FL_Vignette CENTER_X
    float radialCentreY = 0.5f; // FL_Vignette CENTER_Y
    float radius = 0.75f;       // FL_Vignette RADIUS
    float radialFeather = 0.5f; // FL_Vignette FEATHER
    float aspect = 1.0f;        // FL_Vignette ASPECT (width/height)
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

struct VignetteEdgeSettings {
    float amount = 0.0f;     // edge exposure adjustment (stops)
    float centreX = 0.0f;    // centre offset (-1 to 1)
    float centreY = 0.0f;
    float falloff = 0.5f;    // falloff rate
    float edge = 0.5f;       // where the edge effect starts (0-1)
    float mix = 1.0f;
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

// FL_Grain companion settings, mapped from the existing grain controls when
// Film Elements grain is enabled. Shared CPU/Metal element math evaluates it.
struct GrainSettings {
    float amount = 0.0f;     // FL_Grain AMOUNT
    float size = 0.8f;       // CHROMA grain size; cell px = round(size/0.8)
    float density = 1.0f;    // FL_Grain DENSITY_RESPONSE (0..1)
    float correlation = 0.65f; // FL_Grain CORRELATION (1 = shared, 0 = independent)
    int seed = 0;            // FL_Grain SEED
    bool enabled = false;

    bool identity() const {
        return !enabled || amount == 0.0f;
    }
};

// ---------------------------------------------------------------------------
struct FilmElementsSettings {
    int seed=1;
    int persistence=3;
    GrainSettings grain;
    ChromaticAberrationSettings chromaticAberration;
    LensDistortionSettings lensDistortion;
    GateWeaveSettings gateWeave;
    ReframeSettings reframe;
    EdgeBlurSettings edgeBlur;
    FlickerSettings flicker;
    DirtSpotsSettings dirtSpots;
    DirtAndHairSettings dirtAndHair;
    VignetteSettings vignette;
    VignetteEdgeSettings vignetteEdge;

    bool identity() const {
        return chromaticAberration.identity() &&
               lensDistortion.identity() &&
               gateWeave.identity() &&
               reframe.identity() &&
               edgeBlur.identity() &&
               flicker.identity() &&
               dirtSpots.identity() &&
               dirtAndHair.identity() &&
               vignette.identity() &&
               vignetteEdge.identity() &&
               grain.identity();
    }
};

#ifdef CHROMA_REFERENCE_ELEMENTS
void applyChromaticAberration(FEFrame& frame, const ChromaticAberrationSettings& s,
                              const FERng& rng);

void applyLensDistortion(FEFrame& frame, const LensDistortionSettings& s,
                         const FERng& rng);

void applyGateWeave(FEFrame& frame, const GateWeaveSettings& s,
                    int frameIndex, const FERng& rng);

void applyReframe(FEFrame& frame, const ReframeSettings& s);

// B. Spatial processing

void applyEdgeBlur(FEFrame& frame, const EdgeBlurSettings& s);

// C. Procedural / temporal

void applyFlicker(FEFrame& frame, const FlickerSettings& s,
                  int frameIndex, const FERng& rng);

void applyDirtSpots(FEFrame& frame, const DirtSpotsSettings& s,
                    const FERng& rng);

void applyDirtAndHair(FEFrame& frame, const DirtAndHairSettings& s,
                      int frameIndex, const FERng& rng);

// D. Optical shading

void applyVignette(FEFrame& frame, const VignetteSettings& s);

void applyVignetteEdge(FEFrame& frame, const VignetteEdgeSettings& s);

#endif
void applyFilmElements(FEFrame& frame, const FilmElementsSettings& s,
                       int frameIndex);

} // namespace filmlab_filmelements
