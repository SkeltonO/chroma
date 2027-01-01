#!/usr/bin/env python3
import sys
import math
import array
sys.path.insert(0, 'build')
from filmlab_core import defaultParams, calibrate, kStocks, renderPixel, metalPixels, kModeThreeStrip, kModeTwoStrip, kDyeIII, kDyeIV

def test_config(w, h, mode, naturalV1, spectral, preserve, test_name):
    print(f"\n=== Testing {test_name}: {w}x{h} mode={mode} naturalV1={naturalV1} spectral={spectral} preserve={preserve} ===")
    s = kStocks[0]
    p = defaultParams()
    p.processingMode = mode
    p.naturalV1 = naturalV1
    p.spectral = spectral
    p.preserveNegatives = preserve
    
    if spectral:
        p.dyeSeparation = .7
        p.extendedOutput = True
        if mode == 0:
            p.amount = .6
        p.negMix[2] = -.45
        p.printMix[0] = .1
        p.negInteraction[0] = .15
        p.printInteraction[1] = -.1
        p.printPush = .25
    
    if naturalV1:
        p.naturalShoulder = .75
        p.skinBalance = .8
        p.shadowDetail = .7
    
    if preserve:
        p.inputRange = 12.0
        p.targetRange = 8.0
        p.conditionPivot = .18
        p.saturationAware = .5
    
    if mode >= kModeThreeStrip and w == 127:
        p.recordTrim[0] = .3
        p.recordTrim[1] = -.2
        p.recordTrim[2] = .4
        p.transferDensity = .09
        p.transferChroma = 1.12
    
    if w == 127:
        p.masterCurves = 1
        p.responseMask = 15
        for j in range(36): p.response[j] = .001 * (j%5-2)
        for i in range(54): p.knots[i] = .015 * (i%7 - 3)
    
    p.grain = .23
    p.prtGrain = .14
    p.textureSync = 0
    
    cal = calibrate(s, p.contrast, p.push)
    
    # Generate test data
    a = array.array('f', [(i*37%1021)/800.0 for i in range(w*h*3)])
    if naturalV1 or preserve:
        for i in range(len(a)): a[i] = 3.0*a[i] - 0.3
    b = array.array('f', a)
    
    source = array.array('f')
    if mode == 0 or p.amount < 1.0:
        p.amount = .45
        p.grainSize = 1.7
        p.prtGrainSize = .45
        p.printSaturation = 1.25
        p.projectorPower = math.exp2(-.5)
        source = array.array('f', [0.0] * (w*h*3))
    
    from filmlab_core import canProjectOnMetal
    fuse = canProjectOnMetal(p)
    display = mode == 0 and not p.extendedOutput
    
    print(f'  fuse={fuse}, display={display}, extendedOutput={p.extendedOutput}')
    print(f'  amount={p.amount}, naturalV1={p.naturalV1}, spectral={p.spectral}, preserve={p.preserveNegatives}')
    
    result = metalPixels(a, w, h, -5, 8, s, cal, p, fuse, display)
    print(f'  metalPixels returned: {result}')
    
    if fuse:
        from filmlab_core import finishFrame
        finishFrame(b, h, w, p, s, source if len(source) > 0 else None, display)
    
    # Check for non-finite
    non_finite = [(i, v) for i, v in enumerate(a) if not math.isfinite(v)]
    if non_finite:
        print(f'  NON-FINITE VALUES FOUND: {len(non_finite)}')
        for idx, val in non_finite[:5]:
            print(f'    index {idx}: {val}')
        return False
    
    # Compare with CPU
    err = 0.0
    for i in range(len(a)):
        err = max(err, abs(a[i] - b[i]))
    print(f'  max error: {err}')
    return True

# Test the missing configs
print("Testing missing configurations...")

# 127x81 test=14 equivalent: ThreeStrip mode with naturalV1
test_config(127, 81, kModeThreeStrip, True, 1, 0, "127x81 test14 (ThreeStrip+naturalV1)")

# 127x81 test=16 equivalent: TwoStrip mode with naturalV1
test_config(127, 81, kModeTwoStrip, True, 1, 0, "127x81 test16 (TwoStrip+naturalV1)")

# Also test 127x81 test=14 without spectral (just naturalV1 mode 0)
test_config(127, 81, 0, True, 0, 0, "127x81 test14 mode0 naturalV1")

# And test=16 without spectral
test_config(127, 81, 0, True, 0, 0, "127x81 test16 mode0 naturalV1")

# Test preserveNegatives with spectral on 127x81
test_config(127, 81, 0, False, 1, 1, "127x81 preserve+spectral mode0")

# Test preserveNegatives with naturalV1 on 127x81
test_config(127, 81, 0, True, 0, 1, "127x81 preserve+naturalV1 mode0")

print("\nDone.")
