#import <Metal/Metal.h>
#include <cstdlib>
#include <cstddef>
#include "metal_pixel.h"

namespace filmlab {
#if defined(__arm64__)
struct FilmPipeline {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> pipeline;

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
        if (!pipeline) NSLog(@"FilmLab Metal pipeline unavailable: %@", error);
    }
};
#endif

bool metalPixels(float *data, int width, int height, int x, int y, const FilmStock &s,
                 const Calibration &cal, const Params &p, bool finish, bool display) {
#if defined(__arm64__)
    @autoreleasepool {
        static FilmPipeline gpu;
        if (!gpu.pipeline || !gpu.queue) return false;
        const size_t bytes = size_t(width) * height * 3 * sizeof(float);
        if (bytes > gpu.device.maxBufferLength) return false;
        id<MTLBuffer> buf = [gpu.device newBufferWithBytes:data length:bytes
                                                  options:MTLResourceStorageModeShared];
        if (!buf) return false;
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
        [enc dispatchThreads:MTLSizeMake(width, height, 1)
            threadsPerThreadgroup:MTLSizeMake(gpu.pipeline.threadExecutionWidth, 4, 1)];
        [enc endEncoding];
        [cmd commit];
        [cmd waitUntilCompleted];
        if (cmd.status != MTLCommandBufferStatusCompleted) return false;
        std::memcpy(data, buf.contents, bytes);
        static dispatch_once_t once;
        dispatch_once(&once, ^{
            NSLog(@"FilmLab Metal film kernel completed on %@ (%dx%d)", gpu.device.name, width, height);
        });
        return true;
    }
#else
    return false;
#endif
}
} // namespace filmlab
