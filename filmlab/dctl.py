"""Emit a DaVinci Resolve DCTL from the same stock data the Python engine uses.

One file per stock, constants baked, live sliders for the things you actually
grade with. The formulas are the engine's formulas, so a DCTL render and an
engine render agree pixel for pixel apart from grain seeding.
"""

from string import Template

from . import curve as C
from . import stocks as S

TEMPLATE = Template(
    """// FilmLab — $label
// Generated from stocks.py. Do not hand-edit; regenerate instead.
//
// Input: scene-linear RGB (0..1, 0.18 = mid grey). Output: scene-linear.
// This node replaces your display transform, so turn off the usual output
// transform downstream of it and put your display transform after the chain.
//
// Halation is not in this file: a DCTL cannot read neighbouring pixels.
// Node recipe is in README.md ("Halation in Resolve").

#define NEG_GAMMA   ${neg_gamma}f
#define NEG_DMIN    ${neg_dmin}f
#define NEG_DMAX    ${neg_dmax}f
#define NEG_TOE     ${neg_toe}f
#define NEG_SHOULDER ${neg_shoulder}f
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
DEFINE_UI_PARAMS(CONTRAST, Contrast, DCTLUI_SLIDER_FLOAT, 1.0f, 0.5f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_R, Printer R, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_G, Printer G, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_B, Printer B, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(SATURATION, Dye saturation, DCTLUI_SLIDER_FLOAT, 1.0f, 0.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(GRAIN, Grain, DCTLUI_SLIDER_FLOAT, ${grain}f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(SEED, Seed, DCTLUI_SLIDER_INT, 0, 0, 999, 1)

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

__DEVICE__ float hash2(int x, int y, int s)
{
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^ (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float k = _exp2f(EXPOSURE);
    float3 lin = make_float3(p_R * k, p_G * k, p_B * k);
    lin.x = _fmaxf(lin.x, 1e-8f);
    lin.y = _fmaxf(lin.y, 1e-8f);
    lin.z = _fmaxf(lin.z, 1e-8f);

    float3 x;
    x.x = _log2f(lin.x / 0.18f) + NEG_SB_R;
    x.y = _log2f(lin.y / 0.18f) + NEG_SB_G;
    x.z = _log2f(lin.z / 0.18f) + NEG_SB_B;

    float gamma = NEG_GAMMA * CONTRAST;
    float3 d;
    d.x = hd(x.x, NEG_SPEED, gamma, NEG_DMIN, NEG_DMAX, NEG_TOE, NEG_SHOULDER);
    d.y = hd(x.y, NEG_SPEED, gamma, NEG_DMIN, NEG_DMAX, NEG_TOE, NEG_SHOULDER);
    d.z = hd(x.z, NEG_SPEED, gamma, NEG_DMIN, NEG_DMAX, NEG_TOE, NEG_SHOULDER);

    float i00 = 1.0f + (M00 - 1.0f) * SATURATION, i01 = M01 * SATURATION, i02 = M02 * SATURATION;
    float i10 = M10 * SATURATION, i11 = 1.0f + (M11 - 1.0f) * SATURATION, i12 = M12 * SATURATION;
    float i20 = M20 * SATURATION, i21 = M21 * SATURATION, i22 = 1.0f + (M22 - 1.0f) * SATURATION;

    float d0 = d.x * i00 + d.y * i01 + d.z * i02;
    float d1 = d.x * i10 + d.y * i11 + d.z * i12;
    float d2 = d.x * i20 + d.y * i21 + d.z * i22;

    if (GRAIN > 0.0f) {
        float n0 = hash2(p_X, p_Y, SEED) - 0.5f;
        float n1 = hash2(p_X + 7919, p_Y + 104729, SEED) - 0.5f;
        float n2 = hash2(p_X + 15485863, p_Y + 32452843, SEED) - 0.5f;
        float common = 0.65f * (n0 + n1 + n2) / 3.0f;
        float t0 = _fminf(_fmaxf((d0 - NEG_DMIN) / (NEG_DMAX - NEG_DMIN), 0.0f), 1.0f);
        float t1 = _fminf(_fmaxf((d1 - NEG_DMIN) / (NEG_DMAX - NEG_DMIN), 0.0f), 1.0f);
        float t2 = _fminf(_fmaxf((d2 - NEG_DMIN) / (NEG_DMAX - NEG_DMIN), 0.0f), 1.0f);
        d0 = d0 + GRAIN * (0.06f * 4.0f * t0 * (1.0f - t0)) * (0.65f * common + 0.35f * n0);
        d1 = d1 + GRAIN * (0.06f * 4.0f * t1 * (1.0f - t1)) * (0.65f * common + 0.35f * n1);
        d2 = d2 + GRAIN * (0.06f * 4.0f * t2 * (1.0f - t2)) * (0.65f * common + 0.35f * n2);
    }

    float3 xp;
    xp.x = -3.321928094887362f * d0 + PRINTER_R;
    xp.y = -3.321928094887362f * d1 + PRINTER_G;
    xp.z = -3.321928094887362f * d2 + PRINTER_B;

    float3 dp;
    dp.x = hd(xp.x, PRT_SPEED, PRT_GAMMA, PRT_DMIN, PRT_DMAX, PRT_TOE, PRT_SHOULDER);
    dp.y = hd(xp.y, PRT_SPEED, PRT_GAMMA, PRT_DMIN, PRT_DMAX, PRT_TOE, PRT_SHOULDER);
    dp.z = hd(xp.z, PRT_SPEED, PRT_GAMMA, PRT_DMIN, PRT_DMAX, PRT_TOE, PRT_SHOULDER);

    return make_float3(
        _powf(10.0f, -dp.x) * GAIN,
        _powf(10.0f, -dp.y) * GAIN,
        _powf(10.0f, -dp.z) * GAIN
    );
}
"""
)


