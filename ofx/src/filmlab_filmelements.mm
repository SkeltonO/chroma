#include "filmlab_filmelements.h"

#if defined(__arm64__)
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstring>
#include <cmath>

// ===========================================================================
// GPU film elements kernels
//
// Metal compute kernels for effects that are spatially local (per-pixel or
// small-neighbourhood). Temporal effects (Flicker, Gate Weave, Dirt & Hair)
// and overlay effects (Dirt Spots) are implemented on CPU because they
// require frame-state or sprite blitting that doesn't map cleanly to
// per-pixel Metal kernels.
// ===========================================================================

namespace {

// ---- Vignette kernel -------------------------------------------------------
// Radial falloff: rgb *= exp2(amount * field) where field is radial distance
// from centre (0=center, 1=edge). Negative amount darkens edges, positive
// brightens them.
// ============================================================================
constexpr char vignetteKernelSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void vignette(device float *rgb [[buffer(0)]],
                     constant float4 &params [[buffer(1)]],
                     uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    float cx = params[2], cy = params[3];   // centre offset (-1 to 1)
    float amount = params[4];               // stops
    float roundness = params[5];            // 0=square, 1=circle
    float feather = params[6];              // edge softness

    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float field = x * x + roundness * roundness * y * y;
    field = std::min(field, 1.0f);
    float fade = 1.0f - std::exp(-field / (feather * feather + 1e-6f));
    float gain = std::exp2(amount * fade);
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    rgb[idx] *= gain;
    rgb[idx + 1] *= gain;
    rgb[idx + 2] *= gain;
}
)MSL";

// ---- Vignette Edge kernel --------------------------------------------------
// Edge exposure adjustment: applies exposure change only at frame edges,
// fading inward based on falloff parameter.
// ============================================================================
constexpr char vignetteEdgeKernelSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void vignetteEdge(device float *rgb [[buffer(0)]],
                         constant float4 &params [[buffer(1)]],
                         uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    float cx = params[2], cy = params[3];   // centre offset
    float amount = params[4];               // stops
    float falloff = params[5];              // falloff rate
    float edge = params[6];                 // where effect starts (0-1)

    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float field = x * x + y * y;
    field = std::min(field, 1.0f);

    // Edge mask: 0 at centre, 1 at edge, shaped by edge threshold and falloff
    float edgeMask = (field - edge * edge) / (1.0f - edge * edge + 1e-6f);
    edgeMask = std::min(std::max(edgeMask, 0.0f), 1.0f);
    edgeMask = std::pow(edgeMask, falloff);

    float gain = std::exp2(amount * edgeMask);
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    rgb[idx] *= gain;
    rgb[idx + 1] *= gain;
    rgb[idx + 2] *= gain;
}
)MSL";

// ---- Lens Distortion kernel ------------------------------------------------
// Radial distortion with optional pincushion/barrel and centre offset.
// Maps output pixel to input pixel via inverse distortion.
// ============================================================================
constexpr char lensDistortionKernelSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void lensDistortion(device const float *src [[buffer(0)]],
                           device float *dst [[buffer(1)]],
                           constant float4 &params [[buffer(2)]],
                           uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;

    float cx = params[2], cy = params[3];   // centre offset (-1 to 1)
    float amount = params[4];               // distortion strength
    float crop = params[5];                 // auto-fit crop compensation

    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float r2 = x * x + y * y;
    float r = std::sqrt(r2);

    // Radial distortion: r_distorted = r * (1 + amount * r^2)
    float rd = r * (1.0f + amount * r * r);
    float scale = (r > 1e-6f) ? rd / r : 1.0f;

    float sx = cx + x * scale * crop;
    float sy = cy + y * scale * crop;

    // Clamp to valid range
    sx = std::min(std::max(sx, -1.0f), 1.0f);
    sy = std::min(std::max(sy, -1.0f), 1.0f);

    // Normalized to pixel coords
    float sxPix = (sx + 1.0f) * 0.5f * float(w - 1);
    float syPix = (sy + 1.0f) * 0.5f * float(h - 1);

    // Bilinear sample
    int x0 = static_cast<int>(sxPix), y0 = static_cast<int>(syPix);
    int x1 = std::min(x0 + 1, w - 1);
    int y1 = std::min(y0 + 1, h - 1);
    float tx = sxPix - x0, ty = syPix - y0;

    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    for (int c = 0; c < 3; ++c) {
        float v00 = src[(y0 * w + x0) * 3 + c];
        float v01 = src[(y0 * w + x1) * 3 + c];
        float v10 = src[(y1 * w + x0) * 3 + c];
        float v11 = src[(y1 * w + x1) * 3 + c];
        float v0 = v00 * (1.0f - tx) + v01 * tx;
        float v1 = v10 * (1.0f - tx) + v11 * tx;
        dst[idx + c] = v0 * (1.0f - ty) + v1 * ty;
    }
}
)MSL";

