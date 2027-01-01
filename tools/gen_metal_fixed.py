"""Script to generate fixed gen_metal.py - part 3 (renderPixel and final)"""
from pathlib import Path
import re

part2 = Path('tools/gen_metal_part2.py').read_text()

# --- 8. REPLACE renderPixel with corrected version (uses pre-solved calibration) ---
render_pixel = '''inline void renderPixel(constant FilmStock &s, constant Calibration &cal, constant Params &p,
                        float linR, float linG, float linB, int px, int py,
                        thread float *out, thread float *sourceOut) {

    thread TransferControls ctrl;
    ctrl.recordSeparation = p.recordSeparation;
    ctrl.recordContrast[0] = p.recordContrast[0];
    ctrl.recordContrast[1] = p.recordContrast[1];
    ctrl.recordContrast[2] = p.recordContrast[2];
    ctrl.dyePurity = p.dyePurity;
    ctrl.densitySaturation = p.densitySaturation;
    ctrl.shadowSeparation = p.shadowSeparation;
    ctrl.highlightCompression = p.highlightCompression;
    ctrl.neutralLock = p.neutralLock;
    ctrl.printDensityTrim[0] = p.printDensityTrim[0];
    ctrl.printDensityTrim[1] = p.printDensityTrim[1];
    ctrl.printDensityTrim[2] = p.printDensityTrim[2];
    ctrl.gamutContain = p.gamutContain;

    float lin[3] = {linR, linG, linB};
    if (p.processingMode == kModePrintDevelopedDensity) {
        if (p.splitTransferMode==kDyeIII || p.splitTransferMode==kDyeIV) {
            printRecords(lin, p.splitTransferMode==kDyeIII, ctrl);
            timeTransfer(lin,p);
            for(int c=0;c<3;++c)out[c]=lin[c];
            return;
        }
        printDevelopedDensity(s, cal, p, lin, px, py, out);
        return;
    }

    const float k = exp2(p.exposure);
    for (int i = 0; i < 3; ++i) lin[i] *= p.filmFilter[i];
    if (p.inputRange > 0.0f && p.targetRange > 0.0f) {
        const bool signedInput = p.naturalV1 || p.preserveNegatives;
        float pc[3];
        for (int i = 0; i < 3; ++i) {
            const float v = lin[i];
            pc[i] = conditionExposure(v, p.inputRange, p.targetRange, p.conditionPivot);
        }
        const float aware = p.saturationAware < 0.0f ? 0.0f : (p.saturationAware > 1.0f ? 1.0f : p.saturationAware);
        if (aware > 0.0f) {
            const float y = 0.2126f*lin[0]+0.7152f*lin[1]+0.0722f*lin[2];
            const float magnitude = signedInput && y < 0.f ? -y : y;
            const float ys = conditionExposure(magnitude, p.inputRange, p.targetRange, p.conditionPivot);
            const float ratio = signedInput && magnitude <= 1e-8f ? 1.f : ys / max(magnitude, kLogFloor);
            for (int i = 0; i < 3; ++i) pc[i] = pc[i]*(1.0f-aware) + lin[i]*ratio*aware;
        }
        for (int i = 0; i < 3; ++i) lin[i] = pc[i];
    }
    for (int i = 0; i < 3; ++i) {
        lin[i] *= p.wb[i] * k;
        if (!p.spectral && !p.naturalV1 && !p.preserveNegatives) lin[i] = max(lin[i], kLogFloor);
    }

    const float source[3] = {lin[0], lin[1], lin[2]};
    if (sourceOut) {
        for (int i = 0; i < 3; ++i)
            sourceOut[i] = (p.extendedOutput || p.naturalV1) ? source[i] : (source[i] < 0.0f ? 0.0f : (source[i] > 1.0f ? 1.0f : source[i]));
    }
    if (sourceOut && p.amount == 0.f && p.processingMode == 0) {
        for (int i=0;i<3;++i) out[i]=sourceOut[i];
        return;
    }

    if (p.lightResponse>0.f) {
        const float y=.2126f*lin[0]+.7152f*lin[1]+.0722f*lin[2];
        if(y>0.f) {
            const float toe=.09f*(.18f-y)/(.18f+y);
            const float hot=max(y-.18f,0.f);
            const float gain=(1.f+toe)/(1.f+.13f*hot*hot/(hot+.9f));
            for(int i=0;i<3;++i) lin[i]*=1.f+p.lightResponse*(gain-1.f);
        }
    }
    if (p.processingMode==kModeDevelopedDensity && (p.splitTransferMode==kDyeIII || p.splitTransferMode==kDyeIV)) {
        developRecords(lin, p.splitTransferMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), ctrl);
        for(int c=0;c<3;++c)out[c]=lin[c];
        return;
    }
    if (p.processingMode == kDyeIII || p.processingMode == kDyeIV) {
        dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), ctrl);
        timeTransfer(lin,p);
        for(int c=0;c<3;++c)out[c]=lin[c];
        return;
    }
    if (p.processingMode == kModeTwoStrip) {
        DyeTransferParams tp;
        tp.recordR[0]=0.80f; tp.recordR[1]=0.19f; tp.recordR[2]=0.01f;
        tp.recordBG[0]=0.02f; tp.recordBG[1]=0.62f; tp.recordBG[2]=0.36f;
        tp.absorbR[0]=0.94f; tp.absorbR[1]=0.06f;
        tp.absorbG[0]=0.30f; tp.absorbG[1]=0.70f;
        tp.absorbB[0]=0.12f; tp.absorbB[1]=0.88f;
        tp.reliefGain=1.38f; tp.reliefComp=0.015f; tp.greyAnchor=0.18f;
        tp.amount=p.amount; tp.preserveNegatives=p.preserveNegatives?1:0;
        tp.purity=1.0f;
        DyeTransferConstants dtc = buildDyeTransferConstants_TwoStrip(&tp);
        dyeTransferPixel(lin, out, p.exposure, &dtc);
        timeTransfer(out, p);
        return;
    }
    if (p.processingMode == kModeThreeStrip) {
        ThreeStripParams tp;
        tp.masterExposure=p.exposure; tp.masterContrast=p.contrast; tp.amount=p.amount; tp.preserveNegatives=p.preserveNegatives?1:0;
        tp.exposureR=0; tp.exposureG=0; tp.exposureB=0;
        tp.contrastR=1; tp.contrastG=1; tp.contrastB=1;
        tp.densityR=1; tp.densityG=1; tp.densityB=1;
        tp.dyeStrength=1; tp.contamination=0;
        for(int i=0;i<9;++i){ tp.recordMatrix[i]=0; tp.absorptionMatrix[i]=0; tp.contaminationMatrix[i]=0; }
        renderThreeStrip(&tp, lin[0], lin[1], lin[2], 0, 0, out);
        timeTransfer(out, p);
        return;
    }
    if (p.processingMode == 3) {
        for (int i = 0; i < 3; ++i) out[i] = p.naturalV1 ? lin[i] : (lin[i] < 0.0f ? 0.0f : (lin[i] > 1.0f ? 1.0f : lin[i]));
        return;
    }
    if (p.spectral && p.processingMode != 2) {
        for (int i = 0; i < 3; ++i) {
            const float capture = kCapture[i][0]*source[0] + kCapture[i][1]*source[1] + kCapture[i][2]*source[2];
            lin[i] = p.naturalV1 ? capture : max(kLogFloor, capture);
        }
    }
    if ((p.responseMask & 1) && p.processingMode!=2) stockResponse(p,0,lin);
    const float sbReal[3] = {s.speedBalance.r, s.speedBalance.g, s.speedBalance.b};
    const float sb[3] = {sbReal[0], sbReal[1], sbReal[2]};
    const float ng[3] = {s.negGamma.r, s.negGamma.g, s.negGamma.b};
    const float ndn[3] = {s.negDmin.r, s.negDmin.g, s.negDmin.b};
    const float ndx[3] = {s.negDmax.r, s.negDmax.g, s.negDmax.b};
    const float nt[3] = {s.negToe.r, s.negToe.g, s.negToe.b};
    const float ns[3] = {s.negShoulder.r, s.negShoulder.g, s.negShoulder.b};
    const float gammaScale = 1.0f + 0.15f * p.push;
    const float dmaxScale = 1.0f + 0.05f * p.push;
    const float dminLift = 0.02f * p.push + p.devFog + p.negDminOffset;
    float d[3];
    for (int i = 0; i < 3; ++i) {
        if (p.processingMode == 2) {
            float v = lin[i]; v = v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v); d[i] = v * 4.0f;
        } else {
            lin[i] = max(lin[i], kLogFloor);
            float x = log2(lin[i] / 0.18f) + sb[i] + p.layerSpeed[i];
            if (p.tonalContrast != 1.0f) {
                const float pivot = p.tonalPivot != 0.0f ? p.tonalPivot : (sb[i] + p.layerSpeed[i]);
                x = pivot + (x - pivot) * p.tonalContrast;
            }
            d[i] = curve(x, s.negSpeed, ng[i]*p.contrast*gammaScale*p.layerGamma[i], ndn[i]+dminLift, ndx[i]*dmaxScale*p.layerDmax[i], nt[i]*p.negToeScale, ns[i]*p.negShoulderScale);
            if (p.masterCurves) d[i] = masterDensity(p, 9*i, x, 6.f, d[i]);
        }
    }
    if (p.responseMask & 2) stockResponse(p,1,d);
    for (int i = 0; i < 3; ++i) {
        if (p.negResponse[i] != 1.0f) {
            const float span = max(ndx[i]*dmaxScale - (ndn[i]+dminLift), 1e-6f);
            const float t = (d[i] - (ndn[i]+dminLift)) / span;
            const float gain = p.negResponse[i];
            d[i] += (gain - 1.0f) * span * 0.3f * (1.0f - t * t);
        }
    }
    // Saturation-modulated interimage (match CPU lines 1278-1289)
    const float sat = p.saturation;
    float m[3][3] = {{s.m00,s.m01,s.m02},{s.m10,s.m11,s.m12},{s.m20,s.m21,s.m22}};
    interimage(m, p.developerCompetition);
    const float i00 = 1.0f + (m[0][0] - 1.0f) * sat, i01 = m[0][1] * sat, i02 = m[0][2] * sat;
    const float i10 = m[1][0] * sat, i11 = 1.0f + (m[1][1] - 1.0f) * sat, i12 = m[1][2] * sat;
    const float i20 = m[2][0] * sat, i21 = m[2][1] * sat, i22 = 1.0f + (m[2][2] - 1.0f) * sat;

    float dm[3];
    dm[0] = d[0] * i00 + d[1] * i01 + d[2] * i02;
    dm[1] = d[0] * i10 + d[1] * i11 + d[2] * i12;
    dm[2] = d[0] * i20 + d[1] * i21 + d[2] * i22;
    for (int i = 0; i < 3; ++i) dm[i] += p.negInteraction[i] * (dm[i] - d[i]);

    // Exposure-dependent saturation modulation (match CPU lines 1291-1309)
    float satModulation = 1.0f;
    if (p.expDepSaturation > 0.0f) {
        const float spanG = max(ndx[1] * dmaxScale - (ndn[1] + dminLift), 1e-6f);
        float t = (dm[1] - (ndn[1] + dminLift)) / spanG;
        t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
        const float expWeight = 4.0f * t * (1.0f - t);
        satModulation = 1.0f - p.expDepSaturation * (1.0f - expWeight);
    }
    if (p.expDepSaturation > 0.0f) {
        const float meanDm = (dm[0] + dm[1] + dm[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            dm[i] = meanDm + (dm[i] - meanDm) * satModulation;
        }
    }

    // Highlight crossover (match CPU lines 1311-1319)
    for (int i = 0; i < 3; ++i) {
        if (p.highlightCrossover[i] != 0.0f) {
            const float span = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (dm[i] - (ndn[i] + dminLift)) / span;
            const float weight = t * t;
            dm[i] += p.highlightCrossover[i] * weight;
        }
    }

    // Bleach (match CPU lines 1321-1332)
    if (p.bleach > 0.0f) {
        const float luma = (dm[0] + dm[1] + dm[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            float per = p.bleach * p.bleachBias[i];
            per = per < 0.0f ? 0.0f : (per > 1.0f ? 1.0f : per);
            dm[i] = luma + (dm[i] - luma) * (1.0f - per);
        }
        if (p.silverTone != 0.0f) {
            const float tone[3] = {0.05f, 0.0f, -0.05f};
            for (int i = 0; i < 3; ++i) dm[i] += p.silverTone * p.bleach * tone[i];
        }
    }

    // Grain (match CPU lines 1341-1354)
    const float gc = p.grainColour < 0.0f ? 0.0f : (p.grainColour > 1.0f ? 1.0f : p.grainColour);
    const float grainNorm = 1.0f / sqrt((1.0f - gc) * (1.0f - gc) + gc * gc);
    if (p.grain > 0.0f) {
        const float n0 = grainSample(px, py, p.seed, p.grainSize, 0, 0) * kNoiseScale;
        const float n1 = grainSample(px, py, p.seed, p.grainSize, 7919, 104729) * kNoiseScale;
        const float n2 = grainSample(px, py, p.seed, p.grainSize, 15485863, 32452843) * kNoiseScale;
        const float nc = grainSample(px, py, p.seed, p.grainSize, 49979687, 67867967) * kNoiseScale;
        const float nn[3] = {n0, n1, n2};
        for (int i = 0; i < 3; ++i) {
            const float span = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            float t = (dm[i] - (ndn[i] + dminLift)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            const float envelope = (1.0f - p.grainDensity) + p.grainDensity * 4.0f * t * (1.0f - t);
            dm[i] += p.grain * (0.06f * envelope) * ((1.0f - gc) * nc + gc * nn[i]) * grainNorm * (1.f + p.negMix[i]);
        }
    }

    // Midtone expansion (match CPU lines 1356-1366)
    if (p.midtoneExpansion != 0.0f) {
        for (int i = 0; i < 3; ++i) {
            const float spanM = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            float tM = (dm[i] - (ndn[i] + dminLift)) / spanM;
            tM = tM < 0.0f ? 0.0f : (tM > 1.0f ? 1.0f : tM);
            dm[i] += p.midtoneExpansion * 0.25f * 4.0f * tM * (1.0f - tM);
        }
    }

    // Spectral midDensity subtraction (match CPU line 1377)
    if (p.spectral) {
        for (int i = 0; i < 3; ++i) dm[i] -= cal.midDensity[i];
    }

    // kModeDevelopedDensity: return developed negative density (match CPU lines 1380-1383)
    if (p.processingMode == kModeDevelopedDensity) {
        for (int i = 0; i < 3; ++i) out[i] = dm[i];
        return;
    }

    // Mode 0 (default): full print path via printDevelopedDensity (match CPU line 1385)
    if (p.processingMode == 0) {
        printDevelopedDensity(s, cal, p, dm, px, py, out);
        return;
    }

    // Other modes (1, 2, 3, etc.) should have returned earlier
    // Fallback for any unhandled mode
    for (int i = 0; i < 3; ++i) out[i] = 0.0f;
}
'''

