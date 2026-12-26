"""Companion DCTLs: standalone Resolve shaders with Python reference math.

This module generates one standalone DCTL per tool and exposes a matching
scalar reference function so every shader can be tested numerically against
the same formulas.  Nothing here touches the stock catalogue, the OFX bundle
or the packaged DCTL set.

Tools generated
---------------
Negative Space family (DWG primaries + FNWS contract):
  FL — Negative Space Encode   scene-linear Rec.709 -> FNWS
  FL — Negative Space Decode   FNWS -> scene-linear Rec.709
  FL — Negative Space Grade    FNWS -> FNWS
  FL — DNS Density             signed grey-relative density -> same

Natural:
  FL — Natural                 display-bound linear Rec.709 -> display-linear
                               Rec.709, exact ofx naturalDisplay parity

Essentials (stock-independent, lightweight approximations):
  FL — Negative, FL — Print, FL — Film Look, FL — Printer Lights,
  FL — Development, FL — Silver, FL — Film Density, FL — Film Contrast,
  FL — Grain

Deliberately absent: FL — Halation.  A Resolve DCTL transform reads one pixel
and has no neighbour sampling in the standard per-pixel interface.  Halation
is a spatial spread; claiming it in a per-pixel shader would be fiction.  It
stays a node recipe in the documentation and a spatial pass in the OFX engine.

DNS honesty: FL — DNS Density is a density-coordinate utility, not a spectral
simulation.  It does not reproduce dye band absorption or claim equivalence
with Digital Negative Space; no spectral tables are used.

Grain honesty: FL — Grain is a deterministic per-pixel hash pattern seeded by
p_X/p_Y.  It is static in space for a given seed and has no time input; it is
not a temporal film-grain simulator.

All generated files are standalone Resolve source (no includes), use
DEFINE_UI_PARAMS and __DEVICE__ helpers, and carry a header stating input and
output colour domains, signal contract and intentional clamps.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import __version__
from . import dctl_math
from . import fnws as _FNWS
from . import spaces as _SPACES

# ------------------------------------------------------------------ constants
_R709_TO_DWG = _SPACES._FROM_REC709["davinci_wide"]
_DWG_TO_R709 = _SPACES._TO_REC709["davinci_wide"]

_LOG2_10 = 3.321928094887362
_LOG10_2 = math.log10(2.0)
_LUMA_R, _LUMA_G, _LUMA_B = 0.2126, 0.7152, 0.0722
_HUE_E1 = (1.0 / math.sqrt(2.0), -1.0 / math.sqrt(2.0), 0.0)
_HUE_E2 = (1.0 / math.sqrt(6.0), 1.0 / math.sqrt(6.0), -2.0 / math.sqrt(6.0))


def _logadd(a, b):
    m = max(a, b)
    return m + math.log(math.exp(a - m) + math.exp(b - m))


def _softmin(a, b, t):
    if t <= 0.0:
        return min(a, b)
    return -t * _logadd(-a / t, -b / t)


def _softmax(a, b, t):
    if t <= 0.0:
        return max(a, b)
    return t * _logadd(a / t, b / t)


def _hd(x, speed, gamma, dmin, dmax, toe, shoulder):
    straight = gamma * (x - speed)
    return _softmax(_softmin(straight, dmax, shoulder), dmin, toe)


# Mid-grey density of FL — Negative at default controls (density, not density/4).
# FL — Print uses this as its zero-stop reference so the pair lands on 0.18.
_NEG_MID_D = _hd(0.0, 0.0, 0.55, 0.06, 3.0, 0.30, 0.25)


# ----------------------------------------------------------- reference maths
def neg_space_encode(rgb):
    """scene-linear Rec.709 RGB -> FNWS code values (float64 reference)."""
    r, g, b = (_R709_TO_DWG @ np.asarray(rgb, dtype=np.float64))
    out = []
    for x in (r, g, b):
        if x <= _FNWS.TOE:
            out.append(_FNWS._TOE_OFFSET + x * _FNWS._TOE_SLOPE)
        else:
            out.append(math.log2(x / _FNWS.MIDDLE_GREY))
    return np.asarray(out, dtype=np.float64)


def neg_space_decode(y):
    """FNWS code values -> scene-linear Rec.709 RGB (float64 reference)."""
    dwg = []
    for v in y:
        if v <= _FNWS._TOE_FNWS:
            dwg.append((v - _FNWS._TOE_OFFSET) / _FNWS._TOE_SLOPE)
        else:
            dwg.append(_FNWS.MIDDLE_GREY * math.pow(2.0, v))
    return _DWG_TO_R709 @ np.asarray(dwg, dtype=np.float64)


def _density_shape(y, amount):
    if amount > 1e-4:
        k = amount
        return math.asinh(y * k) / math.asinh(k)
    if amount < -1e-4:
        k = -amount
        return math.sinh(y * math.asinh(k)) / k
    return y


def negative_space_grade(rgb, exposure=0.0, balance_r=0.0, balance_g=0.0,
                         balance_b=0.0, contrast=1.0, density=0.0,
                         saturation=1.0, hue=0.0):
    """FNWS -> FNWS grade; defaults are the identity."""
    v = [
        (rgb[0] + exposure + balance_r),
        (rgb[1] + exposure + balance_g),
        (rgb[2] + exposure + balance_b),
    ]
    v = [_density_shape(c, density) for c in v]
    v = [c * contrast for c in v]
    lum = _LUMA_R * v[0] + _LUMA_G * v[1] + _LUMA_B * v[2]
    v = [lum + saturation * (c - lum) for c in v]
    mean = (v[0] + v[1] + v[2]) / 3.0
    p = [c - mean for c in v]
    a = p[0] * _HUE_E1[0] + p[1] * _HUE_E1[1] + p[2] * _HUE_E1[2]
    b = p[0] * _HUE_E2[0] + p[1] * _HUE_E2[1] + p[2] * _HUE_E2[2]
    th = math.radians(hue)
    ct, st = math.cos(th), math.sin(th)
    a2 = ct * a - st * b
    b2 = st * a + ct * b
    out = [
        mean + a2 * _HUE_E1[i] + b2 * _HUE_E2[i] for i in range(3)
    ]
    return np.asarray(out, dtype=np.float64)


def dns_density(rgb, density=0.0, layer_r=0.0, layer_g=0.0, layer_b=0.0,
                contrast=1.0, printer_exposure=0.0):
    """Signed grey-relative density utility; not a spectral DNS model."""
    d = [c * contrast for c in rgb]
    d[0] += density + layer_r
    d[1] += density + layer_g
    d[2] += density + layer_b
    shift = printer_exposure * _LOG10_2
    return np.asarray([c - shift for c in d], dtype=np.float64)


def natural_display(rgb, shoulder=0.0, skin_balance=0.0, shadow_detail=0.0):
    """Exact scalar mirror of ofx/src/filmlab_core.h naturalDisplay."""
    q0, q1, q2 = (float(rgb[0]), float(rgb[1]), float(rgb[2]))
    y = _LUMA_R * q0 + _LUMA_G * q1 + _LUMA_B * q2
    if not (y > 0.0):
        return np.zeros(3, dtype=np.float64)
    t = y - 0.18
    span = 0.82 - 0.32 * shoulder
    mapped = 0.18 + span * t / (span + t) if t > 0.0 else y
    target = mapped
    if shadow_detail > 0.0 and y < 0.18:
        fade = 1.0 - y / 0.18
        target += shadow_detail * 0.018 * y / (0.006 + y) * fade * fade
    rb = q0 - q2
    if skin_balance > 0.0 and rb > 0.0:
        axis = (q1 - q2) / rb
        hue = (axis - 0.14) / 0.46
        sat = rb / y
        if hue > -1.0 and hue < 1.0 and sat < 2.8:
            h = 1.0 - hue * hue
            c = sat / 2.8
            w = skin_balance * h * h * (1.0 - c * c) * (1.0 - c * c)
            delta = w * (0.27 - axis) * rb * 0.72
            q0 -= 0.7152 * delta
            q1 += 0.2848 * delta
            q2 -= 0.7152 * delta
    gain = target / y
    q0 *= gain
    q1 *= gain
    q2 *= gain
    fit = 1.0
    for q in (q0, q1, q2):
        if q < 0.0:
            fit = min(fit, target / (target - q))
        elif q > 1.0:
            fit = min(fit, (1.0 - target) / (q - target))
    if fit < 1.0:
        vals = []
        for q in (q0, q1, q2):
            v = target + fit * (q - target)
            vals.append(min(max(v, 0.0), 1.0))
        q0, q1, q2 = vals
    return np.asarray([q0, q1, q2], dtype=np.float64)


def negative(rgb, exposure=0.0, contrast=1.0, toe=0.30, shoulder=0.25,
             density=1.0):
    """Stock-independent negative H&D response; output density / 4 in [0,1]."""
    k = math.pow(2.0, exposure)
    out = []
    for c in rgb:
        lin = max(c * k, 1e-8)
        x = math.log2(lin / 0.18)
        d = _hd(x, 0.0, 0.55 * contrast, 0.06, 3.0 * density, toe, shoulder)
        out.append(min(max(d * 0.25, 0.0), 1.0))
    return np.asarray(out, dtype=np.float64)


def print_response(p, exposure=0.0, contrast=1.0, aim=0.0):
    """Density/4 input (compatible with FL — Negative) -> scene-linear [0,1]."""
    out = []
    for c in p:
        d = 4.0 * c
        x = _LOG2_10 * (d - _NEG_MID_D)
        z = contrast * (x + exposure) + aim
        o = 0.18 * math.pow(2.0, z)
        out.append(min(max(o, 0.0), 1.0))
    return np.asarray(out, dtype=np.float64)


def film_look(rgb, exposure=0.0, push=0.0, contrast=1.0, saturation=1.0,
              warmth=0.0, fade=0.0):
    """Lightweight combined tone/look; defaults identity on non-negative input."""
    x = []
    gamma = contrast * (1.0 + 0.06 * push)
    warm = (0.22 * warmth, 0.0, -0.22 * warmth)
    for i, c in enumerate(rgb):
        if c <= 0.0:
            v = 0.0
        else:
            s = math.log2(c / 0.18) + exposure + push
            s *= gamma
            s += warm[i]
            v = 0.18 * math.pow(2.0, s)
        x.append(v)
    lum = _LUMA_R * x[0] + _LUMA_G * x[1] + _LUMA_B * x[2]
    out = []
    for c in x:
        v = lum + saturation * (c - lum)
        v = max(v, 0.0)
        v = v * (1.0 - 0.35 * fade) + 0.06 * fade
        out.append(max(v, 0.0))
    return np.asarray(out, dtype=np.float64)


def printer_lights(rgb, printer_r=25.0, printer_g=25.0, printer_b=25.0,
                   ganged=0, gang_points=25.0, exposure_comp=0.0):
    """Printer points (25 neutral, 12 points/stop) as print exposure."""
    if ganged:
        pts = [gang_points, gang_points, gang_points]
    else:
        pts = [printer_r, printer_g, printer_b]
    out = []
    for c, pt in zip(rgb, pts):
        stops = (pt - 25.0) / 12.0 + exposure_comp
        out.append(c * math.pow(2.0, -stops))
    return np.asarray(out, dtype=np.float64)


def development(rgb, push=0.0, contrast=1.0, gamma_r=1.0, gamma_g=1.0,
                gamma_b=1.0, fog=0.0, shape=0.0):
    """Scene-linear development trim; defaults identity on non-negative input."""
    gammas = (gamma_r, gamma_g, gamma_b)
    out = []
    for c, g in zip(rgb, gammas):
        if c <= 0.0:
            out.append(0.0)
            continue
        x = math.log2(c / 0.18)
        x = (x + push) * contrast
        x *= g
        x = x / (1.0 + 0.10 * shape * abs(x))
        x -= 2.0 * fog
        out.append(0.18 * math.pow(2.0, x))
    return np.asarray(out, dtype=np.float64)


def silver(rgb, retain_r=0.0, retain_g=0.0, retain_b=0.0, mono=0.0,
           contrast=1.0, density=1.0):
    """Retained-silver / bleach-bypass weight mix; scene-linear in/out."""
    y = _LUMA_R * rgb[0] + _LUMA_G * rgb[1] + _LUMA_B * rgb[2]
    retain = (retain_r, retain_g, retain_b)
    c1 = [rgb[i] + retain[i] * (y - rgb[i]) for i in range(3)]
    c2 = [c1[i] + mono * (y - c1[i]) for i in range(3)]
    out = []
    for c in c2:
        base = max(c, 0.0)
        if base <= 0.0:
            g = 0.0
        else:
            g = 0.18 * math.pow(base / 0.18, contrast)
        out.append(g * density)
    return np.asarray(out, dtype=np.float64)


def _tanh1(z):
    if z > 10.0:
        return 1.0
    if z < -10.0:
        return -1.0
    e = math.exp(2.0 * z)
    return (e - 1.0) / (e + 1.0)


def film_density(rgb, amount=0.0, pivot=0.0, trim_r=0.0, trim_g=0.0,
                 trim_b=0.0):
    """Per-channel subtractive density shaping around a pivot; default identity."""
    trims = (trim_r, trim_g, trim_b)
    out = []
    for c, tr in zip(rgb, trims):
        if c <= 0.0:
            out.append(0.0)
            continue
        x = math.log2(c / 0.18)
        z = x - pivot
        x2 = pivot + z + amount * (4.0 * _tanh1(z / 4.0) - z)
        x2 += tr
        out.append(0.18 * math.pow(2.0, x2))
    return np.asarray(out, dtype=np.float64)


def film_contrast(rgb, contrast=1.0, pivot=0.0, toe=0.0, shoulder=0.0):
    """Film-inspired smooth monotonic contrast; defaults identity."""
    out = []
    for c in rgb:
        if c <= 0.0:
            out.append(0.0)
            continue
        x = math.log2(c / 0.18)
        z = (x - pivot) * contrast
        if z < 0.0:
            z = z + toe * (8.0 * _tanh1(z / 8.0) - z)
        else:
            z = z + shoulder * (8.0 * _tanh1(z / 8.0) - z)
        out.append(0.18 * math.pow(2.0, pivot + z))
    return np.asarray(out, dtype=np.float64)


def _hash2(x, y, s):
    h = ((x & 0xFFFFFFFF) * 374761393) & 0xFFFFFFFF
    h ^= ((y & 0xFFFFFFFF) * 668265263) & 0xFFFFFFFF
    h ^= ((s & 0xFFFFFFFF) * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return h / 4294967295.0


def grain(rgb, x, y, amount=0.0, size=1, correlation=0.65,
          seed=0, density_response=1.0):
    """Deterministic per-pixel density-aware correlated grain (no time input)."""
    if amount == 0.0:
        return np.asarray(rgb, dtype=np.float64)
    cx = int(x) // int(size)
    cy = int(y) // int(size)
    scale = 3.4641016
    n0 = (_hash2(cx, cy, seed) - 0.5) * scale
    n1 = (_hash2(cx + 7919, cy + 104729, seed) - 0.5) * scale
    n2 = (_hash2(cx + 15485863, cy + 32452843, seed) - 0.5) * scale
    nc = (_hash2(cx + 49979687, cy + 67867967, seed) - 0.5) * scale
    w = math.sqrt(max(1.0 - correlation * correlation, 0.0))
    ns = (correlation * nc + w * n0,
          correlation * nc + w * n1,
          correlation * nc + w * n2)
    out = []
    for c, n in zip(rgb, ns):
        t = min(max(c, 0.0), 1.0)
        env = (1.0 - density_response) + density_response * 4.0 * t * (1.0 - t)
        out.append(c + amount * 0.06 * env * n)
    return np.asarray(out, dtype=np.float64)


# ------------------------------------------------------------------- controls
# (key, label, kind "F"/"I", default, min, max, step)
CONTROLS = {
    "Negative Space Encode": [],
    "Negative Space Decode": [],
    "Negative Space Grade": [
        ("EXPOSURE", "Exposure stops", "F", 0.0, -4.0, 4.0, 0.01),
        ("BALANCE_R", "Balance R stops", "F", 0.0, -2.0, 2.0, 0.01),
        ("BALANCE_G", "Balance G stops", "F", 0.0, -2.0, 2.0, 0.01),
        ("BALANCE_B", "Balance B stops", "F", 0.0, -2.0, 2.0, 0.01),
        ("CONTRAST", "Contrast slope", "F", 1.0, 0.0, 2.0, 0.01),
        ("DENSITY", "Density amount", "F", 0.0, -0.9, 2.0, 0.01),
        ("SATURATION", "Saturation", "F", 1.0, 0.0, 2.0, 0.01),
        ("HUE", "Hue rotation degrees", "F", 0.0, -180.0, 180.0, 0.1),
    ],
    "DNS Density": [
        ("DENSITY", "Density offset", "F", 0.0, -2.0, 2.0, 0.01),
        ("LAYER_R", "Layer balance R", "F", 0.0, -2.0, 2.0, 0.01),
        ("LAYER_G", "Layer balance G", "F", 0.0, -2.0, 2.0, 0.01),
        ("LAYER_B", "Layer balance B", "F", 0.0, -2.0, 2.0, 0.01),
        ("CONTRAST", "Contrast around zero", "F", 1.0, 0.0, 2.0, 0.01),
        ("PRINTER_EXPOSURE", "Printer exposure stops", "F", 0.0, -4.0, 4.0, 0.01),
    ],
    "Natural": [
        ("SHOULDER", "Shoulder", "F", 0.0, 0.0, 1.0, 0.01),
        ("SKIN_BALANCE", "Skin balance", "F", 0.0, 0.0, 1.0, 0.01),
        ("SHADOW_DETAIL", "Shadow detail", "F", 0.0, 0.0, 1.0, 0.01),
    ],
    "Negative": [
        ("EXPOSURE", "Exposure stops", "F", 0.0, -4.0, 4.0, 0.01),
        ("CONTRAST", "Negative contrast", "F", 1.0, 0.5, 2.0, 0.01),
        ("TOE", "Toe softness", "F", 0.30, 0.0, 0.8, 0.01),
        ("SHOULDER", "Shoulder softness", "F", 0.25, 0.0, 0.8, 0.01),
        ("DENSITY", "Density scale", "F", 1.0, 0.5, 1.5, 0.01),
    ],
    "Print": [
        ("EXPOSURE", "Print exposure stops", "F", 0.0, -4.0, 4.0, 0.01),
        ("CONTRAST", "Print contrast", "F", 1.0, 0.5, 2.0, 0.01),
        ("AIM", "Print aim stops", "F", 0.0, -2.0, 2.0, 0.01),
    ],
    "Film Look": [
        ("EXPOSURE", "Exposure stops", "F", 0.0, -4.0, 4.0, 0.01),
        ("PUSH", "Push stops", "F", 0.0, -3.0, 3.0, 0.01),
        ("CONTRAST", "Contrast", "F", 1.0, 0.5, 2.0, 0.01),
        ("SATURATION", "Saturation", "F", 1.0, 0.0, 2.0, 0.01),
        ("WARMTH", "Warmth", "F", 0.0, -1.0, 1.0, 0.01),
        ("FADE", "Fade", "F", 0.0, 0.0, 1.0, 0.01),
    ],
    "Printer Lights": [
        ("PRINTER_R", "Printer R points", "F", 25.0, 0.0, 50.0, 0.1),
        ("PRINTER_G", "Printer G points", "F", 25.0, 0.0, 50.0, 0.1),
        ("PRINTER_B", "Printer B points", "F", 25.0, 0.0, 50.0, 0.1),
        ("GANGED", "Ganged mode", "I", 0, 0, 1, 1),
        ("GANG_POINTS", "Gang points", "F", 25.0, 0.0, 50.0, 0.1),
        ("EXPOSURE_COMP", "Exposure compensation stops", "F", 0.0, -4.0, 4.0, 0.01),
    ],
    "Development": [
        ("PUSH", "Push/pull stops", "F", 0.0, -3.0, 3.0, 0.01),
        ("CONTRAST", "Development contrast", "F", 1.0, 0.5, 2.0, 0.01),
        ("GAMMA_R", "Layer R gamma trim", "F", 1.0, 0.5, 1.5, 0.01),
        ("GAMMA_G", "Layer G gamma trim", "F", 1.0, 0.5, 1.5, 0.01),
        ("GAMMA_B", "Layer B gamma trim", "F", 1.0, 0.5, 1.5, 0.01),
        ("FOG", "Fog density stops", "F", 0.0, 0.0, 1.0, 0.01),
        ("SHAPE", "Tonal shaping", "F", 0.0, 0.0, 2.0, 0.01),
    ],
    "Silver": [
        ("RETAIN_R", "Retained silver R", "F", 0.0, 0.0, 1.0, 0.01),
        ("RETAIN_G", "Retained silver G", "F", 0.0, 0.0, 1.0, 0.01),
        ("RETAIN_B", "Retained silver B", "F", 0.0, 0.0, 1.0, 0.01),
        ("MONO", "Monochrome silver", "F", 0.0, 0.0, 1.0, 0.01),
        ("CONTRAST", "Contrast", "F", 1.0, 0.5, 2.0, 0.01),
        ("DENSITY", "Density trim", "F", 1.0, 0.0, 2.0, 0.01),
    ],
    "Film Density": [
        ("AMOUNT", "Density shaping amount", "F", 0.0, -0.9, 1.0, 0.01),
        ("PIVOT", "Pivot stops from grey", "F", 0.0, -2.0, 2.0, 0.01),
        ("TRIM_R", "Density trim R stops", "F", 0.0, -2.0, 2.0, 0.01),
        ("TRIM_G", "Density trim G stops", "F", 0.0, -2.0, 2.0, 0.01),
        ("TRIM_B", "Density trim B stops", "F", 0.0, -2.0, 2.0, 0.01),
    ],
    "Film Contrast": [
        ("CONTRAST", "Contrast", "F", 1.0, 0.5, 2.0, 0.01),
        ("PIVOT", "Pivot stops from grey", "F", 0.0, -2.0, 2.0, 0.01),
        ("TOE", "Toe softness", "F", 0.0, 0.0, 1.0, 0.01),
        ("SHOULDER", "Shoulder softness", "F", 0.0, 0.0, 1.0, 0.01),
    ],
    "Grain": [
        ("AMOUNT", "Grain amount", "F", 0.0, 0.0, 1.0, 0.01),
        ("SIZE", "Grain cell size px", "I", 1, 1, 4, 1),
        ("CORRELATION", "Channel correlation", "F", 0.65, 0.0, 1.0, 0.01),
        ("SEED", "Seed", "I", 0, 0, 999, 1),
        ("DENSITY_RESPONSE", "Density response", "F", 1.0, 0.0, 1.0, 0.01),
    ],
}


# ------------------------------------------------------------- source helpers
def _flit(x):
    s = f"{float(x):.10g}"
    if "." not in s and "e" not in s and "E" not in s:
        s += ".0"
    return s + "f"


def _def(name, value):
    return f"#define {name} {_flit(value)}\n"


def _mat_defines(prefix, matrix):
    out = []
    for i in range(3):
        for j in range(3):
            out.append(_def(f"{prefix}_{i}{j}", float(matrix[i][j])))
    return "".join(out)


def _controls_source(name):
    lines = []
    for key, label, kind, default, lo, hi, step in CONTROLS[name]:
        if kind == "F":
            lines.append(
                "DEFINE_UI_PARAMS(%s, %s, DCTLUI_SLIDER_FLOAT, %.4ff, %.4ff, %.4ff, %.4ff)"
                % (key, label, default, lo, hi, step)
            )
        else:
            lines.append(
                "DEFINE_UI_PARAMS(%s, %s, DCTLUI_SLIDER_INT, %d, %d, %d, %d)"
                % (key, label, int(default), int(lo), int(hi), int(step))
            )
    return "\n".join(lines) + ("\n" if lines else "")


def _header(name, input_domain, output_domain, contract, clamps, note=""):
    lines = [
        f"// FL — {name}",
        f"// CHROMA {__version__} · standalone companion DCTL. Generated by",
        "// filmlab/dctl_companions.py; do not hand-edit, regenerate instead.",
        "//",
        f"// Input:  {input_domain}",
        f"// Output: {output_domain}",
        f"// Signal contract: {contract}",
        f"// Clamps: {clamps}",
    ]
    if note:
        lines.append(f"// Note: {note}")
    return "\n".join(lines) + "\n\n"


def _assemble(name, header, defines, helpers, body):
    return (
        header
        + defines
        + (dctl_math.ABS if "fl_abs(" in body else "")
        + helpers
        + _controls_source(name)
        + "\n"
        + body.strip()
        + "\n"
    )


_SOFT_HELPERS = """
__DEVICE__ float fl_logadd(float a, float b)
{
    float m = _fmaxf(a, b);
    return m + _logf(_expf(a - m) + _expf(b - m));
}