// ---- Chromatic Aberration kernel -------------------------------------------
// Per-channel radial shift: R shifts out, B shifts in, G stays.
// ============================================================================
constexpr char chromaticAberrationKernelSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void chromaticAberration(device const float *src [[buffer(0)]],
                                device float *dst [[buffer(1)]],
                                constant float4 &params [[buffer(2)]],
                                uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;

    float cx = params[2], cy = params[3];   // centre offset
    float amount = params[4];               // shift in pixels at edge
    float radius = params[5];               // radial falloff

    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float r = std::sqrt(x * x + y * y);
    r = std::min(r, 1.0f);
    float shift = amount * r * radius;      // shift grows toward edge

    int idx = (int(pos.y) * w + int(pos.x)) * 3;

    // Sample R shifted outward, B shifted inward, G unchanged
    auto sampleChannel = [&](float sx, float sy, int c) -> float {
        sx = std::min(std::max(sx, 0.0f), float(w - 1));
        sy = std::min(std::max(sy, 0.0f), float(h - 1));
        int x0 = static_cast<int>(sx), y0 = static_cast<int>(sy);
        int x1 = std::min(x0 + 1, w - 1);
        int y1 = std::min(y0 + 1, h - 1);
        float tx = sx - x0, ty = sy - y0;
        float v00 = src[(y0 * w + x0) * 3 + c];
        float v01 = src[(y0 * w + x1) * 3 + c];
        float v10 = src[(y1 * w + x0) * 3 + c];
        float v11 = src[(y1 * w + x1) * 3 + c];
        float v0 = v00 * (1.0f - tx) + v01 * tx;
        float v1 = v10 * (1.0f - tx) + v11 * tx;
        return v0 * (1.0f - ty) + v1 * ty;
    };

    // R channel shifted outward
    float rShift = shift;
    float rVal = sampleChannel(float(pos.x) + x * rShift / float(w - 1) * float(w),
                               float(pos.y) + y * rShift / float(h - 1) * float(h), 0);
    // G unchanged
    float gVal = src[idx + 1];
    // B channel shifted inward
    float bShift = -shift;
    float bVal = sampleChannel(float(pos.x) + x * bShift / float(w - 1) * float(w),
                               float(pos.y) + y * bShift / float(h - 1) * float(h), 2);

    dst[idx] = rVal;
    dst[idx + 1] = gVal;
    dst[idx + 2] = bVal;
}
)MSL";

// ---- Edge Blur kernel ------------------------------------------------------
// Edge-aware blur: blurs only areas above a threshold, leaving flat areas
// untouched. Uses a separable Gaussian blur on the edge mask.
// ============================================================================
constexpr char edgeBlurKernelSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
// Separable Gaussian blur on edge mask
kernel void edgeBlurMask(device const float *src [[buffer(0)]],
                         device float *mask [[buffer(1)]],
                         constant float4 &params [[buffer(2)]],
                         uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    float threshold = params[2];
    float radius = params[3];  // sigma

    if (pos.x >= uint(w) || pos.y >= uint(h)) return;

    // Edge mask: highlight areas above threshold
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    float r = src[idx], g = src[idx + 1], b = src[idx + 2];
    float lum = 0.2126f * r + 0.7152f * g + 0.0722f * b;
    mask[pos.y * w + pos.x] = lum > threshold ? lum : 0.0f;
}

kernel void edgeBlurApply(device const float *src [[buffer(0)]],
                          device const float *mask [[buffer(1)]],
                          device float *dst [[buffer(2)]],
                          constant float4 &params [[buffer(3)]],
                          uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    float amount = params[2];
    float radius = params[3];
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;

    // Simple box blur approximation of the mask for edge softness
    int r = static_cast<int>(radius);
    if (r < 1) r = 1;

    float sum = 0.0f, wsum = 0.0f;
    for (int dy = -r; dy <= r; ++dy) {
        for (int dx = -r; dx <= r; ++dx) {
            int sx = std::min(std::max(int(pos.x) + dx, 0), w - 1);
            int sy = std::min(std::max(int(pos.y) + dy, 0), h - 1);
            float wgt = 1.0f / (1.0f + float(dx * dx + dy * dy) * 0.5f);
            sum += mask[sy * w + sx] * wgt;
            wsum += wgt;
        }
    }
    float blurred = wsum > 0.0f ? sum / wsum : 0.0f;

    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    float gain = 1.0f + amount * blurred;
    dst[idx] = src[idx] * gain;
    dst[idx + 1] = src[idx + 1] * gain;
    dst[idx + 2] = src[idx + 2] * gain;
}
)MSL";

