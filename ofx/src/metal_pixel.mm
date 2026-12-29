#import <Metal/Metal.h>
#include <cstdlib>
#include <mutex>
#include <cstddef>
#include <map>
#include "metal_pixel.h"

namespace filmlab {
#if defined(__arm64__)
// Metal buffer pool: retains released buffers per size class so that
// consecutive frames reuse GPU memory instead of reallocating. Thread-safe;
// used by metalPixels() and metalBlur() for persistent, reusable buffers.
struct MetalBufferPool {
    std::mutex lock;
    // Map from allocation size to a small stack of idle buffers.
    std::map<size_t, std::vector<id<MTLBuffer>>> pools;
    size_t total_bytes = 0;
    static constexpr size_t kMaxTotalBytes = 512ULL * 1024 * 1024; // 512 MiB cap
    static constexpr int kMaxPerSize = 4;

    id<MTLBuffer> acquire(id<MTLDevice> device, size_t bytes) {
        std::lock_guard<std::mutex> guard(lock);
        auto it = pools.lower_bound(bytes);
        if (it != pools.end() && !it->second.empty()) {
            id<MTLBuffer> buf = it->second.back();
            it->second.pop_back();
            total_bytes -= buf.length;
            return buf;
        }
        return [device newBufferWithLength:bytes options:MTLResourceStorageModeShared];
    }

    void recycle(id<MTLDevice> device, id<MTLBuffer> buffer) {
        if (!buffer) return;
        size_t bytes = buffer.length;
        std::lock_guard<std::mutex> guard(lock);
        auto &vec = pools[bytes];
        if (vec.size() >= kMaxPerSize) {
            // Release oldest buffer to make room.
            total_bytes -= vec.front().length;
            vec.erase(vec.begin());
        }
        // Enforce global cap.
        while (total_bytes + bytes > kMaxTotalBytes && !pools.empty()) {
            auto oldest = pools.begin();
            total_bytes -= oldest->second.front().length;
            oldest->second.erase(oldest->second.begin());
            if (oldest->second.empty()) pools.erase(oldest);
        }
        vec.push_back(buffer);
        total_bytes += bytes;
    }

    void clear() {
        std::lock_guard<std::mutex> guard(lock);
        pools.clear();
        total_bytes = 0;
    }
};

struct FilmPipeline {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> pipeline;

    MetalBufferPool buffer_pool;

    // A render takes exclusive ownership until the command completes.
    // Concurrent frames never share storage.
    std::mutex pipelineLock;

    id<MTLBuffer> acquire(size_t bytes) {
        return buffer_pool.acquire(device, bytes);
    }

    void recycle(id<MTLBuffer> buffer) {
        buffer_pool.recycle(device, buffer);
    }

    FilmPipeline() {
        device = MTLCreateSystemDefaultDevice();
        if (!device || std::getenv("FILMLAB_DISABLE_METAL")) return;
        queue = [device newCommandQueue];
        NSString *source = [NSString stringWithUTF8String:
#include "film_shader.inc"
        ];
        MTLCompileOptions *options = [MTLCompileOptions new];
        if (@available(macOS 15.0, *)) options.mathMode = MTLMathModeSafe;
        else options.fastMathEnabled = NO;
        NSError *error = nil;
        id<MTLLibrary> lib = [device newLibraryWithSource:source options:options error:&error];
        id<MTLFunction> fn = [lib newFunctionWithName:@"film"];
        if (fn) pipeline = [device newComputePipelineStateWithFunction:fn error:&error];
        if (!pipeline) NSLog(@"CHROMA Metal pipeline unavailable: %@", error);
    }
};
#endif

bool metalPixels(float *data, int width, int height, int x, int y, const FilmStock &s,
                 const Calibration &cal, const Params &p, bool finish, bool display) {
#if defined(__arm64__)
    if (!data || width <= 0 || height <= 0 ||
        (size_t)width > std::numeric_limits<size_t>::max() / (3 * sizeof(float) * (size_t)height))
        return false;
    @autoreleasepool {
        @try {
            static FilmPipeline gpu;
            if (!gpu.device || !gpu.pipeline || !gpu.queue) return false;
            const size_t bytes = (size_t)width * (size_t)height * 3 * sizeof(float);
            if (bytes > gpu.device.maxBufferLength) return false;
            id<MTLBuffer> buf = gpu.acquire(bytes);
            if (!buf) return false;
            std::memcpy(buf.contents, data, bytes);
            id<MTLCommandBuffer> cmd = [gpu.queue commandBuffer];
            id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
            if (!enc) return false;
            [enc setComputePipelineState:gpu.pipeline];
            [enc setBuffer:buf offset:0 atIndex:0];
            constexpr size_t offset = offsetof(FilmStock, negGamma);
            [enc setBytes:&s.negGamma length:sizeof(s)-offset atIndex:1];
            [enc setBytes:&cal length:sizeof(cal) atIndex:2];
            [enc setBytes:&p length:sizeof(p) atIndex:3];
            int origin[] = {x, y, finish, display};
            [enc setBytes:origin length:sizeof(origin) atIndex:4];
            const NSUInteger lanes = gpu.pipeline.threadExecutionWidth;
            const NSUInteger maxThreads = gpu.pipeline.maxTotalThreadsPerThreadgroup;
            const NSUInteger perGroup = std::max<NSUInteger>(
                1, std::min<NSUInteger>(4, maxThreads / std::max<NSUInteger>(1, lanes)));
            [enc dispatchThreads:MTLSizeMake(width, height, 1)
                threadsPerThreadgroup:MTLSizeMake(lanes, perGroup, 1)];
            [enc endEncoding];
            [cmd commit];
            [cmd waitUntilCompleted];
            if (cmd.status != MTLCommandBufferStatusCompleted) return false;
            std::memcpy(data, buf.contents, bytes);
            gpu.recycle(buf);
            static dispatch_once_t once;
            dispatch_once(&once, ^{
                NSLog(@"CHROMA Metal film kernel completed on %@ (%dx%d)", gpu.device.name, width, height);
            });
            return true;
        } @catch (NSException *exception) {
            NSLog(@"CHROMA Metal film kernel failed: %@", exception);
            return false;
        }
    }
#else
    return false;
#endif
}
} // namespace filmlab