__DEVICE__ float fl_softmin(float a, float b, float t)
{
    if (t <= 0.0f) return _fminf(a, b);
    return -t * fl_logadd(-a / t, -b / t);
}

__DEVICE__ float fl_softmax(float a, float b, float t)
{
    if (t <= 0.0f) return _fmaxf(a, b);
    return t * fl_logadd(a / t, b / t);
}

__DEVICE__ float fl_hd(float x, float speed, float gamma, float dmin, float dmax, float toe, float shoulder)
{
    float straight = gamma * (x - speed);
    return fl_softmax(fl_softmin(straight, dmax, shoulder), dmin, toe);
}
"""

_TANH_HELPER = """
__DEVICE__ float fl_tanh(float z)
{
    if (z > 10.0f) return 1.0f;
    if (z < -10.0f) return -1.0f;
    float e = _expf(2.0f * z);
    return (e - 1.0f) / (e + 1.0f);
}
"""

_DENSITY_HELPERS = """
__DEVICE__ float fl_asinh(float x)
{
    if (x < 0.0f) {
        float y = -x;
        return -_logf(y + _sqrtf(y * y + 1.0f));
    }
    return _logf(x + _sqrtf(x * x + 1.0f));
}

__DEVICE__ float fl_sinh(float x)
{
    float e = _expf(x);
    return (e - 1.0f / e) * 0.5f;
}