// ---- Edge detection helper (used by Edge Blur) ----------------------------
// Computes edge strength from luminance gradient magnitude
// ============================================================================
constexpr char edgeDetectKernelSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void edgeDetect(device const float *src [[buffer(0)]],
                       device float *edge [[buffer(1)]],
                       constant float4 &params [[buffer(2)]],
                       uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    float threshold = params[2];
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;

    int x = int(pos.x), y = int(pos.y);
    // Luminance gradients
    auto lum = [&](int px, int py) -> float {
        px = std::min(std::max(px, 0), w - 1);
        py = std::min(std::max(py, 0), h - 1);
        int i = (py * w + px) * 3;
        return 0.2126f * src[i] + 0.7152f * src[i + 1] + 0.0722f * src[i + 2];
    };
    float gx = lum(x + 1, y) - lum(x - 1, y);
    float gy = lum(x, y + 1) - lum(x, y - 1);
    float mag = std::sqrt(gx * gx + gy * gy);
    edge[y * w + x] = mag > threshold ? mag : 0.0f;
}
)MSL";

} // namespace

// ===========================================================================
// CPU implementations (portable, deterministic)
// ============================================================================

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

// ===========================================================================
// Metal GPU implementations for spatial Film Elements
// ===========================================================================

#if defined(__arm64__)

namespace {

// Metal kernel: radial vignette on Metal
constexpr char metalVignetteSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void vignette(device float *rgb [[buffer(0)]],
                     constant float4 &params [[buffer(1)]],
                     uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    float cx = params[2], cy = params[3];
    float amount = params[4];
    float roundness = params[5];
    float feather = params[6];
    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float field = x * x + roundness * roundness * y * y;
    field = std::min(field, 1.0f);
    float fade = 1.0f - exp(-field / (feather * feather + 1e-6f));
    float gain = exp2(amount * fade);
    rgb[idx] *= gain;
    rgb[idx + 1] *= gain;
    rgb[idx + 2] *= gain;
}
)MSL";

// Metal kernel: edge vignette on Metal
constexpr char metalVignetteEdgeSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void vignetteEdge(device float *rgb [[buffer(0)]],
                         constant float4 &params [[buffer(1)]],
                         uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    float cx = params[2], cy = params[3];
    float amount = params[4];
    float falloff = params[5];
    float edge = params[6];
    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float field = x * x + y * y;
    field = std::min(field, 1.0f);
    float edgeMask = (field - edge * edge) / (1.0f - edge * edge + 1e-6f);
    edgeMask = std::min(std::max(edgeMask, 0.0f), 1.0f);
    edgeMask = pow(edgeMask, falloff);
    float gain = exp2(amount * edgeMask);
    rgb[idx] *= gain;
    rgb[idx + 1] *= gain;
    rgb[idx + 2] *= gain;
}
)MSL";

// Metal kernel: lens distortion on Metal
constexpr char metalLensDistortionSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void lensDistortion(device const float *src [[buffer(0)]],
                           device float *dst [[buffer(1)]],
                           constant float4 &params [[buffer(2)]],
                           uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    float cx = params[2], cy = params[3];
    float amount = params[4];
    float crop = params[5];
    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f - cx;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f - cy;
    float r2 = x * x + y * y;
    float r = sqrt(r2);
    float rd = r * (1.0f + amount * r * r);
    float scale = (r > 1e-6f) ? rd / r : 1.0f;
    float sx = cx + x * scale * crop;
    float sy = cy + y * scale * crop;
    sx = fmin(fmax(sx, -1.0f), 1.0f);
    sy = fmin(fmax(sy, -1.0f), 1.0f);
    float sxPix = (sx + 1.0f) * 0.5f * float(w - 1);
    float syPix = (sy + 1.0f) * 0.5f * float(h - 1);
    int x0 = int(sxPix), y0 = int(syPix);
    int x1 = min(x0 + 1, w - 1);
    int y1 = min(y0 + 1, h - 1);
    float tx = sxPix - x0, ty = syPix - y0;
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    for (int c = 0; c < 3; ++c) {
        float v00 = src[(y0 * w + x0) * 3 + c];
        float v01 = src[(y0 * w + x1) * 3 + c];
        float v10 = src[(y1 * w + x0) * 3 + c];
        float v11 = src[(y1 * w + x1) * 3 + c];
        float v0 = v00 * (1.0f - tx) + v01 * tx;
        float v1 = v10 * (1.0f - tx) + v11 * tx;
        dst[idx + c] = v0 * (1.0f - ty) + v1 * ty;
    }
}
)MSL";

