"""H&D characteristic curve in closed form.

Density as a function of log2 exposure (stops from mid-grey). Built from a
straight line soft-clipped at both ends, so the toe and shoulder come out the
way film does: exponential toe, straight-line section, rolled shoulder.

Before optional artistic offsets, monotonicity is guaranteed: softmin/softmax of an increasing function against a
constant has derivative w * f' >= 0.
"""

import numpy as np

LN2 = 0.6931471805599453
LOG2_10 = 3.321928094887362


def _softmin(a, b, t):
    """Smooth minimum. `t` may be a scalar or a per-layer array."""
    t = np.asarray(t, dtype=np.float64)
    safe = np.where(t > 0, t, 1.0)
    soft = -safe * np.logaddexp(-a / safe, -b / safe)
    return np.where(t > 0, soft, np.minimum(a, b))


def _softmax(a, b, t):
    """Smooth maximum. `t` may be a scalar or a per-layer array."""
    t = np.asarray(t, dtype=np.float64)
    safe = np.where(t > 0, t, 1.0)
    soft = safe * np.logaddexp(a / safe, b / safe)
    return np.where(t > 0, soft, np.maximum(a, b))


def curve(x, *, speed, gamma, dmin, dmax, toe, shoulder):
    """Density for log2 exposure x.

    speed     exposure (stops) where the straight line lifts off the floor
    gamma     straight-line slope, density per stop
    dmin      base+fog density (floor)
    dmax      maximum density (ceiling)
    toe       toe softness, stops of density
    shoulder  shoulder softness, stops of density
    """
    straight = gamma * (x - speed)
    return _softmax(_softmin(straight, dmax, shoulder), dmin, toe)


def curve_slope_max(*, gamma, dmin, dmax, toe, shoulder):
    """Largest slope reached, for sanity checks."""
    return gamma


def _scalar_gamma(prt):
    g = prt["gamma"]
    return float(g[1]) if hasattr(g, "__len__") else float(g)


def calibrate_speed(d_neg, prt, target_density):
    """Solve the print speed that puts negative density d_neg at target_density.

    Density falls as print speed rises, so the bisection walks upward on "too
    dense". The bracket is checked: an unreachable target is a bad stock
    definition, and returning a plausible-looking speed for it would silently
    wreck every render.
    """
    x_print = -LOG2_10 * float(d_neg)
    prt = {**prt, "gamma": _scalar_gamma(prt)}

    lo, hi = -12.0, 12.0
    d_lo = float(curve(x_print, **{**prt, "speed": lo}))
    d_hi = float(curve(x_print, **{**prt, "speed": hi}))
    if not (d_hi < target_density < d_lo):
        raise ValueError(
            f"target density {target_density:.4f} is outside the print curve's "
            f"reachable range {d_hi:.4f}..{d_lo:.4f} at this negative density; "
            f"adjust print_density or prt.dmin / prt.dmax"
        )

    for _ in range(60):
        mid = (lo + hi) / 2
        if float(curve(x_print, **{**prt, "speed": mid})) > target_density:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def density_to_linear(d):
    return np.power(10.0, -d)


def adjust_density(x, density, curves, stage):
    """Add per-layer density offsets after stock calibration, before dye mixing.

    Piecewise cubic Hermite interpolation uses harmonic-mean slopes where
    adjacent offsets rise or fall together, zero at extrema and the endpoints.
    Outside the editable range the nearest offset stays constant. A chart
    shares one x axis, while an image has a separate exposure per channel.
    """
    if not curves or stage not in curves:
        return density
    extent = {"negative": 6., "print": 3.}[stage]
    result = density.copy()
    for channel, offsets in enumerate(curves[stage]):
        if not any(offsets):
            continue
        y = np.asarray(offsets, dtype=np.float64)
        d = np.diff(y)
        slopes = np.zeros(9)
        product = d[:-1] * d[1:]
        np.divide(2 * product, d[:-1] + d[1:], out=slopes[1:-1], where=product > 0)
        axis = x if x.ndim < density.ndim else x[..., channel]
        u = np.clip((axis + extent) * (4 / extent), 0., 8.)
        i = np.minimum(u.astype(np.intp), 7)
        t = u - i
        # Evaluate each segment in Horner form.
        a = slopes[i] + slopes[i+1] - 2*d[i]
        b = d[i] - slopes[i] - a
        delta = y[i] + t * (slopes[i] + t * (b + t * a))
        result[..., channel] = np.maximum(0., density[..., channel] + delta)
    return result


def response_basis(stage, kind):
    """Illustrative RGB response lobes at 400–720 nm, sampled every 40 nm."""
    centres = {"negative": {"sensitivity": (640, 540, 460), "dye": (670, 550, 470)},
               "print": {"sensitivity": (680, 560, 480), "dye": (650, 540, 480)}}
    wavelengths = np.arange(400, 721, 40)
    widths = np.array([56., 42., 40.]) if kind == "dye" else np.array([38., 32., 30.])
    distance = wavelengths[None, :] - np.array(centres[stage][kind])[:, None]
    return np.exp(-.5 * (distance / widths[:, None]) ** 2)


def apply_response(rgb, curves, stage, kind):
    """Project edits relative to a neutral RGB basis, leaving stock calibration intact."""
    changes = (curves or {}).get(stage + "_" + kind)
    if changes is None or not np.any(changes):
        return rgb
    base = response_basis(stage, kind)
    delta = np.clip(base + changes, 0., 2.) - base
    basis = response_basis("negative", "sensitivity")
    weights = (delta @ basis.T) / (base * basis).sum(axis=1)[:, None]
    return np.maximum(rgb @ (np.eye(3) + weights).T, 1e-8)
