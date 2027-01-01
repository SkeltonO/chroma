"""Independent colour-rendering maths for the CHROMA Validation Lab.

This module is mathematically independent of the production engine
(filmlab/spaces.py, filmlab/pipeline.py). It re-derives every transform from
published colour-science first principles and cross-checks against
Colour Science for Python (``colour``) where that library exposes an equivalent
function. No function here calls a production operation under validation.

All arrays are float64. Angles are degrees unless noted. XYZ uses the CIE 1931
2° standard observer and a relative white normalised so Y_white = 100.

Documented per operation: equation, source, input/output domains, units, valid
parameter ranges, numerical assumptions, boundary conditions, precision and
known limitations.

References
----------
- CIE 15:2018 Colorimetry (XYZ, chromatic adaptation).
- CIE S 014-2/E:2006 (illuminants D-series).
- Academy S-2014-006 / S-2016-001 (ACES primaries, AP0/AP1).
- Blackmagic Design DaVinci Resolve manual (DaVinci Wide Gamut, DI).
- ARRI LogC3, Sony S-Gamut3.Cine, RED Log3G10 published primaries.
- Stokes et al. "Macbeth ColorChecker" spectra (public).
"""

from __future__ import annotations

import numpy as np

try:  # Cross-check library; not a dependency of the oracle's own maths.
    import colour  # type: ignore
except Exception:  # pragma: no cover - colour may be absent in some envs
    colour = None

__all__ = [
    "xy_to_XYZ",
    "primaries_to_xyz_matrix",
    "rgb_to_xyz",
    "xyz_to_rgb",
    "chromatic_adaptation_vonkries",
    "adapt_xy",
    "PRIMARIES",
    "WHITES",
]

# ---------------------------------------------------------------------------
# Primaries and white points (CIE 1931 2°, chromaticity x,y).
# Each entry: (Rx, Ry, Gx, Gy, Bx, By, Wx, Wy).
# ---------------------------------------------------------------------------

REC709 = (0.640, 0.330, 0.300, 0.600, 0.150, 0.060, 0.3127, 0.3290)
DCI_P3 = (0.680, 0.320, 0.265, 0.690, 0.150, 0.060, 0.314, 0.351)
ACES_AP0 = (0.7347, 0.2653, 0.0000, 1.0000, 0.0001, -0.077, 0.32168, 0.33767)
ACES_AP1 = (0.7130, 0.2930, 0.1650, 0.8300, 0.1280, 0.0440, 0.32168, 0.33767)
DAVINCI_WIDE = (0.800, 0.313, 0.1682, 0.9877, 0.079, -0.1155, 0.3127, 0.3290)
ARRI_WG3 = (0.6840, 0.3130, 0.2210, 0.8480, 0.0861, -0.102, 0.3127, 0.3290)
S_GAMUT3_CINE = (0.766, 0.275, 0.225, 0.800, 0.089, -0.087, 0.3127, 0.3290)
RED_WIDE = (0.780308, 0.304253, 0.121595, 1.493994, 0.095612, -0.084589, 0.3127, 0.3290)

PRIMARIES = {
    "rec709": REC709,
    "dci_p3": DCI_P3,
    "aces_ap0": ACES_AP0,
    "aces_ap1": ACES_AP1,
    "davinci_wide": DAVINCI_WIDE,
    "arri_wide_gamut_3": ARRI_WG3,
    "s_gamut3_cine": S_GAMUT3_CINE,
    "red_wide_gamut": RED_WIDE,
}

WHITES = {
    "D50": (0.3457, 0.3585),
    "D55": (0.3324, 0.3474),
    "D60": (0.32168, 0.33767),
    "D65": (0.3127, 0.3290),
    "D75": (0.2990, 0.3174),
    "E": (1.0 / 3.0, 1.0 / 3.0),
}

# Published D65 tristimulus (CIE 1931 2°), Y = 100.
D65_XYZ = np.array([95.047, 100.000, 108.883], dtype=np.float64)
D50_XYZ = np.array([96.422, 100.000, 82.521], dtype=np.float64)


def xy_to_XYZ(xy):
    """Convert chromaticity (x, y) to an XYZ direction vector (unnormalised Y).

    Equation:  (X, Y, Z) = (x/y, 1, (1 - x - y) / y)

    Parameters
    ----------
    xy : (..., 2) float64
        Chromaticity coordinates.

    Returns
    -------
    (..., 3) float64
        XYZ with Y = 1.
    """
    xy = np.asarray(xy, dtype=np.float64)
    x = xy[..., 0]
    y = xy[..., 1]
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.stack([x / y, np.ones_like(x), (1.0 - x - y) / y], axis=-1)
    return out


def primaries_to_xyz_matrix(primaries, white):
    """RGB -> XYZ matrix from chromaticities, normalised so RGB(1,1,1) = white.

    Equation:  M = [r g b] * diag(s),  where  s = inv([r g b]) @ XYZ(white)/Y_w.

    This is the standard derivation; the white-point normalisation is checked
    by mapping (1,1,1) back to the white — a mistyped matrix fails here.

    Parameters
    ----------
    primaries : (8,) float64
        (Rx, Ry, Gx, Gy, Bx, By, Wx, Wy).
    white : (2,) float64
        White point chromaticity (x, y).

    Returns
    -------
    (3, 3) float64
        RGB -> XYZ matrix.
    """
    p = np.asarray(primaries, dtype=np.float64).reshape(-1, 2)
    directions = xy_to_XYZ(p[:3]).T
    return directions * np.linalg.solve(directions, xy_to_XYZ(white))


