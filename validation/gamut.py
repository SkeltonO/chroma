"""Independent gamut-mapping and clipping reference.

Mathematically independent of the production engine. Implements:
- Gamut-boundary detection for linear Rec.709 RGB [0,1].
- Constant-luminance chroma compression (fits within the RGB cube without hard
  clipping) — the same *kind* of operation as production natural_display(), but
  independently derived. This is a reference, not the production implementation.
- Clipping percentage and gamut-excursion metrics.

Conventions
-----------
- Linear Rec.709 RGB, white D65, mid-grey 0.18.
- Luminance Y = 0.2126 R + 0.7152 G + 0.0722 B.
- All float64.

References
----------
- CIE 15:2018 (luminance coefficients).
- Constant-luminance chroma compression (gamut mapping literature).
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "LUMA_COEFFS",
    "luminance",
    "in_gamut",
    "gamut_excursion",
    "clipping_percentage",
    "constant_luminance_chroma_compression",
    "cross_check_compression_bounds",
]

LUMA_COEFFS = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)


def luminance(rgb):
    """Relative luminance of linear Rec.709 RGB."""
    rgb = np.asarray(rgb, dtype=np.float64)
    return rgb @ LUMA_COEFFS


def in_gamut(rgb, lo=0.0, hi=1.0):
    """Boolean mask of pixels within [lo, hi]^3."""
    rgb = np.asarray(rgb, dtype=np.float64)
    return np.all((rgb >= lo) & (rgb <= hi), axis=-1)


def gamut_excursion(rgb, lo=0.0, hi=1.0):
    """Per-pixel amount outside [lo, hi] (sum of channel violations)."""
    rgb = np.asarray(rgb, dtype=np.float64)
    below = np.clip(lo - rgb, 0.0, None)
    above = np.clip(rgb - hi, 0.0, None)
    return below + above


def clipping_percentage(rgb, lo=0.0, hi=1.0):
    """Fraction requiring clipping before mapping. Boundary samples are valid."""
    rgb = np.asarray(rgb, dtype=np.float64)
    clipped = np.any((rgb < lo) | (rgb > hi), axis=-1)
    return float(np.mean(clipped))


def constant_luminance_chroma_compression(rgb, limit=1.0):
    """Compress chroma toward luminance so the result lies in [0, limit]^3.

    For each pixel, scale the chroma offset (rgb - y) by the largest factor that
    keeps every channel within [0, limit], preserving feasible luminance. Outside that range return black or white.

    Equation:
      y = luminance(rgb)
      offset = rgb - y
      room_c = (limit - y) / offset_c   where offset_c > 0
      room_c = (0 - y) / offset_c       where offset_c < 0
      scale = min_c(room_c, 1)
      out = y + offset * scale

    Parameters
    ----------
    rgb : (..., 3) float64 linear light.
    limit : float — upper boundary (1.0 for [0,1]).

    Returns
    -------
    (..., 3) float64 in-gamut.
    """
    rgb = np.asarray(rgb, dtype=np.float64)
    y = luminance(rgb)[..., None]
    offset = rgb - y
    with np.errstate(divide="ignore", invalid="ignore"):
        room = np.where(
            offset > 0,
            (limit - y) / np.maximum(offset, 1e-300),
            np.where(offset < 0, (0.0 - y) / np.minimum(offset, -1e-300), np.inf),
        )
    scale = np.minimum(np.min(room, axis=-1, keepdims=True), 1.0)
    scale = np.maximum(scale, 0.0)
    out = y + offset * scale
    return np.clip(out, 0.0, limit)


def cross_check_compression_bounds(n=50000, tol=1e-9):
    rng = np.random.default_rng(11)
    rgb = rng.uniform(-2.0, 4.0, (n, 3))
    out = constant_luminance_chroma_compression(rgb)
    inside = in_gamut(out)
    y = luminance(rgb)
    feasible = (0 <= y) & (y <= 1)
    luma_ok = np.allclose(luminance(out)[feasible], y[feasible], atol=tol, rtol=0)
    endpoints = np.allclose(out[~feasible], np.clip(y[~feasible, None], 0, 1), atol=tol, rtol=0)
    return {
        "all_in_gamut": bool(np.all(inside)),
        "endpoint_mapping": bool(endpoints),
        "feasible_count": int(feasible.sum()),
        "feasible_luminance_preserved": bool(luma_ok),
        "max_channel_violation": float(np.max(np.abs(gamut_excursion(out)))),
        "pass": bool(np.all(inside) and luma_ok and endpoints),
        "samples": int(n),
    }
