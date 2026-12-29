#import <Metal/Metal.h>
#include <cstdlib>
#include <mutex>
#include <cstddef>
#include <map>
#include "metal_pixel.h"
#include "element_frame.h"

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
    // Two 8K RGB32 frames fit on a 16 GiB machine. Cap idle storage
    // across all instances, and never cache oversized frames.
    const size_t kMaxTotalBytes = std::min<size_t>(1ULL<<30, NSProcessInfo.processInfo.physicalMemory/20);
    static constexpr int kMaxPerSize = 4;

    id<MTLBuffer> acquire(id<MTLDevice> device, size_t bytes) {
        std::lock_guard<std::mutex> guard(lock);
        auto it = pools.lower_bound(bytes);
        if (it != pools.end() && it->first <= bytes + bytes/4 && !it->second.empty()) {
            id<MTLBuffer> buf = it->second.back();
            it->second.pop_back();
            if (it->second.empty()) pools.erase(it);
            total_bytes -= buf.length;
            return buf;
        }
        return [device newBufferWithLength:bytes options:MTLResourceStorageModeShared];
    }

    void recycle(id<MTLDevice> device, id<MTLBuffer> buffer) {
        if (!buffer) return;
        size_t bytes = buffer.length;
        std::lock_guard<std::mutex> guard(lock);
        if (bytes > kMaxTotalBytes) return;
        while (total_bytes + bytes > kMaxTotalBytes && !pools.empty()) {
            auto it = pools.begin();
            total_bytes -= it->second.back().length;
            it->second.pop_back();
            if (it->second.empty()) pools.erase(it);
        }
        auto &vec = pools[bytes];
        if (vec.size() >= kMaxPerSize) return;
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
    id<MTLComputePipelineState> spatial, project, elements;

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
        if (lib) {
            elements = [device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"elements"] error:&error];
            spatial = [device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"spatial"] error:&error];
            project = [device newComputePipelineStateWithFunction:[lib newFunctionWithName:@"projectFrame"] error:&error];
        }
        if (!pipeline || !spatial || !project) NSLog(@"CHROMA Metal pipeline unavailable: %@", error);
    }
};
#endif

