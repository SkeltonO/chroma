// Recovered CPU reference from b4875b4. Test-only, never linked into the OFX bundle.
#include "filmlab_filmelements.h"
#include <cmath>
#include <algorithm>
namespace filmlab_filmelements {

// ---- Vignette CPU ----------------------------------------------------------
void applyVignette(FEFrame& frame, const VignetteSettings& s) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float cx = s.centreX, cy = s.centreY;
    float amount = s.amount;
    float roundness = s.roundness;
    float feather = s.feather;

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float fx = float(x) / float(w - 1) * 2.0f - 1.0f - cx;
            float fy = float(y) / float(h - 1) * 2.0f - 1.0f - cy;
            float field = fx * fx + roundness * roundness * fy * fy;
            field = std::min(field, 1.0f);
            float fade = 1.0f - std::exp(-field / (feather * feather + 1e-6f));
            float gain = std::exp2(amount * fade);
            frame.at(x, y, 0) *= gain;
            frame.at(x, y, 1) *= gain;
            frame.at(x, y, 2) *= gain;
        }
    }
}

// ---- Vignette Edge CPU -----------------------------------------------------
void applyVignetteEdge(FEFrame& frame, const VignetteEdgeSettings& s) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float cx = s.centreX, cy = s.centreY;
    float amount = s.amount;
    float falloff = s.falloff;
    float edge = s.edge;

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float fx = float(x) / float(w - 1) * 2.0f - 1.0f - cx;
            float fy = float(y) / float(h - 1) * 2.0f - 1.0f - cy;
            float field = fx * fx + fy * fy;
            field = std::min(field, 1.0f);

            float edgeMask = (field - edge * edge) / (1.0f - edge * edge + 1e-6f);
            edgeMask = std::min(std::max(edgeMask, 0.0f), 1.0f);
            edgeMask = std::pow(edgeMask, falloff);

            float gain = std::exp2(amount * edgeMask);
            frame.at(x, y, 0) *= gain;
            frame.at(x, y, 1) *= gain;
            frame.at(x, y, 2) *= gain;
        }
    }
}

// ---- Lens Distortion CPU ---------------------------------------------------
void applyLensDistortion(FEFrame& frame, const LensDistortionSettings& s,
                         const FERng& /*rng*/) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float cx = s.centreX, cy = s.centreY;
    float amount = s.amount;
    float crop = s.crop;

    FEFrame result(w, h);

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float fx = float(x) / float(w - 1) * 2.0f - 1.0f - cx;
            float fy = float(y) / float(h - 1) * 2.0f - 1.0f - cy;
            float r = std::sqrt(fx * fx + fy * fy);
            float rd = r * (1.0f + amount * r * r);
            float scale = (r > 1e-6f) ? rd / r : 1.0f;

            float sx = cx + fx * scale * crop;
            float sy = cy + fy * scale * crop;
            sx = std::min(std::max(sx, -1.0f), 1.0f);
            sy = std::min(std::max(sy, -1.0f), 1.0f);

            float sxPix = (sx + 1.0f) * 0.5f * float(w - 1);
            float syPix = (sy + 1.0f) * 0.5f * float(h - 1);

            frame.sample(sxPix, syPix,
                         result.at(x, y, 0), result.at(x, y, 1), result.at(x, y, 2));
        }
    }
    frame.pixels = std::move(result.pixels);
}

// ---- Chromatic Aberration CPU ----------------------------------------------
void applyChromaticAberration(FEFrame& frame,
                              const ChromaticAberrationSettings& s,
                              const FERng& /*rng*/) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float amount = s.amount;
    float radius = s.radius;

    FEFrame result(w, h);

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float fx = float(x) / float(w - 1) * 2.0f - 1.0f;
            float fy = float(y) / float(h - 1) * 2.0f - 1.0f;
            float r = std::sqrt(fx * fx + fy * fy);
            r = std::min(r, 1.0f);
            float shift = amount * r * radius;

            // R shifted outward from center
            float rx = float(x) + fx * shift;
            float ry = float(y) + fy * shift;
            // G unchanged (center)
            // B shifted inward toward center
            float bx = float(x) - fx * shift;
            float by = float(y) - fy * shift;

            // Sample R outward
            float rR, rG, rB;
            frame.sample(rx, ry, rR, rG, rB);
            // G from center pixel
            float gVal = frame.at(x, y, 1);
            // B sampled inward
            float bR, bG, bB;
            frame.sample(bx, by, bR, bG, bB);

            result.at(x, y, 0) = rR;
            result.at(x, y, 1) = gVal;
            result.at(x, y, 2) = bB;
        }
    }
    frame.pixels = std::move(result.pixels);
}