__DEVICE__ float fl_density_shape(float y, float amount)
{
    if (amount > 1e-4f) {
        float k = amount;
        return fl_asinh(y * k) / fl_asinh(k);
    }
    if (amount < -1e-4f) {
        float k = -amount;
        return fl_sinh(y * fl_asinh(k)) / k;
    }
    return y;
}
"""

_HASH_HELPER = """
__DEVICE__ float fl_hash2(int x, int y, int s)
{
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^ (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}
"""

_FNWS_DEFINES = (
    _def("FL_FNWS_GREY", _FNWS.MIDDLE_GREY)
    + _def("FL_FNWS_TOE", _FNWS.TOE)
    + _def("FL_FNWS_TOE_Y", _FNWS._TOE_FNWS)
    + _def("FL_FNWS_TOE_SLOPE", _FNWS._TOE_SLOPE)
    + _def("FL_FNWS_TOE_OFFSET", _FNWS._TOE_OFFSET)
)

_R709_DWG = _mat_defines("FL_R2D", _R709_TO_DWG)
_DWG_R709 = _mat_defines("FL_D2R", _DWG_TO_R709)


# -------------------------------------------------------------------- builders
def _build_encode():
    name = "Negative Space Encode"
    header = _header(
        name,
        "scene-linear Rec.709 RGB (D65), unbounded and signed.",
        "FNWS code values on DaVinci Wide Gamut primaries, unbounded signed float, no clamp.",
        "Rec.709 -> DWG primaries by the derived matrix, then one unit per stop of "
        "scene-linear light: 0.18 grey = 0.0, +1.0 = one stop brighter. Below scene 0.02 "
        "a linear toe with value and slope continuity at the boundary replaces log2.",
        "none. Output is intentionally unbounded and signed.",
        "Pure domain conversion with no UI controls; trim upstream or use Negative Space Grade.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float d0 = FL_R2D_00 * p_R + FL_R2D_01 * p_G + FL_R2D_02 * p_B;
    float d1 = FL_R2D_10 * p_R + FL_R2D_11 * p_G + FL_R2D_12 * p_B;
    float d2 = FL_R2D_20 * p_R + FL_R2D_21 * p_G + FL_R2D_22 * p_B;

    float e0 = d0 <= FL_FNWS_TOE ? FL_FNWS_TOE_OFFSET + d0 * FL_FNWS_TOE_SLOPE : _log2f(d0 / FL_FNWS_GREY);
    float e1 = d1 <= FL_FNWS_TOE ? FL_FNWS_TOE_OFFSET + d1 * FL_FNWS_TOE_SLOPE : _log2f(d1 / FL_FNWS_GREY);
    float e2 = d2 <= FL_FNWS_TOE ? FL_FNWS_TOE_OFFSET + d2 * FL_FNWS_TOE_SLOPE : _log2f(d2 / FL_FNWS_GREY);
    return make_float3(e0, e1, e2);
}
"""
    return _assemble(name, header, _FNWS_DEFINES + _R709_DWG, "", body)


def _build_decode():
    name = "Negative Space Decode"
    header = _header(
        name,
        "FNWS code values (DWG primaries), unbounded signed float.",
        "scene-linear Rec.709 RGB (D65), unbounded, no clamp.",
        "Inverse of Negative Space Encode: FNWS log branch 0.18 * 2^y above the toe, "
        "linear toe inverse at/below the boundary, then DWG -> Rec.709 primaries.",
        "none. Output is intentionally unbounded and signed.",
        "Pure domain conversion with no UI controls; pair with Negative Space Encode.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float g0 = p_R <= FL_FNWS_TOE_Y ? (p_R - FL_FNWS_TOE_OFFSET) / FL_FNWS_TOE_SLOPE : FL_FNWS_GREY * _exp2f(p_R);
    float g1 = p_G <= FL_FNWS_TOE_Y ? (p_G - FL_FNWS_TOE_OFFSET) / FL_FNWS_TOE_SLOPE : FL_FNWS_GREY * _exp2f(p_G);
    float g2 = p_B <= FL_FNWS_TOE_Y ? (p_B - FL_FNWS_TOE_OFFSET) / FL_FNWS_TOE_SLOPE : FL_FNWS_GREY * _exp2f(p_B);

    float o0 = FL_D2R_00 * g0 + FL_D2R_01 * g1 + FL_D2R_02 * g2;
    float o1 = FL_D2R_10 * g0 + FL_D2R_11 * g1 + FL_D2R_12 * g2;
    float o2 = FL_D2R_20 * g0 + FL_D2R_21 * g1 + FL_D2R_22 * g2;
    return make_float3(o0, o1, o2);
}
"""
    return _assemble(name, header, _FNWS_DEFINES + _DWG_R709, "", body)


def _build_grade():
    name = "Negative Space Grade"
    header = _header(
        name,
        "FNWS code values (DWG primaries), unbounded signed float.",
        "FNWS code values (DWG primaries), unbounded signed float, no clamp.",
        "Grade inside FNWS: exposure is additive stops, balance is additive stops per "
        "channel, density is asinh(y*k)/asinh(k) for positive amount and its inverse "
        "(sinh(y*asinh(k))/k) for negative amount with k=|amount| and identity at 0, "
        "contrast is a slope around 0.0, saturation is around Rec.709 luma weights, "
        "hue is a degree rotation in the zero-sum opponent plane (neutral preserved).",
        "none. Pass-through defaults: exposure/balance 0, contrast 1, density 0, "
        "saturation 1, hue 0.",
        "Saturation and hue are coordinate-space looks in FNWS, not linear-light operations.",
    )
    defines = (
        _def("FL_PI", math.pi)
        + _def("FL_E1X", _HUE_E1[0]) + _def("FL_E1Y", _HUE_E1[1])
        + _def("FL_E2X", _HUE_E2[0]) + _def("FL_E2Y", _HUE_E2[1])
        + _def("FL_E2Z", _HUE_E2[2])
        + _def("FL_LUMA_R", _LUMA_R) + _def("FL_LUMA_G", _LUMA_G) + _def("FL_LUMA_B", _LUMA_B)
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float v0 = p_R + EXPOSURE + BALANCE_R;
    float v1 = p_G + EXPOSURE + BALANCE_G;
    float v2 = p_B + EXPOSURE + BALANCE_B;

    v0 = fl_density_shape(v0, DENSITY);
    v1 = fl_density_shape(v1, DENSITY);
    v2 = fl_density_shape(v2, DENSITY);

    v0 *= CONTRAST;
    v1 *= CONTRAST;
    v2 *= CONTRAST;

    float lum = FL_LUMA_R * v0 + FL_LUMA_G * v1 + FL_LUMA_B * v2;
    v0 = lum + SATURATION * (v0 - lum);
    v1 = lum + SATURATION * (v1 - lum);
    v2 = lum + SATURATION * (v2 - lum);

    float mean = (v0 + v1 + v2) * (1.0f / 3.0f);
    float p0 = v0 - mean;
    float p1 = v1 - mean;
    float p2 = v2 - mean;
    float a = p0 * FL_E1X + p1 * FL_E1Y;
    float b = p0 * FL_E2X + p1 * FL_E2Y + p2 * FL_E2Z;
    float rad = HUE * (FL_PI / 180.0f);
    float ct = _cosf(rad);
    float st = _sinf(rad);
    float a2 = ct * a - st * b;
    float b2 = st * a + ct * b;

    float o0 = mean + a2 * FL_E1X + b2 * FL_E2X;
    float o1 = mean + a2 * FL_E1Y + b2 * FL_E2Y;
    float o2 = mean + b2 * FL_E2Z;
    return make_float3(o0, o1, o2);
}
"""
    return _assemble(name, header, defines, _DENSITY_HELPERS, body)


def _build_dns():
    name = "DNS Density"
    header = _header(
        name,
        "signed grey-relative density RGB, float transport, unbounded (may be negative).",
        "signed grey-relative density RGB, unbounded signed float, no clamp.",
        "Density-coordinate utility only: contrast around zero, additive click/density "
        "offset, per-channel layer balance, and printer exposure converted from stops "
        "by d' = d - printerStops*log10(2) using transmission = 10^(-density). "
        "Neutral input stays neutral without per-channel trims.",
        "none. This is float density transport, not an image display value.",
        "NOT a spectral DNS simulation and not equivalent to Digital Negative Space; "
        "no dye bands or spectral tables are modelled.",
    )
    defines = _def("FL_LOG10_2", _LOG10_2)
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float d0 = p_R * CONTRAST;
    float d1 = p_G * CONTRAST;
    float d2 = p_B * CONTRAST;

    d0 += DENSITY + LAYER_R;
    d1 += DENSITY + LAYER_G;
    d2 += DENSITY + LAYER_B;

    float shift = PRINTER_EXPOSURE * FL_LOG10_2;
    return make_float3(d0 - shift, d1 - shift, d2 - shift);
}
"""
    return _assemble(name, header, defines, "", body)


def _build_natural():
    name = "Natural"
    header = _header(
        name,
        "display-bound scene/display-linear Rec.709 RGB (0.18 = middle grey, may extend past 1).",
        "SDR display-linear Rec.709 RGB. Values are bounded to [0, 1] by the "
        "constant-luminance gamut fit; values with non-positive Rec.709 luma map to black.",
        "Natural v1 SDR renderer: shoulder span = 0.82 - 0.32*shoulder, monotone "
        "shoulder above 0.18, shadow fade lift below 0.18, broad skin balance weight "
        "applied before gain, then constant-luminance chroma fit toward target.",
        "Intentional gamut-fit clamp to [0, 1] and non-positive luma -> black; "
        "shoulder/skin/shadow default 0 match ofx naturalDisplay.",
        "Exact formula parity with ofx/src/filmlab_core.h naturalDisplay; put a "
        "display encoding after this node, not before.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float q0 = p_R, q1 = p_G, q2 = p_B;
    float y = 0.2126f * q0 + 0.7152f * q1 + 0.0722f * q2;
    if (!(y > 0.0f)) return make_float3(0.0f, 0.0f, 0.0f);

    float t = y - 0.18f;
    float span = 0.82f - 0.32f * SHOULDER;
    float mapped = t > 0.0f ? 0.18f + span * t / (span + t) : y;
    float target = mapped;
    if (SHADOW_DETAIL > 0.0f && y < 0.18f) {
        float fade = 1.0f - y / 0.18f;
        target += SHADOW_DETAIL * 0.018f * y / (0.006f + y) * fade * fade;
    }

    float rb = q0 - q2;
    if (SKIN_BALANCE > 0.0f && rb > 0.0f) {
        float axis = (q1 - q2) / rb;
        float hue = (axis - 0.14f) / 0.46f;
        float sat = rb / y;
        if (hue > -1.0f && hue < 1.0f && sat < 2.8f) {
            float h = 1.0f - hue * hue;
            float c = sat / 2.8f;
            float w = SKIN_BALANCE * h * h * (1.0f - c * c) * (1.0f - c * c);
            float delta = w * (0.27f - axis) * rb * 0.72f;
            q0 -= 0.7152f * delta;
            q1 += 0.2848f * delta;
            q2 -= 0.7152f * delta;
        }
    }

    float gain = target / y;
    q0 *= gain;
    q1 *= gain;
    q2 *= gain;
    float fit = 1.0f;
    if (q0 < 0.0f) {
        float limit = target / (target - q0);
        if (limit < fit) fit = limit;
    } else if (q0 > 1.0f) {
        float limit = (1.0f - target) / (q0 - target);
        if (limit < fit) fit = limit;
    }
    if (q1 < 0.0f) {
        float limit = target / (target - q1);
        if (limit < fit) fit = limit;
    } else if (q1 > 1.0f) {
        float limit = (1.0f - target) / (q1 - target);
        if (limit < fit) fit = limit;
    }
    if (q2 < 0.0f) {
        float limit = target / (target - q2);
        if (limit < fit) fit = limit;
    } else if (q2 > 1.0f) {
        float limit = (1.0f - target) / (q2 - target);
        if (limit < fit) fit = limit;
    }
    if (fit < 1.0f) {
        q0 = target + fit * (q0 - target);
        q1 = target + fit * (q1 - target);
        q2 = target + fit * (q2 - target);
        q0 = q0 < 0.0f ? 0.0f : (q0 > 1.0f ? 1.0f : q0);
        q1 = q1 < 0.0f ? 0.0f : (q1 > 1.0f ? 1.0f : q1);
        q2 = q2 < 0.0f ? 0.0f : (q2 > 1.0f ? 1.0f : q2);
    }
    return make_float3(q0, q1, q2);
}
"""
    return _assemble(name, header, "", "", body)


