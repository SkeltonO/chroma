"""Linear Rec.709 tetrahedral vertex offsets, extrapolated outside the unit cube."""

from . import __version__

VERTICES = ('Red', 'Green', 'Blue', 'Cyan', 'Magenta', 'Yellow', 'White')


def build():
    lines = [f'// CHROMA {__version__} Tetra | scene-linear Rec.709 in and out.',
             '// Fixed black. Additive vertex offsets, then a row-major RGB matrix.',
             '// Reset all controls to defaults for identity. No clipping or display transform.']
    def slider(key, label, value, low, high):
        lines.append(f'DEFINE_UI_PARAMS({key}, {label}, DCTLUI_SLIDER_FLOAT, '
                     f'{value:.1f}f, {low:.1f}f, {high:.1f}f, 0.001f)')
    slider('AMOUNT', 'Amount', 1, 0, 2)
    slider('PROTECT', 'Neutral protection', 0, 0, 1)
    slider('KEEP_Y', 'Preserve luminance', 0, 0, 1)
    for vertex in VERTICES:
        for c in 'RGB':
            slider(vertex.upper()+'_'+c, vertex+' '+c, 0, -2, 2)
    for row in 'RGB':
        for col in 'RGB':
            slider('MAT_'+row+col, 'Matrix '+row+col, int(row == col), -2, 2)
    # In each ordering only one primary and one secondary have nonzero weights.
    # With r >= g >= b, the weights are r-g (red), g-b (yellow), b (white).
    lines.append("""
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float r, float g, float b)
{
    if (AMOUNT == 0.0f) return make_float3(r,g,b);
    float w = _fminf(r,_fminf(g,b));
    float hi = _fmaxf(r,_fmaxf(g,b));
    float wr = _fmaxf(0.0f,r-_fmaxf(g,b));
    float wg = _fmaxf(0.0f,g-_fmaxf(r,b));
    float wb = _fmaxf(0.0f,b-_fmaxf(r,g));
    float wc = _fminf(g,b)-w;
    float wm = _fminf(r,b)-w;
    float wy = _fminf(r,g)-w;""")
    for c in 'RGB':
        expr = ''.join(f' + w{v[0].lower() if v != "White" else ""}*{v.upper()}_{c}' for v in VERTICES)
        lines.append(f'    float v{c} = {c.lower()}{expr};')
    for c in 'RGB':
        expr = ' + '.join(f'MAT_{c}{j}*v{j}' for j in 'RGB')
        lines.append(f'    float d{c} = ({expr}) - {c.lower()};')
    lines.append("""    float dy = KEEP_Y*(0.2126f*dR + 0.7152f*dG + 0.0722f*dB);
    float t = _fminf(1.0f, (hi-w)/_fmaxf(0.00001f,0.1f*_fmaxf(hi,-w)));
    float mixAmount = AMOUNT*(1.0f-PROTECT*(1.0f-t*t*(3.0f-2.0f*t)));
    return make_float3(r+mixAmount*(dR-dy),g+mixAmount*(dG-dy),b+mixAmount*(dB-dy));
}
""")
    return '\n'.join(lines)


if __name__ == '__main__':
    print(build(), end='')
