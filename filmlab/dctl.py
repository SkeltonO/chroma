"""Emit a DaVinci Resolve DCTL from the same stock data the Python engine uses.

One file per stock, constants baked, live sliders for the things you actually
grade with. The formulas are the engine's formulas, so a DCTL render and an
engine render agree apart from grain seeding (the engine and the shader use
different random-number generators with matched statistics).

There is no Contrast slider on purpose. Scaling the negative's gamma changes
where mid-grey lands, and the engine re-solves the print speed and printer
balance for every contrast value. A shader cannot do that solve per pixel, so
offering the slider would silently move mid-grey by a third of a stop. Use the
Resolve exposure/contrast controls upstream instead, where they belong.
"""

from string import Template

from . import dctl_math
from . import __version__
from . import curve as C
from . import stocks as S

LEGACY_FINISH = """    // roll saturated highlights toward white instead of clipping: a hard clip
    // shifts hue as the frame approaches white
    if (HIGHSOFT > 0.0f) {
        float y = 0.2126f * outc.x + 0.7152f * outc.y + 0.0722f * outc.z;
        float start = 1.0f - 0.5f * HIGHSOFT;
        float m = _fmaxf(outc.x, _fmaxf(outc.y, outc.z));
        float over = _fminf(_fmaxf((m - start) / _fmaxf(1.0f - start, 1e-6f), 0.0f), 1.0f);
        float k = over * HIGHSOFT;
        outc.x += (y - outc.x) * k;
        outc.y += (y - outc.y) * k;
        outc.z += (y - outc.z) * k;
    }
"""

NATURAL_FINISH = """    // Natural v1. Linear Rec.709 in, display-linear Rec.709 out.
    float lum = 0.2126f*outc.x + 0.7152f*outc.y + 0.0722f*outc.z;
    if (lum <= 0.0f) {
        outc = make_float3(0.0f, 0.0f, 0.0f);
    } else {
        float t = lum - 0.18f;
        float mapped = t > 0.0f ? 0.18f + 0.82f*t/(0.82f+t) : lum;
        float scale = mapped / lum;
        float dr = outc.x*scale - mapped;
        float dg = outc.y*scale - mapped;
        float db = outc.z*scale - mapped;
        float high = _fmaxf(dr, _fmaxf(dg, db));
        float low = _fminf(dr, _fminf(dg, db));
        float fit = high > 1.0f-mapped ? (1.0f-mapped)/high : 1.0f;
        if (low < -mapped) fit = _fminf(fit, -mapped/low);
        outc = make_float3(mapped+fit*dr, mapped+fit*dg, mapped+fit*db);
    }
"""


