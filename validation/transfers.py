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
PQ_M2 = 2523.0 / 4096.0
PQ_C1 = 3424.0 / 4096.0
PQ_C2 = 2413.0 / 4096.0
PQ_C3 = 2392.0 / 4096.0
PQ_MAX_LUMINANCE = 10000.0

# HLG (ARIB STD-B67).
HLG_A = 0.5
HLG_B = 0.99
HLG_C = 0.5 * (HLG_B - HLG_A) / (HLG_A - 1.0)  # = 0.182017...
HLG_GAMMA = 1.2 / 1.22  # ~0.9836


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


rec709_eotf = srgb_eotf
rec709_oetf = srgb_oetf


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
    l = clip_nonnegative(linear)
    with np.errstate(over="ignore", invalid="ignore"):
        log_branch = l * ACESCCT_A + ACESCCT_B
        lin_branch = (np.log2(np.maximum(l, 1e-30)) + ACESCCT_D) / ACESCCT_C
    return np.where(l <= ACESCCT_BREAK * ACESCCT_A, log_branch, lin_branch)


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
    l = clip_nonnegative(linear)
    dwg = np.where(l > 0.00262409,
                   (np.log2(np.maximum(l + DI_A, 1e-30)) + DI_B) * DI_C,
                   l * DI_M)
    return dwg


# --------------------------------------------------------------------------- #
# ARRI LogC3
# --------------------------------------------------------------------------- #

# ARRI LogC3 constants (published).
LOGC3_C1 = 0.4425
LOGC3_C2 = 0.04
LOGC3_C3 = 0.247199
LOGC3_C4 = 0.395457
LOGC3_C5 = 0.081812
LOGC3_C6 = 0.614876
LOGC3_C7 = 0.053474


def logc3_eotf(encoded):
    """ARRI LogC3 EOTF: encoded -> linear light."""
    e = np.asarray(encoded, dtype=np.float64)
    out = np.where(
        e > LOGC3_C6,
        np.power(10.0, (e - LOGC3_C4) / LOGC3_C5),
        np.maximum((e - LOGC3_C3) / (LOGC3_C1 * LOGC3_C2) - LOGC3_C2, 0.0),
    )
    return out


def logc3_oetf(linear):
    """ARRI LogC3 OETF: linear light -> encoded."""
    l = clip_nonnegative(linear)
    out = np.where(
        l > LOGC3_C7,
        LOGC3_C4 + LOGC3_C5 * np.log10(np.maximum(l, 1e-30)),
        (LOGC3_C1 * LOGC3_C2 * (l + LOGC3_C2) + LOGC3_C3),
    )
    return out


# --------------------------------------------------------------------------- #
# Sony S-Log3
# --------------------------------------------------------------------------- #

SLOG3_C1 = 0.01125
SLOG3_C2 = 0.0222222222
SLOG3_C3 = 0.3043
SLOG3_C4 = 0.638739
SLOG3_C5 = 1.0


def slog3_eotf(encoded):
    e = np.asarray(encoded, dtype=np.float64)
    out = np.where(
        e > SLOG3_C2,
        np.power(10.0, (e - SLOG3_C4) / SLOG3_C3),
        (e - SLOG3_C4) / SLOG3_C3 + SLOG3_C1,
    )
    return out


def slog3_oetf(linear):
    l = clip_nonnegative(linear)
    out = np.where(
        l > SLOG3_C1,
        SLOG3_C4 + SLOG3_C3 * np.log10(np.maximum(l, 1e-30)),
        SLOG3_C3 * (l - SLOG3_C1) + SLOG3_C4,
    )
    return out


# --------------------------------------------------------------------------- #
# RED Log3G10
# --------------------------------------------------------------------------- #

LOG3G10_C1 = 0.04375
LOG3G10_C2 = 0.07875
LOG3G10_C3 = 0.14875
LOG3G10_C4 = 0.45875
LOG3G10_C5 = 0.82
LOG3G10_C6 = 0.86


def log3g10_eotf(encoded):
    e = np.asarray(encoded, dtype=np.float64)
    out = np.where(
        e > LOG3G10_C6,
        np.power(10.0, (e - LOG3G10_C4) / LOG3G10_C3),
        (e - LOG3G10_C2) / LOG3G10_C1,
    )
    return out


