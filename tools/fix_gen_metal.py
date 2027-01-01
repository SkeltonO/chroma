"""Script to generate fixed gen_metal.py"""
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

for fn in ['log2', 'exp2', 'pow', 'sqrt', 'log', 'exp', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'floor', 'ceil', 'fabs', 'fmod', 'min', 'max', 'clamp', 'cbrt']:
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
    float log2GreyInv;
    float reliefNorm;
    float recordRWeight[3];
    float recordBGWeight[3];
    float absorbMatrix[3][2];
    float reliefGain;
    float reliefComp;
    float greyAnchor;
    float separationDensity;
    float dyePurity;
    float crossBleed;
    float recordContrastR;
    float recordContrastBG;
    float recordBalance;
    float dyeStrength;
    float amount;
    int preserveNegatives;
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

Path('tools/gen_metal_part1.py').write_text(code)
print('Part 1 written')