TEMPLATE = Template(
    """// CHROMA — $label
// CHROMA $version · generated from stocks.py. Do not hand-edit; regenerate instead.
//
// Input: scene-linear RGB (0..1, 0.18 = mid grey). Output: scene-linear.
// This node replaces your display transform, so turn off the usual output
// transform downstream of it and put your display transform after the chain.
//
// Halation is not in this file: a DCTL cannot read neighbouring pixels.
// Node recipe is in README.md ("Halation in Resolve").

#define MONO $mono
#define NATURAL_V1 $natural_v1

#define NEG_GAMMA_R ${ngr}f
#define NEG_GAMMA_G ${ngg}f
#define NEG_GAMMA_B ${ngb}f
#define NEG_DMIN_R  ${ndr}f
#define NEG_DMIN_G  ${ndg}f
#define NEG_DMIN_B  ${ndb}f
#define NEG_DMAX_R  ${nxr}f
#define NEG_DMAX_G  ${nxg}f
#define NEG_DMAX_B  ${nxb}f
#define NEG_TOE_R   ${ntr}f
#define NEG_TOE_G   ${ntg}f
#define NEG_TOE_B   ${ntb}f
#define NEG_SH_R    ${nsr}f
#define NEG_SH_G    ${nsg}f
#define NEG_SH_B    ${nsb}f
#define NEG_SPEED   ${neg_speed}f
#define NEG_SB_R    ${sb0}f
#define NEG_SB_G    ${sb1}f
#define NEG_SB_B    ${sb2}f

#define PRT_GAMMA   ${prt_gamma}f
#define PRT_DMIN    ${prt_dmin}f
#define PRT_DMAX    ${prt_dmax}f
#define PRT_TOE     ${prt_toe}f
#define PRT_SHOULDER ${prt_shoulder}f
#define PRT_SPEED   ${prt_speed}f
#define GAIN        ${gain}f
#define PB0 ${pb0}f
#define PB1 ${pb1}f
#define PB2 ${pb2}f

#define M00 ${m00}f
#define M01 ${m01}f
#define M02 ${m02}f
#define M10 ${m10}f
#define M11 ${m11}f
#define M12 ${m12}f
#define M20 ${m20}f
#define M21 ${m21}f
#define M22 ${m22}f

DEFINE_UI_PARAMS(EXPOSURE, Exposure, DCTLUI_SLIDER_FLOAT, 0.0f, -4.0f, 4.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_R, Printer R, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_G, Printer G, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_B, Printer B, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(SATURATION, Dye saturation, DCTLUI_SLIDER_FLOAT, 1.0f, 0.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(BLEACH, Bleach bypass, DCTLUI_SLIDER_FLOAT, 0.0f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(AMOUNT, Look amount, DCTLUI_SLIDER_FLOAT, 1.0f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(HIGHSOFT, Highlight softness, DCTLUI_SLIDER_FLOAT, 0.35f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(PRESERVE_NEGATIVES, Preserve negative RGB, DCTLUI_SLIDER_INT, $preserve_negatives, 0, 1, 1)
DEFINE_UI_PARAMS(GRAIN, Grain, DCTLUI_SLIDER_FLOAT, ${grain}f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(SEED, Seed, DCTLUI_SLIDER_INT, 0, 0, 999, 1)
${balance_controls}
__DEVICE__ float logadd(float a, float b)
{
    float m = _fmaxf(a, b);
    return m + _logf(_expf(a - m) + _expf(b - m));
}

__DEVICE__ float softmin(float a, float b, float t)
{
    if (t <= 0.0f) return _fminf(a, b);
    return -t * logadd(-a / t, -b / t);
}

__DEVICE__ float softmax(float a, float b, float t)
{
    if (t <= 0.0f) return _fmaxf(a, b);
    return t * logadd(a / t, b / t);
}

__DEVICE__ float hd(float x, float speed, float gamma, float dmin, float dmax, float toe, float shoulder)
{
    float straight = gamma * (x - speed);
    return softmax(softmin(straight, dmax, shoulder), dmin, toe);
}

// uniform on [0,1]; scaled to unit sigma by the caller
__DEVICE__ float hash2(int x, int y, int s)
{
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^ (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}

// a uniform deviate has sigma 1/sqrt(12), so multiply by sqrt(12) to match the
// engine's standard-normal grain
#define NOISE_SCALE 3.4641016f

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float k = _exp2f(EXPOSURE);
    float3 lin = make_float3(p_R * k, p_G * k, p_B * k);
    if (!PRESERVE_NEGATIVES && !NATURAL_V1) {
        lin.x = _fmaxf(lin.x, 1e-8f);
        lin.y = _fmaxf(lin.y, 1e-8f);
        lin.z = _fmaxf(lin.z, 1e-8f);
    }

#if MONO
    float y = lin.x * 0.2126f + lin.y * 0.7152f + lin.z * 0.0722f;
    lin.x = y;
    lin.y = y;
    lin.z = y;
#endif

    float3 src = lin;
${balance_trim}
    float3 x;
    // Match Python's np.maximum(lin, 1e-8) before log2: always clamp so
    // negative scene-linear values don't produce invalid results in log2.
    x.x = _log2f(_fmaxf(lin.x, 1e-8f) / 0.18f) + NEG_SB_R;
    x.y = _log2f(_fmaxf(lin.y, 1e-8f) / 0.18f) + NEG_SB_G;
    x.z = _log2f(_fmaxf(lin.z, 1e-8f) / 0.18f) + NEG_SB_B;

    float3 d;
    d.x = hd(x.x, NEG_SPEED, NEG_GAMMA_R, NEG_DMIN_R, NEG_DMAX_R, NEG_TOE_R, NEG_SH_R);
    d.y = hd(x.y, NEG_SPEED, NEG_GAMMA_G, NEG_DMIN_G, NEG_DMAX_G, NEG_TOE_G, NEG_SH_G);
    d.z = hd(x.z, NEG_SPEED, NEG_GAMMA_B, NEG_DMIN_B, NEG_DMAX_B, NEG_TOE_B, NEG_SH_B);

    float i00 = 1.0f + (M00 - 1.0f) * SATURATION, i01 = M01 * SATURATION, i02 = M02 * SATURATION;
    float i10 = M10 * SATURATION, i11 = 1.0f + (M11 - 1.0f) * SATURATION, i12 = M12 * SATURATION;
    float i20 = M20 * SATURATION, i21 = M21 * SATURATION, i22 = 1.0f + (M22 - 1.0f) * SATURATION;

    float d0 = d.x * i00 + d.y * i01 + d.z * i02;
    float d1 = d.x * i10 + d.y * i11 + d.z * i12;
    float d2 = d.x * i20 + d.y * i21 + d.z * i22;

    // retained silver replaces dye: pull the three densities toward their mean
    if (BLEACH > 0.0f) {
        float luma = (d0 + d1 + d2) / 3.0f;
        d0 = luma + (d0 - luma) * (1.0f - BLEACH);
        d1 = luma + (d1 - luma) * (1.0f - BLEACH);
        d2 = luma + (d2 - luma) * (1.0f - BLEACH);
    }

    if (GRAIN > 0.0f) {
        ${frame_seed}
        float n0 = (hash2(p_X, p_Y, flSeed) - 0.5f) * NOISE_SCALE;
        float n1 = (hash2(p_X + 7919, p_Y + 104729, flSeed) - 0.5f) * NOISE_SCALE;
        float n2 = (hash2(p_X + 15485863, p_Y + 32452843, flSeed) - 0.5f) * NOISE_SCALE;
        float nc = (hash2(p_X + 49979687, p_Y + 67867967, flSeed) - 0.5f) * NOISE_SCALE;
        float t0 = _fminf(_fmaxf((d0 - NEG_DMIN_R) / (NEG_DMAX_R - NEG_DMIN_R), 0.0f), 1.0f);
        float t1 = _fminf(_fmaxf((d1 - NEG_DMIN_G) / (NEG_DMAX_G - NEG_DMIN_G), 0.0f), 1.0f);
        float t2 = _fminf(_fmaxf((d2 - NEG_DMIN_B) / (NEG_DMAX_B - NEG_DMIN_B), 0.0f), 1.0f);
        d0 = d0 + GRAIN * (0.06f * 4.0f * t0 * (1.0f - t0)) * (0.65f * nc + 0.35f * n0);
        d1 = d1 + GRAIN * (0.06f * 4.0f * t1 * (1.0f - t1)) * (0.65f * nc + 0.35f * n1);
        d2 = d2 + GRAIN * (0.06f * 4.0f * t2 * (1.0f - t2)) * (0.65f * nc + 0.35f * n2);
    }

    float3 xp;
    xp.x = -3.321928094887362f * d0 + PRINTER_R + PB0;
    xp.y = -3.321928094887362f * d1 + PRINTER_G + PB1;
    xp.z = -3.321928094887362f * d2 + PRINTER_B + PB2;

    float3 dp;
    dp.x = hd(xp.x, PRT_SPEED, PRT_GAMMA, PRT_DMIN, PRT_DMAX, PRT_TOE, PRT_SHOULDER);
    dp.y = hd(xp.y, PRT_SPEED, PRT_GAMMA, PRT_DMIN, PRT_DMAX, PRT_TOE, PRT_SHOULDER);
    dp.z = hd(xp.z, PRT_SPEED, PRT_GAMMA, PRT_DMIN, PRT_DMAX, PRT_TOE, PRT_SHOULDER);

    float3 outc;
    outc.x = _powf(10.0f, -dp.x) * GAIN;
    outc.y = _powf(10.0f, -dp.y) * GAIN;
    outc.z = _powf(10.0f, -dp.z) * GAIN;
$finish    outc.x = _fminf(_fmaxf(outc.x, 0.0f), 1.0f);
    outc.y = _fminf(_fmaxf(outc.y, 0.0f), 1.0f);
    outc.z = _fminf(_fmaxf(outc.z, 0.0f), 1.0f);

    if (AMOUNT < 1.0f) {
        outc.x = src.x * (1.0f - AMOUNT) + outc.x * AMOUNT;
        outc.y = src.y * (1.0f - AMOUNT) + outc.y * AMOUNT;
        outc.z = src.z * (1.0f - AMOUNT) + outc.z * AMOUNT;
    }
    return outc;
}
"""
)


