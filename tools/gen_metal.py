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
    """Remove template declarations and specialize T, U1-U4 to float."""
    text = re.sub(r'template<class [^>]*>\s*', '', text)
    text = re.sub(r'template <typename [^>]*>\s*', '', text)
    text = re.sub(r'\bT\b', 'float', text)
    text = re.sub(r'\bU[1-4]\b', 'float', text)
    return text

# Keep the CPU stock label pointer out of GPU memory. Pass the numeric suffix.
code = section('struct FilmLayer', 'static const FilmStock', stocks).replace('const char *label;', '')
code += specialize_templates(section('constexpr float kLog2_10', 'inline double x_for_density'))
code += section('struct Calibration', 'struct Development')
code += section('inline void interimage', 'inline Calibration calibrate')
code += section('inline float hash2', 'inline Params defaultParams')
code += section('inline void linearToSrgb', 'constexpr int kDepthByte')
code += section('inline void projectPixel', 'inline void finishFrame')
code += (src / 'dns_tables.h').read_text()
code += section('inline void timeTransfer', '// Separable blur' if '// Separable blur' in core else '// Clamp at the image edges')

# Specialise the same six-band transfer calculation for Metal thread storage.
dye = section('template<class T>', '} // namespace dye_detail', (src / 'dye_transfer.h').read_text())
# Remove ALL template declarations and specialize T, U1, U2, U3, U4 -> float
dye = re.sub(r'template<class [^>]*>\s*', '', dye)  # Remove all template<class ...> lines
dye = re.sub(r'\bT\b', 'float', dye.replace('constexpr T', 'const float'))
dye = re.sub(r'\bU[1-4]\b', 'float', dye)  # Replace U1, U2, U3, U4 with float
dye = dye.replace('std::max', 'max').replace('std::clamp', 'clamp').replace('transfer(', 'dyeTransfer(')
# Fix calls inside dyeTransfer: ctrl is already a pointer, don't add &
dye = dye.replace('developRecords(v, two, float(contrast), float(red), float(green), float(blue), ctrl);', 'developRecords(v, two, float(contrast), float(red), float(green), float(blue), ctrl);')
dye = dye.replace('printRecords(v, two, &ctrl);', 'printRecords(v, two, ctrl);')
dye = dye.replace('applyPrintDensityTrim(v, &ctrl);', 'applyPrintDensityTrim(v, ctrl);')
code = dye + code.replace('chroma::dyeTransfer(', 'dyeTransfer(').replace('chroma::developRecords(', 'developRecords(').replace('chroma::printRecords(', 'printRecords(')

# Remove comments
code = re.sub(r'//.*', '', code)

# Fix variable declarations and types for MSL
code = code.replace('float transferChroma = 1.f;', 'float transferChroma;')

# Fix constexpr -> const (not constant - constant is an address space in MSL)
code = code.replace('constexpr ', 'const ')

