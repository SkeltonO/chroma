"""Fit the engine's stock parameters to a reference look.

The reference can be a .cube LUT or a Lightroom preset's tone curve. The output
is a stock dict — the same shape as stocks.STOCKS — so a fitted look is a data
file, not a code path. No LUT is ever shipped or embedded: it is evidence used
to solve for formulas.

Two stages, because they are nearly independent:
  1. tone   fit the neutral ramp: negative curve + print curve + print density
  2. colour fit crosstalk and per-layer speed on saturated patches, tone frozen
"""

import json

import numpy as np

from . import lut as lut_mod
from . import pipeline

# ---------------------------------------------------------------- optimiser


def nelder_mead(f, x0, step, iters=1200, tol=1e-10):
    """Plain Nelder-Mead. Returns (best_x, best_f). Deterministic."""
    x0 = np.asarray(x0, dtype=np.float64)
    n = x0.size
    step = np.asarray(step, dtype=np.float64)
    simplex = [x0.copy()]
    for i in range(n):
        p = x0.copy()
        p[i] += step[i]
        simplex.append(p)
    vals = [f(p) for p in simplex]

    for _ in range(iters):
        order = np.argsort(vals)
        simplex = [simplex[i] for i in order]
        vals = [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) < tol * (abs(vals[0]) + tol):
            break
        centroid = np.mean(simplex[:-1], axis=0)
        xr = centroid + (centroid - simplex[-1])
        fr = f(xr)
        if fr < vals[0]:
            xe = centroid + 2.0 * (centroid - simplex[-1])
            fe = f(xe)
            if fe < fr:
                simplex[-1], vals[-1] = xe, fe
            else:
                simplex[-1], vals[-1] = xr, fr
        elif fr < vals[-2]:
            simplex[-1], vals[-1] = xr, fr
        else:
            xc = centroid + 0.5 * (simplex[-1] - centroid)
            fc = f(xc)
            if fc < vals[-1]:
                simplex[-1], vals[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    simplex[i] = simplex[0] + 0.5 * (simplex[i] - simplex[0])
                    vals[i] = f(simplex[i])
    i = int(np.argmin(vals))
    return simplex[i], vals[i]


# ---------------------------------------------------------------- reference sets


def neutral_ramp(n=48):
    v = np.linspace(0.0, 1.0, n)[:, None]
    return np.repeat(v, 3, axis=1)


def colour_chart():
    """Macbeth-ish patches in sRGB, plus skin and foliage, as Nx3."""
    srgb = [
        (115, 82, 68), (194, 150, 130), (98, 122, 157), (87, 108, 67),
        (133, 128, 177), (103, 189, 170), (214, 126, 44), (80, 91, 166),
        (193, 90, 99), (94, 60, 108), (157, 188, 64), (224, 163, 46),
        (56, 61, 150), (70, 148, 73), (175, 54, 60), (231, 199, 31),
        (187, 86, 149), (8, 133, 161), (243, 243, 242), (200, 200, 200),
        (160, 160, 160), (122, 122, 121), (85, 85, 85), (52, 52, 52),
        (224, 180, 160), (150, 110, 90), (70, 110, 60), (60, 90, 160),
    ]
    return np.array(srgb, dtype=np.float64) / 255.0


def cube_reference(path, ramp_n=48):
    """Sample a .cube into (tone_pairs, colour_pairs) in sRGB 0..1."""
    table = lut_mod.read_cube(path)
    ramp = neutral_ramp(ramp_n)
    chart = colour_chart()
    return {
        "name": path.rsplit("/", 1)[-1].rsplit(".", 1)[0],
        "tone_in": ramp,
        "tone_out": lut_mod.apply(table, ramp),
        "colour_in": chart,
        "colour_out": lut_mod.apply(table, chart),
        "source": path,
    }


def curve_reference(params, ramp_n=48):
    """Sample a Lightroom preset's tone curve the same way (curve only, no sliders)."""
    from . import xmppreset

    curve = xmppreset.tone_curve(params, n=256)
    if curve is None:
        raise ValueError("preset has no ToneCurvePV2012")
    ramp = neutral_ramp(ramp_n)
    vals = np.interp(ramp[:, 0] * 255.0, np.arange(256), curve) / 255.0
    return {
        "name": params.get("PresetName", "preset"),
        "tone_in": ramp,
        "tone_out": np.repeat(vals[:, None], 3, axis=1),
        "colour_in": None,
        "colour_out": None,
        "source": params.get("PresetPath"),
    }


# ---------------------------------------------------------------- fitting

TONE_KEYS = [
    ("neg_gamma", 0.05, 0.80),
    ("neg_dmin", 0.00, 0.45),
    ("neg_dmax", 1.50, 3.50),
    ("neg_toe", 0.00, 0.60),
    ("neg_shoulder", 0.00, 0.60),
    ("neg_speed", -9.0, -1.0),
    ("print_density", 0.55, 1.10),
    ("prt_dmin", 0.00, 0.40),
    ("prt_dmax", 1.50, 4.00),
    ("prt_toe", 0.00, 0.90),
    ("prt_shoulder", 0.00, 0.90),
]

COLOUR_KEYS = [
    ("m01", 0.0, 0.30), ("m02", 0.0, 0.30),
    ("m10", 0.0, 0.30), ("m12", 0.0, 0.30),
    ("m20", 0.0, 0.30), ("m21", 0.0, 0.30),
    ("sb0", -0.30, 0.30), ("sb1", -0.30, 0.30), ("sb2", -0.30, 0.30),
    ("pb0", -0.40, 0.40), ("pb1", -0.40, 0.40), ("pb2", -0.40, 0.40),
]


def _apply(stock, rgb):
    return pipeline.chain(rgb[None, :, :], stock, halation_amount=0, grain_amount=0)[0]


def fit_tone(ref, stock, iters=900, seed=3, samples_n=2000, polish_n=6):
    """Fit the six parameters that actually shape a print curve.

    Print gamma is pinned to 1.0 and its contrast folded into the negative's:
    only the product moves the tone, so fitting both makes the problem
    degenerate and the optimiser ends up on a bound.
    """
    target = ref["tone_out"]
    x0 = np.array([
        stock["neg"]["gamma"] * stock["prt"]["gamma"],
        stock["neg"]["dmin"], stock["neg"]["dmax"],
        stock["neg"]["toe"], stock["neg"]["shoulder"], stock["neg"]["speed"],
        stock["print_density"], stock["prt"]["dmin"], stock["prt"]["dmax"],
        stock["prt"]["toe"], stock["prt"]["shoulder"],
    ])
    lo = np.array([k[1] for k in TONE_KEYS])
    hi = np.array([k[2] for k in TONE_KEYS])
    step = (hi - lo) * 0.08

    def build(x):
        return {
            **stock,
            "neg": {
                "gamma": x[0], "dmin": x[1], "dmax": x[2],
                "toe": x[3], "shoulder": x[4], "speed": x[5],
            },
            "prt": {
                **stock["prt"], "gamma": 1.0, "dmin": x[7], "dmax": x[8],
                "toe": x[9], "shoulder": x[10],
            },
            "print_density": x[6],
        }

    def loss(x):
        xc = np.clip(x, lo, hi)
        try:
            out = _apply(build(xc), ref["tone_in"])[:, 1]
        except (ValueError, FloatingPointError):
            return 1e6
        if not np.all(np.isfinite(out)):
            return 1e6
        w = 1.0 + 2.0 * np.abs(np.linspace(-1, 1, out.size)) ** 2
        return float(np.mean(w * (out - target[:, 1]) ** 2))

    # random search first: 7 dimensions is enough for Nelder-Mead to trap itself
    # in a bad basin, and a uniform sweep is cheap and deterministic
    rng = np.random.default_rng(seed)
    samples = lo + (hi - lo) * rng.random((samples_n, x0.size))
    scores = np.array([loss(x) for x in samples])
    best_x, best_err = np.clip(x0, lo, hi), loss(np.clip(x0, lo, hi))
    for idx in np.argsort(scores)[:polish_n]:
        if scores[idx] < best_err:
            best_x, best_err = samples[idx], scores[idx]
        xb, eb = nelder_mead(loss, samples[idx], step, iters=iters)
        if eb < best_err:
            best_x, best_err = xb, eb
    return build(np.clip(best_x, lo, hi)), best_err


def fit_colour(ref, stock, iters=900, seed=5, samples_n=2000, polish_n=6):
    if ref["colour_in"] is None:
        return stock, None
    target = ref["colour_out"]

    def build(x):
        m = np.eye(3)
        m[0, 1], m[0, 2] = x[0], x[1]
        m[1, 0], m[1, 2] = x[2], x[3]
        m[2, 0], m[2, 1] = x[4], x[5]
        return {
            **stock,
            "crosstalk": m.tolist(),
            "speed_balance": (x[6], x[7], x[8]),
            "print_balance": (x[9], x[10], x[11]),
        }

    x0 = np.array([
        stock["crosstalk"][0][1], stock["crosstalk"][0][2],
        stock["crosstalk"][1][0], stock["crosstalk"][1][2],
        stock["crosstalk"][2][0], stock["crosstalk"][2][1],
        *stock["speed_balance"],
        *stock.get("print_balance", (0.0, 0.0, 0.0)),
    ])
    lo = np.array([k[1] for k in COLOUR_KEYS])
    hi = np.array([k[2] for k in COLOUR_KEYS])
    step = (hi - lo) * 0.08

    neutral_t = ref["tone_out"]

    def loss(x):
        xc = np.clip(x, lo, hi)
        try:
            out = _apply(build(xc), ref["colour_in"])
            neu = _apply(build(xc), ref["tone_in"])
        except (ValueError, FloatingPointError):
            return 1e6
        if not np.all(np.isfinite(out)) or not np.all(np.isfinite(neu)):
            return 1e6
        # the neutral axis is what the eye judges; do not trade it away for patches
        return float(np.mean((out - target) ** 2) + 4.0 * np.mean((neu - neutral_t) ** 2))

    rng = np.random.default_rng(seed)
    samples = lo + (hi - lo) * rng.random((samples_n, x0.size))
    scores = np.array([loss(x) for x in samples])
    best_x, best_err = np.clip(x0, lo, hi), loss(np.clip(x0, lo, hi))
    for idx in np.argsort(scores)[:polish_n]:
        if scores[idx] < best_err:
            best_x, best_err = samples[idx], scores[idx]
        xb, eb = nelder_mead(loss, samples[idx], step, iters=iters)
        if eb < best_err:
            best_x, best_err = xb, eb
    return build(np.clip(best_x, lo, hi)), best_err


def fit(ref, base_stock, tone_iters=900, colour_iters=900):
    stock, tone_err = fit_tone(ref, base_stock, iters=tone_iters)
    stock, colour_err = fit_colour(ref, stock, iters=colour_iters)
    return stock, {"tone_mse": tone_err, "colour_mse": colour_err}


def _lab(rgb):
    """sRGB 0..1 -> CIE Lab (D65). For error reporting only."""
    a = np.clip(np.asarray(rgb, dtype=np.float64), 0, 1)
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375],
                  [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def report(ref, stock):
    pred = _apply(stock, ref["tone_in"])[:, 1]
    tgt = ref["tone_out"][:, 1]
    tone = float(np.sqrt(np.mean((pred - tgt) ** 2)))
    line = {"tone_rmse": round(tone, 5)}
    if ref["colour_in"] is not None:
        p = _apply(stock, ref["colour_in"])
        t = ref["colour_out"]
        line["colour_rmse"] = round(float(np.sqrt(np.mean((p - t) ** 2))), 5)
        line["colour_maxerr"] = round(float(np.max(np.abs(p - t))), 4)
        de = np.linalg.norm(_lab(p) - _lab(t), axis=-1)
        line["dE_mean"] = round(float(de.mean()), 2)
        line["dE_max"] = round(float(de.max()), 2)
    return line


def save(stock, path, extra=None):
    payload = {k: v for k, v in stock.items() if not k.startswith("_")}
    payload["crosstalk"] = [list(r) for r in stock["crosstalk"]]
    payload["speed_balance"] = list(stock["speed_balance"])
    if "print_balance" in stock:
        payload["print_balance"] = list(stock["print_balance"])
    if extra:
        payload["_fit"] = extra
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)
    return path


def load(path):
    with open(path) as f:
        d = json.load(f)
    d.pop("_fit", None)
    return d
