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
from . import curve as C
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


# ---------------------------------------------------------------- datasheet curves

CHANNELS = ("red", "green", "blue")

# parameter order: gamma, dmin, dmax, toe, shoulder, speed
NEG_LO = np.array([0.04, -0.10, 1.00, 0.00, 0.00, -14.0])
NEG_HI = np.array([0.90, 1.20, 5.00, 1.00, 1.00, 2.0])


def read_curve_csv(path):
    """(log exposure, density) arrays from a sensitometric CSV."""
    xs, ys = [], []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            a, b = line.split(",")[:2]
            xs.append(float(a))
            ys.append(float(b))
    return np.array(xs), np.array(ys)


def spec_reference(curve_dir, logh_ref, name=None):
    """Red/green/blue characteristic curves, converted to engine units.

    The sheet plots Status M density against log10 exposure. The engine wants
    density against stops from 18% grey, so the exposure axis is shifted by the
    sheet's own Log H Ref and divided by log10(2).
    """
    import os

    tone = {}
    for ch in CHANNELS:
        path = os.path.join(curve_dir, f"sensitometric-{ch}.csv")
        logh, dens = read_curve_csv(path)
        stops = (logh - logh_ref) / np.log10(2.0)
        order = np.argsort(stops)
        tone[ch] = (stops[order], dens[order])
    return {
        "name": name or os.path.basename(os.path.normpath(curve_dir)),
        "source": curve_dir,
        "logh_ref": logh_ref,
        "tone": tone,
    }


def _neg_from(x):
    return dict(gamma=x[0], dmin=x[1], dmax=x[2], toe=x[3], shoulder=x[4], speed=x[5])


def _pack_neg(per_channel):
    """Three single-channel fits -> one per-layer neg dict."""
    keys = ("gamma", "dmin", "dmax", "toe", "shoulder")
    out = {k: tuple(per_channel[ch][k] for ch in CHANNELS) for k in keys}
    g = per_channel["green"]["speed"]
    out["speed"] = float(g)
    # an engine curve with one speed and a per-layer offset is the same thing
    # as three curves with three speeds: sb_c = speed_green - speed_c
    out["_speed_balance"] = tuple(g - per_channel[ch]["speed"] for ch in CHANNELS)
    return out


def fit_negative(ref, stock=None):
    """Fit all three measured layer curves independently.

    Six bounded parameters per layer, solved by Levenberg-Marquardt with random
    restarts. The residual is density error in the units the sheet measured,
    so a 0.003 answer means the modelled curve is within three thousandths of a
    density unit of the manufacturer's plot.
    """
    from . import solver

    per_channel, errors = {}, {}
    for ch in CHANNELS:
        x_meas, d_meas = ref["tone"][ch]
        x0 = np.array([0.18, float(d_meas.min()), float(d_meas.max()), 0.15, 0.20, -5.0])

        # bound the curve by what the sheet measured: an unconstrained dmax is
        # never reached and the optimiser just walks to the wall
        lo = NEG_LO.copy()
        hi = NEG_HI.copy()
        lo[1], hi[1] = d_meas.min() - 0.25, d_meas.min() + 0.25
        lo[2], hi[2] = d_meas.max(), d_meas.max() * 1.6

        def residual(p, x_meas=x_meas, d_meas=d_meas):
            return C.curve(x_meas, **_neg_from(p)) - d_meas

        best, cost = solver.multistart(residual, lo, hi, x0, starts=14, seed=7)
        per_channel[ch] = _neg_from(best)
        errors[ch] = float(np.sqrt(cost / x_meas.size))

    packed = _pack_neg(per_channel)
    return packed, per_channel, errors


def report_curve(ref, neg):
    """Per-layer shape error, in density units, on the measured curve."""
    from . import pipeline as P

    vec = P.neg_vectors({"neg": {k: v for k, v in neg.items() if not k.startswith("_")}})
    out = {}
    for ch in CHANNELS:
        xs, ds = ref["tone"][ch]
        idx = CHANNELS.index(ch)
        one = {k: (float(v[idx]) if np.ndim(v) else float(v)) for k, v in vec.items()}
        pred = C.curve(xs + neg.get("_speed_balance", (0, 0, 0))[idx], **one)
        pred = pred - pred.min()
        out[ch] = round(float(np.sqrt(np.mean((pred - (ds - ds.min())) ** 2))), 4)
    return out


def fit_spec(curve_dir, logh_ref, stock=None):
    """Datasheet fit: per-layer negative curves plus the measured layer speeds."""
    ref = spec_reference(curve_dir, logh_ref)
    neg, per_channel, errors = fit_negative(ref, stock)
    info = {
        "layer_rmse": {k: round(v, 4) for k, v in errors.items()},
        "worst_layer_rmse": round(max(errors.values()), 4),
        "report": report_curve(ref, neg),
    }
    return ref, neg, info


def apply_spec(stock, neg):
    """A stock dict with the measured per-layer curve folded in."""
    clean = {k: v for k, v in neg.items() if not k.startswith("_")}
    return {**stock, "neg": clean, "speed_balance": tuple(neg.get("_speed_balance", (0, 0, 0)))}


def save_neg(path, neg, extra=None):
    """Write a per-layer curve as JSON, in the same shape stocks.py uses."""
    import json

    payload = {k: (list(v) if isinstance(v, tuple) else v) for k, v in neg.items() if not k.startswith("_")}
    payload["speed_balance"] = list(neg.get("_speed_balance", (0, 0, 0)))
    if extra:
        payload["_fit"] = extra
    with open(path, "w") as f:
        json.dump(payload, f, indent=2)
    return path


def _crossing(xs, ds, level):
    for i in range(1, len(ds)):
        if (ds[i - 1] - level) * (ds[i] - level) <= 0 and ds[i] != ds[i - 1]:
            t = (level - ds[i - 1]) / (ds[i] - ds[i - 1])
            return xs[i - 1] + t * (xs[i] - xs[i - 1])
    return None


def fit_spec_shared(curve_dir, logh_ref, stock=None, channel="green", level_fraction=0.55):
    """Fit one shared curve plus measured per-layer speeds.

    The sheets give three curves, but the print stage in the engine is a single
    curve plus a dye matrix. Baking three different negative curves into that
    model produces a 0.03 crossover cast, because nothing downstream can
    compensate for the difference. So the reference layer's shape is used for
    all three, and the layers' speed differences — which the model *can*
    represent, as `speed_balance` — are measured from the sheet rather than
    guessed.

    Per-layer curves are supported end to end (`fit_negative`); they need
    per-layer print curves to be worth turning on.
    """
    ref = spec_reference(curve_dir, logh_ref)
    _packed, per_channel, errors = fit_negative(ref, stock)

    crossings = {}
    for ch in CHANNELS:
        xs, ds = ref["tone"][ch]
        lo, hi = float(ds.min()), float(ds.max())
        crossings[ch] = _crossing(xs, ds, lo + level_fraction * (hi - lo))

    if any(v is None for v in crossings.values()):
        speeds = (0.0, 0.0, 0.0)
    else:
        g = crossings["green"]
        speeds = (g - crossings["red"], 0.0, g - crossings["blue"])

    shared = dict(per_channel[channel])
    shared["speed"] = float(per_channel[channel]["speed"])
    info = {
        "layer_rmse": {k: round(v, 4) for k, v in errors.items()},
        "speeds": tuple(round(v, 4) for v in speeds),
        "crossings": {k: (round(v, 4) if v is not None else None) for k, v in crossings.items()},
    }
    return ref, shared, speeds, info
