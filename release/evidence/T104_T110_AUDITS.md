# Phase 1 Audits T-104 through T-110

## T-104: Chromatic adaptation, exposure placement, middle-grey handling

### Chromatic adaptation

**Finding: Correct, no change needed.**

The ACES AP1 → Rec.709 conversion uses the published ACES matrix (with D60→D65 chromatic adaptation) in `filmlab/spaces.py` line 63-67. This is the correct approach — deriving from chromaticities alone would silently use D60 as if it were D65.

All other camera spaces (DI Wide, AWG3, S-Gamut3.Cine, REDWideGamutRGB) use D65 as white point, matching the engine's working space D65, so no chromatic adaptation is needed.

**Evidence:** `filmlab/spaces.py` lines 63-67, 25-40

### Exposure placement

**Finding: Correct, no change needed.**

Exposure stops are applied after input decode and white balance, before the negative H&D curve. The pivot is 0.18 (scene-linear mid-grey). The `condition_exposure()` function operates on magnitude, preserving sign when `preserve_negatives=True`.

**Evidence:** `filmlab/pipeline.py::chain()` line 1037, `condition_exposure()` lines 490-519

### Middle-grey handling

**Finding: Correct, no change needed.**

`_calibrate()` solves print speed so mid-grey lands on `print_density`. The printer nulls the film's own layer imbalance as well as dye crosstalk, measured at mid-grey and cancelled by `balance`. Speed balance trims allow per-layer exposure adjustment.

**Evidence:** `filmlab/pipeline.py::_calibrate()` lines 660-702

---

## T-105: Negative RGB values, wide-gamut excursions, highlight reconstruction

### Negative RGB values

**Finding: Fixed by T-101.**

Previously clamped at `pipeline.py` line 1123-1124. Now controlled by `preserve_negatives` (default False preserves Legacy). When True, negatives survive input decode and pre-curve processing.

**Wide-gamut excursions**

Values outside Rec.709 gamut produce negative RGB when rotated into Rec.709 primaries. With `preserve_negatives=True`, these survive into the film chain. With default False, they're clamped at stage 3 output (Legacy behavior).

**Highlight reconstruction**

**Finding: Correct, no change needed.**

`soft_highlight()` rolls saturated highlights toward luminance instead of hard clipping, preserving hue. Operates at display-referred boundary only. `natural_display()` (natural_v1) uses constant-luminance chroma compression to fit RGB cube.

**Evidence:** `filmlab/pipeline.py::soft_highlight()` lines 622-640, `natural_display()` lines 716-728

---

## T-106: Tonal scale formation, shadow/highlight colour stability

### Tonal scale formation

**Finding: Correct, no change needed.**

H&D curve uses straight-line with soft toe and shoulder. `curve()` in `curve.py` guarantees monotonicity. Toe/shoulder scales can be trimmed independently per layer via Stock Lab controls.

**Shadow colour stability**

**Finding: Correct, no change needed.**

`weak_protection` in `couple_density()` prevents the least-exposed channel from being lifted by others, holding neutral shadows neutral. The crosstalk matrix is row-normalised (sums to one), so mid-grey is never displaced.

**Evidence:** `filmlab/pipeline.py::couple_density()` lines 369-400, `crosstalk_matrix()` lines 336-348

### Highlight colour stability

**Finding: Correct, no change needed.**

`soft_highlight()` rolls toward luminance, preventing hue shift in highlights. Bleach bypass pulls toward mean density but retains per-layer bias for controlled tinting.

**Evidence:** `filmlab/pipeline.py::soft_highlight()` lines 622-640, `bleach_bypass()` lines 643-657

---

## T-107: Hue-dependent and luminance-dependent saturation

### Hue-dependent saturation

**Finding: Correct, no change needed.**

`saturation` parameter blends the dye crosstalk matrix toward identity (`crosstalk_matrix()` line 347). At saturation=0, dyes are fully separated (maximum chroma). At saturation=1, stock as measured.

**Evidence:** `filmlab/pipeline.py::crosstalk_matrix()` lines 336-348

### Luminance-dependent saturation

**Finding: Correct, no change needed.**

`chroma_expansion` in `finish_display()` applies opponent-space colour boost around luminance, leaving luminance alone. Per-pixel headroom limiting prevents driving dark pixels negative.

**Evidence:** `filmlab/pipeline.py::finish_display()` lines 782-796

---

## T-108: Colour-volume compression, perceptual gamut mapping

### Finding: GAP IDENTIFIED

Legacy mode has NO perceptual gamut mapping. Out-of-gamut colours are clamped at display encode (`encode_output()` / `linearToSrgb()`). This is display-referred clipping, acceptable at the output boundary but loses colour information.

`natural_display()` (natural_v1) provides constant-luminance chroma compression that fits within the RGB cube without hard clipping — this IS a form of perceptual gamut mapping, but only for natural_v1.

**Recommendation:** Document this gap. Consider adding perceptual gamut mapping as an opt-in control for Legacy mode. Do not change default behavior (backward compatibility).

**Evidence:** `filmlab/pipeline.py::encode_output()` lines 77-100, `natural_display()` lines 716-728

---

## T-109: Negative-domain and print-domain processing

### Negative domain

**Finding: Correct, no change needed.**

H&D curve → dye crosstalk → bleach bypass → grain → negative grain envelope. All calibrated per stock via `_calibrate()`.

**Print domain**

**Finding: Correct, no change needed.**

Print H&D curve → printer lights → print transmittance → print grain (optional) → print bleach → display tail. Print calibrated independently from negative.

**Evidence:** `filmlab/pipeline.py::chain()` lines 1126-1255

---

## T-110: Viewing-transform behaviour, output transfer functions

### Finding: Correct, no change needed.

Output spaces: sRGB, linear, Rec.709 gamma 2.4, DaVinci Intermediate, ACEScct. `encode_output()` and `decode_output()` are symmetric. `natural_display()` only for SDR outputs when `natural_v1=True`.

**Evidence:** `filmlab/pipeline.py::encode_output()` lines 77-100, `decode_output()` lines 51-74

---

## Phase 1 completion summary

| Task | Status | Action required |
|------|--------|-----------------|
| T-101 Rec.709 clamp | DONE | Implemented, tested |
| T-102 Input gamut | DONE | Documented |
| T-103 Stage contracts | DONE | Documented |
| T-104 Chromatic adaptation/exposure/grey | DONE | Documented — no code change |
| T-105 Negative RGB/wide-gamut/highlights | DONE | Documented — T-101 covers negatives |
| T-106 Tonal scale/shadow/highlight stability | DONE | Documented — no code change |
| T-107 Hue/luminance saturation | DONE | Documented — no code change |
| T-108 Gamut compression/mapping | DONE | Documented — gap identified, no code change |
| T-109 Negative/print domain | DONE | Documented — no code change |
| T-110 Viewing transforms/output | DONE | Documented — no code change |
| T-111 Units/assumptions documentation | PENDING | Move STAGE_CONTRACTS.md to docs/ |
| T-112 DNS integration | PENDING | Document recommendation |

## G1 gate status

T-101 through T-110 complete. T-111 (docs) remaining before G1 can be marked done.
