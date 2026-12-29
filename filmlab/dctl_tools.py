"""Generate the by-function DCTLs.

The per-stock DCTL bakes a whole look into one node. These do the opposite:
each one is a stage you can place, reorder, and grade between.

    FilmLab_NEG      scene-linear  ->  negative density (0..1 = density / 4)
    FilmLab_PRINT    negative density  ->  scene-linear
    FilmLab_GRAIN    scene-linear  ->  scene-linear, with grain

Halation is deliberately absent. A DCTL reads one pixel and cannot see its
neighbours, so a halation shader would have to fake the spread. It stays a node
recipe (blur a clipped highlight pass and add it back).

The NEG/PRINT pair is a working workflow, not a calibrated one: the negative
carries no print timing, so you trim mid-grey with the printer lights, exactly
as a colourist would on a real printer. For an exact render that matches the
engine, use the per-stock DCTL or the OFX plugin.
"""

from . import dctl_math
from . import __version__, pipeline, stocks

HEADER = """\
// CHROMA — {title}
// CHROMA {version} · {blurb}
//
// Generated from filmlab/stocks.py. Do not hand-edit; regenerate instead.
//
// {space}
"""

NEG_BODY = """
#define LOG2_10 3.321928094887362f

__DEVICE__ float logadd(float a, float b)
{{
    float m = _fmaxf(a, b);
    return m + _logf(_expf(a - m) + _expf(b - m));
}}

__DEVICE__ float softmin(float a, float b, float t)
{{
    if (t <= 0.0f) return _fminf(a, b);
    return -t * logadd(-a / t, -b / t);
}}

__DEVICE__ float softmax(float a, float b, float t)
{{
    if (t <= 0.0f) return _fmaxf(a, b);
    return t * logadd(a / t, b / t);
}}

__DEVICE__ float hd(float x, float speed, float gamma, float dmin, float dmax, float toe, float shoulder)
{{
    float straight = gamma * (x - speed);
    return softmax(softmin(straight, dmax, shoulder), dmin, toe);
}}

DEFINE_UI_PARAMS(STOCK, Stock, DCTLUI_SLIDER_INT, 0, 0, {last}, 1)
DEFINE_UI_PARAMS(EXPOSURE, Exposure, DCTLUI_SLIDER_FLOAT, 0.0f, -4.0f, 4.0f, 0.01f)
DEFINE_UI_PARAMS(PUSH, Push, DCTLUI_SLIDER_FLOAT, 0.0f, -3.0f, 3.0f, 0.1f)
DEFINE_UI_PARAMS(CONTRAST, Layer contrast trim, DCTLUI_SLIDER_FLOAT, 1.0f, 0.5f, 2.0f, 0.01f)

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{{
    float k = _exp2f(EXPOSURE);
    float3 lin = make_float3(_fmaxf(p_R * k, 1e-8f), _fmaxf(p_G * k, 1e-8f), _fmaxf(p_B * k, 1e-8f));
    float3 x = make_float3(_log2f(lin.x / 0.18f), _log2f(lin.y / 0.18f), _log2f(lin.z / 0.18f));

    float gs = 1.0f + 0.15f * PUSH;
    float xs = 1.0f + 0.05f * PUSH;
    float dl = 0.02f * PUSH;

    float d0 = 0.0f, d1 = 0.0f, d2 = 0.0f, sb0 = 0.0f, sb1 = 0.0f, sb2 = 0.0f;
    float ng0 = 1.0f, ng1 = 1.0f, ng2 = 1.0f;
    float n0 = 0.0f, n1 = 0.0f, n2 = 0.0f;
    float x0 = 1.0f, x1 = 1.0f, x2 = 1.0f;
    float t0 = 0.0f, t1 = 0.0f, t2 = 0.0f;
    float s0 = 0.0f, s1 = 0.0f, s2 = 0.0f;
    float sp = 0.0f;

{stock_switch}

    d0 = hd(x.x + sb0, sp, ng0 * CONTRAST * gs, n0 + dl, x0 * xs, t0, s0);
    d1 = hd(x.y + sb1, sp, ng1 * CONTRAST * gs, n1 + dl, x1 * xs, t1, s1);
    d2 = hd(x.z + sb2, sp, ng2 * CONTRAST * gs, n2 + dl, x2 * xs, t2, s2);

    // density / 4 keeps the whole range inside 0..1 so the node stays a normal image
    return make_float3(
        _fminf(_fmaxf(d0 * 0.25f, 0.0f), 1.0f),
        _fminf(_fmaxf(d1 * 0.25f, 0.0f), 1.0f),
        _fminf(_fmaxf(d2 * 0.25f, 0.0f), 1.0f)
    );
}}
"""

