#!/usr/bin/env python3
import sys
sys.path.insert(0, '/Users/osamazassir/PROJECTS/Plugins/filmlab/build')
from filmlab_core import defaultParams, calibrate, kStocks, renderPixel, kLogFloor, kMiddleGrey, kLog2_10
import math

p = defaultParams()
s = kStocks[0]
cal = calibrate(s, 1.0, 0.0)

# Trace through renderPixel for neutral 0.18
lin = [0.18, 0.18, 0.18]
print('Input:', lin)

# After filmFilter (all 1.0)
print('After filmFilter:', lin)

# WB and exposure
k = 2**p.exposure
for i in range(3):
    lin[i] *= p.wb[i] * k
print('After WB+exposure:', lin)

# Negative density
sb = [s.speedBalance.r, s.speedBalance.g, s.speedBalance.b]
ng = [s.negGamma.r, s.negGamma.g, s.negGamma.b]
ndn = [s.negDmin.r, s.negDmin.g, s.negDmin.b]
ndx = [s.negDmax.r, s.negDmax.g, s.negDmax.b]
nt = [s.negToe.r, s.negToe.g, s.negToe.b]
ns = [s.negShoulder.r, s.negShoulder.g, s.negShoulder.b]

gammaScale = 1.0 + 0.15 * p.push
dmaxScale = 1.0 + 0.05 * p.push
dminLift = 0.02 * p.push + p.devFog + p.negDminOffset

d = [0, 0, 0]
def logaddT(a, b):
    m = max(a, b)
    smaller = min(a, b)
    return m + math.log(1 + math.exp(smaller - m))
def softminT(a, b, t):
    if t <= 0: return min(a, b)
    return -t * logaddT(-a/t, -b/t)
def softmaxT(a, b, t):
    if t <= 0: return max(a, b)
    return t * logaddT(a/t, b/t)

for i in range(3):
    lin[i] = max(lin[i], kLogFloor)
    x = math.log2(lin[i] / kMiddleGrey) + sb[i] + p.layerSpeed[i]
    print(f'Channel {i}: x={x:.6f}')
    straight = ng[i] * p.contrast * gammaScale * p.layerGamma[i] * (x - s.negSpeed)
    print(f'  straight={straight:.6f}')
    shoulder = ns[i] * p.negShoulderScale
    dmax = ndx[i] * dmaxScale * p.layerDmax[i]
    d[i] = softmaxT(softminT(straight, dmax, shoulder), ndn[i] + dminLift, nt[i] * p.negToeScale)
    print(f'  d[{i}]={d[i]:.6f}')

print('Negative density d:', d)

# interimage
m = [[s.m00,s.m01,s.m02],[s.m10,s.m11,s.m12],[s.m20,s.m21,s.m22]]
dMid = [
    d[0]*m[0][0]+d[1]*m[0][1]+d[2]*m[0][2],
    d[0]*m[1][0]+d[1]*m[1][1]+d[2]*m[1][2],
    d[0]*m[2][0]+d[1]*m[2][1]+d[2]*m[2][2]
]
print('dMid:', dMid)

# Print lights
printerStops = lambda points: (points - 25.0) / 12.0
lights3 = [0,0,0]
ceilingStops = (p.lampCeiling - 25.0) / 12.0
soft = p.ceilingSoftness if p.ceilingSoftness >= 0 and p.ceilingSoftness <= 0.9 else (0.9 if p.ceilingSoftness > 0.9 else 0.0)
print(f'ceilingStops={ceilingStops}, soft={soft}')
spill = 0.0
for i in range(3):
    raw = p.printer[i] + p.printerPower + printerStops(p.printerPoints[i]) + printerStops(p.printerCal[i])
    print(f'  printer[{i}]={p.printer[i]}, printerPower={p.printerPower}, printerPoints={p.printerPoints[i]}, printerCal={p.printerCal[i]}')
    print(f'  raw={raw:.6f}')
    if soft <= 0:
        clipped = raw if raw < ceilingStops else ceilingStops
    else:
        clipped = -soft * logaddT(-raw/soft, -ceilingStops/soft)
    lights3[i] = clipped
    spill += raw - clipped
    print(f'  clipped={clipped:.6f}')
spill /= 3.0
print(f'spill={spill:.6f}')
print('lights3:', lights3)

# exposure
exposure = [0,0,0]
for i in range(3):
    lights = lights3[i] + spill
    exposure[i] = -kLog2_10 * dMid[i] + lights + cal.balance[i] + p.printBalance[i]
    print(f'exposure[{i}]={exposure[i]:.6f} (dMid={dMid[i]:.6f}, cal.balance={cal.balance[i]:.6f})')

# print density
dp = [0,0,0]
for i in range(3):
    xp = exposure[i]
    dminEff = s.prtDmin + p.screenBase + p.prtDminOffset
    straight = s.prtGamma * (xp - cal.speed)
    shoulder = s.prtShoulder * p.prtShoulderScale
    dmax = s.prtDmax
    toe = s.prtToe * p.prtToeScale
    dp[i] = softmaxT(softminT(straight, dmax, shoulder), dminEff, toe)
    print(f'dp[{i}]={dp[i]:.6f} (xp={xp:.6f})')

# output
out = [0,0,0]
for i in range(3):
    out[i] = 10**(-dp[i]) * cal.gain
    print(f'out[{i}]={out[i]:.6f} (dp={dp[i]:.6f}, cal.gain={cal.gain:.6f})')

# Actual renderPixel
out2 = [0,0,0]
renderPixel(s, cal, p, 0.18, 0.18, 0.18, 0, 0, out2, None)
print('Actual renderPixel:', out2)