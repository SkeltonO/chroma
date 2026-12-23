# FilmLab Rendering Contract — Python Engine vs C++ Core

Defines the exact parameter mapping between `filmlab/pipeline.py::chain()` (Python)
and `ofx/src/filmlab_core.h::Params` (C++). Every render control in one
implementation must have a corresponding field in the other, or an explicit,
documented reason for the difference.

## Parameter mapping

| Python `chain()` kwarg | C++ `Params` field | Notes |
|---|---|---|
| `natural_v1` | `naturalV1` | Implies `preserveNegatives=True` when set |
| `preserve_negatives` | `preserveNegatives` | Default 0 (Legacy clamps negatives before log2) |
| `exposure` | `exposure` | Stops of scene exposure |
| `wb` | `wb[3]` | Per-channel white balance gains |
| `printer` | `printer[3]` | Per-channel printer light (stops) |
| `printer_power` | `printerPower` | Master print light (stops) |
| `contrast` | `contrast` | Negative straight-line slope scale |
| `push` | `push` | Negative development (stops); also `printPush` in C++ |
| `dev_fog` | `devFog` | Negative base fog lift |
| `bleach` | `bleach` | Negative bleach bypass (0..1) |
| `silver_tone` | `silverTone` | Bleach tint (R=+0.05, B=-0.05 per unit) |
| `amount` | `amount` | Blend of look over source (0..1) |
| `layer_speed` | `layerSpeed[3]` | Per-layer exposure trim (stops) |
| `layer_gamma` | `layerGamma[3]` | Per-layer contrast multiplier |
| `layer_dmax` | `layerDmax[3]` | Per-layer density ceiling multiplier |
| `neg_toe_scale` | `negToeScale` | Negative toe softness scale |
| `neg_shoulder_scale` | `negShoulderScale` | Negative shoulder softness scale |
| `neg_dmin_offset` | `negDminOffset` | Negative base density offset |
| `prt_toe_scale` | `prtToeScale` | Print toe softness scale |
| `prt_shoulder_scale` | `prtShoulderScale` | Print shoulder softness scale |
| `prt_dmin_offset` | `prtDminOffset` | Print base density offset |
| `print_density_trim` | `printDensityTrim` | Print aim density shift |
| `printer_points` | `printerPoints[3]` | Lab printer points (25 = neutral) |
| `printer_cal` | `printerCal[3]` | Calibration printer points |
| `prt_bleach` | `prtBleach` | Print bleach bypass (0..1) |
| `lamp_ceiling` | `lampCeiling` | Print lamp ceiling (points) |
| `ceiling_softness` | `ceilingSoftness` | Lamp ceiling roll-off (0..0.9) |
| `screen_base` | `screenBase` | Print base density floor |
| `input_range` | `inputRange` | Scene range for conditioning (stops) |
| `target_range` | `targetRange` | Stock range for conditioning (stops) |
| `condition_pivot` | `conditionPivot` | Conditioning pivot (0.18) |
| `saturation_aware` | `saturationAware` | 0=per-layer, 1=luminance-aware |
| `processing_mode` | `processingMode` | 0=neg→print, 1=neg preview, 2=print only, 3=digital |
| `anti_halation` | `antiHalation` | 0..1 anti-halation backing |
| `highlight_softness` | `highlightSoftness` | Highlight roll-off (0..1) |
| `film_filter` | `filmFilter[3]` | Filter gains applied pre-exposure |
| `projector_power` | `projectorPower` | Projector lamp power |
| `projector_light` | `projectorLight[3]` | Per-channel projector tint |
| `developer_competition` | `developerCompetition` | Interlayer coupling strength |
| `bleach_bias` | `bleachBias[3]` | Per-layer retained-silver weight |
| `midtone_expansion` | `midtoneExpansion` | Midtone density lift |
| `chroma_expansion` | `chromaExpansion` | Opponent-space colour boost |
| `output_black` | `outputBlack` | Black point lift/crush |
| `blue_yellow_amount` | `blueYellow` | Blue-vs-yellow axis tint |
| `mtf_acutance` | `mtfAcutance` | Negative MTF edge overshoot |
| `mtf_softness` | `mtfSoftness` | Negative MTF high-frequency roll-off |
| `mtf_radius` | `mtfRadius` | Negative MTF radius (px) |
| `mtf_pressure` | `mtfPressure` | Master MTF strength |
| `digital_contrast` | `digitalContrast` | Digital path contrast |
| `digital_pivot` | `digitalPivot` | Digital path pivot |
| `diffusion_amount` | `diffusionAmount` | Optical diffusion amount |
| `diffusion_radius` | `diffusionRadius` | Optical diffusion radius (px) |
| `saturation` | `saturation` | Dye crosstalk blend toward identity |
| `neg_halation_amount` | *(buffer-level)* | Applied to whole frame, not per-pixel |
| `neg_halation_radius` | *(buffer-level)* | Applied to whole frame |
| `neg_halation_threshold` | *(buffer-level)* | Applied to whole frame |
| `neg_halation_weights` | `halationWeights[3]` | Per-channel halation bleed weights |
| `prt_halation_amount` | `prtHalationAmount` | Print halation (buffer-level) |
| `prt_halation_radius` | `prtHalationRadius` | Print halation radius |
| `prt_halation_threshold` | `prtHalationThreshold` | Print halation threshold |
| `prt_halation_weights` | `prtHalationWeights[3]` | Print halation weights |
| `light_wrap_amount` | `lightWrapAmount` | Light wrap glow amount |
| `light_wrap_radius` | `lightWrapRadius` | Light wrap glow radius |
| `light_wrap_threshold` | `lightWrapThreshold` | Light wrap threshold |
| `light_wrap_colour` | `lightWrapColour[3]` | Light wrap tint |
| `texture_sync` | `textureSync` | 1 = one texture set (negative's) |
| `prt_mtf_acutance` | `prtMtfAcutance` | Print MTF acutance |
| `prt_mtf_softness` | `prtMtfSoftness` | Print MTF softness |
| `prt_mtf_radius` | `prtMtfRadius` | Print MTF radius |
| `prt_grain_amount` | `prtGrain` | Print grain amount |
| `prt_grain_size` | `prtGrainSize` | Print grain size |
| `prt_grain_density` | `prtGrainDensity` | Print grain density |
| `prt_grain_colour` | `prtGrainColour` | Print grain colour |
| `prt_grain_seed` | `prtSeed` | Print grain seed |
| `grain` | `grain` | Negative grain amount |
| `grain_size` | `grainSize` | Negative grain size |
| `grain_density` | `grainDensity` | Negative grain density |
| `grain_colour` | `grainColour` | Negative grain colour |
| `seed` | `seed` | Negative grain seed |
| `input_transfer` | *(OFX decode)* | Decoded before renderPixel |
| `input_is_linear` | *(OFX decode)* | Decoded before renderPixel |
| `display` | *(OFX encode)* | Encoded after renderPixel |
| `output` | *(OFX encode)* | Encoded after renderPixel |
| `stop_after` | *(OFX stage)* | Controls render target |
| `curves` | `masterCurves`, `responseMask`, `response`, `knots` | Master curves string |
| `test_pattern` | *(OFX render)* | Applied in render loop, not Params |

## C++-only parameters (no Python equivalent)

| C++ `Params` field | Purpose |
|---|---|
| `masterCurves` | Set from `P_MASTER_CURVES` string in OFX plugin |
| `responseMask` | Set from master curves parsing |
| `response[36]` | Set from master curves parsing |
| `knots[54]` | Set from master curves parsing |
| `spectral` | Set from `P_DNS` (Digital Negative Space) |
| `extendedOutput` | Derived from output encoding + spectral/natural_v1 |
| `dyeSeparation` | Set from `P_SEPARATION` |
| `printPush` | Post-curve print density adjustment (not in Python) |
| `negMix[3]`, `printMix[3]` | Grain trims |
| `negSpread[3]`, `printSpread[3]` | Halation radius offsets |
| `negInteraction[3]`, `printInteraction[3]` | Interaction terms |

## Python-only parameters (no direct C++ field)

| Python `chain()` kwarg | Handling in C++ |
|---|---|
| `input_transfer` | Decoded by OFX `decodeTransfer()` before `renderPixel` |
| `input_is_linear` | Decoded by OFX `decodeTransfer()` before `renderPixel` |
| `display` | Encoded by OFX `linearToSrgb()` / `encodeTimeline()` after |
| `output` | Encoded by OFX `encodeTimeline()` after |
| `stop_after` | Controls OFX render stage (not passed to renderPixel) |
| `test_pattern` | Applied in OFX render loop before buffer fill |

## Design rules

1. **No silently dropped parameters.** Every Python `chain()` kwarg must either map to a C++ `Params` field or be handled at the OFX render-loop level (decode/encode/buffer operations).

2. **Default values must match.** `Params::defaultParams()` must produce identical renders to Python `chain()` with all defaults.

3. **`natural_v1` implies `preserve_negatives`.** In both implementations, setting `natural_v1=True` enables signed decode and skips the pre-curve negative clamp.

4. **Halation and diffusion are buffer-level.** These operate on the whole frame in the OFX render loop, not per-pixel through `Params`. This is intentional — they require neighbour access.

5. **Master curves are C++-side.** The `curves` parameter in Python is serialized to a string and parsed by `readMasterCurves()` in C++, populating `masterCurves`, `responseMask`, `response`, `knots`.

## Files implementing this contract

- `filmlab/pipeline.py::chain()` — Python reference implementation
- `ofx/src/filmlab_core.h::Params` — C++ shared core
- `ofx/src/filmlab_ofx.cpp::render()` — OFX glue (parameter → Params mapping)
- `filmlab/look.py::chain_kwargs()` — Look preset → Python kwargs mapping
- `filmlab/dctl.py::build()` / `build_preset()` — DCTL shader generation

## Verification

The `test_ofx_parity.py` test suite compiles the C++ core and compares every output
against the Python engine across all stocks and 26 scenarios. Any mapping divergence
shows up as a test failure.

## Unsupported backends

| Backend | Status | Reason |
|---|---|---|
| CPU | Production | Reference implementation, used by all parity tests |
| Metal | Production | Apple Silicon blur pass; CPU fallback identical algorithm |
| DCTL | Production | GPU shader in DaVinci Resolve; scene-linear only, no spatial effects |
| CUDA | Unsupported | Not implemented; no NVIDIA GPU target in source tree |
| OpenCL | Unsupported | Not implemented; no OpenCL backend in source tree |

The DCTL cannot read neighbouring pixels, so halation, diffusion, MTF, and print halation
are not available in DCTL mode. See `filmlab/dctl.py` template header comment for the
node recipe workaround (halation in Resolve via separate nodes).
