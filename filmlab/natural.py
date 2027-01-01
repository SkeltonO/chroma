"""CHROMA Natural v1 — standalone display rendering extracted from the OFX core.

`natural_display()` is an exact float64 port of
`filmlab::naturalDisplay(float *q, float shoulder, float skin, float shadows)`
in `ofx/src/filmlab_core.h`. The math is display-bound only: scene-linear Rec.709
in, display-linear Rec.709 out, clipped to [0, 1] by bounded gamut fit/final
clamp. Do not use it on scene-referred HDR; see `docs/NATURAL_EXTRACTION.md`.

Signal contract:
  - Input: scene-linear Rec.709 RGB (D65, 0.18 middle grey). Signed/negative
    values are allowed; non-positive luminance maps to black.
  - Output: display-linear Rec.709 RGB in [0, 1] (SDR only).
  - `natural_decode_signed()` decodes camera/transfer encodings to signed
    scene-linear Rec.709 without clamping negatives.
  - `natural_encode_output()` encodes display-linear output with the pipeline's
    output transforms; `extended=True` preserves signed values for extended
    outputs (linear, ACEScct, DaVinci Intermediate).

This is the lightweight display-only portion of Natural v1. It does not
reproduce the full spectral / negative / print / texture engine.
"""

import numpy as np

from . import pipeline

NATURAL_KNEE = 0.18
NATURAL_SOFT = 0.82
NATURAL_SPAN_SLOPE = 0.32
_LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)


def natural_decode_signed(rgb, transfer="srgb"):
    """Decode input encoding to scene-linear Rec.709, preserving negatives.

    Thin wrapper over `pipeline.decode_transfer(..., signed=True)`: sRGB and
    log/camera-space decodes keep negative values instead of silently clamping
    to zero, which is required for wide-gamut/signed Natural input.
    """
    return pipeline.decode_transfer(rgb, transfer, signed=True)


def natural_encode_output(linear, output="srgb", *, extended=False):
    """Encode display-linear Rec.709 for the timeline/output encoding.

    With `extended=True` signed values are preserved for extended outputs
    (`linear`, `acescct`, `davinci_intermediate`), matching the core's bypass
    of the SDR display fit for extended output. sRGB and Rec.709 gamma 2.4 are
    always non-negative by definition.
    """
    return pipeline.encode_output(linear, output, signed=bool(extended))


def natural_display(rgb, shoulder=0.0, skin_balance=0.0, shadow_detail=0.0):
    """Natural v1 SDR display transform (exact port of core `naturalDisplay`).

    Parameters
    ----------
    rgb : array_like, shape (..., 3)
        Scene-linear Rec.709 RGB. May contain negative values.
    shoulder : float
        Highlight compression amount. 0 is the default span .82; positive
        values lower the display ceiling via `span = .82 - .32 * shoulder`.
    skin_balance : float
        Broad warm-colour chroma correction weight (0 = off; no complexion
        manipulation at defaults).
    shadow_detail : float
        Bounded toe lift below middle grey (0 = off).

    Returns
    -------
    ndarray, same shape as `rgb`, float64
        Display-linear Rec.709, bounded to [0, 1].
    """
    shoulder = float(shoulder)
    skin_balance = float(skin_balance)
    shadow_detail = float(shadow_detail)

    arr = np.asarray(rgb, dtype=np.float64)
    if arr.shape[-1:] != (3,):
        raise ValueError("rgb must have a trailing dimension of 3")
    shape = arr.shape
    q = arr.reshape(-1, 3)

    y = q @ _LUMA
    active = y > 0.0
    out = np.zeros_like(q)
    if not np.any(active):
        return out.reshape(shape)

    pa = q[active].copy()
    ya = y[active]

    t = ya - NATURAL_KNEE
    span = NATURAL_SOFT - NATURAL_SPAN_SLOPE * shoulder
    mapped = np.where(t > 0.0, NATURAL_KNEE + span * t / (span + t), ya)

    # Shadow detail: bounded toe lift with a fixed black point, faded before
    # middle grey.
    target = mapped.copy()
    if shadow_detail > 0.0:
        below = ya < NATURAL_KNEE
        if np.any(below):
            yb = ya[below]
            fade = 1.0 - yb / NATURAL_KNEE
            target[below] += (shadow_detail * 0.018 * yb / (0.006 + yb)
                              * fade * fade)

    # Broad warm-colour weight, proportional to chroma, luminance-preserving.
    rb = pa[:, 0] - pa[:, 2]
    if skin_balance > 0.0:
        warm = np.nonzero(rb > 0.0)[0]
        if warm.size:
            rbw = rb[warm]
            axis = (pa[warm, 1] - pa[warm, 2]) / rbw
            hue = (axis - 0.14) / 0.46
            sat = rbw / ya[warm]
            branch = (hue > -1.0) & (hue < 1.0) & (sat < 2.8)
            if np.any(branch):
                idx = warm[branch]
                axis_b = axis[branch]
                hue_b = hue[branch]
                sat_b = sat[branch]
                h = 1.0 - hue_b * hue_b
                c = sat_b / 2.8
                w = (skin_balance * h * h * (1.0 - c * c) * (1.0 - c * c))
                delta = w * (0.27 - axis_b) * rbw[branch] * 0.72
                pa[idx, 0] -= 0.7152 * delta
                pa[idx, 1] += 0.2848 * delta
                pa[idx, 2] -= 0.7152 * delta

    gain = target / ya
    pa *= gain[:, None]

    # Bounded gamut fit toward the mapped luminance, then clip.
    fit = np.ones(ya.shape, dtype=np.float64)
    neg = pa < 0.0
    if np.any(neg):
        limit = np.ones_like(pa)
        np.divide(target[:, None], target[:, None] - pa, out=limit, where=neg)
        fit = np.minimum(fit, limit.min(axis=1))
    pos = pa > 1.0
    if np.any(pos):
        limit = np.ones_like(pa)
        np.divide(1.0 - target[:, None], pa - target[:, None],
                  out=limit, where=pos)
        fit = np.minimum(fit, limit.min(axis=1))

    needs = fit < 1.0
    if np.any(needs):
        tn = target[needs, None]
        pa[needs] = np.clip(tn + fit[needs, None] * (pa[needs] - tn),
                            0.0, 1.0)

    out[active] = pa
    return out.reshape(shape)


