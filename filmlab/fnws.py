"""CHROMA Negative Working Space (FNWS).

A reversible, film-informed grading working space built on DaVinci Wide Gamut
primaries (D65 white). It sits between scene-linear RGB and the spectral
Digital Negative Space (DNS): a compact three-channel signed coordinate with
predictable exposure and contrast arithmetic.

Design principles
-----------------
  - No new primaries for branding: DWG primaries and D65 white only.
  - Middle grey at 0.18 scene-linear maps to FNWS 0.0.
  - One unit = one stop of exposure in the logarithmic region; exposure shifts
    are simple additive offsets.
  - Signed coordinates preserved: values below grey (including negative scene
    values) stay signed and finite.
  - Smooth linear toe below 0.02 scene-linear matches value and slope at the
    join, keeps black finite, and avoids -infinity at x = 0.
  - Fully reversible: decode(encode(x)) recovers x to float rounding.
  - Float32 transport safe: no singularities, no silent clamping, no NaN for
    finite inputs in the documented safe range.

Encode / decode
---------------
    y = log2(x / 0.18)                          x >  0.02
    y = log2(0.02 / 0.18) + (x - 0.02) / (0.02 ln 2)   x <= 0.02

    x = 0.18 * 2**y                             y >  y_toe
    x = 0.02 + (y - y_toe) * (0.02 ln 2)        y <= y_toe

Signal contract
---------------
  Input:  scene-linear RGB on DWG primaries, float, unbounded (may be
          negative, zero, or above 1.0).
  Output: FNWS code values, float, unbounded signed, float32 transport safe.
          No normalisation to a display range, no clamping.
  Round trip: decode(encode(x)) == x within float rounding.

Compatible operations inside FNWS: additive stops, straight-line contrast
around a pivot, odd zero-preserving density shaping, channel-identical
offsets. Ordinary RGB gains, offsets, curves, lift/gamma/gain, saturation,
LUTs, and display transforms are NOT meaningful in this domain; decode to
scene-linear (and convert primaries if needed) before using them.

See docs/FNWS_SPECIFICATION.md for the full mathematical contract.
"""

import numpy as np

# ------------------------------------------------------------------ primaries
# DaVinci Wide Gamut primaries (Blackmagic published), D65 white point.
# Identical to filmlab.spaces.PRIMARIES["davinci_wide"]; no bespoke primaries.
FNWS_PRIMARIES = (
    (0.800, 0.313),
    (0.168, 0.987),
    (0.079, 0.000),
)
FNWS_WHITE = (0.3127, 0.3290)  # D65

# Middle grey reference (scene-linear).
MIDDLE_GREY = 0.18

# Linear-toe boundary (scene-linear). Below this, encoding is linear so that
# x = 0 maps to a finite FNWS value instead of -infinity.
TOE = 0.02

# Pre-computed constants.
_LN2 = float(np.log(2.0))
_TOE_FNWS = float(np.log2(TOE / MIDDLE_GREY))        # FNWS value at the toe boundary (~ -3.169925)
_TOE_SLOPE = float(1.0 / (TOE * _LN2))               # d(FNWS)/d(x) at x = TOE (~ 72.134752)
_TOE_OFFSET = float(_TOE_FNWS - TOE * _TOE_SLOPE)    # FNWS value at x = 0 (~ -4.612620)


def fnws_encode(x):
    """Map scene-linear RGB (DWG primaries) to FNWS code values.

    Parameters
    ----------
    x : array_like
        Scene-linear light on DWG primaries. May be negative, zero, or > 1.0.

    Returns
    -------
    ndarray
        FNWS code values. 0.0 = middle grey (0.18), +1.0 = one stop brighter,
        -1.0 = one stop darker in the logarithmic region. Signed and finite
        for every finite input.
    """
    x = np.asarray(x, dtype=np.float64)
    with np.errstate(invalid="ignore", over="ignore", divide="ignore"):
        log_branch = np.log2(np.maximum(x, TOE) / MIDDLE_GREY)
        toe_branch = _TOE_FNWS + (x - TOE) * _TOE_SLOPE
    return np.where(x > TOE, log_branch, toe_branch)


