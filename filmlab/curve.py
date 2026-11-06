"""H&D characteristic curve in closed form.

Density as a function of log2 exposure (stops from mid-grey). Built from a
straight line soft-clipped at both ends, so the toe and shoulder come out the
way film does: exponential toe, straight-line section, rolled shoulder.

Monotonicity is guaranteed: softmin/softmax of an increasing function against a
constant has derivative w * f' >= 0.
"""

import numpy as np

LN2 = 0.6931471805599453


def _softmin(a, b, t):
    if t <= 0:
        return np.minimum(a, b)
    return -t * np.logaddexp(-a / t, -b / t)


def _softmax(a, b, t):
    if t <= 0:
        return np.maximum(a, b)
    return t * np.logaddexp(a / t, b / t)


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


def calibrate_speed(neg, prt, target_density, x_probe=0.0):
    """Solve the print speed so mid-grey lands on target_density.

    Bisection on the print speed. Two parts: where mid-grey sits in the
    negative, then what print speed puts that density at target.
    """
    d_neg = curve(x_probe, **neg)
    x_print = -3.321928094887362 * d_neg  # log2 transmittance
    # density falls as print speed rises, so the bisection walks upward on "too dense"
    lo, hi = -12.0, 12.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if curve(x_print, **{**prt, "speed": mid}) > target_density:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def density_to_linear(d):
    return np.power(10.0, -d)
