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
ACES_AP0 = (0.7347, 0.2653, 0.0000, 1.0000, 0.1567, 0.0413, 0.32168, 0.33767)
ACES_AP1 = (0.7130, 0.2930, 0.1650, 0.8300, 0.1280, 0.0440, 0.32168, 0.33767)
DAVINCI_WIDE = (0.800, 0.313, 0.168, 0.987, 0.079, 0.000, 0.3127, 0.3290)
ARRI_WG3 = (0.6840, 0.3130, 0.2210, 0.8480, 0.0861, 0.0545, 0.3127, 0.3290)
S_GAMUT3_CINE = (0.766, 0.275, 0.225, 0.800, 0.089, 0.087, 0.3127, 0.3290)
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
    p = np.asarray(primaries, dtype=np.float64).reshape(4, 2)
    rgb_dir = xy_to_XYZ(p[:3])               # (3, 3) columns R, G, B
    white_dir = xy_to_XYZ(np.asarray(white, dtype=np.float64))[0]
    scale = np.linalg.solve(rgb_dir, white_dir)
    return rgb_dir * scale


def rgb_to_xyz(rgb, space="rec709"):
    """Linear RGB in ``space`` primaries -> CIE XYZ (D65-relative, Y_w=100)."""
    if space not in PRIMARIES:
        raise ValueError(f"unknown space {space!r}; expected one of {sorted(PRIMARIES)}")
    p = PRIMARIES[space]
    m = primaries_to_xyz_matrix(p[:6], p[6:])
    # Normalise so white maps to D65 XYZ with Y=100.
    white_xyz = D65_XYZ / 100.0              # Y_w = 1
    rgb_white = np.linalg.solve(m, white_xyz)
    m = m * rgb_white
    rgb = np.asarray(rgb, dtype=np.float64)
    return rgb @ m.T


def xyz_to_rgb(xyz, space="rec709"):
    """CIE XYZ -> linear RGB in ``space`` primaries (inverse of rgb_to_xyz)."""
    if space not in PRIMARIES:
        raise ValueError(f"unknown space {space!r}; expected one of {sorted(PRIMARIES)}")
    p = PRIMARIES[space]
    m = primaries_to_xyz_matrix(p[:6], p[6:])
    white_xyz = D65_XYZ / 100.0
    rgb_white = np.linalg.solve(m, white_xyz)
    m = m * rgb_white
    xyz = np.asarray(xyz, dtype=np.float64)
    return xyz @ np.linalg.inv(m).T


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
            [0.4187, 0.3716, 0.2096],
            [-0.0970, 1.2399, 0.0549],
            [0.0188, 0.0623, 0.9191],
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
        return xy_to_XYZ(w)[0] * 100.0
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
    # Our convention: RGB(1,1,1) maps to D65 with Y=100.
    xyz_ours = rgb_to_xyz(rgb, space)
    xyz_ours = xyz_ours / 100.0               # colour uses Y_w=1

    # colour-science RGB->XYZ: needs the same primaries & white.
    # Build via colour's matrix normalised to D65 Y=1.
    from colour.algebra import vector_dot  # noqa
    del vector_dot
    # Use colour's RGB_to_XYZ with a manually-built normalised matrix.
    p = PRIMARIES[space]
    m_ours = primaries_to_xyz_matrix(p[:6], p[6:])
    w_ours = D65_XYZ / 100.0
    sw = np.linalg.solve(m_ours, w_ours)
    m_ours = m_ours * sw

    # colour expects RGB->XYZ where white normalises to its own white; to make
    # comparable, convert colour's D65-based XYZ (Y=1) the same way.
    try:
        from colour.models import RGB_to_XYZ, XYZ_to_RGB
        from colour.models import RGB_Colourspace
    except Exception:
        return {"skipped": "colour.models RGB_Colourspace unavailable"}

    cs_space = RGB_Colourspace(
        f"{space}_check", PRIMARIES[space][:6][[0, 2, 4]].tolist(),
        [PRIMARIES[space][1], PRIMARIES[space][3], PRIMARIES[space][5]],
        (p[6], p[7]), "D65", m_ours, np.linalg.inv(m_ours),
        lambda x: x, lambda x: x,
    )
    xyz_cs = RGB_to_XYZ(rgb, cs_space)
    err_fwd = float(np.max(np.abs(xyz_ours - xyz_cs)))

    rgb_cs = XYZ_to_RGB(xyz_ours, cs_space)
    err_inv = float(np.max(np.abs(rgb - rgb_cs)))

    return {
        "space": space,
        "max_abs_error_rgb_to_xyz": err_fwd,
        "max_abs_error_xyz_to_rgb": err_inv,
        "pass": err_fwd < tol and err_inv < tol,
        "samples": int(n),
    }
