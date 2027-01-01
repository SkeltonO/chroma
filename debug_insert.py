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

pos = code.find('inline void ')
print('First inline void at:', pos)
print('Context:', code[pos:pos+100])