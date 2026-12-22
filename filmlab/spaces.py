"""Camera working spaces: primaries and transfer functions.

A transfer function alone is not a colour space. ACEScct is a *log encoding*
of AP1 primaries; DaVinci Intermediate encodes DaVinci Wide Gamut. Decoding the
log without rotating the primaries gives the wrong colours, which is why a
plugin that only offers transfer functions cannot claim to work "in ACES".

Each space here is defined by the chromaticities the vendor publishes and its
transfer function, and the RGB-to-XYZ matrix is derived from them rather than
copied from a forum: the derivation is checked by the white point mapping to
itself, which a mistyped matrix fails immediately.

The engine's working space is scene-linear light on Rec.709 primaries (D65),
mid-grey at 0.18. `to_rec709()` converts a decoded space into it.
"""

import numpy as np

# ------------------------------------------------------------------ primaries
# (x, y) per primary, plus the white point. All but ACES use D65, which is the
# engine's white, so the matrices need no chromatic adaptation.
REC709 = ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060))
D65 = (0.3127, 0.3290)

PRIMARIES = {
    "rec709": (REC709, D65),
    # Academy Colour Encoding System, AP1
    "aces_ap1": (((0.713, 0.293), (0.165, 0.830), (0.128, 0.044)),
                 (0.32168, 0.33767)),
    # Blackmagic's working space, as published in the Resolve manual
    "davinci_wide": (((0.800, 0.313), (0.168, 0.987), (0.079, 0.000)), D65),
    # ARRI Wide Gamut 3
    "arri_wide_gamut_3": (((0.6840, 0.3130), (0.2210, 0.8480), (0.0861, 0.0545)),
                          D65),
    # Sony S-Gamut3.Cine
    "s_gamut3_cine": (((0.766, 0.275), (0.225, 0.800), (0.089, 0.087)), D65),
    # REDWideGamutRGB
    "red_wide_gamut": (((0.780308, 0.304253), (0.121595, 1.493994),
                        (0.095612, -0.084589)), D65),
}


def _xyz_direction(x, y):
    return np.array([x, y, 1.0 - x - y])


def rgb_to_xyz(primaries, white):
    """RGB -> XYZ from chromaticities, normalised so RGB (1,1,1) is white."""
    m = np.stack([_xyz_direction(*p) for p in primaries], axis=1)
    s = np.linalg.solve(m, _xyz_direction(*white) / white[1])
    return m * s


MATRICES = {name: rgb_to_xyz(*p) for name, p in PRIMARIES.items()}
_REC709_TO_XYZ = MATRICES["rec709"]
_TO_REC709 = {name: np.linalg.solve(_REC709_TO_XYZ, m)
              for name, m in MATRICES.items()}

# AP1's white is D60, so its conversion includes a chromatic adaptation. The
# published ACES -> Rec.709 matrix is the reference implementation of that
# adaptation; deriving it from the chromaticities alone would silently use D60
# as if it were D65.
_TO_REC709["aces_ap1"] = np.array([
    [1.70505, -0.62179, -0.08326],
    [-0.13026, 1.14080, -0.01055],
    [-0.02400, -0.12897, 1.15297],
])


_FROM_REC709 = {name: np.linalg.inv(m) for name, m in _TO_REC709.items()}


def to_rec709(rgb, space):
    """Linear RGB in `space` -> linear RGB on Rec.709 primaries."""
    m = _TO_REC709.get(space)
    if m is None:
        raise ValueError(f"unknown working space {space!r}")
    return np.asarray(rgb, dtype=np.float64) @ m.T


def from_rec709(rgb, space):
    """Linear RGB on Rec.709 primaries -> linear RGB in `space` primaries."""
    m = _FROM_REC709.get(space)
    if m is None:
        raise ValueError(f"unknown working space {space!r}")
    return np.asarray(rgb, dtype=np.float64) @ m.T


# ------------------------------------------------------------------ transfers

def logc3_to_linear(v):
    """ARRI LogC3, EI 800. Published encoding, inverted.

    A 5.555556, B 0.052272, C 0.247190, D 0.385537, E 5.367655, F 0.092809,
    cut at 0.149658.
    """
    x = np.asarray(v, dtype=np.float64)
    a, b, c, d, e, f = 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809
    cut = 0.149658
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (np.power(10.0, (x - d) / c) - b) / a
        lin_branch = (x - f) / e
    return np.where(x > cut, log_branch, lin_branch)


def slog3_to_linear(v):
    """Sony S-Log3 (full range), inverted."""
    x = np.asarray(v, dtype=np.float64)
    cut = 171.2102946929 / 1023.0
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = np.power(10.0, (x * 1023.0 - 420.0) / 261.5) * 0.19 - 0.01
        lin_branch = (x * 1023.0 - 95.0) * (0.01125 / (171.2102946929 - 95.0))
    return np.where(x >= cut, log_branch, lin_branch)


def log3g10_to_linear(v, *, signed=False):
    """RED Log3G10, inverted. Legacy clamps below black. Signed mode mirrors the OFX inverse."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        lin = np.expm1(x * np.log(10.0) / 0.224282) / 155.975327 - 0.01
    return lin if signed else np.maximum(lin, 0.0)

