"""Build the Metal pixel kernel from the same functions the CPU compiles."""
from pathlib import Path
import re

src = Path('ofx/src')
core = (src / 'filmlab_core.h').read_text()
stocks = (src / 'stocks_generated.h').read_text()

def section(start, end, text=core):
    first = text.index(start)
    return text[first:text.index(end, first)]

def specialize_templates(text):
    text = re.sub(r'template<class [^>]*>\s*', '', text)
    text = re.sub(r'template <typename [^>]*>\s*', '', text)
    text = re.sub(r'\bT\b', 'float', text)
    text = re.sub(r'\bU[1-4]\b', 'float', text)
    return text

# --- 1. Extract CPU source sections (matching working eng branch) ---
code = section('struct FilmLayer', 'static const FilmStock', stocks).replace('const char *label;', '')
code += specialize_templates(section('constexpr float kLog2_10', 'inline double x_for_density'))
code += section('struct Calibration', 'struct Development')
code += section('inline void interimage', 'inline Calibration calibrate')
code += section('inline float hash2', 'inline Params defaultParams')
code += section('inline void linearToSrgb', 'constexpr int kDepthByte')
code += section('inline void projectPixel', 'inline void finishFrame')
code += (src / 'dns_tables.h').read_text()
code += section('inline void timeTransfer', '// Separable blur' if '// Separable blur' in core else '// Clamp at the image edges')

# --- 2. Remove comments ---
code = re.sub(r'//.*', '', code)

# --- 3. Working eng branch transformations ---
code = code.replace('constexpr ', 'constant ')
code = code.replace('std::', 'precise::')

for fn in ['log2', 'exp2', 'pow', 'sqrt', 'log', 'exp', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'floor', 'ceil', 'fabs', 'fmod', 'min', 'max', 'clamp']:
    code = re.sub(r'\bprecise::' + fn + r'f\(', r'precise::' + fn + '(', code)
    code = re.sub(r'\b' + fn + r'f\(', r'precise::' + fn + '(', code)

code = code.replace('float m[3][3]', 'thread float m[3][3]')
code = re.sub(r'const (FilmStock|Calibration|Params) &', r'constant \1 &', code)
code = re.sub(r'(const )?float \*', r'thread \1float *', code)
code = code.replace('fmaxf(', 'max(').replace('fminf(', 'min(')
code = code.replace(' = nullptr', '')

# --- 4. Fix cbrt -> signed cube root ---
code = re.sub(r'precise::cbrt\s*\(\s*([^)]+)\s*\)', r'chromaCbrt(\1)', code)
code = re.sub(r'cbrt\s*\(\s*([^)]+)\s*\)', r'chromaCbrt(\1)', code)

# --- 5. Fix linearToSrgb signature for thread-local arrays ---
code = code.replace('linearToSrgb(device const float *in, device float *out, int n)', 'linearToSrgb(thread const float *in, thread float *out, int n)')
code = code.replace('linearToSrgb(device float *in, device float *out, int n)', 'linearToSrgb(thread float *in, thread float *out, int n)')
code = code.replace('linearToSrgb(const float *in, float *out, int n)', 'linearToSrgb(thread const float *in, thread float *out, int n)')
code = code.replace('linearToSrgb(float *in, float *out, int n)', 'linearToSrgb(thread float *in, thread float *out, int n)')