rp_start = part2.find('inline void renderPixel')
if rp_start != -1:
    rp_end = part2.find('\ninline void ', rp_start + 1)
    if rp_end == -1: rp_end = part2.find('\nkernel void ', rp_start + 1)
    if rp_end == -1: rp_end = len(part2)
    part2 = part2[:rp_start] + render_pixel + part2[rp_end:]

# --- Final cleanup pass: fix any remaining C-style math functions in the combined code ---
for fn in ['fmaxf', 'fminf', 'fabsf', 'fmodf', 'expf', 'logf', 'powf', 'sinf', 'cosf', 'tanf', 'asinf', 'acosf', 'atanf', 'atan2f', 'floorf', 'ceilf', 'roundf', 'truncf', 'rintf', 'exp2f', 'log2f', 'sqrtf']:
    part2 = part2.replace(fn + '(', fn[:-1] + '(')
# Also fix fmax/fmin -> max/min
part2 = part2.replace('fmax(', 'max(').replace('fmin(', 'min(')
# Remove duplicate ThreeStripParams struct (keep first one)
# Find second occurrence and remove it
first_ts = part2.find('struct ThreeStripParams {')
second_ts = part2.find('struct ThreeStripParams {', first_ts + 1)
if second_ts != -1:
    # Find the end of the second struct (next struct or blank line + non-indented)
    third_ts = part2.find('struct ', second_ts + 1)
    next_fn = part2.find('\ninline ', second_ts + 1)
    next_const = part2.find('\nconstant ', second_ts + 1)
    ends = [e for e in [third_ts, next_fn, next_const] if e != -1]
    if ends:
        end_pos = min(ends)
        # Include the closing brace and semicolon
        brace_end = part2.find('};', second_ts)
        if brace_end != -1 and brace_end < end_pos:
            end_pos = brace_end + 2
        part2 = part2[:second_ts] + part2[end_pos:]

