"""Build the Metal pixel kernel from the same functions the CPU compiles."""
from pathlib import Path
import re

src = Path('ofx/src')
core = (src / 'filmlab_core.h').read_text()
stocks = (src / 'stocks_generated.h').read_text()

def section(start, end, text=core):
    first = text.index(start)
    return text[first:text.index(end, first)]

# Keep the CPU stock label pointer out of GPU memory. Pass the numeric suffix.
code = section('struct FilmLayer', 'static const FilmStock', stocks).replace('const char *label;', '')
code += section('constexpr float kLog2_10', 'inline double x_for_density')
code += section('struct Calibration', 'struct Development')
code += section('inline void interimage', 'inline Calibration calibrate')
code += section('inline float hash2', 'inline Params defaultParams')
code += section('inline void linearToSrgb', 'constexpr int kDepthByte')
code += section('inline void projectPixel', 'inline void finishFrame')
code += (src / 'dns_tables.h').read_text()
code += section('inline void timeTransfer', '// Separable blur' if '// Separable blur' in core else '// Clamp at the image edges')
# Specialise the same six-band transfer calculation for Metal thread storage.
dye = section('template<class T>', '} // namespace dye_detail', (src / 'dye_transfer.h').read_text())
dye = re.sub(r'\bT\b', 'float', dye.replace('template<class T>', '').replace('constexpr T','const T'))
dye = dye.replace('std::max', 'max').replace('std::clamp', 'clamp').replace('transfer(', 'dyeTransfer(')
code = dye + code.replace('chroma::dyeTransfer(', 'dyeTransfer(').replace('chroma::developRecords(', 'developRecords(').replace('chroma::printRecords(', 'printRecords(')
code = re.sub(r'//.*', '', code)
code = code.replace('float transferChroma = 1.f;', 'float transferChroma;')
code = code.replace('constexpr ', 'constant ').replace('std::', 'precise::')
code = code.replace('float m[3][3]', 'thread float m[3][3]')
code = re.sub(r'const (FilmStock|Calibration|Params) &', r'constant \1 &', code)
code = re.sub(r'(const )?float \*', r'thread \1float *', code)
code = re.sub(r'\b(log2|exp2|pow|sqrt)f\(', r'precise::\1(', code).replace('fmaxf(', 'max(')
code = code.replace(' = nullptr', '')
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
'''
elements = (src / 'element_math.h').read_text().split('// BEGIN ELEMENT MATH')[1]
elements = elements.replace('const float *src','device const float *src').replace('float *out','device float *out')
elements = elements.replace('const ElementFrame &','constant ElementFrame &')
shader += re.sub(r'\b(exp2|sin|cos|sqrt)f\(', r'precise::\1(', elements).replace('fabsf(', 'abs(').replace('fmaxf(', 'max(')
shader += (src / 'resident.metal').read_text()
Path('build/ofx/film_shader.inc').write_text('R"FILM(' + shader + ')FILM"')
