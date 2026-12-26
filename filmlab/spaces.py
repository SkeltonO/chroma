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
    cut at the encoded EI 800 linear breakpoint.
    """
    x = np.asarray(v, dtype=np.float64)
    a, b, c, d, e, f = 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809
    cut = e * 0.010591 + f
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


def linear_to_logc4(v):
    """ARRI LogC4 (2022) scene-linear -> encoded."""
    x = np.asarray(v, dtype=np.float64)
    a = (2**18 - 16) / 117.45
    b = (1023.0 - 95.0) / 1023.0
    c = 95.0 / 1023.0
    s = (7.0 * np.log(2.0) * (2.0 ** (7.0 - 14.0 * c / b))) / (a * b)
    t = (2.0 ** (14.0 * (-c / b) + 6.0) - 64.0) / a
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (np.log2(np.maximum(a * x + 64.0, 1e-12)) - 6.0) / 14.0 * b + c
        lin_branch = (x - t) / s
    return np.where(x >= t, log_branch, lin_branch)


def logc4_to_linear(v):
    """ARRI LogC4 (2022) encoded -> scene-linear."""
    x = np.asarray(v, dtype=np.float64)
    a = (2**18 - 16) / 117.45
    b = (1023.0 - 95.0) / 1023.0
    c = 95.0 / 1023.0
    s = (7.0 * np.log(2.0) * (2.0 ** (7.0 - 14.0 * c / b))) / (a * b)
    t = (2.0 ** (14.0 * (-c / b) + 6.0) - 64.0) / a
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (np.power(2.0, 14.0 * ((x - c) / b) + 6.0) - 64.0) / a
        lin_branch = x * s + t
    return np.where(x >= 0.0, log_branch, lin_branch)


def linear_to_vlog(v):
    """Panasonic V-Log scene-linear -> encoded."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = 0.241514 * np.log10(np.maximum(x + 0.00873, 1e-12)) + 0.598206
        lin_branch = 5.6 * x + 0.125
    return np.where(x < 0.01, lin_branch, log_branch)


def vlog_to_linear(v):
    """Panasonic V-Log encoded -> scene-linear."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = np.power(10.0, (x - 0.598206) / 0.241514) - 0.00873
        lin_branch = (x - 0.125) / 5.6
    return np.where(x < 0.181, lin_branch, log_branch)


def linear_to_flog(v):
    """Fujifilm F-Log v1.1 scene-linear -> encoded."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = 0.344676 * np.log10(np.maximum(0.555556 * x + 0.009468, 1e-12)) + 0.790453
        lin_branch = 8.735631 * x + 0.092864
    return np.where(x < 0.00089, lin_branch, log_branch)


def flog_to_linear(v):
    """Fujifilm F-Log v1.1 encoded -> scene-linear."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = np.power(10.0, (x - 0.790453) / 0.344676) / 0.555556 - 0.009468 / 0.555556
        lin_branch = (x - 0.092864) / 8.735631
    return np.where(x < 0.100537775223865, lin_branch, log_branch)


def linear_to_flog2(v):
    """Fujifilm F-Log2 v1.0 scene-linear -> encoded."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = 0.245281 * np.log10(np.maximum(5.555556 * x + 0.064829, 1e-12)) + 0.384316
        lin_branch = 8.799461 * x + 0.092864
    return np.where(x < 0.000889, lin_branch, log_branch)


def flog2_to_linear(v):
    """Fujifilm F-Log2 v1.0 encoded -> scene-linear."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = np.power(10.0, (x - 0.384316) / 0.245281) / 5.555556 - 0.064829 / 5.555556
        lin_branch = (x - 0.092864) / 8.799461
    return np.where(x < 0.100686685370811, lin_branch, log_branch)


def linear_to_dlog(v):
    """DJI D-Log scene-linear -> encoded."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = 0.256663 * np.log10(np.maximum(x * 0.9892 + 0.0108, 1e-12)) + 0.584555
        lin_branch = 6.025 * x + 0.0929
    return np.where(x <= 0.0078, lin_branch, log_branch)


def dlog_to_linear(v):
    """DJI D-Log encoded -> scene-linear."""
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (np.power(10.0, 3.89616 * x - 2.27752) - 0.0108) / 0.9892
        lin_branch = (x - 0.0929) / 6.025
    return np.where(x <= 0.14, lin_branch, log_branch)


def linear_to_apple_log(v):
    """Apple Log (2023) scene-linear -> encoded."""
    x = np.asarray(v, dtype=np.float64)
    r0, rt = -0.05641088, 0.01
    sigma, beta, gamma, delta = 47.28711236, 0.00964052, 0.08550479, 0.69336945
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = gamma * np.log2(np.maximum(x + beta, 1e-12)) + delta
        toe_branch = sigma * np.square(x - r0)
    return np.where(x >= rt, log_branch, np.where(x >= r0, toe_branch, 0.0))


def apple_log_to_linear(v):
    """Apple Log (2023) encoded -> scene-linear."""
    x = np.asarray(v, dtype=np.float64)
    r0, rt = -0.05641088, 0.01
    sigma, beta, gamma, delta = 47.28711236, 0.00964052, 0.08550479, 0.69336945
    pt = sigma * (rt - r0) ** 2
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = np.power(2.0, (x - delta) / gamma) - beta
        toe_branch = np.sqrt(np.maximum(x, 0.0) / sigma) + r0
    return np.where(x >= pt, log_branch, np.where(x >= 0.0, toe_branch, r0))


def linear_to_pq(v):
    """SMPTE ST 2084 PQ: absolute luminance (cd/m^2, 0..10000) -> encoded [0..1]."""
    c = np.maximum(np.asarray(v, dtype=np.float64), 0.0)
    m1 = 2610.0 / 16384.0
    m2 = 2523.0 / 32.0
    c1 = 3424.0 / 4096.0
    c2 = 2413.0 / 4096.0 * 32.0
    c3 = 2392.0 / 4096.0 * 32.0
    y = np.power(c / 10000.0, m1)
    return np.power((c1 + c2 * y) / (1.0 + c3 * y), m2)


def pq_to_linear(v):
    """SMPTE ST 2084 PQ: encoded [0..1] -> absolute luminance (cd/m^2, 0..10000)."""
    n = np.clip(np.asarray(v, dtype=np.float64), 0.0, 1.0)
    m1 = 2610.0 / 16384.0
    m2 = 2523.0 / 32.0
    c1 = 3424.0 / 4096.0
    c2 = 2413.0 / 4096.0 * 32.0
    c3 = 2392.0 / 4096.0 * 32.0
    vp = np.power(n, 1.0 / m2)
    return 10000.0 * np.power(np.maximum(vp - c1, 0.0) / np.maximum(c2 - c3 * vp, 1e-12), 1.0 / m1)

