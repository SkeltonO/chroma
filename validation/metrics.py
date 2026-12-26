"""Independent perceptual / colorimetric error metrics.

Mathematically independent of the production engine. CIEDE2000 is implemented
from the published CIE formula (CIE 15:2018 / ISO 11664-6) and cross-checked
against Colour Science for Python. No production code is called.

Conventions
-----------
- All float64.
- XYZ relative, D65 white, Y_w = 100.
- Angles in degrees.
- Delta E ITP for HDR: Euclidean in ICtCp (ITU-R BT.2100), documented assumption.

References
----------
- CIE 15:2018 Colorimetry (CIEDE2000).
- ITU-R BT.2100-2 (ICtCp / I'CP'TP', Delta E ITP).
- ISO 11664-6.
"""

from __future__ import annotations

import numpy as np

try:
    import colour  # type: ignore
except Exception:  # pragma: no cover
    colour = None

__all__ = [
    "WHITE_D65",
    "xyz_to_lab",
    "lab_to_xyz",
    "ciede2000",
    "delta_e_00",
    "xyz_error",
    "linear_rgb_error",
    "delta_e_itp",
    "neutral_axis_deviation", "exposure_error",
    "hue_chroma_deviation",
    "cross_check_ciede2000",
]

WHITE_D65 = np.array([95.047, 100.000, 108.883], dtype=np.float64)


# --------------------------------------------------------------------------- #
# XYZ <-> Lab (CIE 1976)
# --------------------------------------------------------------------------- #

def _lab_f(t):
    delta = 6.0 / 29.0
    with np.errstate(all="ignore"):
        out = np.where(
            t > delta ** 3,
            np.power(np.maximum(t, 1e-300), 1.0 / 3.0),
            t / (3.0 * delta ** 2) + 4.0 / 29.0,
        )
    return out


def _lab_f_inv(ft):
    delta = 6.0 / 29.0
    return np.where(ft > delta, ft ** 3, 3.0 * delta ** 2 * (ft - 4.0 / 29.0))


def xyz_to_lab(xyz, white=WHITE_D65):
    """CIE XYZ -> CIELAB (D65 reference white)."""
    xyz = np.asarray(xyz, dtype=np.float64)
    w = np.asarray(white, dtype=np.float64)
    x, y, z = xyz[..., 0], xyz[..., 1], xyz[..., 2]
    xr, yr, zr = x / w[0], y / w[1], z / w[2]
    fx, fy, fz = _lab_f(xr), _lab_f(yr), _lab_f(zr)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def lab_to_xyz(lab, white=WHITE_D65):
    lab = np.asarray(lab, dtype=np.float64)
    w = np.asarray(white, dtype=np.float64)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0
    xr = _lab_f_inv(fx)
    yr = _lab_f_inv(fy)
    zr = _lab_f_inv(fz)
    return np.stack([xr * w[0], yr * w[1], zr * w[2]], axis=-1)


# --------------------------------------------------------------------------- #
# CIEDE2000
# --------------------------------------------------------------------------- #

def ciede2000(lab1, lab2, kl=1.0, kc=1.0, kh=1.0):
    """CIEDE2000 Delta E between two CIELAB pairs.

    Implemented from the published CIEDE2000 equation. Independent of any
    production code.

    Parameters
    ----------
    lab1, lab2 : (..., 3) float64 — [L, a, b].
    kl, kc, kh : parametric weighting factors (default 1).

    Returns
    -------
    (...,) float64 Delta E 00.
    """
    lab1, lab2 = np.asarray(lab1, float), np.asarray(lab2, float)
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]

    C1 = np.sqrt(a1 * a1 + b1 * b1)
    C2 = np.sqrt(a2 * a2 + b2 * b2)
    Cavg = (C1 + C2) / 2.0

    # G factor.
    G = 0.5 * (1.0 - np.sqrt(np.power(Cavg, 7) /
                             (np.power(Cavg, 7) + np.power(25.0, 7))))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.sqrt(a1p * a1p + b1 * b1)
    C2p = np.sqrt(a2p * a2p + b2 * b2)
    Cavgp = (C1p + C2p) / 2.0

    # Hue angles.
    with np.errstate(all="ignore"):
        h1p = np.degrees(np.arctan2(b1, a1p))
        h2p = np.degrees(np.arctan2(b2, a2p))
    h1p = np.where(h1p < 0, h1p + 360.0, h1p)
    h2p = np.where(h2p < 0, h2p + 360.0, h2p)

    dL = L2 - L1
    dC = C2p - C1p

    dhp = h2p - h1p
    dhp = np.where(C1p * C2p == 0.0, 0.0, dhp)
    dhp = np.where(dhp > 180.0, dhp - 360.0, dhp)
    dhp = np.where(dhp < -180.0, dhp + 360.0, dhp)
    dH = 2.0 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp / 2))

    Lavg = (L1 + L2) / 2.0
    Cavgp_safe = Cavgp

    SL = 1.0 + (0.015 * (Lavg - 50.0) ** 2) / np.sqrt(20.0 + (Lavg - 50.0) ** 2)
    SC = 1.0 + 0.045 * Cavgp_safe
    total = h1p + h2p
    mean = np.where(np.abs(h1p-h2p) <= 180, total/2,
                    total/2 + np.where(total < 360, 180, -180))
    h = np.where(C1p*C2p == 0, total, mean)
    t = (1 - 0.17*np.cos(np.radians(h-30)) + 0.24*np.cos(np.radians(2*h))
         + 0.32*np.cos(np.radians(3*h+6)) - 0.20*np.cos(np.radians(4*h-63)))
    SH = 1 + 0.015*Cavgp*t
    theta = 30*np.exp(-((h-275)/25)**2)
    R_T = -2*np.sqrt(Cavgp**7/(Cavgp**7 + 25**7))*np.sin(np.radians(2*theta))

    term1 = (dL / (kl * SL)) ** 2
    term2 = (dC / (kc * SC)) ** 2
    term3 = (dH / (kh * SH)) ** 2
    cross = R_T * (dC / (kc * SC)) * (dH / (kh * SH))
    return np.sqrt(np.maximum(term1 + term2 + term3 + cross, 0.0))


