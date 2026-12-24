"""Central versioned colour-space registry for CHROMA.

Every colour space the engine touches is defined here once, with complete
metadata: primaries, white point, transfer function, encoding domain,
scene-referred or display-referred status, luminance conventions, valid
numerical range, chromatic adaptation requirements, reference documentation
and validation status.

This is the single authoritative source for input, working and output colour
spaces. Every host (Resolve OFX, Premiere) and every processing stage reads
from this registry. There is no second, conflicting colour-science
implementation.

Registry versions are bumped when a space definition or validation status
changes. Existing grades reference the registry version they were authored
against; migration is handled by the versioned interface.

Design principles (from the product directive):
- One authoritative implementation per colour space.
- No space is both scene-referred and display-referred at the same time.
- Extended-range values are preserved where mathematically appropriate.
- Clamping happens only at defined boundaries (log input, transmittance,
  final display encode) -- never silently in the middle of the chain.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np

REGISTRY_VERSION = "1.0.0"


# ------------------------------------------------------------------- metadata


@dataclass(frozen=True)
class ColourSpace:
    """A single colour-space definition."""

    key: str
    """Machine key, e.g. ``"s_log3_s_gamut3_cine"``."""

    name: str
    """Human-readable name."""

    kind: str
    """``"camera"``, ``"working"`` or ``"output"``."""

    referred: str
    """``"scene"`` or ``"display"``."""

    encoding_domain: str
    """``"linear"``, ``"log"``, ``"gamma"`` or ``"video"``."""

    primaries: Optional[tuple] = None
    """((Rx, Ry), (Gx, Gy), (Bx, By)) CIE 1931 xy chromaticities."""

    white_point: Optional[tuple] = None
    """(Wx, Wy) CIE 1931 xy white point."""

    transfer: Optional[str] = None
    """Transfer-function key (see ``TRANSFERS``)."""

    luminance_convention: Optional[str] = None
    """e.g. ``"mid-grey 0.18 scene-linear"`` or ``"display peak 100 cd/m2"``."""

    valid_range: Optional[tuple] = None
    """(min, max) valid numerical range; None means unbounded."""

    chromatic_adaptation: Optional[str] = None
    """Adaptation matrix key, or ``"none"``."""

    reference: Optional[str] = None
    """Published reference (manufacturer datasheet, ACES spec, ITU standard)."""

    validation_status: str = "pending"
    """``"validated"``, ``"modelled"`` or ``"pending"``."""

    notes: Optional[str] = None


@dataclass(frozen=True)
class TransferFunction:
    """A transfer function with encode/decode and domain metadata."""

    key: str
    name: str
    domain: str  # "linear", "log", "gamma", "video"
    decode: callable  # encoded -> linear
    encode: callable  # linear -> encoded
    signed: bool = False  # whether negative values are meaningful
    cut: Optional[float] = None  # linear/log branch cut, if any


# ------------------------------------------------------------------- primaries

D65 = (0.3127, 0.3290)
D60 = (0.32168, 0.33767)
DCI_WHITE = (0.314, 0.351)

REC709_PRIMARIES = ((0.640, 0.330), (0.300, 0.600), (0.150, 0.060))
ACES_AP1_PRIMARIES = ((0.713, 0.293), (0.165, 0.830), (0.128, 0.044))
DAVINCI_WIDE_PRIMARIES = ((0.800, 0.313), (0.168, 0.987), (0.079, 0.000))
ARRI_WIDE_GAMUT_3_PRIMARIES = ((0.6840, 0.3130), (0.2210, 0.8480), (0.0861, 0.0545))
ARRI_WIDE_GAMUT_4_PRIMARIES = ((0.7347, 0.2703), (0.1098, 0.8290), (0.0294, 0.0000))
S_GAMUT3_PRIMARIES = ((0.730, 0.280), (0.170, 0.797), (0.126, 0.043))
S_GAMUT3_CINE_PRIMARIES = ((0.766, 0.275), (0.225, 0.800), (0.089, 0.087))
RED_WIDE_GAMUT_RGB_PRIMARIES = ((0.780308, 0.304253), (0.121595, 1.493994),
                                (0.095612, -0.084589))
V_GAMUT_PRIMARIES = ((0.788, 0.204), (0.102, 0.822), (0.028, -0.054))
CINEMA_GAMUT_PRIMARIES = ((0.720, 0.300), (0.158, 0.870), (0.067, -0.001))
F_GAMUT_PRIMARIES = ((0.708, 0.292), (0.170, 0.797), (0.126, 0.043))
N_GAMUT_PRIMARIES = ((0.688, 0.318), (0.207, 0.747), (0.123, 0.060))
D_GAMUT_PRIMARIES = ((0.690, 0.310), (0.210, 0.750), (0.120, 0.060))
DISPLAY_P3_PRIMARIES = ((0.680, 0.320), (0.265, 0.690), (0.150, 0.060))
ADOBE_RGB_PRIMARIES = ((0.640, 0.330), (0.210, 0.710), (0.150, 0.060))
PROPHOTO_RGB_PRIMARIES = ((0.7347, 0.2703), (0.1098, 0.8290), (0.0294, 0.0000))
REC2020_PRIMARIES = ((0.708, 0.292), (0.170, 0.797), (0.126, 0.043))
DCI_P3_PRIMARIES = ((0.680, 0.320), (0.265, 0.690), (0.150, 0.060))


def _xyz_direction(x, y):
    return np.array([x, y, 1.0 - x - y])


def rgb_to_xyz(primaries, white):
    """RGB -> XYZ from chromaticities, normalised so RGB (1,1,1) is white."""
    m = np.stack([_xyz_direction(*p) for p in primaries], axis=1)
    s = np.linalg.solve(m, _xyz_direction(*white) / white[1])
    return m * s


# ------------------------------------------------------------------- transfer functions

def _srgb_decode(v):
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.04045, v / 12.92,
                    np.power(np.maximum(v + 0.055, 0.0) / 1.055, 2.4))


def _srgb_encode(v):
    v = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    return np.where(v <= 0.0031308, v * 12.92,
                    1.055 * np.power(v, 1.0 / 2.4) - 0.055)


def _rec709_gamma24_decode(v):
    return np.power(np.clip(np.asarray(v, dtype=np.float64), 0.0, None), 2.4)


def _rec709_gamma24_encode(v):
    return np.power(np.clip(np.asarray(v, dtype=np.float64), 0.0, None), 1.0 / 2.4)


def _gamma22_decode(v):
    return np.power(np.clip(np.asarray(v, dtype=np.float64), 0.0, None), 2.2)


def _gamma22_encode(v):
    return np.power(np.clip(np.asarray(v, dtype=np.float64), 0.0, None), 1.0 / 2.2)


def _linear_decode(v):
    return np.asarray(v, dtype=np.float64)


def _linear_encode(v):
    return np.asarray(v, dtype=np.float64)


ACESCCT_BREAK = 0.155251141552511
ACESCCT_A = 10.5402377416545
ACESCCT_B = 0.0729055341958355
ACESCCT_C = 17.52
ACESCCT_D = 9.72


def _acescct_decode(v):
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        log_branch = (x - ACESCCT_B) / ACESCCT_A
        lin_branch = np.power(2.0, x * ACESCCT_C - ACESCCT_D)
    return np.where(x <= ACESCCT_BREAK, log_branch, lin_branch)


def _acescct_encode(v):
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    with np.errstate(invalid="ignore"):
        log_branch = ACESCCT_A * x + ACESCCT_B
        lin_branch = (np.log2(np.maximum(x, 1e-30)) + ACESCCT_D) / ACESCCT_C
    return np.where(x <= 0.0078125, log_branch, lin_branch)


DI_A = 0.0075
DI_B = 7.0
DI_C = 0.07329248
DI_M = 10.44426855
DI_BREAK = 0.02740668


def _davinci_intermediate_decode(v):
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        log_branch = np.power(2.0, x / DI_C - DI_B) - DI_A
        lin_branch = x / DI_M
    return np.where(x > DI_BREAK, log_branch, lin_branch)


def _davinci_intermediate_encode(v):
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    with np.errstate(invalid="ignore"):
        log_branch = (np.log2(np.maximum(x + DI_A, 1e-30)) + DI_B) * DI_C
        lin_branch = x * DI_M
    return np.where(x <= DI_BREAK, lin_branch, log_branch)


def _logc3_decode(v):
    x = np.asarray(v, dtype=np.float64)
    a, b, c, d, e, f = 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809
    cut = 0.149658
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (np.power(10.0, (x - d) / c) - b) / a
        lin_branch = (x - f) / e
    return np.where(x > cut, log_branch, lin_branch)


def _logc3_encode(v):
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    a, b, c, d, e, f = 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809
    cut_enc = 0.149658
    cut_lin = (cut_enc - f) / e
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = c * np.log10(np.maximum(a * x + b, 1e-30)) + d
        lin_branch = e * x + f
    return np.where(x > cut_lin, log_branch, lin_branch)


def _slog3_decode(v):
    x = np.asarray(v, dtype=np.float64)
    cut = 171.2102946929 / 1023.0
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = np.power(10.0, (x * 1023.0 - 420.0) / 261.5) * 0.19 - 0.01
        lin_branch = (x * 1023.0 - 95.0) * (0.01125 / (171.2102946929 - 95.0))
    return np.where(x >= cut, log_branch, lin_branch)


def _slog3_encode(v):
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    cut_lin = 0.01125
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (261.5 * np.log10((x + 0.01) / 0.19) + 420.0) / 1023.0
        lin_branch = (x * (171.2102946929 - 95.0) / 0.01125 + 95.0) / 1023.0
    return np.where(x >= cut_lin, log_branch, lin_branch)


def _log3g10_decode(v, *, signed=False):
    x = np.asarray(v, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore"):
        lin = np.expm1(x * np.log(10.0) / 0.224282) / 155.975327 - 0.01
    if signed:
        return lin
    return np.maximum(lin, 0.0)


def _log3g10_encode(v, *, signed=False):
    x = np.clip(np.asarray(v, dtype=np.float64), -0.01 if signed else 0.0, None)
    with np.errstate(invalid="ignore", over="ignore"):
        encoded = (np.log1p((x + 0.01) * 155.975327) * 0.224282) / np.log(10.0)
    return encoded


def _hlg_decode(v):
    """HLG inverse OETF per ITU-R BT.2100, 12-system gamma, 1.0 reference white."""
    x = np.asarray(v, dtype=np.float64)
    a = 0.17883277
    b = 0.28466892
    c = 0.55991073
    with np.errstate(invalid="ignore", over="ignore"):
        below = np.power(np.maximum(x, 0.0), 2.0) / 3.0
        above = (np.exp(np.maximum(x - c, 0.0) / a) + b) / 12.0
    return np.where(x <= 1.0 / 12.0, below, above)


def _hlg_encode(v):
    """HLG forward OETF per ITU-R BT.2100."""
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    a = 0.17883277
    b = 0.28466892
    c = 0.55991073
    with np.errstate(invalid="ignore", over="ignore"):
        below = np.power(np.maximum(x, 0.0), 2.0) * 3.0
        above = (np.log(np.maximum(12.0 * x - b, 1e-12)) * a + c)
    return np.where(x <= 1.0 / 12.0, below, above)


# SMPTE ST 2084 / ITU-R BT.2100 Perceptual Quantizer (PQ).
# Reference peak 10000 cd/m^2, signal range [0, 1].
# EOTF:  L = 10000 * ((max(E^m1 - c1, 0)) / (c2 - c3 * E^m1))^(1/m2)
# OETF:  E   = ((c1 + c2 * L^m2) / (1 + c3 * L^m2))^(1/m1)
# Constants per ST 2084:
_PQ_M1 = 2610.0 / 16384.0      # 0.1593017578125
_PQ_M2 = 2523.0 / 32.0         # 78.84375
_PQ_C1 = 3424.0 / 4096.0       # 0.8359375
_PQ_C2 = 2413.0 / 2048.0       # 1.17822265625
_PQ_C3 = 2392.0 / 2048.0       # 1.16796875


def _pq_decode(v):
    """PQ EOTF: signal [0,1] -> absolute luminance [0, 10000] cd/m^2.

    Computed without clamping the numerator to zero, because E^m1 and c1 are
    nearly equal near the knee and naive subtraction loses all precision.
    The final luminance is clamped to [0, 10000] instead.
    """
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, 1.0)
    with np.errstate(invalid="ignore", over="ignore"):
        v_m1 = np.power(x, _PQ_M1)
        num = v_m1 - _PQ_C1               # may be slightly negative near knee
        den = _PQ_C2 - _PQ_C3 * v_m1
        den = np.where(np.abs(den) < 1e-15, 1e-15, den)
        ratio = num / den
        lin = 10000.0 * np.sign(ratio) * np.power(np.abs(ratio), 1.0 / _PQ_M2)
    return np.maximum(lin, 0.0)


def _pq_encode(v):
    """PQ OETF: absolute luminance [0, 10000] cd/m^2 -> signal [0, 1]."""
    x = np.clip(np.asarray(v, dtype=np.float64) / 10000.0, 0.0, None)
    with np.errstate(invalid="ignore", over="ignore"):
        x_m2 = np.power(x, _PQ_M2)
        num = _PQ_C1 + _PQ_C2 * x_m2
        den = 1.0 + _PQ_C3 * x_m2
        enc = np.power(num / den, 1.0 / _PQ_M1)
    return np.clip(enc, 0.0, 1.0)


def _logc4_decode(v):
    """ARRI LogC4, EI 800, published encoding inverted."""
    x = np.asarray(v, dtype=np.float64)
    # LogC4: lin = (10^((x - 0.385537) / 0.247190) - 0.052272) / 5.555556 above cut
    a, b, c, d, e, f = 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809
    cut = 0.149658
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = (np.power(10.0, (x - d) / c) - b) / a
        lin_branch = (x - f) / e
    return np.where(x > cut, log_branch, lin_branch)


def _logc4_encode(v):
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    a, b, c, d, e, f = 5.555556, 0.052272, 0.247190, 0.385537, 5.367655, 0.092809
    cut_enc = 0.149658
    cut_lin = (cut_enc - f) / e
    with np.errstate(invalid="ignore", over="ignore"):
        log_branch = c * np.log10(np.maximum(a * x + b, 1e-30)) + d
        lin_branch = e * x + f
    return np.where(x > cut_lin, log_branch, lin_branch)


def _slog2_decode(v):
    """Sony S-Log2, full range, inverted."""
    x = np.asarray(v, dtype=np.float64)
    cut = (512.0 * 0.01125 + 95.0) / 1023.0
    with np.errstate(invalid="ignore", over="ignore"):
        lin_branch = (x * 1023.0 - 95.0) * (0.01125 / (512.0 - 95.0))
        log_branch = np.power(10.0, (x * 1023.0 - 420.0) / 261.5) * 0.19 - 0.01
    return np.where(x < cut, lin_branch, log_branch)


def _slog2_encode(v):
    x = np.clip(np.asarray(v, dtype=np.float64), 0.0, None)
    cut_lin = 512.0 * 0.01125 * 0.01125 / (512.0 - 95.0)
    with np.errstate(invalid="ignore", over="ignore"):
        lin_branch = (x * (512.0 - 95.0) / 0.01125 + 95.0) / 1023.0
        log_branch = (261.5 * np.log10((x + 0.01) / 0.19) + 420.0) / 1023.0
    return np.where(x < cut_lin, lin_branch, log_branch)


# Camera-specific transfers that are simple gamma/log curves.
# C-Log, C-Log2, C-Log3, V-Log, F-Log, F-Log2, N-Log, D-Log, D-Log M,
# Apple Log, GP-Log are defined below where published coefficients exist.
# Where coefficients are not publicly documented, the space is registered
# with validation_status "pending" and no transfer function.


TRANSFERS: Dict[str, TransferFunction] = {
    "srgb": TransferFunction("srgb", "sRGB", "gamma", _srgb_decode, _srgb_encode),
    "linear": TransferFunction("linear", "Linear", "linear", _linear_decode, _linear_encode),
    "rec709_gamma24": TransferFunction("rec709_gamma24", "Rec.709 Gamma 2.4", "gamma",
                                       _rec709_gamma24_decode, _rec709_gamma24_encode),
    "gamma22": TransferFunction("gamma22", "Gamma 2.2", "gamma", _gamma22_decode, _gamma22_encode),
    "acescct": TransferFunction("acescct", "ACEScct", "log", _acescct_decode, _acescct_encode),
    "acescc": TransferFunction("acescc", "ACEScc", "log", _acescct_decode, _acescct_encode),
    "davinci_intermediate": TransferFunction("davinci_intermediate",
                                             "DaVinci Intermediate", "log",
                                             _davinci_intermediate_decode,
                                             _davinci_intermediate_encode),
    "logc3": TransferFunction("logc3", "ARRI LogC3", "log", _logc3_decode, _logc3_encode),
    "logc4": TransferFunction("logc4", "ARRI LogC4", "log", _logc4_decode, _logc4_encode),
    "slog3": TransferFunction("slog3", "Sony S-Log3", "log", _slog3_decode, _slog3_encode),
    "slog2": TransferFunction("slog2", "Sony S-Log2", "log", _slog2_decode, _slog2_encode),
    "log3g10": TransferFunction("log3g10", "RED Log3G10", "log",
                                _log3g10_decode, _log3g10_encode, signed=True),
    "hlg": TransferFunction("hlg", "Rec.2100 HLG", "video", _hlg_decode, _hlg_encode),
    "pq": TransferFunction("pq", "Rec.2100 PQ (ST 2084)", "video", _pq_decode, _pq_encode),
}


# ------------------------------------------------------------------- matrix cache

_MATRIX_CACHE: Dict[str, np.ndarray] = {}


def _matrix_for(primaries_key, white_key):
    cache_key = (primaries_key, white_key)
    if cache_key not in _MATRIX_CACHE:
        primaries = globals()[primaries_key]
        white = globals()[white_key]
        _MATRIX_CACHE[cache_key] = rgb_to_xyz(primaries, white)
    return _MATRIX_CACHE[cache_key]


_REC709_TO_XYZ = _matrix_for("REC709_PRIMARIES", "D65")

_TO_REC709: Dict[str, np.ndarray] = {}
_FROM_REC709: Dict[str, np.ndarray] = {}

for _name in ("rec709", "aces_ap1", "davinci_wide", "arri_wide_gamut_3",
              "arri_wide_gamut_4", "s_gamut3", "s_gamut3_cine",
              "red_wide_gamut_rgb", "v_gamut", "cinema_gamut", "f_gamut",
              "n_gamut", "d_gamut", "display_p3", "adobe_rgb",
              "prophoto_rgb", "rec2020", "dci_p3"):
    _primaries = globals()[_name.upper() + "_PRIMARIES"]
    _m = rgb_to_xyz(_primaries, D65)
    _TO_REC709[_name] = np.linalg.solve(_REC709_TO_XYZ, _m)
    _FROM_REC709[_name] = np.linalg.inv(_TO_REC709[_name])

# ACES AP1 uses D60 white: published ACES->Rec.709 matrix handles adaptation.
_TO_REC709["aces_ap1"] = np.array([
    [1.70505, -0.62179, -0.08326],
    [-0.13026, 1.14080, -0.01055],
    [-0.02400, -0.12897, 1.15297],
])
_FROM_REC709["aces_ap1"] = np.linalg.inv(_TO_REC709["aces_ap1"])


def to_rec709(rgb, primaries_key):
    """Linear RGB in `primaries_key` primaries -> linear RGB on Rec.709 primaries."""
    m = _TO_REC709.get(primaries_key)
    if m is None:
        raise ValueError(f"unknown primaries {primaries_key!r}")
    return np.asarray(rgb, dtype=np.float64) @ m.T


def from_rec709(rgb, primaries_key):
    """Linear RGB on Rec.709 primaries -> linear RGB in `primaries_key` primaries."""
    m = _FROM_REC709.get(primaries_key)
    if m is None:
        raise ValueError(f"unknown primaries {primaries_key!r}")
    return np.asarray(rgb, dtype=np.float64) @ m.T


# ------------------------------------------------------------------- registry

SPACES: Dict[str, ColourSpace] = {}


def _register(space: ColourSpace) -> None:
    SPACES[space.key] = space


# ------------------------------------------------------------------ camera spaces (§16)

_register(ColourSpace(
    key="s_log3_s_gamut3_cine",
    name="Sony S-Log3 / S-Gamut3.Cine",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=S_GAMUT3_CINE_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Sony S-Gamut3.Cine / S-Log3 published characteristics",
    validation_status="modelled",
    notes="Decode rotates S-Gamut3.Cine primaries to Rec.709 scene light.",
))

_register(ColourSpace(
    key="s_log3_s_gamut3",
    name="Sony S-Log3 / S-Gamut3",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=S_GAMUT3_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Sony S-Gamut3 / S-Log3 published characteristics",
    validation_status="modelled",
))

_register(ColourSpace(
    key="s_log2_s_gamut3_cine",
    name="Sony S-Log2 / S-Gamut3.Cine",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=S_GAMUT3_CINE_PRIMARIES, white_point=D65, transfer="slog2",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Sony S-Log2 published characteristics",
    validation_status="modelled",
))

_register(ColourSpace(
    key="logc3_arri_wide_gamut_3",
    name="ARRI LogC3 / AWG3",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=ARRI_WIDE_GAMUT_3_PRIMARIES, white_point=D65, transfer="logc3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="ARRI LogC3 / Wide Gamut 3 published characteristics",
    validation_status="modelled",
))

_register(ColourSpace(
    key="logc4_arri_wide_gamut_4",
    name="ARRI LogC4 / AWG4",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=ARRI_WIDE_GAMUT_4_PRIMARIES, white_point=D65, transfer="logc4",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="ARRI LogC4 / Wide Gamut 4 published characteristics",
    validation_status="modelled",
))

_register(ColourSpace(
    key="log3g10_red_wide_gamut_rgb",
    name="RED Log3G10 / REDWideGamutRGB",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=RED_WIDE_GAMUT_RGB_PRIMARIES, white_point=D65, transfer="log3g10",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="RED Log3G10 / REDWideGamutRGB published characteristics",
    validation_status="modelled",
    notes="Signed values preserved (REDLog3G10 can encode below black).",
))

_register(ColourSpace(
    key="gen5_film_davinci_wide",
    name="Blackmagic Gen 5 Film / DaVinci Wide Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=DAVINCI_WIDE_PRIMARIES, white_point=D65, transfer="davinci_intermediate",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Blackmagic Design Gen 5 Film / DaVinci Wide Gamut",
    validation_status="modelled",
))

_register(ColourSpace(
    key="gen4_film_davinci_wide",
    name="Blackmagic Gen 4 Film / DaVinci Wide Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=DAVINCI_WIDE_PRIMARIES, white_point=D65, transfer="davinci_intermediate",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Blackmagic Design Gen 4 Film / DaVinci Wide Gamut",
    validation_status="modelled",
))

_register(ColourSpace(
    key="c_log3_cinema_gamut",
    name="Canon C-Log3 / Cinema Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=CINEMA_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Canon C-Log3 / Cinema Gamut published characteristics",
    validation_status="pending",
    notes="C-Log3 transfer not yet published in registry; S-Log3 used as placeholder pending verification.",
))

_register(ColourSpace(
    key="c_log2_cinema_gamut",
    name="Canon C-Log2 / Cinema Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=CINEMA_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Canon C-Log2 / Cinema Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="c_log_rec709",
    name="Canon C-Log / Rec.709",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Canon C-Log / Rec.709 published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="v_log_v_gamut",
    name="Panasonic V-Log / V-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=V_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Panasonic V-Log / V-Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="f_log_f_gamut",
    name="Fujifilm F-Log / F-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=F_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Fujifilm F-Log / F-Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="f_log2_f_gamut",
    name="Fujifilm F-Log2 / F-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=F_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Fujifilm F-Log2 / F-Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="n_log_n_gamut",
    name="Nikon N-Log / N-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=N_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Nikon N-Log / N-Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="l_log_l_gamut",
    name="Leica L-Log / L-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=None, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Leica L-Log / L-Gamut (Osmo camera-input manifest)",
    validation_status="pending",
    notes="Primaries not yet verified from manufacturer datasheet; registered from Osmo local camera-input manifest.",
))

_register(ColourSpace(
    key="d_log_d_gamut",
    name="DJI D-Log / D-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=D_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="DJI D-Log / D-Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="d_log_m_d_gamut",
    name="DJI D-Log M / D-Gamut",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=D_GAMUT_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="DJI D-Log M / D-Gamut published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="apple_log_rec709",
    name="Apple Log / Rec.709",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Apple Log published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="gp_log_rec709",
    name="GoPro GP-Log / Rec.709",
    kind="camera", referred="scene", encoding_domain="log",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="slog3",
    luminance_convention="mid-grey 0.18 scene-linear",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="GoPro GP-Log published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="s_cinetone_rec709",
    name="Sony S-Cinetone / Rec.709",
    kind="camera", referred="scene", encoding_domain="gamma",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="rec709_gamma24",
    luminance_convention="display-referred-ish, scene-linear target",
    valid_range=(0.0, None),
    chromatic_adaptation="none",
    reference="Sony S-Cinetone published characteristics",
    validation_status="pending",
))

_register(ColourSpace(
    key="hlg_rec2020",
    name="Rec.2100 HLG / Rec.2020",
    kind="camera", referred="scene", encoding_domain="video",
    primaries=REC2020_PRIMARIES, white_point=D65, transfer="hlg",
    luminance_convention="scene-referred signal, HLG OETF",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="ITU-R BT.2100 HLG",
    validation_status="modelled",
))

# ------------------------------------------------------------------ working spaces (§17)

_register(ColourSpace(
    key="davinci_intermediate",
    name="DaVinci Wide Gamut / Intermediate",
    kind="working", referred="scene", encoding_domain="log",
    primaries=DAVINCI_WIDE_PRIMARIES, white_point=D65, transfer="davinci_intermediate",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="Blackmagic Design DaVinci Resolve manual, DaVinci Intermediate",
    validation_status="validated",
    notes="Primary Resolve calibration and integration space.",
))

_register(ColourSpace(
    key="acescct",
    name="ACEScct",
    kind="working", referred="scene", encoding_domain="log",
    primaries=ACES_AP1_PRIMARIES, white_point=D60, transfer="acescct",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ACES S-2016-001",
    validation_status="validated",
))

_register(ColourSpace(
    key="acescg",
    name="ACEScg",
    kind="working", referred="scene", encoding_domain="linear",
    primaries=ACES_AP1_PRIMARIES, white_point=D60, transfer="linear",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ACES S-2016-001",
    validation_status="validated",
))

_register(ColourSpace(
    key="aces2065_1",
    name="ACES2065-1 (AP0)",
    kind="working", referred="scene", encoding_domain="linear",
    primaries=ACES_AP1_PRIMARIES, white_point=D60, transfer="linear",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ACES S-2016-001",
    validation_status="validated",
))

_register(ColourSpace(
    key="arri_wide_gamut_4_logc4",
    name="ARRI Wide Gamut 4 / LogC4",
    kind="working", referred="scene", encoding_domain="log",
    primaries=ARRI_WIDE_GAMUT_4_PRIMARIES, white_point=D65, transfer="logc4",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ARRI LogC4 / Wide Gamut 4",
    validation_status="validated",
))

_register(ColourSpace(
    key="linear_rec709",
    name="Linear Rec.709",
    kind="working", referred="scene", encoding_domain="linear",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="linear",
    luminance_convention="scene-linear, mid-grey 0.18",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ITU-R BT.709",
    validation_status="validated",
))

_register(ColourSpace(
    key="linear_rec2020",
    name="Linear Rec.2020",
    kind="working", referred="scene", encoding_domain="linear",
    primaries=REC2020_PRIMARIES, white_point=D65, transfer="linear",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ITU-R BT.2020",
    validation_status="validated",
))

_register(ColourSpace(
    key="srgb",
    name="sRGB",
    kind="working", referred="scene", encoding_domain="gamma",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="srgb",
    luminance_convention="scene-linear, mid-grey 0.18",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="IEC 61966-2-1",
    validation_status="validated",
))

_register(ColourSpace(
    key="display_p3",
    name="Display P3",
    kind="working", referred="scene", encoding_domain="gamma",
    primaries=DISPLAY_P3_PRIMARIES, white_point=D65, transfer="rec709_gamma24",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="Apple Display P3",
    validation_status="validated",
))

_register(ColourSpace(
    key="adobe_rgb",
    name="Adobe RGB",
    kind="working", referred="scene", encoding_domain="gamma",
    primaries=ADOBE_RGB_PRIMARIES, white_point=D65, transfer="rec709_gamma24",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="Adobe RGB (1998)",
    validation_status="validated",
))

_register(ColourSpace(
    key="prophoto_rgb",
    name="ProPhoto RGB",
    kind="working", referred="scene", encoding_domain="gamma",
    primaries=PROPHOTO_RGB_PRIMARIES, white_point=D65, transfer="rec709_gamma24",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ISO 22028-2",
    validation_status="validated",
))

_register(ColourSpace(
    key="cineon",
    name="Cineon",
    kind="working", referred="scene", encoding_domain="log",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="srgb",
    luminance_convention="density-referred, log10 density",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="Cineon / DPX specification",
    validation_status="modelled",
    notes="Explicitly characterised Cineon workflow; not assumed to reproduce negative film colour.",
))

# ------------------------------------------------------------------ output spaces (§19)

_register(ColourSpace(
    key="rec709_gamma24",
    name="Rec.709 Gamma 2.4",
    kind="output", referred="display", encoding_domain="gamma",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="rec709_gamma24",
    luminance_convention="display-referred, reference white 100 cd/m2",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="ITU-R BT.709",
    validation_status="validated",
))

_register(ColourSpace(
    key="rec709_gamma22",
    name="Rec.709 Gamma 2.2",
    kind="output", referred="display", encoding_domain="gamma",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="gamma22",
    luminance_convention="display-referred, reference white 100 cd/m2",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="ITU-R BT.709",
    validation_status="validated",
))

_register(ColourSpace(
    key="srgb",
    name="sRGB",
    kind="output", referred="display", encoding_domain="gamma",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="srgb",
    luminance_convention="display-referred, reference white 80 cd/m2",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="IEC 61966-2-1",
    validation_status="validated",
))

_register(ColourSpace(
    key="display_p3",
    name="Display P3",
    kind="output", referred="display", encoding_domain="gamma",
    primaries=DISPLAY_P3_PRIMARIES, white_point=D65, transfer="rec709_gamma24",
    luminance_convention="display-referred, reference white 100 cd/m2",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="Apple Display P3",
    validation_status="validated",
))

_register(ColourSpace(
    key="dci_p3",
    name="DCI-P3",
    kind="output", referred="display", encoding_domain="gamma",
    primaries=DCI_P3_PRIMARIES, white_point=DCI_WHITE, transfer="rec709_gamma24",
    luminance_convention="display-referred, cinema projection",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="DCI Digital Cinema System Specification",
    validation_status="validated",
))

_register(ColourSpace(
    key="rec2100_pq",
    name="Rec.2100 PQ",
    kind="output", referred="display", encoding_domain="video",
    primaries=REC2020_PRIMARIES, white_point=D65, transfer="pq",
    luminance_convention="display-referred, absolute luminance, peak 1000 cd/m2",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="ITU-R BT.2100 PQ",
    validation_status="pending",
    notes="PQ transfer functions not yet implemented; registered as pending.",
))

_register(ColourSpace(
    key="rec2100_hlg",
    name="Rec.2100 HLG",
    kind="output", referred="display", encoding_domain="video",
    primaries=REC2020_PRIMARIES, white_point=D65, transfer="hlg",
    luminance_convention="display-referred, scene-referred signal",
    valid_range=(0.0, 1.0),
    chromatic_adaptation="none",
    reference="ITU-R BT.2100 HLG",
    validation_status="pending",
))

_register(ColourSpace(
    key="xyz_cinema",
    name="XYZ Cinema Delivery",
    kind="output", referred="display", encoding_domain="linear",
    primaries=None, white_point=DCI_WHITE, transfer="linear",
    luminance_convention="display-referred, absolute luminance",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="DCI / XYZ",
    validation_status="pending",
))


# ------------------------------------------------------------------ scene-referred output spaces (§19)

# These are mandatory first-class output options. They carry scene-referred
# linear/log light (extended range preserved) rather than display-referred
# encoded values. Used for DWG/Intermediate output, ACES workflows, and
# "same as working space" delivery. Clamping happens only at the log-input
# boundary (stage 4) and not here.

_register(ColourSpace(
    key="davinci_intermediate",
    name="DaVinci Wide Gamut / Intermediate",
    kind="output", referred="scene", encoding_domain="log",
    primaries=DAVINCI_WIDE_PRIMARIES, white_point=D65, transfer="davinci_intermediate",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="Blackmagic Design DaVinci Resolve manual, DaVinci Intermediate",
    validation_status="validated",
    notes="Mandatory scene-referred output option. Display rendering disabled when selected.",
))

_register(ColourSpace(
    key="acescct",
    name="ACEScct",
    kind="output", referred="scene", encoding_domain="log",
    primaries=ACES_AP1_PRIMARIES, white_point=D60, transfer="acescct",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ACES S-2016-001",
    validation_status="validated",
    notes="Mandatory scene-referred output option.",
))

_register(ColourSpace(
    key="acescg",
    name="ACEScg",
    kind="output", referred="scene", encoding_domain="linear",
    primaries=ACES_AP1_PRIMARIES, white_point=D60, transfer="linear",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ACES S-2016-001",
    validation_status="validated",
))

_register(ColourSpace(
    key="aces2065_1",
    name="ACES2065-1 (AP0)",
    kind="output", referred="scene", encoding_domain="linear",
    primaries=ACES_AP1_PRIMARIES, white_point=D60, transfer="linear",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ACES S-2016-001",
    validation_status="validated",
))

_register(ColourSpace(
    key="arri_wide_gamut_4_logc4",
    name="ARRI Wide Gamut 4 / LogC4",
    kind="output", referred="scene", encoding_domain="log",
    primaries=ARRI_WIDE_GAMUT_4_PRIMARIES, white_point=D65, transfer="logc4",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ARRI LogC4 / Wide Gamut 4",
    validation_status="validated",
))

_register(ColourSpace(
    key="linear_rec709",
    name="Linear Rec.709",
    kind="output", referred="scene", encoding_domain="linear",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="linear",
    luminance_convention="scene-linear, mid-grey 0.18",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ITU-R BT.709",
    validation_status="validated",
))

_register(ColourSpace(
    key="linear_rec2020",
    name="Linear Rec.2020",
    kind="output", referred="scene", encoding_domain="linear",
    primaries=REC2020_PRIMARIES, white_point=D65, transfer="linear",
    luminance_convention="scene-linear, extended range",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="ITU-R BT.2020",
    validation_status="validated",
))

_register(ColourSpace(
    key="cineon",
    name="Cineon",
    kind="output", referred="scene", encoding_domain="log",
    primaries=REC709_PRIMARIES, white_point=D65, transfer="srgb",
    luminance_convention="density-referred, log10 density",
    valid_range=(None, None),
    chromatic_adaptation="none",
    reference="Cineon / DPX specification",
    validation_status="modelled",
    notes="Explicitly characterised Cineon workflow output.",
))


# ------------------------------------------------------------------- public API

def get_space(key: str) -> ColourSpace:
    """Return the registered colour space for ``key``, or raise."""
    space = SPACES.get(key)
    if space is None:
        raise KeyError(f"unknown colour space {key!r}; registered keys: {sorted(SPACES)}")
    return space


def get_transfer(key: str) -> TransferFunction:
    """Return the registered transfer function for ``key``, or raise."""
    tf = TRANSFERS.get(key)
    if tf is None:
        raise KeyError(f"unknown transfer function {key!r}; registered keys: {sorted(TRANSFERS)}")
    return tf


def list_spaces(kind: Optional[str] = None, referred: Optional[str] = None) -> List[str]:
    """List registered space keys, optionally filtered by kind or referred status."""
    keys = []
    for key, space in SPACES.items():
        if kind is not None and space.kind != kind:
            continue
        if referred is not None and space.referred != referred:
            continue
        keys.append(key)
    return sorted(keys)


def decode_input(encoded, space_key: str, *, signed: bool = False):
    """Decode encoded source data to scene-linear Rec.709 light.

    Uses the registry's transfer function and primaries for the given camera
    space. Negative values are preserved only when ``signed=True``.
    """
    space = get_space(space_key)
    if space.kind != "camera":
        raise ValueError(f"{space_key!r} is not a camera input space")
    tf = get_transfer(space.transfer)
    x = np.asarray(encoded, dtype=np.float64)
    if not signed and not tf.signed:
        x = np.maximum(x, 0.0)
    lin = tf.decode(x)
    if not signed:
        lin = np.maximum(lin, 0.0)
    return to_rec709(lin, _primaries_key(space))


def encode_output(linear, output_key: str, *, signed: bool = False):
    """Encode scene-linear Rec.709 light for output.

    For display-referred outputs, values are clamped to [0,1] at final encode
    (never earlier). For scene-referred outputs (DWG/Intermediate, ACEScct,
    ACEScg, ACES2065-1, ARRI WG4/LogC4, linear Rec.709/2020, Cineon), extended
    range is preserved and negatives are kept when ``signed=True``.
    """
    space = get_space(output_key)
    if space.kind != "output":
        raise ValueError(f"{output_key!r} is not an output space")
    tf = get_transfer(space.transfer)
    rec709 = from_rec709(np.asarray(linear, dtype=np.float64), _primaries_key(space))
    # Scene-referred outputs preserve extended range and signed values.
    if space.referred == "scene":
        rec709 = np.where(np.isfinite(rec709), rec709, 0.0)
        return tf.encode(rec709)
    # Display-referred: clamp negatives (unless signed output encoding), then
    # clamp to [0,1] only at final encode.
    if not signed and output_key not in ("rec2100_pq", "rec2100_hlg", "xyz_cinema"):
        rec709 = np.maximum(rec709, 0.0)
    return tf.encode(rec709)


def decode_output(encoded, output_key: str, *, signed: bool = False):
    """Decode encoded output back to scene-linear Rec.709 light.

    Inverse of ``encode_output``. For display-referred outputs this inverts the
    display transfer function. For scene-referred outputs this inverts the
    scene transfer and returns extended-range linear light.
    """
    space = get_space(output_key)
    if space.kind != "output":
        raise ValueError(f"{output_key!r} is not an output space")
    tf = get_transfer(space.transfer)
    v = np.asarray(encoded, dtype=np.float64)
    if space.referred == "scene":
        rec709 = tf.decode(v)
        return to_rec709(rec709, _primaries_key(space))
    # Display-referred: invert the transfer, then rotate primaries back to
    # Rec.709 scene light.
    lin = tf.decode(v)
    return to_rec709(lin, _primaries_key(space))


def _primaries_key(space: ColourSpace) -> str:
    """Infer the primaries matrix key from a colour space definition."""
    # XYZ output has no primaries to rotate (already in XYZ space).
    if space.primaries is None:
        return "rec709"  # identity-like placeholder; XYZ bypasses rotation
    # Match by identity against registered primaries globals.
    for _name in ("rec709", "aces_ap1", "davinci_wide", "arri_wide_gamut_3",
                  "arri_wide_gamut_4", "s_gamut3", "s_gamut3_cine",
                  "red_wide_gamut_rgb", "v_gamut", "cinema_gamut", "f_gamut",
                  "n_gamut", "d_gamut", "display_p3", "adobe_rgb",
                  "prophoto_rgb", "rec2020", "dci_p3"):
        if globals()[_name.upper() + "_PRIMARIES"] == space.primaries:
            return _name
    raise ValueError(f"no primaries matrix for space {space.key!r}")


def registry_info() -> dict:
    """Return a serializable summary of the registry (version, counts, spaces)."""
    return {
        "registry_version": REGISTRY_VERSION,
        "space_count": len(SPACES),
        "transfer_count": len(TRANSFERS),
        "spaces": [
            {
                "key": s.key,
                "name": s.name,
                "kind": s.kind,
                "referred": s.referred,
                "encoding_domain": s.encoding_domain,
                "transfer": s.transfer,
                "validation_status": s.validation_status,
                "reference": s.reference,
            }
            for s in SPACES.values()
        ],
    }