# --- 6. Define structs and helper functions (MUST come before first use) ---
structs = '''
struct TransferControls {
    float recordSeparation;
    float recordContrast[3];
    float dyePurity;
    float densitySaturation;
    float shadowSeparation;
    float highlightCompression;
    float neutralLock;
    float printDensityTrim[3];
    float gamutContain;
};

struct DyeTransferParams {
    float recordR[3];
    float recordBG[3];
    float absorbR[2];
    float absorbG[2];
    float absorbB[2];
    float reliefGain;
    float reliefComp;
    float greyAnchor;
    float amount;
    int preserveNegatives;
    float purity;
    float densitySaturation;
    float shadowSeparation;
    float highlightCompression;
    float neutralLock;
    float printDensityTrim[3];
    float gamutContain;
    float recordContrast[3];
    float recordSeparation;
};

struct DyeTransferConstants {
    float m[3][3];
    float reliefGain;
    float reliefComp;
    float greyAnchor;
};

struct ThreeStripParams {
    float exposureR;
    float exposureG;
    float exposureB;
    float contrastR;
    float contrastG;
    float contrastB;
    float densityR;
    float densityG;
    float densityB;
    float dyeStrength;
    float contamination;
    float masterExposure;
    float masterContrast;
    float amount;
    int preserveNegatives;
    float recordMatrix[9];
    float absorptionMatrix[9];
    float contaminationMatrix[9];
};
'''

code = structs + code.replace('chroma::dyeTransfer(', 'dyeTransfer(').replace('chroma::developRecords(', 'developRecords(').replace('chroma::printRecords(', 'printRecords(')

