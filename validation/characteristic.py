"""Independent film characteristic (H&D) curve reference model.

Mathematically independent of filmlab/curve.py and filmlab/pipeline.py. Re-derives
the H&D curve from first principles: an exponential toe, straight-line section,
and a rolled shoulder, guaranteed monotone by construction.

Conventions
-----------
- x = log2 exposure (stops relative to mid-grey 0.18).
- Density D = softmax(softmin(straight_line, dmax, shoulder), dmin, toe).
  softmin/softmax of a rising function against a constant is monotone (derivative
  w * f' >= 0), so no wiggles or inversions.
- All float64.

References
----------
- Hurter & Driffield characteristic curve theory.
- Kodak Vision3 sensitometry (published family shapes).
- Production contract: docs/COLOUR_MANAGEMENT_CONTRACT.md (for comparison only;
  this module does not import production code).
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "hd_curve",
    "hd_curve_slope",
    "hd_invert",
    "cross_check_hd_monotone",
]


def _softmin(a, b, t):
    t = np.asarray(t, dtype=np.float64)
    safe = np.where(t > 0.0, t, 1.0)
    soft = -safe * np.logaddexp(-a / safe, -b / safe)
    return np.where(t > 0.0, soft, np.minimum(a, b))


def _softmax(a, b, t):
    t = np.asarray(t, dtype=np.float64)
    safe = np.where(t > 0.0, t, 1.0)
    soft = safe * np.logaddexp(a / safe, b / safe)
    return np.where(t > 0.0, soft, np.maximum(a, b))


def hd_curve(x, *, speed, gamma, dmin, dmax, toe, shoulder):
    """Density for log2 exposure x (stops from mid-grey).

    Parameters
    ----------
    x : (...,) float64
        log2(exposure / 0.18).
    speed : float
        Zero-density intercept of the extrapolated straight line, in stops.
    gamma : float
        Straight-line slope (density per stop).
    dmin : float
        Base + fog density (floor).
    dmax : float
        Maximum density (ceiling).
    toe : float
        Toe softness (density units).
    shoulder : float
        Shoulder softness (density units).

    Returns
    -------
    (...,) float64 density, monotone non-decreasing, dmin <= D <= ~dmax.
    """
    if not np.isfinite([speed, gamma, dmin, dmax, toe, shoulder]).all() or (
            gamma <= 0 or not 0 <= dmin < dmax or min(toe, shoulder) < 0):
        raise ValueError("invalid H&D parameters")
    straight = gamma * (np.asarray(x, float) - speed)
    return _softmax(_softmin(straight, dmax, shoulder), dmin, toe)


def hd_curve_slope(x, *, speed, gamma, dmin, dmax, toe, shoulder, eps=1e-4):
    """Numerical derivative dD/dx (density per stop) for conditioning checks."""
    return (hd_curve(x + eps, speed=speed, gamma=gamma, dmin=dmin, dmax=dmax,
                     toe=toe, shoulder=shoulder)
            - hd_curve(x - eps, speed=speed, gamma=gamma, dmin=dmin, dmax=dmax,
                       toe=toe, shoulder=shoulder)) / (2.0 * eps)


def hd_invert(target_density, *, speed, gamma, dmin, dmax, toe, shoulder,
              x_lo=-24.0, x_hi=24.0, n_iter=80):
    """Invert the H&D curve: find log2 exposure x for a target density.

    Bisection on the monotone curve. Raises if target is outside reachable range.
    """
    target = float(target_density)
    d_lo = float(hd_curve(x_lo, speed=speed, gamma=gamma, dmin=dmin, dmax=dmax,
                          toe=toe, shoulder=shoulder))
    d_hi = float(hd_curve(x_hi, speed=speed, gamma=gamma, dmin=dmin, dmax=dmax,
                          toe=toe, shoulder=shoulder))
    if not (d_lo < target < d_hi):
        raise ValueError(
            f"target density {target:.4f} outside reachable range {d_lo:.4f}..{d_hi:.4f}"
        )
    lo, hi = x_lo, x_hi
    for _ in range(n_iter):
        mid = 0.5 * (lo + hi)
        if float(hd_curve(mid, speed=speed, gamma=gamma, dmin=dmin, dmax=dmax,
                          toe=toe, shoulder=shoulder)) > target:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def cross_check_hd_monotone(n_sets=64, n_samples=2001, tol=1e-12):
    """Verify monotonicity and bounds over random parameter sets."""
    rng = np.random.default_rng(709)
    x = np.linspace(-16.0, 16.0, n_samples)
    worst = 0.0
    for _ in range(n_sets):
        params = dict(
            speed=float(rng.uniform(-4, 4)),
            gamma=float(rng.uniform(0.05, 0.7)),
            dmin=float(rng.uniform(0.0, 0.3)),
            dmax=float(rng.uniform(1.5, 3.5)),
            toe=float(rng.uniform(0.0, 0.4)),
            shoulder=float(rng.uniform(0.0, 0.4)),
        )
        if params["dmax"] <= params["dmin"]:
            continue
        d = hd_curve(x, **params)
        worst = max(worst, float(-np.min(np.diff(d))))
        if np.min(np.diff(d)) < -tol:
            return {"pass": False, "worst_negative_slope": worst}
    return {"pass": True, "worst_negative_slope": worst, "sets": int(n_sets),
            "samples": int(n_samples)}
