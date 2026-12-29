#include "filmlab_metal.h"

#if defined(__arm64__)
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstring>

namespace {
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

    BlurRuntime() {
        if (!queue) return;
        id<MTLLibrary> library = [device newLibraryWithSource:[NSString stringWithUTF8String:source]
                                                    options:nil error:nil];
        id<MTLFunction> function = [library newFunctionWithName:@"filmBlur"];
        if (function)
            pipeline = [device newComputePipelineStateWithFunction:function error:nil];
    }
};
}
#endif

bool filmlab::metalBlur(float *data, int h, int w, const float *kernel, int radius) {
#if defined(__arm64__)
    if (!data || !kernel || h <= 0 || w <= 0 || radius <= 0 ||
        radius > 32767 || (size_t)h * w > INT_MAX - radius) return false;
    @autoreleasepool {
        @try {
            static const BlurRuntime runtime;
            if (!runtime.pipeline) return false;
            const size_t bytes = (size_t)h * w * sizeof(float);
            if (bytes > runtime.device.maxBufferLength) return false;
            id<MTLBuffer> image = [runtime.device newBufferWithBytes:data length:bytes
                                                              options:MTLResourceStorageModeShared];
            id<MTLBuffer> temp = [runtime.device newBufferWithLength:bytes
                                                              options:MTLResourceStorageModePrivate];
            id<MTLBuffer> weights = [runtime.device newBufferWithBytes:kernel
                                                   length:(2 * radius + 1) * sizeof(float)
                                                  options:MTLResourceStorageModeShared];
            if (!image || !temp || !weights) return false;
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
            std::memcpy(data, image.contents, bytes);
            return true;
        } @catch (NSException *) {
            return false;
        }
    }
#else
    return false;
#endif
}