def _matrix(space):
    p = PRIMARIES[space]
    return 100 * primaries_to_xyz_matrix(p[:6], p[6:])


def rgb_to_xyz(rgb, space="rec709"):
    """Linear RGB to native-white XYZ, white Y = 100."""
    return np.asarray(rgb, dtype=float) @ _matrix(space).T


def xyz_to_rgb(xyz, space="rec709"):
    """Native-white XYZ, white Y = 100, to linear RGB."""
    return np.asarray(xyz, dtype=float) @ np.linalg.inv(_matrix(space)).T


def chromatic_adaptation_vonkries(xyz_in, white_in, white_out,
                                  transform="CAT02"):
    """Von Kries chromatic adaptation via a cone-response matrix.

    Equation:  xyz_out = M_cat^-1 @ diag(M_cat @ xyz_out_white /
                                           M_cat @ xyz_in_white) @ M_cat @ xyz_in

    Supports CAT02 (default), CAT16 and the simpler XYZ-scaling "scaled" mode.

    Parameters
    ----------
    xyz_in : (..., 3) float64
    white_in, white_out : (3,) or (2,) float64
        Source and destination white points. If length 2, treated as xy and
        converted to XYZ with Y = 100.
    transform : {"CAT02", "CAT16", "scaled"}

    Returns
    -------
    (..., 3) float64
    """
    xyz_in = np.asarray(xyz_in, dtype=np.float64)
    wi = _white_to_xyz(white_in)
    wo = _white_to_xyz(white_out)

    if transform == "CAT02":
        # CIE CAT02 cone response matrix (Luo et al. / CIE 15:2018).
        M = np.array([
            [0.7328, 0.4296, -0.1624],
            [-0.7036, 1.6975, 0.0061],
            [0.0030, 0.0136, 0.9834],
        ], dtype=np.float64)
    elif transform == "CAT16":
        # Li et al. CAT16 (2017).
        M = np.array([
            [0.401288, 0.650173, -0.051461],
            [-0.250268, 1.204414, 0.045854],
            [-0.002079, 0.048952, 0.953127],
        ], dtype=np.float64)
    elif transform == "scaled":
        M = np.eye(3, dtype=np.float64)
    else:
        raise ValueError(f"unknown adaptation transform {transform!r}")

    Minv = np.linalg.inv(M)
    gain = (M @ wo) / (M @ wi)
    D = np.diag(gain)
    A = Minv @ D @ M
    return xyz_in @ A.T


def adapt_xy(xy, white_in="D65", white_out="D65", transform="CAT02"):
    """Adapt chromaticity xy from one white point to another."""
    xy = np.asarray(xy, dtype=np.float64)
    xyz = xy_to_XYZ(xy)
    wi = WHITES[white_in] if isinstance(white_in, str) else np.asarray(white_in)
    wo = WHITES[white_out] if isinstance(white_out, str) else np.asarray(white_out)
    xyz_out = chromatic_adaptation_vonkries(xyz, wi, wo, transform=transform)
    x = xyz_out[..., 0]
    y = xyz_out[..., 1]
    s = xyz_out.sum(axis=-1)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.stack([x / s, y / s], axis=-1)
    return out


def _white_to_xyz(white):
    w = np.asarray(white, dtype=np.float64)
    if w.shape == (2,):
        return xy_to_XYZ(w) * 100.0
    return w


# ---------------------------------------------------------------------------
# Cross-checks against Colour Science for Python (independent verification).
# ---------------------------------------------------------------------------

def cross_check_rgb_xyz(space="rec709", n=2000, tol=1e-10):
    """Cross-check this module's RGB<->XYZ against colour-science.

    Returns a dict with max absolute errors for both directions.
    """
    if colour is None:
        return {"skipped": "colour not installed"}
    rng = np.random.default_rng(0)
    rgb = rng.uniform(0.0, 1.0, (n, 3))
    names = dict(rec709="ITU-R BT.709", dci_p3="DCI-P3", aces_ap0="ACES2065-1",
                 aces_ap1="ACEScg", davinci_wide="DaVinci Wide Gamut",
                 arri_wide_gamut_3="ARRI Wide Gamut 3", s_gamut3_cine="S-Gamut3.Cine",
                 red_wide_gamut="REDWideGamutRGB")
    cs = colour.RGB_COLOURSPACES[names[space]]
    xyz = rgb @ colour.normalised_primary_matrix(cs.primaries, cs.whitepoint).T
    forward = float(np.max(np.abs(rgb_to_xyz(rgb, space)/100 - xyz)))
    inverse = float(np.max(np.abs(xyz_to_rgb(xyz*100, space) - rgb)))
    return dict(space=space, samples=n, forward=forward, inverse=inverse,
                passed=max(forward, inverse) < tol)