def fnws_decode(y):
    """Map FNWS code values back to scene-linear RGB (DWG primaries).

    Inverse of :func:`fnws_encode`. Round trip recovers the input within
    floating-point rounding.
    """
    y = np.asarray(y, dtype=np.float64)
    with np.errstate(over="ignore", invalid="ignore"):
        log_branch = MIDDLE_GREY * np.exp2(y)
        toe_branch = TOE + (y - _TOE_FNWS) / _TOE_SLOPE
    return np.where(y > _TOE_FNWS, log_branch, toe_branch)


def fnws_from_rec709_linear(rgb_rec709_linear):
    """Linear Rec.709 RGB -> FNWS code values.

    Converts primaries Rec.709 -> DWG (D65 white, no chromatic adaptation),
    then encodes to FNWS.
    """
    from . import spaces as SP
    rgb_dwg = SP.from_rec709(rgb_rec709_linear, "davinci_wide")
    return fnws_encode(rgb_dwg)


def fnws_to_rec709_linear(fnws_rgb):
    """FNWS code values -> linear Rec.709 RGB.

    Decodes FNWS to DWG linear, then converts primaries DWG -> Rec.709.
    """
    from . import spaces as SP
    rgb_dwg = fnws_decode(fnws_rgb)
    return SP.to_rec709(rgb_dwg, "davinci_wide")


# ------------------------------------------------------------------ round-trip check

def round_trip_error(x, dtype=np.float32):
    """Maximum absolute error of decode(encode(x)) for a sample array.

    Encodes ``x``, transports the result through ``dtype`` (float32 by
    default), decodes back, and returns the maximum absolute error in
    scene-linear units as a Python float.
    """
    x = np.asarray(x, dtype=np.float64)
    encoded = fnws_encode(x).astype(dtype)
    decoded = fnws_decode(encoded.astype(np.float64))
    return float(np.max(np.abs(decoded - x)))


# ------------------------------------------------------------------ operations

def fnws_add_stops(y, stops):
    """Add exposure stops to FNWS code values (simple addition).

    For inputs above the linear toe, adding ``+1`` doubles the decoded
    scene-linear value exactly (within float rounding); ``-1`` halves it.
    Below the toe the encoding is linear, so an additive stop is a constant
    code offset rather than a multiplicative exposure change.
    """
    y = np.asarray(y, dtype=np.float64)
    return y + np.asarray(stops, dtype=np.float64)


def fnws_contrast(y, gamma, pivot=0.0):
    """Apply film-like contrast around a pivot in FNWS space.

    ``pivot = 0.0`` is middle grey. ``gamma > 1`` increases contrast (steeper
    slope), ``gamma == 1`` is exact identity, ``0 < gamma < 1`` decreases
    contrast. Operates on the signed FNWS coordinate directly.
    """
    y = np.asarray(y, dtype=np.float64)
    return pivot + (y - pivot) * gamma


def fnws_density(y, amount):
    """Apply a smooth, odd, zero-preserving density shaping around grey.

    ``amount`` must be finite and strictly greater than -1; invalid values
    raise ``ValueError`` (no silent clamping). ``amount == 0`` is exact
    identity.

    The shaping uses an asinh family parameterised by ``k = |amount|`` so
    that it passes continuously through identity at ``amount == 0``:

    - ``amount > 0``:   ``asinh(k * y) / asinh(k)``
    - ``-1 < amount < 0`` (``s = -amount``): ``sinh(y * asinh(s)) / s``

    Both branches are odd, strictly increasing, smooth in ``y``, preserve
    zero, and have unit slope at ``y = 0`` as ``amount -> 0``. Positive
    amounts steepen the near-grey slope and compress extremes; negative
    amounts soften the near-grey slope and expand extremes.

    Note: the literal form ``asinh(y * (1 + amount)) / asinh(1 + amount)``
    is not identity at ``amount == 0`` (it evaluates to
    ``asinh(y) / asinh(1)``), so ``k = |amount|`` is used instead to satisfy
    the identity and continuity contract.
    """
    y = np.asarray(y, dtype=np.float64)
    try:
        a = float(amount)
    except (TypeError, ValueError):
        raise ValueError("fnws_density amount must be a finite number > -1") from None
    if not np.isfinite(a) or a <= -1.0:
        raise ValueError(
            "fnws_density amount must be finite and > -1 (got %r)" % (amount,)
        )
    if a == 0.0:
        return y.copy()
    with np.errstate(over="ignore", invalid="ignore"):
        if a > 0.0:
            k = a
            return np.arcsinh(k * y) / np.arcsinh(k)
        s = -a
        return np.sinh(y * np.arcsinh(s)) / s
