"""Independent opto-electronic / electro-optical transfer functions.

Mathematically independent of filmlab/pipeline.py (decode_transfer, encode_output)
and filmlab/spaces.py. Each transfer is derived from its published specification.

Conventions
-----------
- All functions accept and return float64 arrays; elementwise unless noted.
- EOTF: encoded signal -> linear light. OETF: linear light -> encoded signal.
- Signed variants preserve negative input (used for scene-referred signed working
  spaces such as Natural v1 / ACEScct signed).
- "Break" points, constants and slopes are taken from the published specs and
  documented per function.

References
----------
- IEC 61966-2-1:1999 (sRGB).
- SMPTE ST 2084:2014 (PQ).
- ARIB STD-B67 (HLG).
- Academy S-2016-001 (ACEScct).
- Blackmagic Design (DaVinci Intermediate).
- ARRI LogC3, Sony S-Log3, RED Log3G10 published specs.

Cross-checked against Colour Science for Python where an equivalent exists.
"""

from __future__ import annotations

import numpy as np

try:
    import colour  # type: ignore
except Exception:  # pragma: no cover
    colour = None

__all__ = [
    # name -> (eotf, oetf) callables: linear <-> encoded
    "TRANSFERS",
    "eotf", "oetf",
    # named transfers
    "srgb_eotf", "srgb_oetf",
    "rec709_eotf", "rec709_oetf",
    "gamma_eotf", "gamma_oetf",
    "acescct_eotf", "acescct_oetf",
    "davinci_intermediate_eotf", "davinci_intermediate_oetf",
    "logc3_eotf", "logc3_oetf",
    "slog3_eotf", "slog3_oetf",
    "log3g10_eotf", "log3g10_oetf",
    "pq_eotf", "pq_oetf",
    "hlg_eotf", "hlg_oetf",
    # cross-checks
    "cross_check_transfer",
]

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

# sRGB / Rec.709 (identical transfer).
SRGB_BREAK = 0.04045
SRGB_LIN_SCALE = 1.0 / 12.92
SRGB_EXP = 2.4
SRGB_A = 1.055
SRGB_B = 0.055

# ACEScct (Academy S-2016-001).
ACESCCT_BREAK = 0.155251141552511
ACESCCT_A = 10.5402377416545      # linear (log) segment slope
ACESCCT_B = 0.0729055341958355    # linear segment offset
ACESCCT_C = 17.52                 # log segment
ACESCCT_D = 9.72

# DaVinci Intermediate (Blackmagic published).
DI_A = 0.0075
DI_B = 7.0
DI_C = 0.07329248
DI_M = 10.44426855
DI_BREAK = 0.02740668

# PQ (SMPTE ST 2084).
PQ_M1 = 2610.0 / 16384.0
PQ_M2 = 2523 / 32
PQ_C1 = 3424 / 4096
PQ_C2 = 2413 / 128
PQ_C3 = 2392 / 128
PQ_MAX_LUMINANCE = 10000.0

HLG_A = 0.17883277
HLG_B = 1 - 4 * HLG_A
HLG_C = 0.5 - HLG_A * np.log(4 * HLG_A)


def clip_nonnegative(x):
    return np.maximum(np.asarray(x, dtype=np.float64), 0.0)


# --------------------------------------------------------------------------- #
# sRGB / Rec.709
# --------------------------------------------------------------------------- #

def srgb_eotf(encoded):
    """sRGB EOTF: encoded -> linear light."""
    v = clip_nonnegative(encoded)
    return np.where(
        v <= SRGB_BREAK,
        v * SRGB_LIN_SCALE,
        np.power((v + SRGB_B) / SRGB_A, SRGB_EXP),
    )


def srgb_oetf(linear):
    """sRGB OETF: linear light -> encoded."""
    v = clip_nonnegative(linear)
    return np.where(
        v <= 0.0031308,
        v * 12.92,
        SRGB_A * np.power(v, 1.0 / SRGB_EXP) - SRGB_B,
    )


def rec709_eotf(encoded):
    x = clip_nonnegative(encoded)
    return np.where(x < 1.099 * 0.018**0.45 - 0.099, x / 4.5, ((x + 0.099) / 1.099)**(1 / 0.45))


def rec709_oetf(linear):
    x = clip_nonnegative(linear)
    return np.where(x < 0.018, 4.5 * x, 1.099 * x**0.45 - 0.099)


# --------------------------------------------------------------------------- #
# Pure gamma
# --------------------------------------------------------------------------- #