def delta_e_00(rgb1, rgb2, xyz1=None, xyz2=None, space_transform=None):
    """Delta E 00 between two sRGB/linear-RGB pairs via Lab.

    If xyz1/xyz2 given, those are converted to Lab directly.
    """
    if xyz1 is None:
        from .colorimetry import rgb_to_xyz
        xyz1 = rgb_to_xyz(rgb1, "rec709") / 100.0
        xyz2 = rgb_to_xyz(rgb2, "rec709") / 100.0
    lab1 = xyz_to_lab(xyz1 * 100.0)
    lab2 = xyz_to_lab(xyz2 * 100.0)
    return ciede2000(lab1, lab2)


# --------------------------------------------------------------------------- #
# Delta E ITP (HDR)
# --------------------------------------------------------------------------- #

def _rgb_to_itp(rgb):
    """BT.2100 PQ ICtCp from absolute linear BT.2020 RGB in cd/m²."""
    from .transfers import pq_oetf
    rgb = np.asarray(rgb, dtype=np.float64)
    if rgb.shape[-1:] != (3,) or not np.all(np.isfinite(rgb) & (rgb >= 0) & (rgb <= 10000)):
        raise ValueError("expected absolute BT.2020 RGB in [0, 10000]")
    lms = np.array([[1688,2146,262], [683,2951,462], [99,309,3688]]) / 4096
    opponent = np.array([[2048,2048,0], [6610,-13613,7003], [17933,-17390,-543]]) / 4096
    return pq_oetf(rgb @ lms.T) @ opponent.T


def delta_e_itp(rgb1, rgb2):
    """BT.2124 difference for absolute linear BT.2020 RGB in cd/m²."""
    diff = _rgb_to_itp(rgb1) - _rgb_to_itp(rgb2)
    return 720 * np.linalg.norm(diff * [1, 0.5, 1], axis=-1)


# Simple metrics
# --------------------------------------------------------------------------- #

def xyz_error(xyz1, xyz2):
    return np.linalg.norm(np.asarray(xyz1) - np.asarray(xyz2), axis=-1)


def linear_rgb_error(rgb1, rgb2):
    return np.linalg.norm(np.asarray(rgb1) - np.asarray(rgb2), axis=-1)


def neutral_axis_deviation(rgb):
    """Distance to the equal-channel axis, independent of the target exposure."""
    x = np.asarray(rgb, dtype=float)
    return np.linalg.norm(x - x.mean(axis=-1, keepdims=True), axis=-1)


def exposure_error(measured, reference):
    """Signed stops for positive luminances. Undefined samples return NaN."""
    a, b = np.broadcast_arrays(np.asarray(measured, float), np.asarray(reference, float))
    return np.log2(np.divide(a, b, where=(a > 0) & (b > 0), out=np.full(a.shape, np.nan)))


def hue_chroma_deviation(rgb1, rgb2):
    """Signed hue and radial chroma differences in rg, relative to equal energy."""
    def hc(rgb):
        x = np.asarray(rgb, dtype=float)
        total = x.sum(axis=-1, keepdims=True)
        rg = np.divide(x, total, where=total > 0, out=np.full_like(x, np.nan))[..., :2] - 1/3
        return np.degrees(np.arctan2(rg[..., 1], rg[..., 0])), np.linalg.norm(rg, axis=-1)
    h1, c1 = hc(rgb1)
    h2, c2 = hc(rgb2)
    return np.where(np.minimum(c1,c2) > 1e-12, (h1-h2+180)%360-180, np.nan), c1-c2


def cross_check_ciede2000(n=2000, tol=1e-3):
    if colour is None:
        return {"skipped": "colour not installed"}
    from colour.difference import delta_E_CIE2000
    rng = np.random.default_rng(21)
    lab1 = rng.uniform([0.0, -100.0, -100.0], [100.0, 100.0, 100.0], (n, 3))
    lab2 = lab1 + rng.uniform(-10.0, 10.0, (n, 3))
    ours = ciede2000(lab1, lab2)
    theirs = delta_E_CIE2000(lab1, lab2)
    err = float(np.max(np.abs(ours - theirs)))
    return {
        "max_abs_error": err,
        "pass": err < tol,
        "samples": int(n),
        "median_error": float(np.median(np.abs(ours - theirs))),
    }
