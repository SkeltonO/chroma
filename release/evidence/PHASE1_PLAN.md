# Phase 1 — Remaining Audit Plan (T-104 through T-112)

## T-104: Chromatic adaptation, exposure placement, middle-grey handling

**What to audit:**
- ACES AP1 (D60) → Rec.709 (D65) chromatic adaptation in `spaces.py` — uses published matrix, correct
- Exposure placement: `exposure` stops applied after decode, before negative curve — check pivot at 0.18
- Middle-grey handling: `_calibrate()` solves print speed so mid-grey lands on `print_density` — verify for all stocks
- `condition_exposure()` pivot at 0.18 — verify HDR compression doesn't shift grey

**Where:** `filmlab/pipeline.py::_calibrate()`, `condition_exposure()`, `filmlab/spaces.py`

**Expected:** No changes needed unless audit finds drift. Document current behavior.

## T-105: Negative RGB values, wide-gamut excursions, highlight reconstruction

**What to audit:**
- Negative RGB survival through stages 1-3 (fixed by T-101 `preserve_negatives`)
- Highlight reconstruction: `soft_highlight()` rolls toward luminance instead of clipping — verify no hue shift
- Wide-gamut excursions: values >1.0 preserved through print transmittance, clamped only at display encode

**Where:** `filmlab/pipeline.py::finish_display()`, `soft_highlight()`

**Expected:** Document current behavior. `soft_highlight` is already designed correctly.

## T-106: Tonal scale formation, shadow/highlight colour stability

**What to audit:**
- Shadow colour stability: `weak_protection` in `couple_density()` prevents weak channel lift
- Highlight colour stability: `soft_highlight()` preserves hue in highlights
- Tonal scale: H&D curve toe/shoulder shape, `midtone_expansion` doesn't move toe/shoulder

**Where:** `filmlab/pipeline.py::couple_density()`, `soft_highlight()`, `curve.py`

**Expected:** Document current behavior.

## T-107: Hue-dependent and luminance-dependent saturation

**What to audit:**
- `saturation` parameter: blends crosstalk matrix toward identity — affects hue-dependent saturation
- `chroma_expansion`: opponent-space colour boost around luminance — luminance-dependent
- `print_saturation`: linear-light colour around projected luminance

**Where:** `filmlab/pipeline.py::crosstalk_matrix()`, `finish_display()`

**Expected:** Document current behavior.

## T-108: Colour-volume compression, perceptual gamut mapping

**What to audit:**
- `natural_display()`: constant-luminance chroma compression to fit RGB cube — used by natural_v1
- No perceptual gamut mapping for Legacy mode — values are clamped, not mapped
- This is a known gap: Legacy mode clips out-of-gamut colours instead of mapping them

**Where:** `filmlab/pipeline.py::natural_display()`, `finish_display()`

**Expected:** Document the gap. Consider adding perceptual gamut mapping as opt-in.

## T-109: Negative-domain and print-domain processing

**What to audit:**
- Negative domain: H&D curve, dye crosstalk, bleach bypass, grain
- Print domain: print H&D curve, printer lights, print bleach, print grain
- Both domains calibrated independently via `_calibrate()`

**Where:** `filmlab/pipeline.py::chain()`, `_calibrate()`

**Expected:** Document current behavior.

## T-110: Viewing-transform behaviour, output transfer functions

**What to audit:**
- Output spaces: sRGB, linear, Rec.709 gamma 2.4, DaVinci Intermediate, ACEScct
- `encode_output()` / `decode_output()` symmetry
- `natural_display()` only for SDR outputs

**Where:** `filmlab/pipeline.py::encode_output()`, `decode_output()`

**Expected:** Document current behavior.

## T-111: Document all units, assumptions, reference white points, encoding domains, valid ranges

**Where:** `release/evidence/STAGE_CONTRACTS.md` (done), needs to be moved to `docs/`

**Expected:** Create `docs/COLOUR_MANAGEMENT_CONTRACT.md` and `docs/mathematical-specification.md`

## T-112: Evaluate density/negative-space integration into rendering modes

**What to audit:**
- Currently DNS is an optional effect (`processing_mode`, `spectral` flag)
- Should it be integrated into Natural rendering mode?
- Preserve explicit control and compatibility

**Where:** `filmlab/pipeline.py::chain()`, `processing_mode` parameter

**Expected:** Document recommendation. Do not change default behavior.

## Phase 1 completion criteria

- [ ] T-101: Rec.709 clamp fix implemented and tested (DONE)
- [ ] T-102: Gamut conversion audit documented (DONE)
- [ ] T-103: Stage contracts defined (DONE)
- [ ] T-104 through T-110: Each stage audited, findings documented
- [ ] T-111: Units/assumptions documented in docs/
- [ ] T-112: DNS integration recommendation documented
- [ ] G1 gate: Colour-management and image-formation contracts validated