def build(stock_name, *, natural_v1=False, preserve_negatives=False):
    stock = S.get(stock_name) if isinstance(stock_name, str) else stock_name
    neg, prt, speed, gain, balance = _calibrate(stock)
    m = _crosstalk(stock)
    sb = stock["speed_balance"]
    creative = stock.get("print_balance", (0.0, 0.0, 0.0))
    pb = [balance[i] + creative[i] for i in range(3)]
    # The new fixed finishes expose scene balance in stops. Keep earlier UI layouts intact.
    trims = isinstance(stock_name, str) and S._key(stock_name) in (
        {S._key(k) for k in S.APPENDED_STILLS} | {S._key(k) for k in S.QA4_APPENDED_STILLS}
    )
    text = TEMPLATE.substitute(
        balance_controls="""DEFINE_UI_PARAMS(WARMTH, Warmth stops, DCTLUI_SLIDER_FLOAT, 0.0f, -1.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(TINT, Magenta tint stops, DCTLUI_SLIDER_FLOAT, 0.0f, -1.0f, 1.0f, 0.01f)
""" if trims else "",
        balance_trim="""    lin.x *= _exp2f(WARMTH + 0.5f * TINT);
    lin.y *= _exp2f(-TINT);
    lin.z *= _exp2f(-WARMTH + 0.5f * TINT);
""" if trims else "",
        finish=NATURAL_FINISH if natural_v1 else LEGACY_FINISH,
        label=stock["label"],
        version=__version__,
        mono="1" if stock.get("monochrome") else "0",
        preserve_negatives="1" if preserve_negatives else "0",
        natural_v1="1" if natural_v1 else "0",
        neg_speed=f"{neg['speed']:.7f}",
        ngr=f"{neg['gamma'][0]:.7f}", ngg=f"{neg['gamma'][1]:.7f}", ngb=f"{neg['gamma'][2]:.7f}",
        ndr=f"{neg['dmin'][0]:.7f}", ndg=f"{neg['dmin'][1]:.7f}", ndb=f"{neg['dmin'][2]:.7f}",
        nxr=f"{neg['dmax'][0]:.7f}", nxg=f"{neg['dmax'][1]:.7f}", nxb=f"{neg['dmax'][2]:.7f}",
        ntr=f"{neg['toe'][0]:.7f}", ntg=f"{neg['toe'][1]:.7f}", ntb=f"{neg['toe'][2]:.7f}",
        nsr=f"{neg['shoulder'][0]:.7f}", nsg=f"{neg['shoulder'][1]:.7f}", nsb=f"{neg['shoulder'][2]:.7f}",
        sb0=f"{sb[0]:.7f}",
        sb1=f"{sb[1]:.7f}",
        sb2=f"{sb[2]:.7f}",
        prt_gamma=f"{C._scalar_gamma(prt):.7f}",
        prt_dmin=f"{prt['dmin']:.7f}",
        prt_dmax=f"{prt['dmax']:.7f}",
        prt_toe=f"{prt['toe']:.7f}",
        prt_shoulder=f"{prt['shoulder']:.7f}",
        prt_speed=f"{speed:.6f}",
        gain=f"{gain:.6f}",
        m00=f"{m[0][0]:.7f}", m01=f"{m[0][1]:.7f}", m02=f"{m[0][2]:.7f}",
        m10=f"{m[1][0]:.7f}", m11=f"{m[1][1]:.7f}", m12=f"{m[1][2]:.7f}",
        m20=f"{m[2][0]:.7f}", m21=f"{m[2][1]:.7f}", m22=f"{m[2][2]:.7f}",
        frame_seed=dctl_math.FRAME_SEED.replace("\n", "\n    "),
        grain=f"{stock['grain']:.3f}",
        pb0=f"{pb[0]:.7f}",
        pb1=f"{pb[1]:.7f}",
        pb2=f"{pb[2]:.7f}",
    )
    if natural_v1:
        text = ''.join(line for line in text.splitlines(keepends=True)
                       if not line.startswith("DEFINE_UI_PARAMS(HIGHSOFT,"))
        start = text.index("// Input:")
        end = text.index("// Halation", start)
        text = (text[:start] + "// Natural v1 SDR. Scene-linear Rec.709 input, display-linear Rec.709 output.\n"
                "// Apply only a display encoding downstream.\n" + text[end:])
    return text