# Fix std:: and precise:: namespaces - MSL math functions are in global namespace
for fn in ['exp', 'log', 'log2', 'exp2', 'pow', 'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'sinh', 'cosh', 'tanh', 'floor', 'ceil', 'fabs', 'fmod', 'max', 'min', 'clamp', 'abs']:
    code = code.replace(f'std::{fn}', fn)
    code = code.replace(f'precise::{fn}', fn)

# Fix fminf/fmaxf -> fmin/fmax (MSL names) then fmin/fmax -> min/max
code = code.replace('fminf(', 'fmin(').replace('fmaxf(', 'fmax(')
code = code.replace('fmin(', 'min(').replace('fmax(', 'max(')

# Fix sqrtf -> sqrt, logf -> log, expf -> exp, powf -> pow, etc.
for fn in ['sqrtf', 'logf', 'expf', 'powf', 'sinf', 'cosf', 'tanf', 'asinf', 'acosf', 'atanf', 'atan2f', 'floorf', 'ceilf', 'fabsf', 'fmodf', 'roundf', 'truncf', 'rintf', 'exp2f', 'log2f']:
    code = code.replace(f'{fn}(', f'{fn[:-1]}(')

# Remove nullptr (not valid in MSL)
code = code.replace(' = nullptr', '')

# Remove chroma:: and dye_transfer:: namespace prefixes from type usage
code = code.replace('chroma::TransferControls', 'TransferControls')
code = code.replace('dye_transfer::DyeTransferParams', 'DyeTransferParams')
code = code.replace('dye_transfer::ThreeStripParams', 'ThreeStripParams')
code = code.replace('dye_transfer::buildDyeTransferConstants', 'buildDyeTransferConstants')
code = code.replace('dye_transfer::dyeTransferPixel', 'dyeTransferPixel')
code = code.replace('dye_transfer::renderThreeStrip', 'renderThreeStrip')

# Remove chroma:: from variable declarations
code = re.sub(r'chroma::TransferControls\s+(\w+);', r'TransferControls \1;', code)
code = re.sub(r'dye_transfer::DyeTransferParams\s+(\w+);', r'DyeTransferParams \1;', code)
code = re.sub(r'dye_transfer::ThreeStripParams\s+(\w+);', r'ThreeStripParams \1;', code)

# Fix auto keyword (not in MSL) - replace with explicit type
code = re.sub(r'\bauto\s+(\w+)\s*=', r'float \1 =', code)

# Fix TransferControls usage: change reference parameters to pointers with thread address space
code = re.sub(r'const\s+TransferControls\s*&\s*(\w+)', r'thread TransferControls *\1', code)
code = re.sub(r'TransferControls\s*&\s*(\w+)', r'thread TransferControls *\1', code)

# Fix member access on TransferControls pointers: ctrl.member -> ctrl->member
for member in ['recordSeparation', 'recordContrast', 'dyePurity', 'densitySaturation', 
               'shadowSeparation', 'highlightCompression', 'neutralLock', 'printDensityTrim', 
               'gamutContain']:
    code = code.replace(f'ctrl.{member}', f'ctrl->{member}')

# Fix function calls passing TransferControls by value -> pass address
code = re.sub(r'(developRecords|printRecords|applyPrintDensityTrim|dyeTransfer)\s*\(([^)]+),\s*ctrl\)', r'\1(\2, &ctrl)', code)

# Fix dyeTransfer function: ctrl is already a pointer, so calls inside should use ctrl not &ctrl
code = code.replace('developRecords(v, two, float(contrast), float(red), float(green), float(blue), &ctrl);', 'developRecords(v, two, float(contrast), float(red), float(green), float(blue), ctrl);')
code = code.replace('printRecords(v, two, &ctrl);', 'printRecords(v, two, ctrl);')
code = code.replace('applyPrintDensityTrim(v, &ctrl);', 'applyPrintDensityTrim(v, ctrl);')

# Fix default arguments: = TransferControls() -> remove (MSL doesn't support default args)
code = re.sub(r'=\s*TransferControls\(\)', '', code)
code = re.sub(r'=\s*DyeTransferParams\(\)', '', code)
code = re.sub(r'=\s*ThreeStripParams\(\)', '', code)

# Fix the buildAbsorptions pointer assignment with ternary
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

# Now define the TransferControls struct for MSL
transfer_controls_struct = '''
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
'''

# Define DyeTransferParams and ThreeStripParams structs (minimal for compilation)
dye_transfer_params_struct = '''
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
};

struct DyeTransferConstants {
    float m[3][3];
    float reliefGain;
    float reliefComp;
    float greyAnchor;
};

struct ThreeStripParams {
    float masterExposure;
    float masterContrast;
    float amount;
    int preserveNegatives;
};
'''

# Insert structs after Params struct definition
params_end = code.find('};', code.find('struct Params'))
if params_end != -1:
    params_end = code.find('\n', params_end) + 1
    code = code[:params_end] + transfer_controls_struct + dye_transfer_params_struct + code[params_end:]

# Stub implementations for two-strip/three-strip (not tested but needed for compilation)
stubs = '''
// Stubs for two-strip/three-strip dye transfer (not ported to MSL yet)
inline DyeTransferConstants buildDyeTransferConstants(thread DyeTransferParams *tp) {
    DyeTransferConstants c;
    c.m[0][0] = 1.0f; c.m[0][1] = 0.0f; c.m[0][2] = 0.0f;
    c.m[1][0] = 0.0f; c.m[1][1] = 1.0f; c.m[1][2] = 0.0f;
    c.m[2][0] = 0.0f; c.m[2][1] = 0.0f; c.m[2][2] = 1.0f;
    c.reliefGain = tp->reliefGain;
    c.reliefComp = tp->reliefComp;
    c.greyAnchor = tp->greyAnchor;
    return c;
}

inline void dyeTransferPixel(float *rgb, float *out, float exposure, thread DyeTransferConstants *c) {
    // Identity passthrough
    out[0] = rgb[0]; out[1] = rgb[1]; out[2] = rgb[2];
}

inline void renderThreeStrip(thread ThreeStripParams *tp, float r, float g, float b, int x, int y, float *out) {
    // Identity passthrough
    out[0] = r; out[1] = g; out[2] = b;
}
'''

# Insert stubs before renderPixel
render_pixel_pos = code.find('inline void renderPixel')
if render_pixel_pos != -1:
    code = code[:render_pixel_pos] + stubs + '\n' + code[render_pixel_pos:]

# Fix renderPixel local TransferControls usage:
# In renderPixel, TransferControls is a local variable, so use . not ->
# developRecords(..., ctrl) -> developRecords(..., &ctrl)
# dyeTransfer(..., ctrl) -> dyeTransfer(..., &ctrl)

# Find the renderPixel function and only replace within it
render_pixel_start = code.find('inline void renderPixel')
if render_pixel_start != -1:
    # Find the end of renderPixel function (next inline void or kernel void)
    next_func = code.find('\ninline void ', render_pixel_start + 1)
    if next_func == -1:
        next_func = code.find('\nkernel void ', render_pixel_start + 1)
    if next_func == -1:
        next_func = len(code)
    
    render_pixel_code = code[render_pixel_start:next_func]
    
    # In renderPixel, TransferControls is a local variable, so use . not ->
    for member in ['recordSeparation', 'recordContrast[0]', 'recordContrast[1]', 'recordContrast[2]', 
                   'dyePurity', 'densitySaturation', 'shadowSeparation', 'highlightCompression', 
                   'neutralLock', 'printDensityTrim[0]', 'printDensityTrim[1]', 'printDensityTrim[2]', 
                   'gamutContain']:
        render_pixel_code = render_pixel_code.replace(f'ctrl->{member}', f'ctrl.{member}')
    
    # Also fix the function calls to pass &ctrl
    render_pixel_code = re.sub(
        r'developRecords\(lin, p\.splitTransferMode==kDyeIII, p\.contrast,\s*exp2\(p\.recordTrim\[0\]\),\s*exp2\(p\.recordTrim\[1\]\),\s*exp2\(p\.recordTrim\[2\]\),\s*ctrl\);',
        'developRecords(lin, p.splitTransferMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), &ctrl);',
        render_pixel_code
    )
    render_pixel_code = re.sub(
        r'dyeTransfer\(lin, p\.processingMode==kDyeIII, p\.contrast,\s*exp2\(p\.recordTrim\[0\]\),\s*exp2\(p\.recordTrim\[1\]\),\s*exp2\(p\.recordTrim\[2\]\),\s*ctrl\);',
        'dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), &ctrl);',
        render_pixel_code
    )
    
    # Replace the renderPixel section in the full code
    code = code[:render_pixel_start] + render_pixel_code + code[next_func:]

# Fix the function calls to pass &ctrl (more flexible pattern)
code = re.sub(
    r'developRecords\(lin, p\.splitTransferMode==kDyeIII, p\.contrast,\s*exp2\(p\.recordTrim\[0\]\),\s*exp2\(p\.recordTrim\[1\]\),\s*exp2\(p\.recordTrim\[2\]\),\s*ctrl\);',
    'developRecords(lin, p.splitTransferMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), &ctrl);',
    code
)

code = re.sub(
    r'dyeTransfer\(lin, p\.processingMode==kDyeIII, p\.contrast,\s*exp2\(p\.recordTrim\[0\]\),\s*exp2\(p\.recordTrim\[1\]\),\s*exp2\(p\.recordTrim\[2\]\),\s*ctrl\);',
    'dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), &ctrl);',
    code
)

# Fix two-strip block: DyeTransferParams tp; ... float c = buildDyeTransferConstants(tp);
code = re.sub(
    r'float c = buildDyeTransferConstants\(tp\);',
    'DyeTransferConstants dtc = buildDyeTransferConstants(&tp);',
    code
)
code = re.sub(
    r'dyeTransferPixel\(lin, out, p\.exposure, c\);',
    'dyeTransferPixel(lin, out, p.exposure, &dtc);',
    code
)

# Fix three-strip block: renderThreeStrip(tp, ...) -> renderThreeStrip(&tp, ...)
code = re.sub(
    r'renderThreeStrip\(tp, lin\[0\], lin\[1\], lin\[2\], 0, 0, out\);',
    'renderThreeStrip(&tp, lin[0], lin[1], lin[2], 0, 0, out);',
    code
)

# Fix any remaining fmax -> max (should be done already but safety)
code = code.replace('fmax(', 'max(')
code = code.replace('fmin(', 'min(')

# Fix program scope constants to use constant address space
code = re.sub(r'^const float (k[A-Za-z0-9_]+) =', r'constant float \1 =', code, flags=re.MULTILINE)
code = re.sub(r'^const int (k[A-Za-z0-9_]+) =', r'constant int \1 =', code, flags=re.MULTILINE)
code = re.sub(r'^const float (k[A-Za-z0-9_]+)\[', r'constant float \1[', code, flags=re.MULTILINE)

# Process element_math.h
elements = (src / 'element_math.h').read_text().split('// BEGIN ELEMENT MATH')[1]
elements = elements.replace('const float *src', 'device const float *src').replace('float *out', 'device float *out')
elements = elements.replace('const ElementFrame &', 'constant ElementFrame &')
# Fix math functions in element math
for fn in ['exp2', 'sin', 'cos', 'sqrt']:
    elements = re.sub(r'\b' + fn + r'f\(', fn + '(', elements)
elements = elements.replace('fabsf(', 'fabs(').replace('fmaxf(', 'max(').replace('fminf(', 'min(')
elements = elements.replace('expf(', 'exp(').replace('logf(', 'log(').replace('powf(', 'pow(')
elements = elements.replace('sinf(', 'sin(').replace('cosf(', 'cos(').replace('tanf(', 'tan(')
elements = elements.replace('floorf(', 'floor(').replace('ceilf(', 'ceil(').replace('roundf(', 'round(')
elements = elements.replace('sqrtf(', 'sqrt(')
elements = elements.replace('exp2f(', 'exp2(')
elements = elements.replace('fmax(', 'max(').replace('fmin(', 'min(')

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