PRINT_BODY = """
#define LOG2_10 3.321928094887362f

__DEVICE__ float logadd(float a, float b)
{{
    float m = _fmaxf(a, b);
    return m + _logf(_expf(a - m) + _expf(b - m));
}}

__DEVICE__ float softmin(float a, float b, float t)
{{
    if (t <= 0.0f) return _fminf(a, b);
    return -t * logadd(-a / t, -b / t);
}}

__DEVICE__ float softmax(float a, float b, float t)
{{
    if (t <= 0.0f) return _fmaxf(a, b);
    return t * logadd(a / t, b / t);
}}

__DEVICE__ float hd(float x, float speed, float gamma, float dmin, float dmax, float toe, float shoulder)
{{
    float straight = gamma * (x - speed);
    return softmax(softmin(straight, dmax, shoulder), dmin, toe);
}}

DEFINE_UI_PARAMS(STOCK, Print stock, DCTLUI_SLIDER_INT, 0, 0, {last}, 1)
DEFINE_UI_PARAMS(CONTRAST, Print contrast, DCTLUI_SLIDER_FLOAT, 1.0f, 0.4f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_R, Printer R, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_G, Printer G, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(PRINTER_B, Printer B, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(BLEACH, Bleach bypass, DCTLUI_SLIDER_FLOAT, 0.0f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(AIM_TRIM, Print aim trim, DCTLUI_SLIDER_FLOAT, 0.0f, -0.4f, 0.4f, 0.005f)

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{{
    float d0 = p_R * 4.0f, d1 = p_G * 4.0f, d2 = p_B * 4.0f;

    if (BLEACH > 0.0f) {{
        float luma = (d0 + d1 + d2) / 3.0f;
        d0 = luma + (d0 - luma) * (1.0f - BLEACH);
        d1 = luma + (d1 - luma) * (1.0f - BLEACH);
        d2 = luma + (d2 - luma) * (1.0f - BLEACH);
    }}

    float g = 0.72f, dmin = 0.06f, dmax = 3.0f, toe = 0.30f, sh = 0.25f, aim = 0.82f;
{stock_switch}

    g *= CONTRAST;
    float x0 = -LOG2_10 * d0 + PRINTER_R;
    float x1 = -LOG2_10 * d1 + PRINTER_G;
    float x2 = -LOG2_10 * d2 + PRINTER_B;

    float gain = 0.18f / _powf(10.0f, -(aim + AIM_TRIM));
    float o0 = _powf(10.0f, -hd(x0, 0.0f, g, dmin, dmax, toe, sh)) * gain;
    float o1 = _powf(10.0f, -hd(x1, 0.0f, g, dmin, dmax, toe, sh)) * gain;
    float o2 = _powf(10.0f, -hd(x2, 0.0f, g, dmin, dmax, toe, sh)) * gain;

    return make_float3(
        _fminf(_fmaxf(o0, 0.0f), 1.0f),
        _fminf(_fmaxf(o1, 0.0f), 1.0f),
        _fminf(_fmaxf(o2, 0.0f), 1.0f)
    );
}}
"""

GRAIN_BODY = """
__DEVICE__ float hash2(int x, int y, int s)
{{
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^ (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}}

#define NOISE_SCALE 3.4641016f

DEFINE_UI_PARAMS(AMOUNT, Grain amount, DCTLUI_SLIDER_FLOAT, 0.2f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(DENSITY, Density response, DCTLUI_SLIDER_FLOAT, 1.0f, 0.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(SEED, Seed, DCTLUI_SLIDER_INT, 0, 0, 999, 1)

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{{
    """+ dctl_math.FRAME_SEED + """
    float n0 = (hash2(p_X, p_Y, flSeed) - 0.5f) * NOISE_SCALE;
    float n1 = (hash2(p_X + 7919, p_Y + 104729, flSeed) - 0.5f) * NOISE_SCALE;
    float n2 = (hash2(p_X + 15485863, p_Y + 32452843, flSeed) - 0.5f) * NOISE_SCALE;
    float nc = (hash2(p_X + 49979687, p_Y + 67867967, flSeed) - 0.5f) * NOISE_SCALE;

    // grain follows density: strongest in the mid-tones, clean at both ends
    float y0 = p_R < 0.0f ? 0.0f : (p_R > 1.0f ? 1.0f : p_R);
    float y1 = p_G < 0.0f ? 0.0f : (p_G > 1.0f ? 1.0f : p_G);
    float y2 = p_B < 0.0f ? 0.0f : (p_B > 1.0f ? 1.0f : p_B);

    float e0 = (1.0f - DENSITY) + DENSITY * 4.0f * y0 * (1.0f - y0);
    float e1 = (1.0f - DENSITY) + DENSITY * 4.0f * y1 * (1.0f - y1);
    float e2 = (1.0f - DENSITY) + DENSITY * 4.0f * y2 * (1.0f - y2);

    float s = AMOUNT * 0.06f;
    return make_float3(
        _fminf(_fmaxf(p_R + s * e0 * (0.65f * nc + 0.35f * n0), 0.0f), 1.0f),
        _fminf(_fmaxf(p_G + s * e1 * (0.65f * nc + 0.35f * n1), 0.0f), 1.0f),
        _fminf(_fmaxf(p_B + s * e2 * (0.65f * nc + 0.35f * n2), 0.0f), 1.0f)
    );
}}
"""