def _calibrate(stock):
    from .pipeline import _calibrate as cal
    return cal(stock, 1.0)


def _crosstalk(stock):
    from .pipeline import crosstalk_matrix
    return crosstalk_matrix(stock)


def write(stock_name, path):
    text = build(stock_name)
    with open(path, "w") as f:
        f.write(text)
    return path


def build_preset(look):
    """Build a scene-linear DCTL with the preset controls supported by this shader."""
    import re

    from .look import stock_name

    negative, print_stage = (look["stages"][key] for key in ("negative", "print"))
    grain = look["textures"]["negative"]["grain"]
    defaults = {
        "EXPOSURE": negative["exposure"],
        **dict(zip(("PRINTER_R", "PRINTER_G", "PRINTER_B"), print_stage["printer"])),
        "SATURATION": look["saturation"], "BLEACH": look["bleach"], "AMOUNT": look["amount"],
        "GRAIN": grain["amount"] if grain["enabled"] else 0.0,
    }
    text = build(stock_name(look), preserve_negatives=look.get("preserve_negatives", False),
                 natural_v1=look.get("rendering") == "natural-v1")
    for control, value in defaults.items():
        text = re.sub(rf"(DEFINE_UI_PARAMS\({control}, [^,]+, DCTLUI_SLIDER_FLOAT, )[^,]+",
                      lambda match: match[1] + f"{value:.6f}f", text, count=1)
    return f"// Preset: {str(look['name']).replace(chr(10), ' ').replace(chr(13), ' ')} (scene-linear; spatial effects use OFX)\n" + text