def _build_negative():
    name = "Negative"
    defines = _def("FL_NEG_BASE_GAMMA", 0.55)
    header = _header(
        name,
        "scene-linear Rec.709 RGB (0.18 = middle grey); values <= 0 are floored to 1e-8.",
        "negative density encoded as density/4 in [0, 1], compatible with FL — Print.",
        "Stock-independent H&D-style response: exposure stops, contrast scale, softmin "
        "toe and softmax shoulder around log2 exposure, density scale on dmax. "
        "Not a calibrated stock curve; lightweight Essentials approximation.",
        "Exposure floor 1e-8 before log2 and output clamp to [0, 1] on density/4.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float k = _exp2f(EXPOSURE);
    float l0 = _fmaxf(p_R * k, 1e-8f);
    float l1 = _fmaxf(p_G * k, 1e-8f);
    float l2 = _fmaxf(p_B * k, 1e-8f);
    float x0 = _log2f(l0 / 0.18f);
    float x1 = _log2f(l1 / 0.18f);
    float x2 = _log2f(l2 / 0.18f);
    float g = FL_NEG_BASE_GAMMA * CONTRAST;
    float d0 = fl_hd(x0, 0.0f, g, 0.06f, 3.0f * DENSITY, TOE, SHOULDER);
    float d1 = fl_hd(x1, 0.0f, g, 0.06f, 3.0f * DENSITY, TOE, SHOULDER);
    float d2 = fl_hd(x2, 0.0f, g, 0.06f, 3.0f * DENSITY, TOE, SHOULDER);
    return make_float3(
        _fminf(_fmaxf(d0 * 0.25f, 0.0f), 1.0f),
        _fminf(_fmaxf(d1 * 0.25f, 0.0f), 1.0f),
        _fminf(_fmaxf(d2 * 0.25f, 0.0f), 1.0f)
    );
}
"""
    return _assemble(name, header, defines, _SOFT_HELPERS, body)


def _build_print():
    name = "Print"
    defines = _def("FL_LOG2_10", _LOG2_10) + _def("FL_NEG_MID_D", _NEG_MID_D)
    header = _header(
        name,
        "negative density encoded as density/4 (compatible with FL — Negative); 0..1 expected.",
        "scene-linear Rec.709 RGB, print light output bounded to [0, 1].",
        "Print response with print exposure and aim in stops around a mid-grey "
        "reference density of %.6f (FL — Negative default middle grey), contrast "
        "slope, then 10^(-density) converted to stops. Lightweight approximation." % _NEG_MID_D,
        "Intentional output clamp to [0, 1]; input density is not clamped.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float d0 = p_R * 4.0f;
    float d1 = p_G * 4.0f;
    float d2 = p_B * 4.0f;
    float z0 = CONTRAST * (FL_LOG2_10 * (d0 - FL_NEG_MID_D) + EXPOSURE) + AIM;
    float z1 = CONTRAST * (FL_LOG2_10 * (d1 - FL_NEG_MID_D) + EXPOSURE) + AIM;
    float z2 = CONTRAST * (FL_LOG2_10 * (d2 - FL_NEG_MID_D) + EXPOSURE) + AIM;
    float o0 = 0.18f * _exp2f(z0);
    float o1 = 0.18f * _exp2f(z1);
    float o2 = 0.18f * _exp2f(z2);
    return make_float3(
        _fminf(_fmaxf(o0, 0.0f), 1.0f),
        _fminf(_fmaxf(o1, 0.0f), 1.0f),
        _fminf(_fmaxf(o2, 0.0f), 1.0f)
    );
}
"""
    return _assemble(name, header, defines, "", body)


