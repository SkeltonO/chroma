# Phase 1 Findings — Scientific Correctness Audit

## T-101: Input transfer-function decoding — Rec.709 clamp of negative wide-gamut RGB

### Finding

Both the Python engine and the C++ core clamp negative RGB values to 0 (or 1e-8) in the default Legacy processing mode. This occurs at three points:

### 1. After exposure / white balance, before the negative curve

**Python** (`filmlab/pipeline.py`, line 1123-1124):
```python
if not natural_v1:
    lin = np.clip(lin, 1e-8, None)
```

**C++** (`ofx/src/filmlab_core.h`, line 874):
```cpp
if (!p.spectral && !p.naturalV1) lin[i] = fmaxf(lin[i], 1e-8f);
```

Effect: any negative RGB value produced by wide-gamut-to-Rec.709 conversion, or by exposure/WB adjustments that push a channel below zero, is destroyed before the film curve sees it. This is scene-linear data being clamp-truncated in the middle of the pipeline, not at a display-referred output boundary.

### 2. Input transfer decode (camera spaces)

**Python** (`decode_transfer`, line 174-177):
```python
lin = np.maximum(_decode_log(v, log), 0.0)
return np.maximum(SP.to_rec709(lin, primaries), 0.0)
```

**C++** (`decodeCameraSpace`, line 441-472):
```cpp
const float v = signedInput ? in[c] : std::max(0.0f, in[c]);
...
linear[c] = signedInput ? decoded : std::max(0.0f, decoded);
...
out[c] = signedInput ? v : std::max(0.0f, v);
```

Effect: for non-signed input (the default), negative values are clamped at three stages: before log decode, after log decode, and after primaries rotation. A wide-gamut camera space encoding that decodes to a negative Rec.709 value loses that information.

The `signed=True` path (used only by `natural_v1`) preserves negatives through all three stages.

### 3. Output encode (sRGB / Rec.709 gamma)

**Python** (`encode_output`, line 82-83):
```python
if not signed or output in ("srgb", "rec709_gamma24"):
    v = np.maximum(v, 0.0)
```

**C++** (`linearToSrgb`, line 554):
```cpp
if (v < 0.0f) v = 0.0f;
```

**C++** (`encodeTimeline`, line 480, Rec.709 gamma 2.4):
```cpp
out[c] = powf(std::max(0.f, rgb[c]), 1.f / 2.4f);
```

Effect: negative print transmittance values (which can legitimately occur from the film curve, especially in shadow regions with dye crosstalk) are clamped to 0 before display encoding. This is display-referred clipping, which is acceptable at the output boundary — but it should be explicit and documented, not scattered through the pipeline.

### Consistency assessment

Python and C++ clamp identically. Backend parity is preserved — both engines destroy negatives the same way. This is good for parity but means both share the same limitation.

### The `natural_v1` exception

When `natural_v1=True` (opt-in), `signed=True` is passed to `decode_transfer`, and the `if not natural_v1` clip at line 1124 is skipped. Negative values are preserved through the pipeline. The `naturalDisplay()` function then maps the result into the display gamut using a constant-luminance chroma compression that fits within the RGB cube without hard clipping.

This means the clamp issue only affects Legacy mode (the default). Natural v1 avoids it by design.

### Recommendation

1. **Document the clamping contract explicitly.** Define which stages are scene-referred (negatives allowed), density-referred (densities are always non-negative), and display-referred (clamping at output is expected).
2. **Move the line-1124 clamp to the display-referred boundary only.** The scene-linear data between decode and the negative curve should preserve negatives so that wide-gamut-to-Rec.709 conversions don't destroy shadow colour.
3. **Ensure `encode_output` / `linearToSrgb` only clamps at the final display output**, not at intermediate boundaries.
4. **Make the clamp behavior a controllable parameter** (e.g., `clamp_negatives`) so colour-managed pipelines can opt out of double transforms.
5. **Keep Legacy mode behavior unchanged by default** for backward compatibility; add an explicit opt-in for scene-referred negative preservation.

### Evidence location

- `filmlab/pipeline.py` lines 1123-1124, 162-177, 77-100, 37-39
- `ofx/src/filmlab_core.h` lines 872-874, 420-473, 477-502, 551-557

---

## T-102: Input gamut conversion and scene-linear processing

### Finding

The engine works in scene-linear Rec.709 (D65, mid-grey at 0.18). Camera spaces (ACES AP1, DaVinci Wide Gamut, ARRI Wide Gamut 3, S-Gamut3.Cine, REDWideGamutRGB) are decoded to linear then rotated to Rec.709 via `to_rec709()` in `filmlab/spaces.py`.

The rotation matrices in `spaces.py` are derived from published primaries and validated by white-point self-mapping. The ACES AP1 matrix uses the published ACES → Rec.709 matrix (with D60→D65 chromatic adaptation) rather than deriving from chromaticities alone, which is correct.

### Concern

When a wide-gamut colour is rotated into Rec.709 primaries, negative RGB values can result (e.g., a saturated green outside the Rec.709 gamut). These are clamped at line 1124 (see T-101). The colour information is lost before the film curve.

### Recommendation

Allow scene-linear negatives to survive into the film chain. The negative H&D curve operates on log exposure, which requires positive values — so a strategy is needed: either clamp at the curve input only (preserving the negative for the overall colour balance), or apply a chromatic adaptation / gamut mapping before the curve. This should be a documented processing choice.

---

## T-103: Scene-referred / density-referred / print-referred / display-referred contracts

### Not yet defined. Needed.

| Stage | Domain | Negatives allowed? | Clamping at boundary? |
| --- | --- | --- | --- |
| Input decode | scene-linear | No (Legacy), Yes (natural_v1) | Clamped at line 1124 |
| Exposure / WB | scene-linear | No (clipped at 1124) | Yes |
| Negative H&D curve | density (log10) | N/A (density is positive) | N/A |
| Dye crosstalk | density | N/A | N/A |
| Print H&D curve | density (log10) | N/A | N/A |
| Print transmittance | linear (0..1+) | No | Yes, at encode |
| Display output | encoded | No (sRGB/Rec.709 clamp) | Yes |

### Recommendation

Document these contracts in `docs/COLOUR_MANAGEMENT_CONTRACT.md` and the mathematical specification. Make the boundary between scene-referred and display-referred explicit: clamping happens only at the final encode, never in the middle of the chain.

---

## T-104 through T-110

Not yet started. Depend on T-101 through T-103 being resolved first.

### Priority order for Phase 1

1. **T-101** — Document and fix the negative-value clamp (most impactful on image quality)
2. **T-102** — Audit gamut conversion (related to T-101)
3. **T-103** — Define stage contracts (enables all subsequent audit tasks)
4. **T-104 to T-110** — Sequential audits of each processing stage

### Blockers

- None technical. Requires owner approval to change Legacy mode clamping behavior (backward compatibility concern).
- Changing the clamp at line 1124 will alter Legacy mode output for images with negative or near-zero values. This is a visual change that must be versioned and explicitly controlled per Section 03.

### Evidence location

- `release/evidence/PHASE1_FINDINGS.md` (this file)
- `filmlab/pipeline.py` — the chain function
- `ofx/src/filmlab_core.h` — the C++ core
