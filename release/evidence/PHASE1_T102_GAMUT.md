# Phase 1 T-102 — Input Gamut Conversion and Scene-Linear Processing

## Finding

The engine works in scene-linear Rec.709 (D65, mid-grey at 0.18). Camera spaces are decoded
to linear then rotated to Rec.709 via `to_rec709()` in `filmlab/spaces.py`.

## Spaces supported

| Space | Transfer | Primaries | White point | Matrix source |
|-------|----------|-----------|-------------|---------------|
| sRGB | sRGB gamma | Rec.709 | D65 | Derived from chromaticities |
| linear | — | Rec.709 | D65 | Identity |
| ACEScct | ACEScct | AP1 | D60 | Published ACES→Rec.709 matrix (D60→D65 adaptation) |
| DaVinci Intermediate | DI | DI Wide | D65 | Derived from chromaticities |
| ACES | ACEScct | AP1 | D60 | Published ACES→Rec.709 matrix |
| DaVinci Wide Gamut | DI | DI Wide | D65 | Derived from chromaticities |
| ARRI LogC3 | LogC3 | AWG3 | D65 | Derived from chromaticities |
| Sony S-Log3 | S-Log3 | S-Gamut3.Cine | D65 | Derived from chromaticities |
| RED Log3G10 | Log3G10 | REDWideGamutRGB | D65 | Derived from chromaticities |

## Matrix validation

Matrices in `spaces.py` are derived from published primaries and validated by white-point
self-mapping: RGB(1,1,1) must map to itself. A mistyped matrix fails immediately.

The ACES AP1 matrix uses the published ACES→Rec.709 matrix (with D60→D65 chromatic
adaptation) rather than deriving from chromaticities alone, which is correct — deriving
from chromaticities would silently use D60 as if it were D65.

## Issue: wide-gamut → Rec.709 rotation produces negatives

When a wide-gamut colour outside the Rec.709 gamut is rotated into Rec.709 primaries,
negative RGB values can result. Example: a saturated green in AP1 may decode to a negative
Rec.709 blue channel.

These negatives were clamped at `pipeline.py` line 1123-1124 (now conditioned on
`preserve_negatives`). The fix in T-101 allows them to survive into the film chain when
`preserve_negatives=True`.

## Recommendation

1. Document the gamut conversion contract (done in STAGE_CONTRACTS.md)
2. The `preserve_negatives` control lets users opt into scene-referred processing where
   negatives survive the gamut rotation
3. For display-referred pipelines (Legacy mode), negatives are clamped at stage 3 output,
   which is correct for display output but loses shadow colour information

## Evidence

- `filmlab/spaces.py` — matrix derivation and validation
- `filmlab/pipeline.py::decode_transfer()` — camera-space decode with signed option
- `ofx/src/filmlab_core.h::decodeCameraSpace()` — C++ equivalent