def _build_film_look():
    name = "Film Look"
    defines = _def("FL_LUMA_R", _LUMA_R) + _def("FL_LUMA_G", _LUMA_G) + _def("FL_LUMA_B", _LUMA_B)
    header = _header(
        name,
        "scene-linear Rec.709 RGB (0.18 = middle grey), non-negative.",
        "scene-linear Rec.709 RGB, non-negative, unbounded above; intentional lower clamp at 0.",
        "Lightweight combined negative+print look: exposure and push stops, contrast "
        "and push-boosted slope around 0.18, warmth as +/-0.22 stops R/B, Rec.709 "
        "luma-axis saturation, then fade blend toward 0.06. Defaults are identity.",
        "Intentional floor at 0 after saturation and fade; no upper clamp.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float g = CONTRAST * (1.0f + 0.06f * PUSH);
    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f;
    if (p_R > 0.0f) {
        float s = _log2f(p_R / 0.18f) + EXPOSURE + PUSH;
        s = s * g + 0.22f * WARMTH;
        v0 = 0.18f * _exp2f(s);
    }
    if (p_G > 0.0f) {
        float s = _log2f(p_G / 0.18f) + EXPOSURE + PUSH;
        s = s * g;
        v1 = 0.18f * _exp2f(s);
    }
    if (p_B > 0.0f) {
        float s = _log2f(p_B / 0.18f) + EXPOSURE + PUSH;
        s = s * g - 0.22f * WARMTH;
        v2 = 0.18f * _exp2f(s);
    }
    float lum = FL_LUMA_R * v0 + FL_LUMA_G * v1 + FL_LUMA_B * v2;
    v0 = lum + SATURATION * (v0 - lum);
    v1 = lum + SATURATION * (v1 - lum);
    v2 = lum + SATURATION * (v2 - lum);
    v0 = _fmaxf(v0, 0.0f);
    v1 = _fmaxf(v1, 0.0f);
    v2 = _fmaxf(v2, 0.0f);
    v0 = v0 * (1.0f - 0.35f * FADE) + 0.06f * FADE;
    v1 = v1 * (1.0f - 0.35f * FADE) + 0.06f * FADE;
    v2 = v2 * (1.0f - 0.35f * FADE) + 0.06f * FADE;
    return make_float3(_fmaxf(v0, 0.0f), _fmaxf(v1, 0.0f), _fmaxf(v2, 0.0f));
}
"""
    return _assemble(name, header, defines, "", body)


def _build_printer():
    name = "Printer Lights"
    defines = _def("FL_POINT_NEUTRAL", 25.0) + _def("FL_POINTS_PER_STOP", 12.0)
    header = _header(
        name,
        "scene-linear Rec.709 RGB (print light before print density).",
        "scene-linear Rec.709 RGB, no clamp.",
        "Calibrated RGB printer points 0..50 with 25 neutral and 12 points per stop "
        "(same conversion as core printerStops). A higher point is more print light "
        "and prints darker, so output = input * 2^(-totalStops); EXPOSURE_COMP adds "
        "stops to print light. GANGED=1 replaces individual points with GANG_POINTS.",
        "none. Defaults 25 points and 0 compensation are the identity.",
        "Lightweight exposure trim, not a stock print curve.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float pr = GANGED != 0 ? GANG_POINTS : PRINTER_R;
    float pg = GANGED != 0 ? GANG_POINTS : PRINTER_G;
    float pb = GANGED != 0 ? GANG_POINTS : PRINTER_B;
    float sr = (pr - FL_POINT_NEUTRAL) / FL_POINTS_PER_STOP + EXPOSURE_COMP;
    float sg = (pg - FL_POINT_NEUTRAL) / FL_POINTS_PER_STOP + EXPOSURE_COMP;
    float sb = (pb - FL_POINT_NEUTRAL) / FL_POINTS_PER_STOP + EXPOSURE_COMP;
    return make_float3(p_R * _exp2f(-sr), p_G * _exp2f(-sg), p_B * _exp2f(-sb));
}
"""
    return _assemble(name, header, defines, "", body)