# Standalone DCTL function reproducing `filmlab::naturalDisplay` exactly.
# Uses only `__DEVICE__`, `float3`, `make_float3` and float32 arithmetic so it
# can be dropped into a Resolve DCTL or included after a test shim.
NATURAL_DCTL_TEMPLATE = """
__DEVICE__ float3 naturalDisplay(float3 rgb, float shoulder, float skinBalance, float shadowDetail)
{
    const float y = 0.2126f * rgb.x + 0.7152f * rgb.y + 0.0722f * rgb.z;
    if (!(y > 0.0f)) {
        return make_float3(0.0f, 0.0f, 0.0f);
    }
    const float t = y - 0.18f;
    const float span = 0.82f - 0.32f * shoulder;
    const float mapped = t > 0.0f ? 0.18f + span * t / (span + t) : y;

    float target = mapped;
    if (shadowDetail > 0.0f && y < 0.18f) {
        const float fade = 1.0f - y / 0.18f;
        target += shadowDetail * 0.018f * y / (0.006f + y) * fade * fade;
    }

    float r = rgb.x;
    float g = rgb.y;
    float b = rgb.z;
    const float rb = r - b;
    if (skinBalance > 0.0f && rb > 0.0f) {
        const float axis = (g - b) / rb;
        const float hue = (axis - 0.14f) / 0.46f;
        const float sat = rb / y;
        if (hue > -1.0f && hue < 1.0f && sat < 2.8f) {
            const float h = 1.0f - hue * hue;
            const float c = sat / 2.8f;
            const float w = skinBalance * h * h * (1.0f - c * c) * (1.0f - c * c);
            const float delta = w * (0.27f - axis) * rb * 0.72f;
            r -= 0.7152f * delta;
            g += 0.2848f * delta;
            b -= 0.7152f * delta;
        }
    }

    const float gain = target / y;
    r *= gain;
    g *= gain;
    b *= gain;

    float fit = 1.0f;
    if (r < 0.0f) {
        const float limit = target / (target - r);
        if (limit < fit) fit = limit;
    } else if (r > 1.0f) {
        const float limit = (1.0f - target) / (r - target);
        if (limit < fit) fit = limit;
    }
    if (g < 0.0f) {
        const float limit = target / (target - g);
        if (limit < fit) fit = limit;
    } else if (g > 1.0f) {
        const float limit = (1.0f - target) / (g - target);
        if (limit < fit) fit = limit;
    }
    if (b < 0.0f) {
        const float limit = target / (target - b);
        if (limit < fit) fit = limit;
    } else if (b > 1.0f) {
        const float limit = (1.0f - target) / (b - target);
        if (limit < fit) fit = limit;
    }

    if (fit < 1.0f) {
        r = target + fit * (r - target);
        r = r < 0.0f ? 0.0f : (r > 1.0f ? 1.0f : r);
        g = target + fit * (g - target);
        g = g < 0.0f ? 0.0f : (g > 1.0f ? 1.0f : g);
        b = target + fit * (b - target);
        b = b < 0.0f ? 0.0f : (b > 1.0f ? 1.0f : b);
    }
    return make_float3(r, g, b);
}
"""


def natural_dctlsource():
    """Return the standalone DCTL `naturalDisplay` function source."""
    return NATURAL_DCTL_TEMPLATE
