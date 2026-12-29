// swift tools/dctl_metal.swift build/dctl > inventory.json
// External Metal check. Resolve supplies its own preprocessor and math library.
import Foundation
import Metal

let device = MTLCreateSystemDefaultDevice()!
let queue = device.makeCommandQueue()!
let root = URL(fileURLWithPath: CommandLine.arguments[1])
let files = try FileManager.default.contentsOfDirectory(at: root, includingPropertiesForKeys:nil)
    .filter { $0.pathExtension == "dctl" }.sorted { $0.path < $1.path }
let prefix = """
#include <metal_stdlib>
using namespace metal;
#define TIMELINE_FRAME_INDEX 0
#define __DEVICE__ inline
#define make_float3 float3
#define DCTLUI_SLIDER_FLOAT float
#define DCTLUI_SLIDER_INT int
#define DEFINE_UI_PARAMS(id,label,type,value,lo,hi,step) constant type id = value;
#define _fminf min
#define _fmaxf max
#define _powf pow
#define _atan2f atan2
#define _cosf cos
#define _exp2f exp2
#define _expf exp
#define _floorf floor
#define _log2f log2
#define _logf log
#define _sinf sin
#define _sqrtf sqrt

"""
let suffix = """

kernel void probe(device float4 *data [[buffer(0)]], uint i [[thread_position_in_grid]]) {
    float3 c = data[i].xyz;
    data[i] = float4(transform(1920,1080,960,540,c.x,c.y,c.z),1.0f);
}
"""
let samples: [SIMD4<Float>] = [.zero, .init(repeating:0.18), .init(repeating:1),
    .init(-1,-0.2,-0.01,0), .init(-0.5,1.5,0,0), .init(16,-4,32,0), .init(64,64,64,0)]
func execute(_ source: String, kernel: String = suffix) throws -> [Float] {
    let library = try device.makeLibrary(source:prefix + source + kernel,options:nil)
    let pipeline = try device.makeComputePipelineState(function:library.makeFunction(name:"probe")!)
    let buffer = device.makeBuffer(bytes:samples,length:samples.count * MemoryLayout<SIMD4<Float>>.stride,options:.storageModeShared)!
    let command = queue.makeCommandBuffer()!
    let encoder = command.makeComputeCommandEncoder()!
    encoder.setComputePipelineState(pipeline)
    encoder.setBuffer(buffer,offset:0,index:0)
    encoder.dispatchThreads(MTLSize(width:samples.count,height:1,depth:1),threadsPerThreadgroup:MTLSize(width:samples.count,height:1,depth:1))
    encoder.endEncoding()
    command.commit()
    command.waitUntilCompleted()
    if let error = command.error { throw error }
    let data = buffer.contents().assumingMemoryBound(to:Float.self)
    return Array(UnsafeBufferPointer(start:data,count:samples.count*4))
}

func test(_ file: URL) throws -> String {
    let source = try String(contentsOf:file,encoding:.utf8)
    let values = try execute(source)
    guard values.allSatisfy({ $0.isFinite }) else { return "nonfinite" }
    guard file.lastPathComponent == "FL_Balance.dctl" else { return "pass" }
    // Balance defaults are identity. Its transform does not call the shared
    // math helpers, so exercise those explicitly to avoid dead-code removal.
    let math = suffix.replacingOccurrences(
        of:"transform(1920,1080,960,540,c.x,c.y,c.z)",
        with:"float3(fl_cbrt(c.x),fl_cbrt(c.y),fl_cbrt(c.z))")
    let roots = try execute(source,kernel:math)
    for (i, sample) in samples.enumerated() {
        for channel in 0..<3 {
            let index = i*4 + channel
            let x = sample[channel]
            guard values[index] == x else { return "balance identity mismatch at sample \(i) channel \(channel)" }
            let expected = cbrtf(x)
            guard abs(roots[index] - expected) <= 2e-6 * max(1,abs(expected)) else {
                return "signed cube root mismatch at sample \(i) channel \(channel)"
            }
        }
    }
    return "pass"
}
var results = [[String:String]]()
for file in files {
    autoreleasepool {
        var row = ["file":file.lastPathComponent,"resolve":"untested","cuda":"untested","opencl":"untested"]
        do { row["externalMetal"] = try test(file) }
        catch { row["externalMetal"] = error.localizedDescription }
        results.append(row)
    }
}
let output = try JSONSerialization.data(withJSONObject:results,options:[.prettyPrinted,.sortedKeys])
FileHandle.standardOutput.write(output)
exit(!files.isEmpty && results.allSatisfy { $0["externalMetal"] == "pass" } ? 0 : 1)