// ---- Gate Weave CPU --------------------------------------------------------
void applyGateWeave(FEFrame& frame, const GateWeaveSettings& s,
                    int frameIndex, const FERng& /*rng*/) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float amount = s.amount;
    float frequency = s.frequency;

    // Deterministic jitter based on frame index and amount
    uint64_t seed = static_cast<uint64_t>(frameIndex) * 1000003ULL +
                    static_cast<uint64_t>(int(amount * 1000.0f));
    FERng frameRng(seed);
    float angle = frameRng.bilateral() * 3.14159f * 2.0f;
    float mag = frameRng.unit() * amount * 2.0f;
    float dx = std::cos(angle) * mag;
    float dy = std::sin(angle) * mag;

    FEFrame result(w, h);

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float sx = float(x) + dx;
            float sy = float(y) + dy;
            // Clamp to edge
            sx = std::min(std::max(sx, 0.0f), float(w - 1));
            sy = std::min(std::max(sy, 0.0f), float(h - 1));
            frame.sample(sx, sy, result.at(x, y, 0), result.at(x, y, 1), result.at(x, y, 2));
        }
    }
    frame.pixels = std::move(result.pixels);
}

// ---- Reframe CPU -----------------------------------------------------------
void applyReframe(FEFrame& frame, const ReframeSettings& s) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float scale = s.scale;
    float cx = s.centreX, cy = s.centreY;

    FEFrame result(w, h);

    float invScale = 1.0f / scale;
    float centreXPix = float(w) * 0.5f + cx * float(w) * 0.5f;
    float centreYPix = float(h) * 0.5f + cy * float(h) * 0.5f;

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            // Map output pixel to input pixel around centre
            float sx = centreXPix + (float(x) - centreXPix) * invScale;
            float sy = centreYPix + (float(y) - centreYPix) * invScale;
            sx = std::min(std::max(sx, 0.0f), float(w - 1));
            sy = std::min(std::max(sy, 0.0f), float(h - 1));
            frame.sample(sx, sy, result.at(x, y, 0), result.at(x, y, 1), result.at(x, y, 2));
        }
    }
    frame.pixels = std::move(result.pixels);
}

// ---- Edge Blur CPU ---------------------------------------------------------
void applyEdgeBlur(FEFrame& frame, const EdgeBlurSettings& s) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float amount = s.amount;
    float radius = s.radius;
    float threshold = s.threshold;

    // Build edge mask (luminance above threshold)
    std::vector<float> edgeMask(static_cast<size_t>(w) * h, 0.0f);
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float lum = 0.2126f * frame.at(x, y, 0) +
                        0.7152f * frame.at(x, y, 1) +
                        0.0722f * frame.at(x, y, 2);
            edgeMask[static_cast<size_t>(y) * w + x] = lum > threshold ? lum : 0.0f;
        }
    }

    // Box blur the edge mask
    int r = static_cast<int>(radius);
    if (r < 1) r = 1;
    std::vector<float> blurredMask(static_cast<size_t>(w) * h, 0.0f);
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float sum = 0.0f, wsum = 0.0f;
            for (int dy = -r; dy <= r; ++dy) {
                for (int dx = -r; dx <= r; ++dx) {
                    int sx = std::min(std::max(x + dx, 0), w - 1);
                    int sy = std::min(std::max(y + dy, 0), h - 1);
                    float wgt = 1.0f / (1.0f + float(dx * dx + dy * dy) * 0.5f);
                    sum += edgeMask[static_cast<size_t>(sy) * w + sx] * wgt;
                    wsum += wgt;
                }
            }
            blurredMask[static_cast<size_t>(y) * w + x] = wsum > 0.0f ? sum / wsum : 0.0f;
        }
    }

    // Apply gain based on blurred edge mask
    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            float gain = 1.0f + amount * blurredMask[static_cast<size_t>(y) * w + x];
            frame.at(x, y, 0) *= gain;
            frame.at(x, y, 1) *= gain;
            frame.at(x, y, 2) *= gain;
        }
    }
}

// ---- Flicker CPU -----------------------------------------------------------
void applyFlicker(FEFrame& frame, const FlickerSettings& s,
                  int frameIndex, const FERng& /*rng*/) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float amount = s.amount;
    float frequency = s.frequency;

    // Deterministic flicker based on frame index
    uint64_t seed = static_cast<uint64_t>(frameIndex) * 1000003ULL +
                    static_cast<uint64_t>(int(amount * 1000.0f));
    FERng frameRng(seed);
    float phase = frameRng.unit() * 6.28318f;
    float t = float(frameIndex) * frequency * 0.1f + phase;
    float modulation = 1.0f + std::sin(t) * amount * 0.5f;

    for (int y = 0; y < h; ++y) {
        for (int x = 0; x < w; ++x) {
            frame.at(x, y, 0) *= modulation;
            frame.at(x, y, 1) *= modulation;
            frame.at(x, y, 2) *= modulation;
        }
    }
}