def _build_development():
    name = "Development"
    header = _header(
        name,
        "scene-linear Rec.709 RGB (0.18 = middle grey); values <= 0 map to 0.",
        "scene-linear Rec.709 RGB, non-negative, unbounded above.",
        "Development-style trims in log2 stops around 0.18: push/pull exposure, "
        "contrast, per-layer gamma trims, smooth tonal shape x/(1+0.1*shape*|x|), "
        "then fog as a base-density offset of 2*FOG stops. Defaults are identity.",
        "Intentional map of non-positive input to 0; no upper clamp.",
        "Lightweight approximation; not a stock-calibrated development model.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f;
    if (p_R > 0.0f) {
        float x = _log2f(p_R / 0.18f);
        x = (x + PUSH) * CONTRAST * GAMMA_R;
        x = x / (1.0f + 0.10f * SHAPE * fl_abs(x));
        x -= 2.0f * FOG;
        v0 = 0.18f * _exp2f(x);
    }
    if (p_G > 0.0f) {
        float x = _log2f(p_G / 0.18f);
        x = (x + PUSH) * CONTRAST * GAMMA_G;
        x = x / (1.0f + 0.10f * SHAPE * fl_abs(x));
        x -= 2.0f * FOG;
        v1 = 0.18f * _exp2f(x);
    }
    if (p_B > 0.0f) {
        float x = _log2f(p_B / 0.18f);
        x = (x + PUSH) * CONTRAST * GAMMA_B;
        x = x / (1.0f + 0.10f * SHAPE * fl_abs(x));
        x -= 2.0f * FOG;
        v2 = 0.18f * _exp2f(x);
    }
    return make_float3(v0, v1, v2);
}
"""
    return _assemble(name, header, "", "", body)


def _build_silver():
    name = "Silver"
    header = _header(
        name,
        "scene-linear Rec.709 RGB, non-negative.",
        "scene-linear Rec.709 RGB, non-negative, unbounded above.",
        "Retained-silver / bleach-bypass response: per-channel retained weights mix "
        "toward Rec.709 luminance, optional full monochrome silver mix, contrast as "
        "a gamma around 0.18, then linear density trim. Defaults are identity.",
        "Clamp of base at 0 before contrast pow; no upper clamp.",
        "Lightweight approximation; silver is a neutral mix, not a physical layer model.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float y = 0.2126f * p_R + 0.7152f * p_G + 0.0722f * p_B;
    float c0 = p_R + RETAIN_R * (y - p_R);
    float c1 = p_G + RETAIN_G * (y - p_G);
    float c2 = p_B + RETAIN_B * (y - p_B);
    c0 = c0 + MONO * (y - c0);
    c1 = c1 + MONO * (y - c1);
    c2 = c2 + MONO * (y - c2);
    float b0 = _fmaxf(c0, 0.0f);
    float b1 = _fmaxf(c1, 0.0f);
    float b2 = _fmaxf(c2, 0.0f);
    float o0 = b0 > 0.0f ? 0.18f * _powf(b0 / 0.18f, CONTRAST) : 0.0f;
    float o1 = b1 > 0.0f ? 0.18f * _powf(b1 / 0.18f, CONTRAST) : 0.0f;
    float o2 = b2 > 0.0f ? 0.18f * _powf(b2 / 0.18f, CONTRAST) : 0.0f;
    return make_float3(o0 * DENSITY, o1 * DENSITY, o2 * DENSITY);
}
"""
    return _assemble(name, header, "", "", body)