# Remove duplicate reliefDensity(float record, float gain) - keep first one
first_rd = part2.find('inline float reliefDensity(float record, float gain)')
second_rd = part2.find('inline float reliefDensity(float record, float gain)', first_rd + 1)
if second_rd != -1:
    # Find end of second function
    next_fn = part2.find('\ninline ', second_rd + 1)
    next_const = part2.find('\nconstant ', second_rd + 1)
    next_struct = part2.find('\nstruct ', second_rd + 1)
    ends = [e for e in [next_fn, next_const, next_struct] if e != -1]
    if ends:
        end_pos = min(ends)
        part2 = part2[:second_rd] + part2[end_pos:]

# --- 9. Process element_math.h ---
src = Path('ofx/src')
elements = (src / 'element_math.h').read_text().split('// BEGIN ELEMENT MATH')[1]
elements = elements.replace('const float *src', 'device const float *src').replace('float *out', 'device float *out')
elements = elements.replace('const ElementFrame &', 'constant ElementFrame &')
for fn in ['exp2', 'sin', 'cos', 'sqrt']:
    elements = re.sub(r'\b' + fn + r'f\(', fn + '(', elements)
elements = elements.replace('fabsf(', 'fabs(').replace('fmaxf(', 'max(').replace('fminf(', 'min(')
elements = elements.replace('expf(', 'exp(').replace('logf(', 'log(').replace('powf(', 'pow(')
elements = elements.replace('sinf(', 'sin(').replace('cosf(', 'cos(').replace('tanf(', 'tan(')
elements = elements.replace('floorf(', 'floor(').replace('ceilf(', 'ceil(').replace('roundf(', 'round(')
elements = elements.replace('sqrtf(', 'sqrt(').replace('exp2f(', 'exp2(')
elements = elements.replace('fmax(', 'max(').replace('fmin(', 'min(')