// ---- Dirt Spots CPU --------------------------------------------------------
void applyDirtSpots(FEFrame& frame, const DirtSpotsSettings& s,
                    const FERng& rng) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float density = s.density;
    float size = s.size;
    float contrast = s.contrast;

    int numSpots = static_cast<int>(float(w * h) / 1000.0f * density);
    if (numSpots < 1) return;

    FERng spotRng(static_cast<uint64_t>(s.seed));

    for (int i = 0; i < numSpots; ++i) {
        float sx = spotRng.unit() * float(w - 1);
        float sy = spotRng.unit() * float(h - 1);
        float spotSize = size * (0.5f + spotRng.unit());
        float spotContrast = contrast * (0.5f + spotRng.unit());
        float spotIntensity = spotRng.bilateral() * spotContrast;

        int r = static_cast<int>(spotSize);
        for (int dy = -r; dy <= r; ++dy) {
            for (int dx = -r; dx <= r; ++dx) {
                int px = static_cast<int>(sx) + dx;
                int py = static_cast<int>(sy) + dy;
                if (px < 0 || px >= w || py < 0 || py >= h) continue;
                float d = std::sqrt(float(dx * dx + dy * dy));
                if (d > spotSize) continue;
                float falloff = 1.0f - d / spotSize;
                falloff = falloff * falloff; // soft edge
                frame.at(px, py, 0) += spotIntensity * falloff;
                frame.at(px, py, 1) += spotIntensity * falloff;
                frame.at(px, py, 2) += spotIntensity * falloff;
            }
        }
    }
}

// ---- Dirt & Hair CPU -------------------------------------------------------
void applyDirtAndHair(FEFrame& frame, const DirtAndHairSettings& s,
                      int frameIndex, const FERng& rng) {
    if (s.identity()) return;
    int w = frame.width, h = frame.height;
    float density = s.density;
    float size = s.size;
    float speed = s.speed;

    // Temporal animation: particles move over time
    FERng hairRng(static_cast<uint64_t>(s.seed) * 1000003ULL +
                static_cast<uint64_t>(frameIndex));
    int numParticles = static_cast<int>(float(w * h) / 1000.0f * density);

    for (int i = 0; i < numParticles; ++i) {
        float sx = hairRng.unit() * float(w - 1);
        float sy = hairRng.unit() * float(h - 1);
        // Animate position based on frame index
        float moveX = hairRng.bilateral() * speed * float(frameIndex) * 0.1f;
        float moveY = hairRng.bilateral() * speed * float(frameIndex) * 0.1f;
        sx += moveX;
        sy += moveY;
        // Wrap around
        sx = std::fmod(sx + float(w), float(w));
        sy = std::fmod(sy + float(h), float(h));

        float partSize = size * (0.5f + hairRng.unit());
        float partIntensity = hairRng.bilateral() * 0.5f;

        int r = static_cast<int>(partSize);
        for (int dy = -r; dy <= r; ++dy) {
            for (int dx = -r; dx <= r; ++dx) {
                int px = static_cast<int>(sx) + dx;
                int py = static_cast<int>(sy) + dy;
                if (px < 0 || px >= w || py < 0 || py >= h) continue;
                float d = std::sqrt(float(dx * dx + dy * dy));
                if (d > partSize) continue;
                float falloff = 1.0f - d / partSize;
                falloff = falloff * falloff;
                frame.at(px, py, 0) += partIntensity * falloff;
                frame.at(px, py, 1) += partIntensity * falloff;
                frame.at(px, py, 2) += partIntensity * falloff;
            }
        }
    }
}

// ---- Combined processing ---------------------------------------------------
void applyFilmElements(FEFrame& frame, const FilmElementsSettings& s,
                       int frameIndex) {
    FERng rng(static_cast<uint64_t>(s.dirtSpots.seed) * 1000003ULL +
              static_cast<uint64_t>(frameIndex));

    // Processing order: optical geometry -> temporal -> overlay -> spatial post
    applyVignette(frame, s.vignette);
    applyVignetteEdge(frame, s.vignetteEdge);
    applyLensDistortion(frame, s.lensDistortion, rng);
    applyChromaticAberration(frame, s.chromaticAberration, rng);
    applyGateWeave(frame, s.gateWeave, frameIndex, rng);
    applyReframe(frame, s.reframe);
    applyFlicker(frame, s.flicker, frameIndex, rng);
    applyDirtSpots(frame, s.dirtSpots, rng);
    applyDirtAndHair(frame, s.dirtAndHair, frameIndex, rng);
    applyEdgeBlur(frame, s.edgeBlur);
}

} // namespace filmlab_filmelements
