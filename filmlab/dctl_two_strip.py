"""Technicolor No. II / III two-colour dye-transfer DCTL (interpretive model).

Physical structure:
  1. Two colour separation records (red-orange and blue-green) whose weights
     sum to 1.0 so neutral exposure maps equally to both records.
  2. Inverse-relief matrix dye loading in log2 optical density, anchored at
     0.18 middle grey (same transfer family as CHROMA's kModeThreeStrip).
  3. Two complementary subtractive dyes (cyan / blue-green and red-orange)
     combined additively in optical density, producing the authentic two-colour
     gamut (vermilion reds, jade/teal greens, cyan-shifted blues).

Provenance: creative interpretive model — no measured historical filter or
dye spectra are claimed.
"""
from __future__ import annotations

import math
import numpy as np

# Rows sum to 1.0 (achromatic preservation).
RECORD_R = (0.80, 0.19, 0.01)
RECORD_BG = (0.02, 0.62, 0.36)

# Dye absorption rows (cyan dye loaded from red-orange record,
# red-orange dye loaded from blue-green record). Rows sum to 1.0.
ABSORB_R = (0.94, 0.06)
ABSORB_G = (0.30, 0.70)
ABSORB_B = (0.12, 0.88)

GREY_ANCHOR = 0.18
LOG2_GREY_INV = math.log2(1.0 / GREY_ANCHOR)  # ~2.4739312
RELIEF_COMP = 0.015
RELIEF_NORM = 1.0 + LOG2_GREY_INV * RELIEF_COMP  # ~1.037108968
BASE_GAIN = 1.38


def _relief_density(record: float, gain: float) -> float:
    stops = math.log2(max(record, 1e-8) / GREY_ANCHOR)
    load = math.log2(1.0 + ((1.0 - GREY_ANCHOR) / GREY_ANCHOR) * math.exp2(-stops * gain))
    return (load / (1.0 + load * RELIEF_COMP)) * RELIEF_NORM


def reference(rgb, *, exposure=0.0, contrast=1.0, balance=0.0,
              dye_strength=1.0, amount=1.0, preserve_negatives=0):
    """Exact Python reference matching FL_Technicolor_2Strip.dctl."""
    arr = np.asarray(rgb, dtype=np.float64)
    flat = arr.reshape(-1, 3)
    out = np.empty_like(flat)
    exp_k = math.exp2(exposure)
    bal_r = math.exp2(0.5 * balance)
    bal_bg = math.exp2(-0.5 * balance)
    gain = max(0.05, BASE_GAIN * contrast)

    for i in range(flat.shape[0]):
        r0, g0, b0 = float(flat[i, 0]), float(flat[i, 1]), float(flat[i, 2])
        if preserve_negatives:
            lr, lg, lb = r0 * exp_k, g0 * exp_k, b0 * exp_k
        else:
            lr = max(r0 * exp_k, 1e-8)
            lg = max(g0 * exp_k, 1e-8)
            lb = max(b0 * exp_k, 1e-8)

        rec_r = (RECORD_R[0] * lr + RECORD_R[1] * lg + RECORD_R[2] * lb) * bal_r
        rec_bg = (RECORD_BG[0] * lr + RECORD_BG[1] * lg + RECORD_BG[2] * lb) * bal_bg

        d_r = _relief_density(rec_r, gain)
        d_bg = _relief_density(rec_bg, gain)
        d_mid = 0.5 * (d_r + d_bg)
        d_r = d_mid + dye_strength * (d_r - d_mid)
        d_bg = d_mid + dye_strength * (d_bg - d_mid)

        or_ = math.exp2(-(ABSORB_R[0] * d_r + ABSORB_R[1] * d_bg))
        og_ = math.exp2(-(ABSORB_G[0] * d_r + ABSORB_G[1] * d_bg))
        ob_ = math.exp2(-(ABSORB_B[0] * d_r + ABSORB_B[1] * d_bg))

        out[i, 0] = r0 + amount * (or_ - r0)
        out[i, 1] = g0 + amount * (og_ - g0)
        out[i, 2] = b0 + amount * (ob_ - b0)
    return out.reshape(arr.shape)