static bool submit(float *data, int width, int height, int x, int y, const FilmStock &s,
                 const Calibration &cal, const Params &p, bool finish, bool display, bool resident, CapturePass capture) {
#if defined(__arm64__)
    if ((!data && !(capture.decode && capture.output)) || width <= 0 || height <= 0 ||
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
            if(capture.decode) {
                if(!capture.decode(static_cast<float*>(buf.contents))) return false;
            } else std::memcpy(buf.contents, data, bytes);
            id<MTLCommandBuffer> cmd = [gpu.queue commandBuffer];
            id<MTLComputeCommandEncoder> enc = [cmd computeCommandEncoder];
            if (!enc) return false;
            const bool print = resident && !finish && !p.textureSync;
            const bool diffuse = resident && !finish && p.diffusionAmount>0 && p.diffusionRadius>0;
            id<MTLBuffer> scratch = nil;
            if (resident && (!gpu.spatial || !gpu.project)) return false;
            auto blur = [&](int op,float sigma,float a,float b,float c,float threshold,int channel=-1) {
                if (!std::isfinite(sigma) || sigma<=0) return false;
                if (!scratch) scratch=gpu.acquire(bytes);
                if (!scratch) return false;
                sigma=std::min(sigma,128.f);
                int r=int(ceilf(3*sigma));
                float weights[769], sum=0;
                for(int i=-r;i<=r;++i) sum+=(weights[i+r]=expf(-.5f*(i*i)/(sigma*sigma)));
                for(int i=0;i<=2*r;++i) weights[i]/=sum;
                float values[]={a,b,c,threshold};
                [enc setComputePipelineState:gpu.spatial];
                [enc setBuffer:buf offset:0 atIndex:0];
                [enc setBuffer:scratch offset:0 atIndex:1];
                [enc setBytes:weights length:(2*r+1)*sizeof(float) atIndex:2];
                [enc setBytes:values length:sizeof(values) atIndex:4];
                for(int direction=0;direction<2;++direction) {
                    int cfg[]={r,op,channel,direction};
                    [enc setBytes:cfg length:sizeof(cfg) atIndex:3];
                    [enc dispatchThreads:MTLSizeMake(width,height,1) threadsPerThreadgroup:MTLSizeMake(32,4,1)];
                }
                return true;
            };
            auto halo=[&](float amount,float radius,float threshold,const float *w,const float *spread){
                if(amount<=0 || radius<=0) return true;
                float sigma=fmaxf(radius*.5f,.001f);
                if(!spread || s.monochrome || (spread[0]==spread[1] && spread[1]==spread[2]))
                    return blur(1,sigma*(spread && !s.monochrome ? exp2f(spread[0]):1.f),
                                amount*w[0],amount*w[1],amount*w[2],threshold);
                for(int i=0;i<3;++i)
                    if(!blur(1,sigma*exp2f(spread[i]),amount*w[0],amount*w[1],amount*w[2],threshold,i)) return false;
                return true;
            };
            auto mtf=[&](float a,float b,float radius){
                a*=p.mtfPressure; b*=p.mtfPressure;
                return (a<=0 && b<=0) || radius<=0 || blur(2,fmaxf(radius*.5f,.001f),a,b,0,0);
            };
            if(capture.elements) {
                if (!gpu.elements) return false;
                scratch=gpu.acquire(bytes);
                if (!scratch) return false;
                [enc setComputePipelineState:gpu.elements];
                [enc setBuffer:buf offset:0 atIndex:0];
                [enc setBuffer:scratch offset:0 atIndex:1];
                [enc setBytes:capture.elements length:sizeof(ElementFrame) atIndex:2];
                [enc dispatchThreads:MTLSizeMake(width,height,1) threadsPerThreadgroup:MTLSizeMake(32,4,1)];
                id<MTLBuffer> input=buf;
                buf=scratch;
                scratch=input;
            }
            if(capture.active &&
               (!halo(capture.amount,capture.radius,capture.threshold,p.halationWeights,p.negSpread) ||
                !halo(p.lightWrapAmount,p.lightWrapRadius,p.lightWrapThreshold,p.lightWrapColour,nullptr) ||
                !mtf(p.mtfAcutance,p.mtfSoftness,p.mtfRadius))) return false;
            [enc setComputePipelineState:gpu.pipeline];
            [enc setBuffer:buf offset:0 atIndex:0];
            constexpr size_t offset = offsetof(FilmStock, negGamma);
            [enc setBytes:&s.negGamma length:sizeof(s)-offset atIndex:1];
            [enc setBytes:&cal length:sizeof(cal) atIndex:2];
            [enc setBytes:&p length:sizeof(p) atIndex:3];
            bool save=resident && !finish && p.processingMode==0 && p.amount<1.f;
            id<MTLBuffer> saved=save?gpu.acquire(bytes):nil;
            if(save && !saved) return false;
            [enc setBuffer:(save?saved:buf) offset:0 atIndex:5];
            int origin[] = {x, y, save?2:int(finish), display};
            [enc setBytes:origin length:sizeof(origin) atIndex:4];
            const NSUInteger lanes = gpu.pipeline.threadExecutionWidth;
            const NSUInteger maxThreads = gpu.pipeline.maxTotalThreadsPerThreadgroup;
            const NSUInteger perGroup = std::max<NSUInteger>(
                1, std::min<NSUInteger>(4, maxThreads / std::max<NSUInteger>(1, lanes)));
            [enc dispatchThreads:MTLSizeMake(width, height, 1)
                threadsPerThreadgroup:MTLSizeMake(lanes, perGroup, 1)];
            if (resident && !finish) {
                if (diffuse && !blur(0,fmaxf(p.diffusionRadius*.5f,.001f),std::min(1.f,p.diffusionAmount),0,0,0)) return false;
                if (print && (!halo(p.prtHalationAmount,p.prtHalationRadius,p.prtHalationThreshold,
                                    p.prtHalationWeights,p.printSpread) ||
                              !mtf(p.prtMtfAcutance,p.prtMtfSoftness,p.prtMtfRadius))) return false;
                int encode=display;
                [enc setComputePipelineState:gpu.project];
                [enc setBuffer:buf offset:0 atIndex:0];
                [enc setBytes:&p length:sizeof(p) atIndex:1];
                [enc setBuffer:(save?saved:buf) offset:0 atIndex:3];
                [enc setBytes:&encode length:sizeof(encode) atIndex:2];
                [enc dispatchThreads:MTLSizeMake(size_t(width)*height,1,1) threadsPerThreadgroup:MTLSizeMake(128,1,1)];
            }
            [enc endEncoding];
            [cmd commit];
            [cmd waitUntilCompleted];
            if (cmd.status != MTLCommandBufferStatusCompleted) return false;
            if(capture.output) capture.output(static_cast<const float*>(buf.contents));
            else std::memcpy(data, buf.contents, bytes);
            gpu.recycle(buf);
            gpu.recycle(scratch);
            gpu.recycle(saved);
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

bool metalPixels(float *data,int w,int h,int x,int y,const FilmStock &s,const Calibration &cal,
                 const Params &p,bool finish,bool display) {
    return submit(data,w,h,x,y,s,cal,p,finish,display,false,{});
}

bool metalFrame(float *data,int w,int h,int x,int y,const FilmStock &s,const Calibration &cal,
                const Params &p,bool display,CapturePass capture) {
    const bool fuse=canProjectOnMetal(p) || (p.processingMode==0 && p.amount==0.f);
    if (!fuse && (p.digitalContrast!=1.f ||
        (p.processingMode!=0 && p.processingMode!=kModePrintDevelopedDensity))) return false;
    return submit(data,w,h,x,y,s,cal,p,fuse,display,true,capture);
}
} // namespace filmlab