def _build_film_density():
    name = "Film Density"
    header = _header(
        name,
        "scene-linear Rec.709 RGB (0.18 = middle grey); values <= 0 map to 0.",
        "scene-linear Rec.709 RGB, non-negative; bounded in log only when amount = 1.",
        "Per-channel subtractive density shaping around a pivot in log2 stops: "
        "x' = pivot + z + amount*(4*tanh(z/4) - z), z = x - pivot, then per-channel "
        "density trims in stops. Neutral preserving when trims are equal; defaults identity.",
        "Intentional map of non-positive input to 0; no output clamp.",
        "Lightweight colour-density look; hue is protected only by per-channel "
        "neutrality, not by a hue-family segmentation.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f;
    if (p_R > 0.0f) {
        float x = _log2f(p_R / 0.18f);
        float z = x - PIVOT;
        v0 = PIVOT + z + AMOUNT * (4.0f * fl_tanh(z / 4.0f) - z) + TRIM_R;
        v0 = 0.18f * _exp2f(v0);
    }
    if (p_G > 0.0f) {
        float x = _log2f(p_G / 0.18f);
        float z = x - PIVOT;
        v1 = PIVOT + z + AMOUNT * (4.0f * fl_tanh(z / 4.0f) - z) + TRIM_G;
        v1 = 0.18f * _exp2f(v1);
    }
    if (p_B > 0.0f) {
        float x = _log2f(p_B / 0.18f);
        float z = x - PIVOT;
        v2 = PIVOT + z + AMOUNT * (4.0f * fl_tanh(z / 4.0f) - z) + TRIM_B;
        v2 = 0.18f * _exp2f(v2);
    }
    return make_float3(v0, v1, v2);
}
"""
    return _assemble(name, header, "", _TANH_HELPER, body)


def _build_film_contrast():
    name = "Film Contrast"
    header = _header(
        name,
        "scene-linear Rec.709 RGB (0.18 = middle grey); values <= 0 map to 0.",
        "scene-linear Rec.709 RGB, non-negative, unbounded above.",
        "Film-inspired tonal response in log2 stops: contrast around a pivot, then "
        "toe (z<0) and shoulder (z>0) blend toward +/-8 stops through 8*tanh(z/8); "
        "smooth and monotonic. Defaults are identity.",
        "Intentional map of non-positive input to 0; no output clamp.",
        "Lightweight approximate curve; not a stock characteristic curve.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    float v0 = 0.0f, v1 = 0.0f, v2 = 0.0f;
    if (p_R > 0.0f) {
        float x = _log2f(p_R / 0.18f);
        float z = (x - PIVOT) * CONTRAST;
        z = z < 0.0f ? z + TOE * (8.0f * fl_tanh(z / 8.0f) - z)
                     : z + SHOULDER * (8.0f * fl_tanh(z / 8.0f) - z);
        v0 = 0.18f * _exp2f(PIVOT + z);
    }
    if (p_G > 0.0f) {
        float x = _log2f(p_G / 0.18f);
        float z = (x - PIVOT) * CONTRAST;
        z = z < 0.0f ? z + TOE * (8.0f * fl_tanh(z / 8.0f) - z)
                     : z + SHOULDER * (8.0f * fl_tanh(z / 8.0f) - z);
        v1 = 0.18f * _exp2f(PIVOT + z);
    }
    if (p_B > 0.0f) {
        float x = _log2f(p_B / 0.18f);
        float z = (x - PIVOT) * CONTRAST;
        z = z < 0.0f ? z + TOE * (8.0f * fl_tanh(z / 8.0f) - z)
                     : z + SHOULDER * (8.0f * fl_tanh(z / 8.0f) - z);
        v2 = 0.18f * _exp2f(PIVOT + z);
    }
    return make_float3(v0, v1, v2);
}
"""
    return _assemble(name, header, "", _TANH_HELPER, body)


