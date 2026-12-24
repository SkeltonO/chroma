# Natural v1 extraction

Standalone Python extraction of CHROMA Natural v1's display-transform
mathematics, for use without the OFX plugin or the full film chain.

## Source of truth

- Core C++: `ofx/src/filmlab_core.h`, `filmlab::naturalDisplay(float *q, float shoulder, float skin, float shadows)` (line ~586).
- Default Python chain: `filmlab/pipeline.py`, `natural_display(rgb)` (line ~716), called by `finish_display` / `chain` when `natural_v1=True`.
- Extracted module: `filmlab/natural.py` (`natural_display`, `natural_decode_signed`, `natural_encode_output`, `NATURAL_DCTL_TEMPLATE`, `natural_dctlsource`).

The previous draft in `filmlab/natural.py` did not match the core's
skin-balance, shadow/shoulder, and gamut-fit math. It has been replaced with a
direct float64 port of the core function. No hidden complexion or default
manipulation is applied: `shoulder=0`, `skin_balance=0`, `shadow_detail=0`
leave only the core's default SDR shoulder (`span = .82 - .32 * shoulder`,
i.e. `.82` at zero) and constant-luminance gamut fit.

## Signal contract

### Input

- Scene-linear RGB on Rec.709 primaries, D65 white, 0.18 middle grey.
- Signed/negative channel values are allowed. Non-positive luminance
  (`y <= 0`, including `y = 0` and negative `y`) maps the pixel to
  `[0, 0, 0]` exactly as the core does.
- If the source is encoded (sRGB, ACEScct, DaVinci Intermediate, ACES AP1,
  DaVinci Wide Gamut, LogC3, S-Log3, Log3G10), decode first with
  `natural_decode_signed(rgb, transfer)`, which delegates to
  `pipeline.decode_transfer(..., signed=True)` and preserves negative values
  (no silent clamping). `transfer="linear"` returns scene-linear values
  unchanged.
- `natural_display` accepts arrays shaped `(..., 3)` and returns float64 with
  the same shape.

### Luminance and display transform

Rec.709 luminance weights: `.2126, .7152, .0722`.

- Default shoulder span: `.82 - .32 * shoulder` (so zero -> `.82`).
- Above middle grey, mapped luminance is
  `.18 + span * t / (span + t)` with `t = y - .18`.
- `shadow_detail` adds a bounded toe lift
  `shadow * .018 * y / (.006 + y) * (1 - y/.18)^2` only below `.18`.
- `skin_balance` applies a broad, continuous warm-colour weight based on
  red-minus-blue, hue axis, and saturation; it moves chroma in a
  luminance-preserving direction (`-0.7152, +0.2848, -0.7152` weighted deltas)
  and is off at zero.
- All output channels are scaled by the mapped luminance and bounded by
  constant-luminance chroma fit toward the mapped luminance, then clamped to
  `[0, 1]`.

### Output and encodings

- `natural_display` returns **display-linear Rec.709**, SDR, clipped to
  `[0, 1]`. This is intentional: it is a display-bound transform. The gamut
  fit and final clips to `[0, 1]` are part of the core definition and must not
  be used on scene-referred HDR material.
- Reference white/headroom: display white is 1.0; SDR headroom beyond that is
  compressed by the shoulder then gamut-fit/clamped. There is no HDR output
  contract here.
- `natural_encode_output(linear, output="srgb", *, extended=False)` delegates
  to `pipeline.encode_output(linear, output, signed=bool(extended))`.
  Supported outputs are the pipeline's `OUTPUTS` (`srgb`, `linear`,
  `rec709_gamma24`, `davinci_intermediate`, `acescct`). With `extended=True`,
  signed values are preserved for extended outputs (`linear`, `acescct`,
  `davinci_intermediate`); sRGB and Rec.709 gamma 2.4 remain non-negative.
  Extended outputs bypass the SDR `natural_display` fit in the full pipeline,
  not inside `natural_display` itself.

### Exposure semantics

- `natural_display` performs no exposure, white balance, or scene-lighting
  conditioning. Exposure stops are applied upstream in scene-linear light
  before this stage. Middle grey remains `.18`; there is no auto-exposure and
  no implicit tone mapping of scene white.

### SDR only — HDR unsupported

- SDR Rec.709 only. HDR workflows (PQ/HLG, scene-referred HDR, ACES output,
  extended dynamic range) are unsupported and unvalidated for this extracted
  transform. `natural_display` clips at 1.0 by definition.

## Classification per mandate

- **Exact-equivalent:** `natural_display` reproduces the core
  `filmlab::naturalDisplay` SDR display stage. Defaults match
  `pipeline.natural_display` to <= 1e-12 (observed <= 5.6e-17).
- **Not reproduced:** the full Natural v1 chain is not reproduced here. The
  extraction is the lightweight display-only stage: no negative H&D curve,
  no dye crosstalk, no print H&D/transmittance, no spectral reconstruction,
  no grain, diffusion, halation, light wrap, MTF, or other texture stages.
- **What produces the pleasing look:** the photographic character comes from
  the upstream film formation stages (negative and print curves, spectral
  colour response, projector/digital finishing, and texture). The extracted
  stage only provides the Natural v1 display shoulder, optional skin chroma
  balance, optional shadow toe lift, and constant-luminance gamut fit. It is
  not a claim to replace the full spectral engine.

## DCTL template

`filmlab/natural.py` exposes `NATURAL_DCTL_TEMPLATE` and
`natural_dctlsource()`. The template defines a float32-style
`__DEVICE__ float3 naturalDisplay(float3 rgb, float shoulder, float skinBalance,
float shadowDetail)` that mirrors the core arithmetic (including
`! (y > 0)` black handling, span, toe lift, warm-colour weight, and ordered
gamut-fit limits). It uses only `float3` fields `.x/.y/.z`, `make_float3`,
`__DEVICE__`, and standard float arithmetic so it can be included after a
small shim or pasted into a DCTL. Extract it with:

```python
from filmlab.natural import natural_dctlsource
print(natural_dctlsource())
```

## Parity evidence

Test suite: `tests/test_natural_extraction.py` (run with
`python3 -m unittest tests.test_natural_extraction -v`).

Observed on the extraction run:

- Defaults vs `pipeline.natural_display` on 2500 random inputs:
  max abs difference `5.551115123125783e-17` (tolerance `1e-12`).
- Defaults vs pipeline on the grey ramp: `0.0`.
- Float32 rounding of output vs float64: `2.98e-08` (tolerance `1e-6`).
- Pinned shoulder/skin/shadow cases match the C++ core reference to `5e-8`
  (pinned table; test tolerance `5e-8`).
- C++ parity: test compiles a program including `ofx/src/filmlab_core.h` with
  `c++ -std=c++17 -O2 -Iofx/src -Iofx/include`, calls
  `filmlab::naturalDisplay(q, shoulder, skin, shadows)` on random and edge
  samples across parameter sets, and compares to Python with tolerance
  `1e-5` (passed).
- DCTL parity: test compiles `NATURAL_DCTL_TEMPLATE` with a `float3` shim and
  compares against Python with tolerance `1e-5` (passed).
- Bounded-output, neutral identity/monotonicity, non-positive-luminance,
  signed decode, and output-encode tests all passed (9/9 tests).