def gamma_eotf(encoded, gamma=2.4):
    v = clip_nonnegative(encoded)
    return np.power(v, gamma)


def gamma_oetf(linear, gamma=2.4):
    v = clip_nonnegative(linear)
    return np.power(v, 1.0 / gamma)


# --------------------------------------------------------------------------- #
# ACEScct
# --------------------------------------------------------------------------- #

def acescct_eotf(encoded):
    """ACEScct EOTF: encoded -> linear light (AP1 domain)."""
    e = np.asarray(encoded, dtype=np.float64)
    with np.errstate(over="ignore"):
        log_branch = (e - ACESCCT_B) / ACESCCT_A
        lin_branch = np.power(2.0, e * ACESCCT_C - ACESCCT_D)
    return np.where(e <= ACESCCT_BREAK, log_branch, lin_branch)


def acescct_oetf(linear):
    """ACEScct OETF: linear light -> encoded."""
    l = np.asarray(linear, dtype=np.float64)
    with np.errstate(over="ignore", invalid="ignore"):
        log_branch = l * ACESCCT_A + ACESCCT_B
        lin_branch = (np.log2(np.maximum(l, 1e-30)) + ACESCCT_D) / ACESCCT_C
    return np.where(l <= 0.0078125, log_branch, lin_branch)


# --------------------------------------------------------------------------- #
# DaVinci Intermediate
# --------------------------------------------------------------------------- #

def davinci_intermediate_eotf(encoded):
    e = np.asarray(encoded, dtype=np.float64)
    with np.errstate(over="ignore"):
        log_branch = np.power(2.0, e / DI_C - DI_B) - DI_A
        lin_branch = e / DI_M
    return np.where(e > DI_BREAK, log_branch, lin_branch)


def davinci_intermediate_oetf(linear):
    l = np.asarray(linear, dtype=np.float64)
    dwg = np.where(l > 0.00262409,
                   (np.log2(np.maximum(l + DI_A, 1e-30)) + DI_B) * DI_C,
                   l * DI_M)
    return dwg


# --------------------------------------------------------------------------- #
# ARRI LogC3
# --------------------------------------------------------------------------- #

# ARRI LogC3 constants (published).
# SUP 3.x, EI 800, linear scene exposure.
def logc3_eotf(encoded):
    x = np.asarray(encoded, dtype=np.float64)
    return np.where(x > 5.367655 * 0.010591 + 0.092809,
                    (10**((x - 0.385537) / 0.247190) - 0.052272) / 5.555556,
                    (x - 0.092809) / 5.367655)


def logc3_oetf(linear):
    x = np.asarray(linear, dtype=np.float64)
    return np.where(x > 0.010591,
                    0.247190 * np.log10(np.maximum(5.555556*x + 0.052272, 1e-30)) + 0.385537,
                    5.367655*x + 0.092809)


def slog3_eotf(encoded):
    x = np.asarray(encoded, dtype=np.float64) * 1023
    return np.where(x >= 171.2102946929, 0.19 * 10**((x - 420)/261.5) - 0.01,
                    (x - 95) * 0.01125 / (171.2102946929 - 95))


def slog3_oetf(linear):
    x = np.asarray(linear, dtype=np.float64)
    return np.where(x >= 0.01125, 420 + 261.5*np.log10(np.maximum(x + 0.01, 1e-30)/0.19),
                    95 + x*(171.2102946929 - 95)/0.01125) / 1023


def log3g10_eotf(encoded):
    x = np.asarray(encoded, dtype=np.float64)
    return np.where(x < 0, x / 15.1927, (10**(x / 0.224282) - 1) / 155.975327) - 0.01


def log3g10_oetf(linear):
    x = np.asarray(linear, dtype=np.float64) + 0.01
    return np.where(x < 0, 15.1927*x, 0.224282*np.log10(1 + 155.975327*np.maximum(x, 0)))


def pq_eotf(encoded, Lp=PQ_MAX_LUMINANCE):
    """ST 2084 normalized code to cd/m²."""
    x = clip_nonnegative(encoded)**(1/PQ_M2)
    return Lp * (np.maximum(x-PQ_C1, 0)/(PQ_C2-PQ_C3*x))**(1/PQ_M1)


def pq_oetf(linear, Lp=PQ_MAX_LUMINANCE):
    x = (clip_nonnegative(linear)/Lp)**PQ_M1
    return ((PQ_C1 + PQ_C2*x)/(1 + PQ_C3*x))**PQ_M2