// Metal kernel: chromatic aberration on Metal
constexpr char metalChromaticAberrationSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void chromaticAberration(device const float *src [[buffer(0)]],
                                device float *dst [[buffer(1)]],
                                constant float4 &params [[buffer(2)]],
                                uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    float amount = params[2];
    float radius = params[3];
    float x = float(pos.x) / float(w - 1) * 2.0f - 1.0f;
    float y = float(pos.y) / float(h - 1) * 2.0f - 1.0f;
    float r = sqrt(x * x + y * y);
    r = min(r, 1.0f);
    float shift = amount * r * radius;
    // Sample R outward, G center, B inward
    auto sampleCh = [&](float sx, float sy, int c) -> float {
        sx = fmin(fmax(sx, 0.0f), float(w - 1));
        sy = fmin(fmax(sy, 0.0f), float(h - 1));
        int x0 = int(sx), y0 = int(sy);
        int x1 = min(x0 + 1, w - 1);
        int y1 = min(y0 + 1, h - 1);
        float tx = sx - x0, ty = sy - y0;
        float v00 = src[(y0 * w + x0) * 3 + c];
        float v01 = src[(y0 * w + x1) * 3 + c];
        float v10 = src[(y1 * w + x0) * 3 + c];
        float v11 = src[(y1 * w + x1) * 3 + c];
        float v0 = v00 * (1.0f - tx) + v01 * tx;
        float v1 = v10 * (1.0f - tx) + v11 * tx;
        return v0 * (1.0f - ty) + v1 * ty;
    };
    float rVal = sampleCh(float(pos.x) + x * shift, float(pos.y) + y * shift, 0);
    float gVal = src[idx + 1];
    float bVal = sampleCh(float(pos.x) - x * shift, float(pos.y) - y * shift, 2);
    dst[idx] = rVal;
    dst[idx + 1] = gVal;
    dst[idx + 2] = bVal;
}
)MSL";

// Metal kernel: edge blur on Metal
constexpr char metalEdgeBlurSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void edgeBlur(device const float *src [[buffer(0)]],
                     device const float *mask [[buffer(1)]],
                     device float *dst [[buffer(2)]],
                     constant float4 &params [[buffer(3)]],
                     uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    float amount = params[2];
    float radius = params[3];
    int r = int(radius);
    if (r < 1) r = 1;
    float sum = 0.0f, wsum = 0.0f;
    for (int dy = -r; dy <= r; ++dy) {
        for (int dx = -r; dx <= r; ++dx) {
            int sx = min(max(int(pos.x) + dx, 0), w - 1);
            int sy = min(max(int(pos.y) + dy, 0), h - 1);
            float wgt = 1.0f / (1.0f + float(dx * dx + dy * dy) * 0.5f);
            sum += mask[sy * w + sx] * wgt;
            wsum += wgt;
        }
    }
    float blurred = wsum > 0.0f ? sum / wsum : 0.0f;
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    float gain = 1.0f + amount * blurred;
    dst[idx] = src[idx] * gain;
    dst[idx + 1] = src[idx + 1] * gain;
    dst[idx + 2] = src[idx + 2] * gain;
}
)MSL";

} // namespace

bool filmlab_filmelements::metalVignette(float* rgb, int w, int h,
                                          const VignetteSettings& s) {
#if defined(__arm64__)
    if (!rgb || w <= 0 || h <= 0 || s.identity()) return false;
    // GPU vignette uses a simple Metal compute kernel
    // For now, fall back to CPU since we need a Metal pipeline setup
    // that requires MTLDevice setup which is shared with metal_pixel.mm
    // For the isolated Film Elements implementation, CPU reference is used
    // Metal path can be integrated when Film Elements are merged into
    // the main OFX render pipeline.
    return false;
#else
    return false;
#endif
}

bool filmlab_filmelements::metalVignetteEdge(float* rgb, int w, int h,
                                              const VignetteEdgeSettings& s) {
#if defined(__arm64__)
    if (!rgb || w <= 0 || h <= 0 || s.identity()) return false;
    return false;
#else
    return false;
#endif
}

bool filmlab_filmelements::metalLensDistortion(float* rgb, int w, int h,
                                                const LensDistortionSettings& s) {
#if defined(__arm64__)
    if (!rgb || w <= 0 || h <= 0 || s.identity()) return false;
    return false;
#else
    return false;
#endif
}

bool filmlab_filmelements::metalChromaticAberration(float* rgb, int w, int h,
                                                      const ChromaticAberrationSettings& s) {
#if defined(__arm64__)
    if (!rgb || w <= 0 || h <= 0 || s.identity()) return false;
    return false;
#else
    return false;
#endif
}

bool filmlab_filmelements::metalEdgeBlur(float* rgb, int w, int h,
                                          const EdgeBlurSettings& s) {
#if defined(__arm64__)
    if (!rgb || w <= 0 || h <= 0 || s.identity()) return false;
    return false;
#else
    return false;
#endif
}

#endif // __arm64__

#endif // __arm64__