def _build_grain():
    name = "Grain"
    defines = _def("FL_NOISE_SCALE", 3.4641016)
    header = _header(
        name,
        "scene-linear Rec.709 RGB; density envelope active only in 0..1.",
        "scene-linear Rec.709 RGB; identity at amount 0, no clamp.",
        "Deterministic per-pixel grain from a hash of cell(p_X/SIZE, p_Y/SIZE) and "
        "SEED: unit-sigma common noise correlated per channel by CORRELATION, "
        "mid-tone density envelope 4*t*(1-t) blended by DENSITY_RESPONSE, amplitude "
        "0.06*AMOUNT. Defaults amount 0 are the identity.",
        "none. Envelope is zero outside 0..1 so channels <=0 or >=1 are unchanged.",
        "No time input and no neighbour sampling: static pattern for stills, not a "
        "temporal film-grain simulator; SIZE is a hash cell size, not a blur.",
    )
    body = """
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{
    int cx = p_X / SIZE;
    int cy = p_Y / SIZE;
    float n0 = (fl_hash2(cx, cy, SEED) - 0.5f) * FL_NOISE_SCALE;
    float n1 = (fl_hash2(cx + 7919, cy + 104729, SEED) - 0.5f) * FL_NOISE_SCALE;
    float n2 = (fl_hash2(cx + 15485863, cy + 32452843, SEED) - 0.5f) * FL_NOISE_SCALE;
    float nc = (fl_hash2(cx + 49979687, cy + 67867967, SEED) - 0.5f) * FL_NOISE_SCALE;
    float w = _sqrtf(_fmaxf(1.0f - CORRELATION * CORRELATION, 0.0f));
    float m0 = CORRELATION * nc + w * n0;
    float m1 = CORRELATION * nc + w * n1;
    float m2 = CORRELATION * nc + w * n2;

    float t0 = _fminf(_fmaxf(p_R, 0.0f), 1.0f);
    float t1 = _fminf(_fmaxf(p_G, 0.0f), 1.0f);
    float t2 = _fminf(_fmaxf(p_B, 0.0f), 1.0f);
    float e0 = (1.0f - DENSITY_RESPONSE) + DENSITY_RESPONSE * 4.0f * t0 * (1.0f - t0);
    float e1 = (1.0f - DENSITY_RESPONSE) + DENSITY_RESPONSE * 4.0f * t1 * (1.0f - t1);
    float e2 = (1.0f - DENSITY_RESPONSE) + DENSITY_RESPONSE * 4.0f * t2 * (1.0f - t2);
    float s = AMOUNT * 0.06f;
    return make_float3(p_R + s * e0 * m0, p_G + s * e1 * m1, p_B + s * e2 * m2);
}
"""
    return _assemble(name, header, defines, _HASH_HELPER, body)


_BUILDERS = {
    "Negative Space Encode": _build_encode,
    "Negative Space Decode": _build_decode,
    "Negative Space Grade": _build_grade,
    "DNS Density": _build_dns,
    "Natural": _build_natural,
    "Negative": _build_negative,
    "Print": _build_print,
    "Film Look": _build_film_look,
    "Printer Lights": _build_printer,
    "Development": _build_development,
    "Silver": _build_silver,
    "Film Density": _build_film_density,
    "Film Contrast": _build_film_contrast,
    "Grain": _build_grain,
}


# ------------------------------------------------------------------ public API
def sources():
    """Return {tool name: standalone Resolve DCTL source} for every tool."""
    return {name: builder() for name, builder in _BUILDERS.items()}


def filename(name):
    """File name for a tool key, e.g. FL_Negative_Space_Encode.dctl."""
    return "FL_" + name.replace(" ", "_") + ".dctl"


def generate(out_dir):
    """Write every standalone DCTL into out_dir and return the paths."""
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in sources().items():
        path = directory / filename(name)
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written