def hlg_eotf(encoded):
    """Inverse scene OETF, without display OOTF."""
    x = clip_nonnegative(encoded)
    return np.where(x <= 0.5, x*x/3, (np.exp((x-HLG_C)/HLG_A)+HLG_B)/12)


def hlg_oetf(linear):
    x = clip_nonnegative(linear)
    return np.where(x <= 1/12, np.sqrt(3*x),
                    HLG_A*np.log(np.maximum(12*x-HLG_B, 1e-30)) + HLG_C)


TRANSFERS = {
    "srgb": (srgb_eotf, srgb_oetf),
    "rec709": (rec709_eotf, rec709_oetf),
    "gamma24": (lambda e: gamma_eotf(e, 2.4), lambda l: gamma_oetf(l, 2.4)),
    "gamma22": (lambda e: gamma_eotf(e, 2.2), lambda l: gamma_oetf(l, 2.2)),
    "gamma18": (lambda e: gamma_eotf(e, 1.8), lambda l: gamma_oetf(l, 1.8)),
    "acescct": (acescct_eotf, acescct_oetf),
    "davinci_intermediate": (davinci_intermediate_eotf, davinci_intermediate_oetf),
    "davinci_wide": (davinci_intermediate_eotf, davinci_intermediate_oetf),
    "logc3": (logc3_eotf, logc3_oetf),
    "slog3": (slog3_eotf, slog3_oetf),
    "redlog3g10": (log3g10_eotf, log3g10_oetf),
    "log3g10": (log3g10_eotf, log3g10_oetf),
    "pq": (pq_eotf, pq_oetf),
    "hlg": (hlg_eotf, hlg_oetf),
    "linear": (lambda x: np.asarray(x, dtype=np.float64),
               lambda x: np.asarray(x, dtype=np.float64)),
}


def eotf(encoded, transfer="srgb"):
    if transfer not in TRANSFERS:
        raise ValueError(f"unknown transfer {transfer!r}; expected one of {sorted(TRANSFERS)}")
    return TRANSFERS[transfer][0](encoded)


def oetf(linear, transfer="srgb"):
    if transfer not in TRANSFERS:
        raise ValueError(f"unknown transfer {transfer!r}; expected one of {sorted(TRANSFERS)}")
    return TRANSFERS[transfer][1](linear)


# --------------------------------------------------------------------------- #
# Cross-checks against colour-science
# --------------------------------------------------------------------------- #

def cross_check_transfer(transfer="srgb", n=5000, tol=1e-6):
    """Compare both directions on independent grids, plus a round trip."""
    if colour is None:
        raise RuntimeError("colour-science required for independent checks")
    m = colour.models
    refs = {
        "linear": (np.copy, np.copy),
        "srgb": (m.eotf_inverse_sRGB, m.eotf_sRGB),
        "rec709": (m.oetf_BT709, m.oetf_inverse_BT709),
        "acescct": (m.log_encoding_ACEScct, m.log_decoding_ACEScct),
        "davinci_intermediate": (m.oetf_DaVinciIntermediate, m.oetf_inverse_DaVinciIntermediate),
        "logc3": (m.log_encoding_ARRILogC3, m.log_decoding_ARRILogC3),
        "slog3": (m.log_encoding_SLog3, m.log_decoding_SLog3),
        "log3g10": (m.log_encoding_Log3G10, m.log_decoding_Log3G10),
        "pq": (m.eotf_inverse_ST2084, m.eotf_ST2084),
        "hlg": (m.oetf_BT2100_HLG, m.oetf_inverse_BT2100_HLG),
    }
    if transfer.startswith("gamma"):
        g = int(transfer[5:])/10
        encode, decode = lambda v: colour.algebra.spow(v, 1/g), lambda v: colour.algebra.spow(v, g)
    else:
        encode, decode = refs[{"davinci_wide": "davinci_intermediate",
                               "redlog3g10": "log3g10"}.get(transfer, transfer)]
    code = np.linspace(0, 1, n)
    x = code * (10000 if transfer == "pq" else 1)
    y = oetf(x, transfer)
    errors = [float(np.max(np.abs(d))) for d in
              (y-encode(x), eotf(code, transfer)-decode(code), eotf(y, transfer)-x)]
    return dict(transfer=transfer, samples=n, max_abs_error_oetf=errors[0],
                max_abs_error_eotf=errors[1], round_trip_error=errors[2],
                colour_absolute_pass=all(e <= tol for e in errors[:2]),
                round_trip_pass=errors[2] <= tol)