def _num(v):
    a = v if not hasattr(v, "__len__") else v[0]
    return float(a)


def _vec(v):
    a = list(v) if hasattr(v, "__len__") else [v, v, v]
    return a


def _neg_entries():
    """Every base that carries a negative curve."""
    out = []
    for name in stocks.LEGACY_NEGATIVES:
        out.append((name, stocks.compose(name, stocks.DEFAULT_PRINT[name])))
    for name in ("portra400", "portra160", "ektar100", "gold200", "pro400h", "superia400", "hp5"):
        out.append((name, stocks.STILLS[name]))
    for name in stocks.NEGATIVE:
        if name not in stocks.LEGACY_NEGATIVES:
            out.append((name, stocks.STOCKS[name]))
    return out





def build_neg():
    entries = _neg_entries()
    cases = []
    for i, (name, stock) in enumerate(entries):
        neg = pipeline.neg_vectors(stock)
        sb = stock["speed_balance"]
        cases.append(
            "        case %d:  // %s\n"
            "            sb0 = %.5ff; sb1 = %.5ff; sb2 = %.5ff;\n"
            "            sp = %.5ff;\n"
            "            ng0 = %.5ff; ng1 = %.5ff; ng2 = %.5ff;\n"
            "            n0 = %.5ff; n1 = %.5ff; n2 = %.5ff;\n"
            "            x0 = %.5ff; x1 = %.5ff; x2 = %.5ff;\n"
            "            t0 = %.5ff; t1 = %.5ff; t2 = %.5ff;\n"
            "            s0 = %.5ff; s1 = %.5ff; s2 = %.5ff;\n"
            "            break;\n"
            % (i, name,
               sb[0], sb[1], sb[2], neg["speed"],
               neg["gamma"][0], neg["gamma"][1], neg["gamma"][2],
               neg["dmin"][0], neg["dmin"][1], neg["dmin"][2],
               neg["dmax"][0], neg["dmax"][1], neg["dmax"][2],
               neg["toe"][0], neg["toe"][1], neg["toe"][2],
               neg["shoulder"][0], neg["shoulder"][1], neg["shoulder"][2])
        )
    switch = "    switch (STOCK) {\n" + "".join(cases) + "        default: break;\n    }"
    body = NEG_BODY.format(last=len(entries) - 1, stock_switch=switch)
    head = HEADER.format(
        version=__version__,
        title="NEG",
        blurb="Scene-linear in, negative density out (0..1 = density / 4).",
        space="Pair with FilmLab_PRINT. Record what stock the negative is:\n// " + ", ".join(n for n, _ in entries),
    )
    return head + body


def build_print():
    entries = [(name, stocks.PRINT[name]) for name in stocks.PRINT]
    cases = []
    for i, (name, prt) in enumerate(entries):
        p = prt["prt"]
        g = _num(p["gamma"])
        cases.append(
            "        case %d:  // %s\n"
            "            g = %.5ff; dmin = %.5ff; dmax = %.5ff; toe = %.5ff; sh = %.5ff;\n"
            "            aim = %.5ff;\n"
            "            break;\n"
            % (i, name, g, p["dmin"], p["dmax"], p["toe"], p["shoulder"],
               _num(prt["print_density"]))
        )
    switch = "    switch (STOCK) {\n" + "".join(cases) + "        default: break;\n    }"
    body = PRINT_BODY.format(last=len(entries) - 1, stock_switch=switch)
    head = HEADER.format(
        version=__version__,
        title="PRINT",
        blurb="Negative density in (0..1 = density / 4), scene-linear out.",
        space="Pair with FilmLab_NEG. Printer lights are the trim: the negative\n// carries no print timing, so mid-grey is set here.",
    )
    return head + body


def build_grain():
    head = HEADER.format(
        version=__version__,
        title="GRAIN",
        blurb="Density-aware, channel-correlated grain. Add after the chain.",
        space="No neighbour sampling, so grain size is fixed at one pixel. Use the\n// OFX plugin or the CLI if you need clumps.",
    )
    return head + GRAIN_BODY


def build_all():
    """name -> source for every by-function DCTL."""
    return {
        "FilmLab_NEG": build_neg(),
        "FilmLab_PRINT": build_print(),
        "FilmLab_GRAIN": build_grain(),
    }


def write_all(directory):
    import os

    os.makedirs(directory, exist_ok=True)
    out = []
    for name, source in build_all().items():
        path = os.path.join(directory, f"{name}.dctl")
        with open(path, "w") as f:
            f.write(source)
        out.append(path)
    return out
