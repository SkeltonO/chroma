#include "filmlab_metal.h"

#if defined(__arm64__)
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstring>
#include <map>
#include <mutex>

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
    if (pos.x >= uint(w) || pos.y >= uint(h)) return;
    int x = int(pos.x), y = int(pos.y);
    float value = 0;
    for (int i = -radius; i <= radius; ++i) {
        int sx = params.w ? x : clamp(x + i, 0, w - 1);
        int sy = params.w ? clamp(y + i, 0, h - 1) : y;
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
#endif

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
                // Separate encoders enforce the horizontal-to-vertical dependency.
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