# Replace std:: math functions with precise:: namespace (Metal's precise math)
for fn in ['exp', 'log', 'log2', 'exp2', 'pow', 'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'sinh', 'cosh', 'tanh', 'floor', 'ceil', 'fabs', 'fmod', 'max', 'min', 'clamp', 'abs']:
    code = code.replace(f'std::{fn}', f'precise::{fn}')

# Signed cube root: replace cbrt with chromaCbrt
code = re.sub(r'std::cbrt\s*\(\s*([^)]+)\s*\)', r'chromaCbrt(\1)', code)
code = re.sub(r'cbrt\s*\(\s*([^)]+)\s*\)', r'chromaCbrt(\1)', code)

# fminf/fmaxf -> fmin/fmax -> min/max
code = code.replace('fminf(', 'fmin(').replace('fmaxf(', 'fmax(')
code = code.replace('fmin(', 'min(').replace('fmax(', 'max(')

# *f -> * (sqrtf -> sqrt, etc.)
for fn in ['sqrtf', 'logf', 'expf', 'powf', 'sinf', 'cosf', 'tanf', 'asinf', 'acosf', 'atanf', 'atan2f', 'floorf', 'ceilf', 'fabsf', 'fmodf', 'roundf', 'truncf', 'rintf', 'exp2f', 'log2f']:
    code = code.replace(f'{fn}(', f'{fn[:-1]}(')

code = code.replace(' = nullptr', '')

# Remove namespace prefixes
code = code.replace('chroma::TransferControls', 'TransferControls')
code = code.replace('dye_transfer::DyeTransferParams', 'DyeTransferParams')
code = code.replace('dye_transfer::ThreeStripParams', 'ThreeStripParams')
code = code.replace('dye_transfer::buildDyeTransferConstants', 'buildDyeTransferConstants')
code = code.replace('dye_transfer::dyeTransferPixel', 'dyeTransferPixel')
code = code.replace('dye_transfer::renderThreeStrip', 'renderThreeStrip')
code = re.sub(r'chroma::TransferControls\s+(\w+);', r'TransferControls \1;', code)
code = re.sub(r'dye_transfer::DyeTransferParams\s+(\w+);', r'DyeTransferParams \1;', code)
code = re.sub(r'dye_transfer::ThreeStripParams\s+(\w+);', r'ThreeStripParams \1;', code)
code = re.sub(r'\bauto\s+(\w+)\s*=', r'float \1 =', code)

# Remove default args
code = re.sub(r'=\s*TransferControls\(\)', '', code)
code = re.sub(r'=\s*DyeTransferParams\(\)', '', code)
code = re.sub(r'=\s*ThreeStripParams\(\)', '', code)

# Fix ternary pointer assignments
code = re.sub(
    r'const float \(\*orig_f\)\[3\] = two \? origIII_f : origIV_f;',
    'thread const float (*orig_f)[3];\n    if (two) orig_f = origIII_f; else orig_f = origIV_f;',
    code
)
code = re.sub(
    r'const float \(\*pure_f\)\[3\] = two \? pureIII_f : pureIV_f;',
    'thread const float (*pure_f)[3];\n    if (two) pure_f = pureIII_f; else pure_f = pureIV_f;',
    code
)

# --- 7. Helper functions (MUST come before first use) ---
helpers = '''
// Signed cube root: cbrt(x) = sign(x) * pow(|x|, 1/3)
inline float chromaCbrt(float x) {
    return copysign(pow(fabs(x), 1.0f / 3.0f), x);
}

// Relief function (from dye_transfer.h)
inline float relief(float logExposure, float slope, float capacity) {
    const float greyDensity = 0.7447274948966939f;
    return capacity / (1.0f + (capacity / greyDensity - 1.0f) * exp(slope * logExposure));
}

// Build absorption matrix (from dye_transfer.h)
inline void buildAbsorptions(thread float absorptions[6][3], bool two, float purity) {
    const float origIII_f[6][3] = {{.90f,.10f,0.0f},{.98f,.02f,0.0f},{.39f,.61f,0.0f},{.21f,.79f,0.0f},{.16f,.84f,0.0f},{.08f,.92f,0.0f}};
    const float origIV_f[6][3] = {{.91f,.071f,.019f},{.984f,.011f,.005f},{.078f,.896f,.026f},{.016f,.936f,.048f},{.028f,.091f,.881f},{.008f,.033f,.959f}};
    const float pureIII_f[6][3] = {{1,0,0},{1,0,0},{0,1,0},{0,1,0},{0,0,1},{0,0,1}};
    const float pureIV_f[6][3] = {{1,0,0},{1,0,0},{0,1,0},{0,1,0},{0,0,1},{0,0,1}};
    thread const float (*orig_f)[3];
    if (two) orig_f = origIII_f; else orig_f = origIV_f;
    thread const float (*pure_f)[3];
    if (two) pure_f = pureIII_f; else pure_f = pureIV_f;
    for (int k = 0; k < 6; ++k) {
        for (int c = 0; c < 3; ++c) {
            absorptions[k][c] = orig_f[k][c] + purity * (pure_f[k][c] - orig_f[k][c]);
        }
    }
}

// Apply record separation (from dye_transfer.h)
inline void applyRecordSeparation(thread float record[3], thread const float v[3], bool two, float separation) {
    const float orig2_f[2][3] = {{.80f, .19f, .01f}, {.02f, .62f, .36f}};
    const float orig3_f[3][3] = {{.945f, .05f, .005f}, {.035f, .935f, .03f}, {.01f, .065f, .925f}};
    if (two) {
        for (int i = 0; i < 2; ++i) {
            for (int c = 0; c < 3; ++c) {
                const float diag = (i == c) ? 1.0f : 0.0f;
                const float m = orig2_f[i][c] + separation * (diag - orig2_f[i][c]);
                record[i] += m * v[c];
            }
        }
        record[2] = 0.0f;
    } else {
        for (int i = 0; i < 3; ++i) {
            for (int c = 0; c < 3; ++c) {
                const float diag = (i == c) ? 1.0f : 0.0f;
                const float m = orig3_f[i][c] + separation * (diag - orig3_f[i][c]);
                record[i] += m * v[c];
            }
        }
    }
}

// Print records (from dye_transfer.h)
inline void printRecords(thread float *v, bool two, thread const TransferControls &ctrl) {
    const float dye[] = {v[0], v[1], two ? 0.0f : v[2]};
    float absorptions[6][3];
    buildAbsorptions(absorptions, two, ctrl.dyePurity);
    float band[6];
    for (int k = 0; k < 6; ++k) {
        const float d = absorptions[k][0] * dye[0] + absorptions[k][1] * dye[1] + absorptions[k][2] * dye[2];
        band[k] = exp(-2.302585092994045684f * d);
    }
    if (two) {
        v[0] = (band[0] + band[1]) * 0.5f;
        v[1] = (band[2] + band[3]) * 0.5f;
        if (ctrl.dyePurity > 0.5f) {
            v[2] = v[1];
        } else {
            v[2] = (band[4] + band[5]) * 0.5f;
        }
    } else {
        for (int c = 0; c < 3; ++c) v[c] = (band[2*c] + band[2*c+1]) * 0.5f;
    }
}

// Develop records (from dye_transfer.h)
inline void developRecords(thread float *v, bool two, float contrast,
                           float red, float green, float blue,
                           thread const TransferControls &ctrl) {
    const float r = v[0], g = v[1], b = v[2];
    float record[3] = {0, 0, 0};
    applyRecordSeparation(record, v, two, ctrl.recordSeparation);

    const bool neutralInput = (fabs(r - g) < 1e-6f && fabs(g - b) < 1e-6f);

    float redMul = red, greenMul = green, blueMul = blue;
    if (neutralInput) {
        const float geoMean = chromaCbrt(red * green * blue);
        redMul = geoMean; greenMul = geoMean; blueMul = geoMean;
    }
    record[0] *= redMul; record[1] *= greenMul; record[2] *= blueMul;

    const float recordContrast[3] = {ctrl.recordContrast[0], ctrl.recordContrast[1], ctrl.recordContrast[2]};
    for (int i = 0; i < (two ? 2 : 3); ++i) {
        if (!neutralInput) {
            record[i] = pow(record[i], recordContrast[i]);
        }
    }

    const float mean = two ? 0.30f*record[0]+0.70f*record[1] : 0.21f*record[0]+0.72f*record[1]+0.07f*record[2];
    const float gain = clamp(contrast, 0.05f, 8.0f);
    const float reference = gain * (log(max(mean, 1e-10f)) + 1.7147984280919266f);
    const float neutral = relief(reference, 0.91f, 2.65f);
    float dye[3] = {0, 0, 0};

    const float slopes[3] = {0.89f, two ? 0.95f : 0.93f, 0.86f};
    const float caps[3] = {2.62f, 2.72f, 2.52f};
    for (int i = 0; i < (two ? 2 : 3); ++i) {
        const float capacity = caps[i];
        const float logExp = gain * (log(max(record[i], 1e-10f)) + 1.7147984280919266f);
        const float d = relief(logExp, slopes[i], capacity);
        const float balance = relief(reference, slopes[i], capacity);
        float diff = d - balance;

        if (ctrl.densitySaturation > 0.0f) {
            const float localDensity = d / capacity;
            const float mod = 1.0f - ctrl.densitySaturation * (1.0f - localDensity) * localDensity * 4.0f;
            diff *= mod;
        }

        if (ctrl.shadowSeparation > 0.0f || ctrl.highlightCompression > 0.0f) {
            const float logE = logExp;
            if (ctrl.shadowSeparation > 0.0f && logE < reference) {
                const float shadowFactor = (reference - logE) / (reference + 1.0f);
                diff *= 1.0f + ctrl.shadowSeparation * shadowFactor;
            }
            if (ctrl.highlightCompression > 0.0f && logE > reference) {
                const float highlightFactor = (logE - reference) / (3.0f + logE - reference);
                diff *= 1.0f - ctrl.highlightCompression * highlightFactor;
            }
        }

        if (ctrl.neutralLock > 0.0f) {
            if (ctrl.neutralLock >= 1.0f) diff = 0.0f;
            else diff *= (1.0f - ctrl.neutralLock);
        }

        if (ctrl.neutralLock >= 1.0f) dye[i] = 0.7447274948966939f;
        else dye[i] = clamp(neutral + diff, 0.0f, 2.75f);
    }

    if (ctrl.gamutContain > 0.0f && !two) {
        float maxDye = max(dye[0], max(dye[1], dye[2]));
        if (maxDye > 0.5f) {
            const float scale = 0.5f / maxDye;
            const float pull = ctrl.gamutContain * (1.0f - scale);
            for (int i = 0; i < 3; ++i) {
                const float meanDye = (dye[0] + dye[1] + dye[2]) / 3.0f;
                dye[i] = dye[i] * (1.0f - pull) + meanDye * pull;
            }
        }
    }

    for (int c = 0; c < 3; ++c) v[c] = dye[c];
}

// Apply print density trim (from dye_transfer.h)
inline void applyPrintDensityTrim(thread float *v, thread const TransferControls &ctrl) {
    if (ctrl.neutralLock >= 1.0f) return;
    for (int c = 0; c < 3; ++c) {
        if (ctrl.printDensityTrim[c] != 0.0f) {
            const float d = -log(max(v[c], 1e-10f)) / 2.302585092994045684f;
            const float d2 = d + ctrl.printDensityTrim[c];
            v[c] = exp(-2.302585092994045684f * max(d2, 0.0f));
        }
    }
}

// dyeTransfer (from chroma namespace, 7-param version)
inline void dyeTransfer(thread float *v, bool two, float contrast,
                        float red, float green, float blue,
                        thread const TransferControls &ctrl) {
    developRecords(v, two, contrast, red, green, blue, ctrl);
    printRecords(v, two, ctrl);
    applyPrintDensityTrim(v, ctrl);
}

// Two-strip/three-strip dye transfer implementations from CPU dye_transfer_filmlab.h
inline DyeTransferConstants buildDyeTransferConstants(thread DyeTransferParams *tp) {
    DyeTransferConstants c;
    const float orig2_f[2][3] = {{0.80f, 0.19f, 0.01f}, {0.02f, 0.62f, 0.36f}};
    const float pure2_f[2][3] = {{1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}};
    const float orig3_f[3][3] = {{0.945f, 0.050f, 0.005f}, {0.035f, 0.935f, 0.030f}, {0.010f, 0.065f, 0.925f}};
    const float pure3_f[3][3] = {{1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, {0.0f, 0.0f, 1.0f}};
    bool two = tp->purity > 0.5f;
    if (two) {
        for (int i = 0; i < 2; ++i) for (int j = 0; j < 3; ++j)
            c.m[i][j] = orig2_f[i][j] + tp->purity * (pure2_f[i][j] - orig2_f[i][j]);
        c.m[2][0] = c.m[2][1] = c.m[2][2] = 0.0f;
    } else {
        for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j)
            c.m[i][j] = orig3_f[i][j] + tp->purity * (pure3_f[i][j] - orig3_f[i][j]);
    }
    c.reliefGain = tp->reliefGain;
    c.reliefComp = tp->reliefComp;
    c.greyAnchor = tp->greyAnchor;
    return c;
}

inline void dyeTransferPixel(thread float *rgb, thread float *out, float exposure, thread DyeTransferConstants *c) {
    float r = rgb[0], g = rgb[1], b = rgb[2];
    out[0] = c->m[0][0]*r + c->m[0][1]*g + c->m[0][2]*b;
    out[1] = c->m[1][0]*r + c->m[1][1]*g + c->m[1][2]*b;
    out[2] = c->m[2][0]*r + c->m[2][1]*g + c->m[2][2]*b;
}

inline void renderThreeStrip(thread ThreeStripParams *tp, float r, float g, float b, int x, int y, thread float *out) {
    float masterExpK = exp2(tp->masterExposure);
    r *= masterExpK * exp2(tp->exposureR);
    g *= masterExpK * exp2(tp->exposureG);
    b *= masterExpK * exp2(tp->exposureB);
    if (!tp->preserveNegatives) { r = max(r, 1e-8f); g = max(g, 1e-8f); b = max(b, 1e-8f); }

    const float recordMat[3][3] = {{0.945f,0.050f,0.005f},{0.035f,0.935f,0.030f},{0.010f,0.065f,0.925f}};
    const float absorbMat[3][3] = {{0.947f,0.041f,0.012f},{0.047f,0.916f,0.037f},{0.018f,0.062f,0.920f}};
    const float contamMat[3][3] = {{1.0f,0.0f,0.0f},{0.0f,1.0f,0.0f},{0.0f,0.0f,1.0f}};

    bool hasRecord=false, hasAbsorb=false, hasContam=false;
    for (int i=0;i<9;++i){ if(tp->recordMatrix[i]!=0) hasRecord=true; if(tp->absorptionMatrix[i]!=0) hasAbsorb=true; if(tp->contaminationMatrix[i]!=0) hasContam=true; }

    float record[3];
    if (hasRecord) {
        record[0]=tp->recordMatrix[0]*r+tp->recordMatrix[1]*g+tp->recordMatrix[2]*b;
        record[1]=tp->recordMatrix[3]*r+tp->recordMatrix[4]*g+tp->recordMatrix[5]*b;
        record[2]=tp->recordMatrix[6]*r+tp->recordMatrix[7]*g+tp->recordMatrix[8]*b;
    } else {
        record[0]=recordMat[0][0]*r+recordMat[0][1]*g+recordMat[0][2]*b;
        record[1]=recordMat[1][0]*r+recordMat[1][1]*g+recordMat[1][2]*b;
        record[2]=recordMat[2][0]*r+recordMat[2][1]*g+recordMat[2][2]*b;
    }

    const float kBaseGain=1.38f;
    float gainR=max(0.05f,kBaseGain*tp->masterContrast*tp->contrastR);
    float gainG=max(0.05f,kBaseGain*tp->masterContrast*tp->contrastG);
    float gainB=max(0.05f,kBaseGain*tp->masterContrast*tp->contrastB);

    const float kGreyAnchor=0.18f, kLog2GreyInv=2.473931188332412f, kReliefComp=0.015f, kReliefNorm=1.0f+kLog2GreyInv*kReliefComp;
    auto relief=[&](float rec,float gain){ float s=max(rec,1e-8f); float st=log2(s/kGreyAnchor); float ld=log2(1.0f+((1.0f-kGreyAnchor)/kGreyAnchor)*exp2(-st*gain)); return (ld/(1.0f+ld*kReliefComp))*kReliefNorm; };

    float dye[3] = {relief(record[0],gainR)*tp->densityR, relief(record[1],gainG)*tp->densityG, relief(record[2],gainB)*tp->densityB};
    if (tp->dyeStrength!=1.0f) { float dMid=(dye[0]+dye[1]+dye[2])/3.0f; dye[0]=dMid+tp->dyeStrength*(dye[0]-dMid); dye[1]=dMid+tp->dyeStrength*(dye[1]-dMid); dye[2]=dMid+tp->dyeStrength*(dye[2]-dMid); }

    float eff[3][3];
    for(int ch=0;ch<3;++ch)for(int di=0;di<3;++di){
        float a=hasAbsorb?tp->absorptionMatrix[ch*3+di]:absorbMat[ch][di];
        float c_=hasContam?tp->contaminationMatrix[ch*3+di]:contamMat[ch][di];
        eff[ch][di]=a*(1.0f-tp->contamination)+c_*tp->contamination;
    }
    float dens[3]={0,0,0};
    for(int ch=0;ch<3;++ch)for(int di=0;di<3;++di)dens[ch]+=eff[ch][di]*dye[di];
    float trans[3]={exp2(-dens[0]),exp2(-dens[1]),exp2(-dens[2])};
    float a=tp->amount;
    out[0]=r+a*(trans[0]-r); out[1]=g+a*(trans[1]-g); out[2]=b+a*(trans[2]-b);
}
'''

# Insert helpers before first inline function
insert_pos = code.find('inline void ')
if insert_pos != -1:
    code = code[:insert_pos] + helpers + '\n' + code[insert_pos:]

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
        DyeTransferConstants dtc = buildDyeTransferConstants(&tp);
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

rp_start = code.find('inline void renderPixel')
if rp_start != -1:
    rp_end = code.find('\ninline void ', rp_start + 1)
    if rp_end == -1: rp_end = code.find('\nkernel void ', rp_start + 1)
    if rp_end == -1: rp_end = len(code)
    code = code[:rp_start] + render_pixel + code[rp_end:]

# --- 9. Process element_math.h ---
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
''' + code + '''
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