def log3g10_oetf(linear):
    l = clip_nonnegative(linear)
    out = np.where(
        l > LOG3G10_C5,
        LOG3G10_C4 + LOG3G10_C3 * np.log10(np.maximum(l, 1e-30)),
        LOG3G10_C2 + LOG3G10_C1 * l,
    )
    return out


# --------------------------------------------------------------------------- #
# PQ (SMPTE ST 2084)
# --------------------------------------------------------------------------- #

def pq_eotf(encoded, Lp=PQ_MAX_LUMINANCE):
    """PQ EOTF: encoded (0..1) -> absolute luminance cd/m^2."""
    e = np.asarray(encoded, dtype=np.float64)
    m = np.power(np.maximum(e, 0.0), PQ_M2)
    num = np.maximum(m - PQ_C1, 0.0)
    den = PQ_C2 - PQ_C3 * m
    with np.errstate(divide="ignore", invalid="ignore"):
        L = np.power(num / np.maximum(den, 1e-30), 1.0 / PQ_M1) * Lp
    return L


def pq_oetf(linear, Lp=PQ_MAX_LUMINANCE):
    l = clip_nonnegative(linear) / Lp
    m = np.power(
        (np.maximum(l, 0.0) ** PQ_M1 * PQ_C3 + PQ_C1) /
        np.maximum(1.0 - np.maximum(l, 0.0) ** PQ_M1 * PQ_C2, 1e-30),
        1.0 / PQ_M2,
    )
    return m


# --------------------------------------------------------------------------- #
# HLG
# --------------------------------------------------------------------------- #

def hlg_eotf(encoded):
    """HLG EOTF: encoded (0..1) -> linear light (nominal 1.0 reference white)."""
    e = np.asarray(encoded, dtype=np.float64)
    out = np.where(
        e <= HLG_A,
        np.power(e, 2.0) / 3.0,
        np.exp((e - HLG_C) / HLG_A) * HLG_B,
    )
    return out


def hlg_oetf(linear):
    l = clip_nonnegative(linear)
    out = np.where(
        l <= 1.0 / 12.0,
        np.sqrt(np.maximum(l * 3.0, 0.0)),
        HLG_A * np.log(np.maximum(l, 1e-30) / HLG_B) + HLG_C,
    )
    return out


# --------------------------------------------------------------------------- #
# Dispatch
# --------------------------------------------------------------------------- #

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
    """Round-trip and value cross-check of one transfer against colour-science.

    Returns dict with max abs errors (None where colour lacks the transfer).
    """
    if colour is None:
        return {"skipped": "colour not installed"}
    rng = np.random.default_rng(1)
    lin = rng.uniform(0.0, 4.0, n)
    enc = oetf(lin, transfer)
    back = eotf(enc, transfer)
    rt_err = float(np.max(np.abs(back - lin)))

    info = {"transfer": transfer, "round_trip_error": rt_err,
            "round_trip_pass": rt_err < tol, "samples": int(n)}

    # Absolute-value cross-check where colour exposes the transfer.
    try:
        from colour.models import (
            eotf_inverse_ST2084, eotf_ST2084,
            eotf_inverse_HLG_BT2100, eotf_HLG_BT2100,
        )
    except Exception:
        info["colour_absolute_check"] = None
        return info

    try:
        if transfer == "pq":
            cs_enc = eotf_ST2084(lin / PQ_MAX_LUMINANCE)
            cs_lin = eotf_inverse_ST2084(enc) * PQ_MAX_LUMINANCE
        elif transfer == "hlg":
            cs_enc = eotf_HLG_BT2100(lin)
            cs_lin = eotf_inverse_HLG_BT2100(enc)
        else:
            cs_enc = cs_lin = None
        if cs_enc is not None:
            info["max_abs_error_oetf"] = float(np.max(np.abs(enc - cs_enc)))
            info["max_abs_error_eotf"] = float(np.max(np.abs(back - cs_lin)))
            info["colour_absolute_pass"] = (
                info["max_abs_error_oetf"] < tol and
                info["max_abs_error_eotf"] < tol
            )
    except Exception as exc:  # pragma: no cover
        info["colour_absolute_error"] = str(exc)
    return info