# --- 10. Build final shader ---
shader = '''#include <metal_stdlib>
using namespace metal;
''' + part2 + '''
kernel void film(device float *rgb [[buffer(0)]], constant FilmStock &stock [[buffer(1)]],
                 constant Calibration &cal [[buffer(2)]], constant Params &p [[buffer(3)]],
                 constant int4 &origin [[buffer(4)]], device float *saved [[buffer(5)]], uint2 pos [[thread_position_in_grid]],
                 uint2 size [[threads_per_grid]]) {
    uint i = (pos.y * size.x + pos.x) * 3;
    float out[3], source[3];
    bool blend = origin.z && p.processingMode == 0 && p.amount < 1.f;
    renderPixel(stock, cal, p, rgb[i], rgb[i+1], rgb[i+2],
                int(pos.x) + origin.x, int(pos.y) + origin.y, out, blend ? source : nullptr);
    if (origin.z == 2) {
        for(int j=0;j<3;++j) saved[i+j]=source[j];
    } else if (origin.z) {
        projectPixel(out, p);
        if (blend) {
            for (int j = 0; j < 3; ++j) {
                const float value = source[j] * (1.f - p.amount) + out[j] * p.amount;
                out[j] = p.extendedOutput ? value : clamp(value, 0.f, 1.f);
            }
        }
        if (origin.w) linearToSrgb(out, out, 3);
    }
    for (int c = 0; c < 3; ++c) rgb[i+c] = out[c];
}
''' + elements + (src / 'resident.metal').read_text()

Path('build/ofx/film_shader.inc').write_text('R"FILM(' + shader + ')FILM"')
print('Shader written to build/ofx/film_shader.inc')