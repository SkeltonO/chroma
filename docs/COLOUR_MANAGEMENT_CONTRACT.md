# Colour Management Contract

Defines which CHROMA processing stages are scene-referred, density-referred,
print-referred and display-referred. Documents all units, assumptions, reference
white points, encoding domains and valid numerical ranges.

This contract governs where clamping is permitted and where it is not.

## Stage domains

| # | Stage | Domain | Unit | Negatives allowed? | Clamp at boundary? | Notes |
|---|-------|--------|------|-------------------|-------------------|-------|
| 1 | Input decode | Scene-referred | Linear light, Rec.709 primaries, D65 | Yes (if `preserve_negatives` or `natural_v1`) | No | Decode from sRGB/ACEScct/DI/LogC3/S-Log3/Log3G10/ACES/DI-Wide. Camera-space decode rotates primaries to Rec.709. Negative values can result from wide-gamut encodings and must be preserved into the chain. |
| 2 | Exposure / white balance | Scene-referred | Linear light, stops | Yes | No | `wb` gains and `exposure` stops applied in scene linear. Can push channels below zero. |
| 3 | Input conditioning | Scene-referred | Linear light | Yes | No | `input_range`/`target_range` stop compression. Operates on magnitude, preserves sign. |
| 4 | Negative H&D curve | Density-referred | log10 density | N/A (input must be >0) | Yes, at curve input | `lin = clip(lin, 1e-8)` before `log2(lin/0.18)`. This is the only legitimate pre-curve clamp: log requires positive input. |
| 5 | Dye crosstalk | Density-referred | log10 density | N/A | No | Row-normalised matrix, redistributes density. |
| 6 | Print H&D curve | Density-referred | log10 density | N/A | No | Print density always >= 0. |
| 7 | Print transmittance | Print-referred | Linear transmittance (0..1+) | No | Yes | `pow(10, -d_print) * gain`. Negative print density is unphysical. Clamp at transmittance boundary. |
| 8 | Display encode | Display-referred | Encoded (sRGB/Rec.709/DI/ACEScct) | No | Yes | Final clamp to [0,1] for sRGB/Rec.709 output. This is display-referred clipping and is expected. |

## Opt-in Technicolor transfer DCTLs

The [transfer DCTLs](COMPANION_DCTLS.md#technicolor-dye-transfer-6) replace
stages 4–7 with an estimated dye model. Combined and Negative accept
scene-linear Rec.709 D65 with middle grey at 0.18. The model floors record
and reference exposures at `1e-10` for logarithms after separation.

Negative writes log10 matrix densities bounded internally to [0, 2.75].
Process III uses R and G for its two records and writes zero to B. Process IV
uses all three channels. Feed these values directly to Print of the same
process in floating point. Preserve values above 1 and bypass all intervening
colour management, clipping and blending.

Print and Combined return relative linear Rec.709 print transmittance in
[0, 1]. Transfer timing floors adjusted optical density at zero. Display
encoding belongs downstream.

## Where clamping IS permitted

1. **Before the negative H&D curve** (stage 4 input): `lin = max(lin, 1e-8)`. Required because `log2(0)` is undefined. This is a mathematical necessity, not a creative choice.

2. **At print transmittance** (stage 7): negative transmittance is unphysical. `pow(10, -d)` with d < 0 gives values > 1, which is valid (specular highlights). Negative d values from the curve are not possible since density >= dmin >= 0.

3. **At final display encode** (stage 8): sRGB and Rec.709 cannot represent values outside [0,1]. Clamp here is display-referred and expected.

## Where clamping is NOT permitted

1. **Between input decode and the negative curve** (stages 1-3): Previously, `lin = clip(lin, 1e-8)` destroyed negative RGB values produced by wide-gamut-to-Rec.709 conversion. Fixed by the `preserve_negatives` control.

2. **Inside density calculations**: Density values from the H&D curve are always >= dmin >= 0, so no clamp needed.

3. **Between print transmittance and display encode**: The projector, chroma expansion, black point, etc. operate on linear light. Values can exceed 1.0 (specular highlights) and should be preserved until the final encode.

## The `preserve_negatives` control

- **Default: `False`** — Legacy mode, bit-identical to pre-1.3.0 behavior. Negatives are clamped at stage 3 output.
- **`True`** — Scene-referred negatives preserved through stages 1-3. The stage 4 clamp still applies (log requires positive input).
- **`natural_v1=True`** implies `preserve_negatives=True`.

## Numerical ranges

| Quantity | Valid range | Notes |
|----------|-------------|-------|
| Scene-linear RGB | (-inf, +inf) | With `preserve_negatives`; otherwise [0, +inf) |
| Exposure (stops) | -8 .. +8 | UI limit; mathematically unbounded |
| Density (log10) | 0 .. +inf | dmin >= 0, dmax is ceiling |
| Print transmittance | 0 .. +inf | >1 = specular highlight |
| Display-encoded RGB | [0, 1] | Clamped at final encode |
| Mid-grey | 0.18 | Scene-linear reference |
| White point | D65 (0.3127, 0.3290) | Engine working white |

## Known gap

Legacy mode has no perceptual gamut mapping: out-of-gamut colours are clamped at
display encode. `natural_v1` provides constant-luminance chroma compression
(`natural_display()`) that fits within the RGB cube without hard clipping — a
form of perceptual gamut mapping available only in Natural mode.

## Backward compatibility

Changing the stage 3 clamp default would alter Legacy mode output for images with
negative or near-zero scene-linear values. The default remains `True`
(`preserve_negatives=False`). Opting into scene-referred processing requires
explicitly setting `preserve_negatives=True` or `natural_v1=True`. This is a
versioned, explicitly controlled change.