SOURCE = f"""// CHROMA — Technicolor Two-Colour Dye Transfer (No. II / III, interpretive)
// Input / Output: Scene-linear Rec.709 (connect after camera CST, before display transform).
// Model: Two separation records (red-orange and blue-green) -> inverse relief optical density
//        -> complementary cyan and red-orange subtractive dye absorption.
// Provenance: Creative interpretive model. No measured historical filter or dye spectra claimed.

DEFINE_UI_PARAMS(EXPOSURE, Exposure stops, DCTLUI_SLIDER_FLOAT, 0.0f, -4.0f, 4.0f, 0.01f)
DEFINE_UI_PARAMS(CONTRAST, Contrast, DCTLUI_SLIDER_FLOAT, 1.0f, 0.4f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(BALANCE, Red Cyan balance, DCTLUI_SLIDER_FLOAT, 0.0f, -2.0f, 2.0f, 0.01f)
DEFINE_UI_PARAMS(DYE_STRENGTH, Dye separation, DCTLUI_SLIDER_FLOAT, 1.0f, 0.0f, 1.5f, 0.01f)
DEFINE_UI_PARAMS(AMOUNT, Look amount, DCTLUI_SLIDER_FLOAT, 1.0f, 0.0f, 1.0f, 0.01f)
DEFINE_UI_PARAMS(PRESERVE_NEGATIVES, Preserve negative RGB, DCTLUI_SLIDER_INT, 0, 0, 1, 1)

__DEVICE__ float fl_2strip_relief(float record, float gain)
{{
    float safe = _fmaxf(record, 1e-8f);
    float stops = _log2f(safe / {GREY_ANCHOR:.8f}f);
    float load = _log2f(1.0f + {(1.0 - GREY_ANCHOR) / GREY_ANCHOR:.8f}f * _exp2f(-stops * gain));
    return (load / (1.0f + load * {RELIEF_COMP:.8f}f)) * {RELIEF_NORM:.8f}f;
}}

__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)
{{
    float exp_k = _exp2f(EXPOSURE);
    float lr = p_R * exp_k;
    float lg = p_G * exp_k;
    float lb = p_B * exp_k;
    if (PRESERVE_NEGATIVES == 0) {{
        lr = _fmaxf(lr, 1e-8f);
        lg = _fmaxf(lg, 1e-8f);
        lb = _fmaxf(lb, 1e-8f);
    }}

    float bal_r = _exp2f(0.5f * BALANCE);
    float bal_bg = _exp2f(-0.5f * BALANCE);

    float rec_r = ({RECORD_R[0]:.6f}f * lr + {RECORD_R[1]:.6f}f * lg + {RECORD_R[2]:.6f}f * lb) * bal_r;
    float rec_bg = ({RECORD_BG[0]:.6f}f * lr + {RECORD_BG[1]:.6f}f * lg + {RECORD_BG[2]:.6f}f * lb) * bal_bg;

    float gain = _fmaxf(0.05f, {BASE_GAIN:.6f}f * CONTRAST);
    float d_r = fl_2strip_relief(rec_r, gain);
    float d_bg = fl_2strip_relief(rec_bg, gain);

    float d_mid = 0.5f * (d_r + d_bg);
    d_r = d_mid + DYE_STRENGTH * (d_r - d_mid);
    d_bg = d_mid + DYE_STRENGTH * (d_bg - d_mid);

    float out_r = _exp2f(-({ABSORB_R[0]:.6f}f * d_r + {ABSORB_R[1]:.6f}f * d_bg));
    float out_g = _exp2f(-({ABSORB_G[0]:.6f}f * d_r + {ABSORB_G[1]:.6f}f * d_bg));
    float out_b = _exp2f(-({ABSORB_B[0]:.6f}f * d_r + {ABSORB_B[1]:.6f}f * d_bg));

    return make_float3(
        p_R + AMOUNT * (out_r - p_R),
        p_G + AMOUNT * (out_g - p_G),
        p_B + AMOUNT * (out_b - p_B)
    );
}}
"""


def build() -> str:
    return SOURCE
