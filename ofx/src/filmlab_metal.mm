#include "filmlab_metal.h"

#if defined(__arm64__)
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstring>
#include <map>
#include <mutex>
#include <vector>
#include <cmath>

namespace {
// Metal buffer pool shared by metalBlur() calls. Retains image and temp
// buffers per size class so consecutive blur passes reuse GPU memory instead
// of reallocating. Thread-safe.
struct BlurBufferPool {
    struct Key {
        size_t bytes;
        MTLResourceOptions options;
        bool operator<(const Key &o) const {
            if (bytes != o.bytes) return bytes < o.bytes;
            return options < o.options;
        }
        bool operator==(const Key &o) const {
            return bytes == o.bytes && options == o.options;
        }
    };
    std::mutex lock;
    std::map<Key, std::vector<id<MTLBuffer>>> pools;
    size_t total_bytes = 0;
    static constexpr size_t kMaxTotalBytes = 256ULL * 1024 * 1024; // 256 MiB cap
    static constexpr int kMaxPerSize = 4;

    id<MTLBuffer> acquire(id<MTLDevice> device, size_t bytes,
                          MTLResourceOptions options) {
        std::lock_guard<std::mutex> guard(lock);
        Key key{bytes, options};
        auto it = pools.lower_bound(key);
        if (it != pools.end() && it->first == key && !it->second.empty()) {
            id<MTLBuffer> buf = it->second.back();
            it->second.pop_back();
            total_bytes -= buf.length;
            return buf;
        }
        return [device newBufferWithLength:bytes options:options];
    }

    void recycle(id<MTLDevice> device, id<MTLBuffer> buffer) {
        if (!buffer) return;
        size_t bytes = buffer.length;
        MTLResourceOptions options = buffer.storageMode;
        std::lock_guard<std::mutex> guard(lock);
        Key key{bytes, options};
        auto &vec = pools[key];
        if (vec.size() >= kMaxPerSize) {
            total_bytes -= vec.front().length;
            vec.erase(vec.begin());
        }
        while (total_bytes + bytes > kMaxTotalBytes && !pools.empty()) {
            auto oldest = pools.begin();
            total_bytes -= oldest->second.front().length;
            oldest->second.erase(oldest->second.begin());
            if (oldest->second.empty()) pools.erase(oldest);
        }
        vec.push_back(buffer);
        total_bytes += bytes;
    }
};

// Metal blur kernel: separable horizontal+vertical Gaussian blur.
// Each axis is a separate encoder to enforce the dependency.
constexpr char source[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void filmBlur(device const float *src [[buffer(0)]],
                     device float *dst [[buffer(1)]],
                     device const float *weights [[buffer(2)]],
                     constant int4 &params [[buffer(3)]],
                     uint2 pos [[thread_position_in_grid]]) {
    int w = params.x, h = params.y, radius = params.z;
    int axis = params.w;
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int x = int(pos.x), y = int(pos.y);
    float value = 0;
    for (int i = -radius; i <= radius; ++i) {
        int sx = axis ? x : clamp(x + i, 0, w - 1);
        int sy = axis ? clamp(y + i, 0, h - 1) : y;
        value = fma(src[sy * w + sx], weights[i + radius], value);
    }
    dst[y * w + x] = value;
}
)MSL";

// Initialization is serialized by C++ local-static semantics. Metal queues
// allow simultaneous submitters. Buffers and commands belong to one call.
struct BlurRuntime {
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    id<MTLCommandQueue> queue = [device newCommandQueue];
    id<MTLComputePipelineState> pipeline = nil;
    BlurBufferPool pool;

    BlurRuntime() {
        if (!queue) return;
        id<MTLLibrary> library = [device newLibraryWithSource:[NSString stringWithUTF8String:source]
                                                    options:nil error:nil];
        id<MTLFunction> function = [library newFunctionWithName:@"filmBlur"];
        if (function)
            pipeline = [device newComputePipelineStateWithFunction:function error:nil];
    }
};
} // namespace

