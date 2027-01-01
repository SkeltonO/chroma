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

# Find exact signatures
funcs = ['printRecords', 'developRecords', 'dyeTransfer', 'buildDyeTransferConstants', 'dyeTransferPixel', 'renderThreeStrip']
for f in funcs:
    idx = code.find(f)
    if idx != -1:
        # Find the function signature
        line_start = code.rfind('\n', 0, idx) + 1
        line_end = code.find('\n', idx)
        if line_end == -1: line_end = idx + 100
        print(f'{f}: {code[line_start:line_end].strip()}')
    else:
        print(f'{f}: NOT FOUND')