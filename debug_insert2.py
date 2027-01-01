from pathlib import Path
import re

src = Path('ofx/src')
core = (src / 'filmlab_core.h').read_text()
stocks = (src / 'stocks_generated.h').read_text()

def section(start, end, text=core):
    first = text.index(start)
    return text[first:text.index(end, first)]

code = section('struct FilmLayer', 'static const FilmStock', stocks).replace('const char *label;', '')
code += section('constexpr float kLog2_10', 'inline double x_for_density')
code += section('struct Calibration', 'struct Development')
code += section('inline void interimage', 'inline Calibration calibrate')
code += section('inline float hash2', 'inline Params defaultParams')
code += section('inline void linearToSrgb', 'constexpr int kDepthByte')
code += section('inline void projectPixel', 'inline void finishFrame')
code += (src / 'dns_tables.h').read_text()
code += section('inline void timeTransfer', '// Separable blur' if '// Separable blur' in core else '// Clamp at the image edges')

code = re.sub(r'//.*', '', code)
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

# Aggressive cleanup
dye_transfer_functions = [
    'reliefDensity', 'dyeTransferPixel', 'resolveMatrices', 'renderThreeStrip',
    'chromaCbrt', 'buildAbsorptions', 'applyRecordSeparation', 'printRecords',
    'developRecords', 'applyPrintDensityTrim', 'dyeTransfer', 'buildDyeTransferConstants',
    'buildDyeTransferConstants_DyeIII', 'dyeTransferPixel_DyeIII',
    'relief', 'buildAbsorptions', 'applyRecordSeparation', 'printRecords',
    'developRecords', 'applyPrintDensityTrim', 'dyeTransfer',
    'buildDyeTransferConstants_DyeIII', 'dyeTransferPixel_DyeIII',
]

for fn_name in dye_transfer_functions:
    patterns = [
        f'inline float {fn_name}(',
        f'inline void {fn_name}(',
        f'inline {fn_name}(',
    ]
    for pattern in patterns:
        first = code.find(pattern)
        while first != -1:
            next_fn = code.find('\ninline ', first + 1)
            next_const = code.find('\nconstant ', first + 1)
            next_struct = code.find('\nstruct ', first + 1)
            next_def = code.find('\n//', first + 1)
            ends = [e for e in [next_fn, next_const, next_struct, next_def] if e != -1 and e > first]
            if ends:
                end_pos = min(ends)
                code = code[:first] + code[end_pos:]
            else:
                code = code[:first]
            first = code.find(pattern)

const_matrices = ['kDefaultRecordMatrix', 'kDefaultAbsorptionMatrix', 'kDefaultContaminationMatrix']
for mat_name in const_matrices:
    pattern = f'constant float {mat_name}'
    first = code.find(pattern)
    while first != -1:
        next_const = code.find('\nconstant ', first + 1)
        next_struct = code.find('\nstruct ', first + 1)
        next_fn = code.find('\ninline ', first + 1)
        ends = [e for e in [next_const, next_struct, next_fn] if e != -1 and e > first]
        if ends:
            end_pos = min(ends)
            code = code[:first] + code[end_pos:]
        else:
            code = code[:first]
        first = code.find(pattern)

# Check for inline void
pos = code.find('inline void ')
print('First inline void at:', pos)
if pos != -1:
    print('Context:', code[pos:pos+80])
else:
    print('NO inline void found!')