bool filmlab::metalBlur(float *data, int h, int w, const float *kernel, int radius) {
#if defined(__arm64__)
    if (!data || !kernel || h <= 0 || w <= 0 || radius <= 0 ||
        radius > 32767 || (size_t)h * w > INT_MAX - radius) return false;
    @autoreleasepool {
        @try {
            static BlurRuntime runtime;
            if (!runtime.pipeline) return false;
            const size_t bytes = (size_t)h * w * sizeof(float);
            if (bytes > runtime.device.maxBufferLength) return false;

            id<MTLBuffer> image = runtime.pool.acquire(runtime.device, bytes,
                                                       MTLResourceStorageModeShared);
            id<MTLBuffer> temp = runtime.pool.acquire(runtime.device, bytes,
                                                      MTLResourceStorageModePrivate);
            id<MTLBuffer> weights = runtime.pool.acquire(runtime.device,
                (2 * radius + 1) * sizeof(float), MTLResourceStorageModeShared);
            if (!image || !temp || !weights) return false;

            // Upload input image and kernel weights.
            std::memcpy(image.contents, data, bytes);
            std::memcpy(weights.contents, kernel, (2 * radius + 1) * sizeof(float));

            id<MTLCommandBuffer> command = [runtime.queue commandBuffer];
            const NSUInteger lanes = runtime.pipeline.threadExecutionWidth;
            for (int axis = 0; axis < 2; ++axis) {
                id<MTLComputeCommandEncoder> encoder = [command computeCommandEncoder];
                if (!encoder) return false;
                [encoder setComputePipelineState:runtime.pipeline];
                [encoder setBuffer:(axis ? temp : image) offset:0 atIndex:0];
                [encoder setBuffer:(axis ? image : temp) offset:0 atIndex:1];
                [encoder setBuffer:weights offset:0 atIndex:2];
                const int params[] = {w, h, radius, axis};
                [encoder setBytes:params length:sizeof(params) atIndex:3];
                [encoder dispatchThreads:MTLSizeMake(w, h, 1)
                   threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                [encoder endEncoding];
            }
            [command commit];
            [command waitUntilCompleted];
            if (command.status != MTLCommandBufferStatusCompleted) return false;

            // Read back result and recycle buffers.
            std::memcpy(data, image.contents, bytes);
            runtime.pool.recycle(runtime.device, image);
            runtime.pool.recycle(runtime.device, temp);
            runtime.pool.recycle(runtime.device, weights);
            return true;
        } @catch (NSException *) {
            return false;
        }
    }
#else
    return false;
#endif
}

#endif // __arm64__

// ===========================================================================
// GPU halation (Priority C - GPU spatial processing)
//
// Mathematically equivalent to filmlab::halation() in ofx/src/filmlab_core.h.
// Per channel:
//   plane = max(rgb - threshold, 0)
//   plane = gaussianBlur(plane, sigma)
//   rgb += amount * weight[c] * plane
//
// On failure the caller falls back to the CPU halation() implementation.
// ===========================================================================

#if defined(__arm64__)

namespace {

// Halation pass 1: threshold -> plane (per channel)
constexpr char gpuHalationPass1Source[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void halationPass1(device const float *rgb [[buffer(0)]],
                          device float *plane [[buffer(1)]],
                          constant float4 &params [[buffer(2)]],
                          uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    int c = int(params[2]);
    float threshold = params[3];
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3 + c;
    float v = rgb[idx] - threshold;
    plane[int(pos.y) * w + int(pos.x)] = v > 0.0f ? v : 0.0f;
}
)MSL";

// Halation pass 2: add blurred plane back to rgb (per channel)
constexpr char gpuHalationPass2Source[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void halationPass2(device const float *plane [[buffer(0)]],
                          device float *rgb [[buffer(1)]],
                          device const float *weights [[buffer(2)]],
                          constant float4 &params [[buffer(3)]],
                          uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    int c = int(params[2]);
    float amount = params[3];
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3 + c;
    rgb[idx] += amount * weights[c] * plane[int(pos.y) * w + int(pos.x)];
}
)MSL";

// Halation runtime: persistent pipelines for threshold/add-back passes.
// The Gaussian blur step reuses metalBlur() which already has buffer pooling.
struct HalationRuntime {
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    id<MTLCommandQueue> queue = [device newCommandQueue];
    id<MTLComputePipelineState> pass1Pipeline = nil;
    id<MTLComputePipelineState> pass2Pipeline = nil;
    BlurBufferPool pool;

    HalationRuntime() {
        if (!queue) return;
        auto makePipeline = [&](const char *src, const char *name) {
            id<MTLLibrary> lib = [device newLibraryWithSource:
                [NSString stringWithUTF8String:src] options:nil error:nil];
            id<MTLFunction> fn = [lib newFunctionWithName:
                [NSString stringWithUTF8String:name]];
            if (!fn) return id<MTLComputePipelineState>(nil);
            NSError *err = nil;
            return [device newComputePipelineStateWithFunction:fn error:&err];
        };
        pass1Pipeline = makePipeline(gpuHalationPass1Source, "halationPass1");
        pass2Pipeline = makePipeline(gpuHalationPass2Source, "halationPass2");
    }
};

static HalationRuntime *gHalationRuntime() {
    static HalationRuntime runtime;
    return &runtime;
}

} // namespace

bool filmlab::gpuHalation(float *rgb, int h, int w, float amount, float threshold,
                          float radius, bool mono, const float *weights,
                          const float *spread) {
#if defined(__arm64__)
    if (!rgb || h <= 0 || w <= 0 || amount <= 0.0f || radius <= 0.0f) return false;
    auto *rt = gHalationRuntime();
    if (!rt->device || !rt->queue || !rt->pass1Pipeline || !rt->pass2Pipeline)
        return false;
    @autoreleasepool {
        @try {
            const size_t pixels = size_t(w) * h;
            const size_t bytes = pixels * sizeof(float);
            const float sigma = fmaxf(radius / 2.0f, 1e-3f);
            const int r = (int)std::ceil(3.0f * sigma);

            // Build 1D Gaussian kernel (radius r) for metalBlur()
            std::vector<float> kernel(2 * r + 1);
            float ksum = 0;
            for (int i = -r; i <= r; ++i) {
                kernel[i + r] = expf(-0.5f * (float)(i * i) / (sigma * sigma));
                ksum += kernel[i + r];
            }
            for (float &v : kernel) v /= ksum;

            const float defaultW[3] = {1.0f, mono ? 1.0f : 0.55f,
                                       mono ? 1.0f : 0.25f};
            const float *wgt = weights ? weights : defaultW;

            for (int c = 0; c < 3; ++c) {
                float scale = 1.0f;
                if (spread && !mono) scale = exp2f(spread[c]);
                int scaledRadius = (int)std::ceil(3.0f * sigma * scale);
                if (scaledRadius < 1) scaledRadius = 1;
                if (scaledRadius > r) scaledRadius = r;

                // Allocate plane and rgb buffers
                id<MTLBuffer> plane = rt->pool.acquire(rt->device, bytes,
                                                       MTLResourceStorageModePrivate);
                id<MTLBuffer> rgbBuf = rt->pool.acquire(rt->device,
                    pixels * 3 * sizeof(float), MTLResourceStorageModeShared);
                std::memcpy(rgbBuf.contents, rgb, pixels * 3 * sizeof(float));

                id<MTLCommandBuffer> cmd = [rt->queue commandBuffer];
                const NSUInteger lanes = rt->pass1Pipeline.threadExecutionWidth;

                // Pass 1: threshold -> plane (per channel)
                {
                    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
                    [enc setComputePipelineState:rt->pass1Pipeline];
                    [enc setBuffer:rgbBuf offset:0 atIndex:0];
                    [enc setBuffer:plane offset:0 atIndex:1];
                    const float params[4] = {float(w), float(h), float(c), threshold};
                    [enc setBytes:params length:sizeof(params) atIndex:2];
                    [enc dispatchThreads:MTLSizeMake(w, h, 1)
                       threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                    [enc endEncoding];
                }

                // Gaussian blur on plane using metalBlur() (single channel)
                if (!metalBlur((float *)plane.contents, h, w, kernel.data(), scaledRadius)) {
                    rt->pool.recycle(rt->device, plane);
                    rt->pool.recycle(rt->device, rgbBuf);
                    return false;
                }

                // Pass 2: add blurred plane back to rgb (per channel)
                {
                    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
                    [enc setComputePipelineState:rt->pass2Pipeline];
                    [enc setBuffer:plane offset:0 atIndex:0];
                    [enc setBuffer:rgbBuf offset:0 atIndex:1];
                    [enc setBytes:wgt length:3 * sizeof(float) atIndex:2];
                    const float params[4] = {float(w), float(h), float(c), amount};
                    [enc setBytes:params length:sizeof(params) atIndex:3];
                    [enc dispatchThreads:MTLSizeMake(w, h, 1)
                       threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                    [enc endEncoding];
                }

                [cmd commit];
                [cmd waitUntilCompleted];
                if (cmd.status != MTLCommandBufferStatusCompleted) {
                    rt->pool.recycle(rt->device, plane);
                    rt->pool.recycle(rt->device, rgbBuf);
                    return false;
                }
                std::memcpy(rgb, rgbBuf.contents, pixels * 3 * sizeof(float));
                rt->pool.recycle(rt->device, plane);
                rt->pool.recycle(rt->device, rgbBuf);
            }
            return true;
        } @catch (NSException *) {
            return false;
        }
    }
#else
    return false;
#endif
}

#endif // __arm64__

#if defined(__arm64__)
// ===========================================================================
// GPU diffusion (Priority C - GPU spatial processing)
//
// Mathematically equivalent to the diffusion block in filmlab::finishFrame()
// in ofx/src/filmlab_core.h:
//   For each channel: plane = rgb[channel], plane = gaussianBlur(plane, sigma),
//   rgb = rgb * (1 - amount) + plane * amount.
//
// On failure the caller falls back to the CPU diffusion implementation.
// ===========================================================================

namespace {

// GPU diffusion pass: copy one channel to plane, blur in place, mix back.
constexpr char gpuDiffusionPassSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void diffusionCopyPlane(device const float *rgb [[buffer(0)]],
                               device float *plane [[buffer(1)]],
                               constant int4 &params [[buffer(2)]],
                               uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    int c = int(params[2]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3 + c;
    plane[int(pos.y) * w + int(pos.x)] = rgb[idx];
}

kernel void diffusionMixBack(device const float *plane [[buffer(0)]],
                             device float *rgb [[buffer(1)]],
                             constant float4 &params [[buffer(2)]],
                             uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    int c = int(params[2]);
    float amount = params[3];
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3 + c;
    rgb[idx] = rgb[idx] * (1.0f - amount) + plane[int(pos.y) * w + int(pos.x)] * amount;
}
)MSL";

// Diffusion runtime: persistent pipelines for copy/mix-back passes.
// The Gaussian blur step reuses metalBlur() which already has buffer pooling.
struct DiffusionRuntime {
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    id<MTLCommandQueue> queue = [device newCommandQueue];
    id<MTLComputePipelineState> copyPipeline = nil;
    id<MTLComputePipelineState> mixPipeline = nil;
    BlurBufferPool pool;

    DiffusionRuntime() {
        if (!queue) return;
        auto makePipeline = [&](const char *src, const char *name) {
            id<MTLLibrary> lib = [device newLibraryWithSource:
                [NSString stringWithUTF8String:src] options:nil error:nil];
            id<MTLFunction> fn = [lib newFunctionWithName:
                [NSString stringWithUTF8String:name]];
            if (!fn) return id<MTLComputePipelineState>(nil);
            NSError *err = nil;
            return [device newComputePipelineStateWithFunction:fn error:&err];
        };
        copyPipeline = makePipeline(gpuDiffusionPassSource, "diffusionCopyPlane");
        mixPipeline = makePipeline(gpuDiffusionPassSource, "diffusionMixBack");
    }
};

static DiffusionRuntime *gDiffusionRuntime() {
    static DiffusionRuntime runtime;
    return &runtime;
}
} // namespace

bool filmlab::gpuDiffusion(float *rgb, int h, int w, float amount, float radius,
                           bool mono) {
#if defined(__arm64__)
    if (!rgb || h <= 0 || w <= 0 || amount <= 0.0f || radius <= 0.0f) return false;
    auto *rt = gDiffusionRuntime();
    if (!rt->device || !rt->queue || !rt->copyPipeline || !rt->mixPipeline)
        return false;
    @autoreleasepool {
        @try {
            const size_t pixels = size_t(w) * h;
            const size_t bytes = pixels * sizeof(float);
            const float sigma = fmaxf(radius / 2.0f, 1e-3f);
            const int r = (int)std::ceil(3.0f * sigma);

            // Build 1D Gaussian kernel (radius r) for metalBlur()
            std::vector<float> kernel(2 * r + 1);
            float ksum = 0;
            for (int i = -r; i <= r; ++i) {
                kernel[i + r] = expf(-0.5f * (float)(i * i) / (sigma * sigma));
                ksum += kernel[i + r];
            }
            for (float &v : kernel) v /= ksum;

            id<MTLBuffer> kernelBuf = rt->pool.acquire(rt->device,
                (2 * r + 1) * sizeof(float), MTLResourceStorageModeShared);
            std::memcpy(kernelBuf.contents, kernel.data(),
                        kernel.size() * sizeof(float));

            const int channels = mono ? 1 : 3;
            for (int c = 0; c < channels; ++c) {
                // Allocate plane buffer
                id<MTLBuffer> plane = rt->pool.acquire(rt->device, bytes,
                                                       MTLResourceStorageModePrivate);
                id<MTLBuffer> rgbBuf = rt->pool.acquire(rt->device,
                    pixels * 3 * sizeof(float), MTLResourceStorageModeShared);
                std::memcpy(rgbBuf.contents, rgb, pixels * 3 * sizeof(float));

                id<MTLCommandBuffer> cmd = [rt->queue commandBuffer];
                const NSUInteger lanes = rt->copyPipeline.threadExecutionWidth;

                // Pass 1: copy channel to plane
                {
                    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
                    [enc setComputePipelineState:rt->copyPipeline];
                    [enc setBuffer:rgbBuf offset:0 atIndex:0];
                    [enc setBuffer:plane offset:0 atIndex:1];
                    const int params[4] = {w, h, c, 0};
                    [enc setBytes:params length:sizeof(params) atIndex:2];
                    [enc dispatchThreads:MTLSizeMake(w, h, 1)
                       threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                    [enc endEncoding];
                }

                // Gaussian blur on plane using metalBlur() (single channel)
                if (!metalBlur((float *)plane.contents, h, w, kernel.data(), r)) {
                    rt->pool.recycle(rt->device, plane);
                    rt->pool.recycle(rt->device, rgbBuf);
                    return false;
                }

                // Pass 2: mix blurred plane back into rgb
                {
                    id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
                    [enc setComputePipelineState:rt->mixPipeline];
                    [enc setBuffer:plane offset:0 atIndex:0];
                    [enc setBuffer:rgbBuf offset:0 atIndex:1];
                    const float params[4] = {float(w), float(h), float(c), amount};
                    [enc setBytes:params length:sizeof(params) atIndex:2];
                    [enc dispatchThreads:MTLSizeMake(w, h, 1)
                       threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                    [enc endEncoding];
                }

                [cmd commit];
                [cmd waitUntilCompleted];
                if (cmd.status != MTLCommandBufferStatusCompleted) {
                    rt->pool.recycle(rt->device, plane);
                    rt->pool.recycle(rt->device, rgbBuf);
                    return false;
                }
                std::memcpy(rgb, rgbBuf.contents, pixels * 3 * sizeof(float));
                rt->pool.recycle(rt->device, plane);
                rt->pool.recycle(rt->device, rgbBuf);
            }
            rt->pool.recycle(rt->device, kernelBuf);
            return true;
        } @catch (NSException *) {
            return false;
        }
    }
#else
    return false;
#endif
}

// ===========================================================================
// GPU MTF (Priority C - GPU spatial processing)
//
// Mathematically equivalent to filmlab::applyMtf() in ofx/src/filmlab_core.h:
//   luma = rgb luminance, low = gaussianBlur(luma, radius),
//   detail = luma - low, shaped = luma + (acutance - softness) * detail,
//   gain = clamp(shaped / max(luma, 1e-6), 0, 4), rgb *= gain.
//
// On failure the caller falls back to the CPU applyMtf() implementation.
// ===========================================================================

#endif // __arm64__

#if defined(__arm64__)

namespace {

// GPU MTF pass 1: compute luminance from RGB.
constexpr char gpuMtfLumaSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void mtfComputeLuma(device const float *rgb [[buffer(0)]],
                           device float *luma [[buffer(1)]],
                           uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = (int(pos.y) * w + int(pos.x)) * 3;
    luma[int(pos.y) * w + int(pos.x)] =
        0.2126f * rgb[idx] + 0.7152f * rgb[idx + 1] + 0.0722f * rgb[idx + 2];
}
)MSL";

// GPU MTF pass 3: apply gain from luma and low to RGB.
constexpr char gpuMtfApplyGainSource[] = R"MSL(
#include <metal_stdlib>
using namespace metal;
kernel void mtfApplyGain(device const float *luma [[buffer(0)]],
                         device const float *low [[buffer(1)]],
                         device float *rgb [[buffer(2)]],
                         constant float4 &params [[buffer(3)]],
                         uint2 pos [[thread_position_in_grid]]) {
    int w = int(params[0]), h = int(params[1]);
    float acutance = params[2];
    float softness = params[3];
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int idx = int(pos.y) * w + int(pos.x);
    float l = luma[idx], lo = low[idx];
    float detail = l - lo;
    float shaped = l + acutance * detail - softness * detail;
    float gain = shaped / fmaxf(l, 1e-6f);
    gain = gain < 0.0f ? 0.0f : (gain > 4.0f ? 4.0f : gain);
    int ridx = idx * 3;
    rgb[ridx] *= gain;
    rgb[ridx + 1] *= gain;
    rgb[ridx + 2] *= gain;
}
)MSL";

// MTF runtime: persistent pipelines for luminance/gain passes.
// The Gaussian blur step reuses metalBlur() which already has buffer pooling.
struct MtfRuntime {
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    id<MTLCommandQueue> queue = [device newCommandQueue];
    id<MTLComputePipelineState> lumaPipeline = nil;
    id<MTLComputePipelineState> applyGainPipeline = nil;
    BlurBufferPool pool;

    MtfRuntime() {
        if (!queue) return;
        auto makePipeline = [&](const char *src, const char *name) {
            id<MTLLibrary> lib = [device newLibraryWithSource:
                [NSString stringWithUTF8String:src] options:nil error:nil];
            id<MTLFunction> fn = [lib newFunctionWithName:
                [NSString stringWithUTF8String:name]];
            if (!fn) return id<MTLComputePipelineState>(nil);
            NSError *err = nil;
            return [device newComputePipelineStateWithFunction:fn error:&err];
        };
        lumaPipeline = makePipeline(gpuMtfLumaSource, "mtfComputeLuma");
        applyGainPipeline = makePipeline(gpuMtfApplyGainSource, "mtfApplyGain");
    }
};

static MtfRuntime *gMtfRuntime() {
    static MtfRuntime runtime;
    return &runtime;
}
} // namespace

bool filmlab::gpuMtf(float *rgb, int h, int w, float acutance, float softness,
                     float radius) {
#if defined(__arm64__)
    if (!rgb || h <= 0 || w <= 0 ||
        (acutance <= 0.0f && softness <= 0.0f) || radius <= 0.0f) return false;
    auto *rt = gMtfRuntime();
    if (!rt->device || !rt->queue || !rt->lumaPipeline || !rt->applyGainPipeline)
        return false;
    @autoreleasepool {
        @try {
            const size_t pixels = size_t(w) * h;
            const size_t bytes = pixels * sizeof(float);
            const float sigma = fmaxf(radius / 2.0f, 1e-3f);
            const int r = (int)std::ceil(3.0f * sigma);

            // Build 1D Gaussian kernel (radius r) for metalBlur()
            std::vector<float> kernel(2 * r + 1);
            float ksum = 0;
            for (int i = -r; i <= r; ++i) {
                kernel[i + r] = expf(-0.5f * (float)(i * i) / (sigma * sigma));
                ksum += kernel[i + r];
            }
            for (float &v : kernel) v /= ksum;

            id<MTLBuffer> kernelBuf = rt->pool.acquire(rt->device,
                (2 * r + 1) * sizeof(float), MTLResourceStorageModeShared);
            std::memcpy(kernelBuf.contents, kernel.data(),
                        kernel.size() * sizeof(float));

            // Allocate luma and low buffers
            id<MTLBuffer> lumaBuf = rt->pool.acquire(rt->device, bytes,
                                                     MTLResourceStorageModePrivate);
            id<MTLBuffer> lowBuf = rt->pool.acquire(rt->device, bytes,
                                                   MTLResourceStorageModePrivate);
            id<MTLBuffer> rgbBuf = rt->pool.acquire(rt->device,
                pixels * 3 * sizeof(float), MTLResourceStorageModeShared);
            std::memcpy(rgbBuf.contents, rgb, pixels * 3 * sizeof(float));

            id<MTLCommandBuffer> cmd = [rt->queue commandBuffer];
            const NSUInteger lanes = rt->lumaPipeline.threadExecutionWidth;

            // Pass 1: compute luminance
            {
                id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
                [enc setComputePipelineState:rt->lumaPipeline];
                [enc setBuffer:rgbBuf offset:0 atIndex:0];
                [enc setBuffer:lumaBuf offset:0 atIndex:1];
                [enc dispatchThreads:MTLSizeMake(w, h, 1)
                   threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                [enc endEncoding];
            }

            // Gaussian blur on luma using metalBlur() (single channel)
            if (!metalBlur((float *)lumaBuf.contents, h, w, kernel.data(), r)) {
                rt->pool.recycle(rt->device, lumaBuf);
                rt->pool.recycle(rt->device, lowBuf);
                rt->pool.recycle(rt->device, rgbBuf);
                return false;
            }

            // Pass 3: apply gain to RGB
            {
                id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
                [enc setComputePipelineState:rt->applyGainPipeline];
                [enc setBuffer:lumaBuf offset:0 atIndex:0];
                [enc setBuffer:lowBuf offset:0 atIndex:1];
                [enc setBuffer:rgbBuf offset:0 atIndex:2];
                const float params[4] = {float(w), float(h), acutance, softness};
                [enc setBytes:params length:sizeof(params) atIndex:3];
                [enc dispatchThreads:MTLSizeMake(w, h, 1)
                   threadsPerThreadgroup:MTLSizeMake(lanes, 4, 1)];
                [enc endEncoding];
            }

            [cmd commit];
            [cmd waitUntilCompleted];
            if (cmd.status != MTLCommandBufferStatusCompleted) {
                rt->pool.recycle(rt->device, lumaBuf);
                rt->pool.recycle(rt->device, lowBuf);
                rt->pool.recycle(rt->device, rgbBuf);
                return false;
            }
            std::memcpy(rgb, rgbBuf.contents, pixels * 3 * sizeof(float));
            rt->pool.recycle(rt->device, lumaBuf);
            rt->pool.recycle(rt->device, lowBuf);
            rt->pool.recycle(rt->device, rgbBuf);
            rt->pool.recycle(rt->device, kernelBuf);
            return true;
        } @catch (NSException *) {
            return false;
        }
    }
#else
    return false;
#endif
}

#endif // __arm64__