def build(stock_name):
    stock = S.get(stock_name)
    neg, prt, speed, gain = _calibrate(stock)
    m = stock["crosstalk"]
    sb = stock["speed_balance"]
    return TEMPLATE.substitute(
        label=stock["label"],
        neg_gamma=f"{neg['gamma']:.5f}",
        neg_dmin=f"{neg['dmin']:.5f}",
        neg_dmax=f"{neg['dmax']:.5f}",
        neg_toe=f"{neg['toe']:.5f}",
        neg_shoulder=f"{neg['shoulder']:.5f}",
        neg_speed=f"{neg['speed']:.5f}",
        sb0=f"{sb[0]:.5f}",
        sb1=f"{sb[1]:.5f}",
        sb2=f"{sb[2]:.5f}",
        prt_gamma=f"{prt['gamma']:.5f}",
        prt_dmin=f"{prt['dmin']:.5f}",
        prt_dmax=f"{prt['dmax']:.5f}",
        prt_toe=f"{prt['toe']:.5f}",
        prt_shoulder=f"{prt['shoulder']:.5f}",
        prt_speed=f"{speed:.6f}",
        gain=f"{gain:.6f}",
        m00=f"{m[0][0]:.5f}", m01=f"{m[0][1]:.5f}", m02=f"{m[0][2]:.5f}",
        m10=f"{m[1][0]:.5f}", m11=f"{m[1][1]:.5f}", m12=f"{m[1][2]:.5f}",
        m20=f"{m[2][0]:.5f}", m21=f"{m[2][1]:.5f}", m22=f"{m[2][2]:.5f}",
        grain=f"{stock['grain']:.3f}",
    )


def _calibrate(stock):
    from .pipeline import _calibrate as cal
    return cal(stock, 1.0)


def write(stock_name, path):
    text = build(stock_name)
    with open(path, "w") as f:
        f.write(text)
    return path
