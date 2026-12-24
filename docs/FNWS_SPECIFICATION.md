# CHROMA Negative Working Space (FNWS) specification

FNWS is the signed, reversible three-channel working coordinate implemented in
`filmlab/fnws.py`. It uses DaVinci Wide Gamut (DWG) primaries and a D65 white
point. It adds no primaries for branding and makes no claim of being a display
space. Tests enforcing this contract live in `tests/test_fnws.py`.

## Primaries and white point

| Primary | x | y |
|---|---|---|
| R | 0.800 | 0.313 |
| G | 0.168 | 0.987 |
| B | 0.079 | 0.000 |
| White (D65) | 0.3127 | 0.3290 |

These are identical to `filmlab.spaces.PRIMARIES["davinci_wide"]`. The Rec.709
helpers `fnws_from_rec709_linear` and `fnws_to_rec709_linear` call
`filmlab.spaces.from_rec709(..., "davinci_wide")` and `to_rec709(...)`. Both
spaces share D65, so the conversion is a matrix change of primaries with no
chromatic adaptation. The neutral axis is preserved: equal Rec.709 channels map
to equal DWG channels and back.

## Signal contract

| Stage | Domain | Units and range |
|---|---|---|
| Input to `fnws_encode` | Scene-linear RGB on DWG primaries | Float, unbounded, signed (negative, zero, > 1 allowed) |
| Output of `fnws_encode` | FNWS code values | Float, unbounded, signed; `0.0` = middle grey, one unit = one stop in the log region |
| Input to `fnws_decode` | FNWS code values | Float, unbounded, signed |
| Output of `fnws_decode` | Scene-linear RGB on DWG primaries | Float, unbounded, signed |

- Encode and decode are elementwise on scalars or arrays. The Rec.709 helpers
  take an RGB value on the last axis and preserve the leading shape.
- There is no implicit normalisation to 0…1, no display transfer function, no
  implicit clamp, and no hidden scale factor.
- `decode(encode(x))` recovers `x` to floating-point rounding, subject to the
  precision and toe-resolution limits below. `encode(decode(y))` recovers `y`
  on the same terms.
- Middle grey is the scene-linear constant `MIDDLE_GREY = 0.18`; the toe
  boundary is `TOE = 0.02`. Both are defined in scene-linear units.

## Encoding and decoding

Let `x` be scene-linear RGB, `y` the FNWS code value, `G = 0.18`,
`TOE = 0.02`, and `y_toe = log2(TOE / G)`.

Encode:

```
y = log2(x / G)                                      x > TOE
y = y_toe + (x - TOE) / (TOE * ln 2)                 x <= TOE
```

Decode:

```
x = G * 2^y                                          y > y_toe
x = TOE + (y - y_toe) * (TOE * ln 2)                 y <= y_toe
```

Constants in float64:

| Constant | Value |
|---|---|
| `y_toe = log2(0.02 / 0.18)` | `-3.169925001442312` |
| toe slope `1 / (0.02 ln 2)` | `72.13475204444816` |
| inverse toe slope `0.02 ln 2` | `0.013862943611198907` |
| `y(0)` = `y_toe - TOE * slope` | `-4.612620042331276` |

## Grey scale

Middle grey maps exactly: `encode(0.18) = 0.0` and `decode(0.0) = 0.18`.
Above the toe, one unit is one stop of exposure:

| Scene-linear x | FNWS y | Relationship |
|---|---|---|
| `0.0` | `-4.612620` | Black is finite, not `-infinity` |
| `0.02` | `-3.169925` | Toe join |
| `0.045` | `-2.0` | 2 stops below grey |
| `0.09` | `-1.0` | 1 stop below grey |
| `0.18` | `0.0` | Middle grey |
| `0.36` | `+1.0` | 1 stop above grey |
| `0.72` | `+2.0` | 2 stops above grey |
| `1.0` | `+2.473931` | Extrapolated log |
| `4.0` | `+4.473931` | Extrapolated log |
| `10.0` | `+5.795859` | Extrapolated log |

## Toe continuity

At `x = TOE = 0.02` both encode branches agree in value (`y_toe`) and slope:

- Log branch derivative: `d(log2(x / G))/dx = 1 / (x ln 2)`, which at
  `x = 0.02` is `72.13475204444816`.
- Linear toe branch slope: `1 / (TOE ln 2)`, the same value.

The decode join at `y = y_toe` is likewise continuous in value (`x = 0.02`)
and slope: both branches have derivative `TOE * ln 2 = 0.013862943611198907`
there. The piecewise function is C1 continuous at the join; its second
derivative changes at the join, which is the intended piecewise definition.

This is the black-conditioning mechanism: `log(0)` is never evaluated on the
input path, so `x = 0` maps to the finite value `-4.612620042331276`, and
negative scene values continue linearly below that.

## Valid range, dynamic range, and conditioning

- Encode is finite for every finite float64 input. Above the toe the log
  branch is unbounded upward; at and below the toe the linear branch is
  unbounded downward and accepts negative `x`. There is no clamp at either end.
- Decode is finite over the representable float64 domain: the log branch
  (`G * 2^y`) overflows float64 at `y >= 1024`; the linear toe branch is
  finite until roughly `|y| ~ 2.5e306`. Neither produces a clamp; results
  beyond binary-float range become `inf` by IEEE arithmetic.
- FNWS is float32 transport safe for the tested ranges. Transporting code
  values through float32 gives a maximum absolute round-trip error of
  `7.92e-08` scene-linear units over samples from `-1.0` through `1.0`
  (including the toe and negative values; the test budget is `1e-6`), and a
  maximum relative error of `6.61e-07` over `1.0` through `1e8`.
- Error grows with the magnitude of the encoded coordinate, so large scene
  values are judged by relative error. For positive decoded scene-linear
  values, the normal float32 ceiling corresponds to a code value of about
  `y = +130.47`; negative scene-linear values follow the linear toe branch and
  stay finite over the representable float32 range.
- Toe resolution floor: because the toe slope is about `72.13` code units per
  scene-linear unit, float32 rounding near `y(0) = -4.612620` (half an ulp
  divided by the slope) is about `3.3e-09` scene-linear units, and float64
  rounding is about `6.2e-18` scene-linear units. Positive values far below
  that floor map to the same code as zero; FNWS is reversible to floating-point
  resolution, not to infinite precision below the floor. Negative values are
  not folded into zero.
- Density shaping with negative `amount` close to `-1` expands distant
  coordinates through `sinh`; it can reach binary overflow at extreme `|y|`
  while remaining finite and NaN-free over realistic grading ranges.

## Signed handling

- `x < 0`: encoded by the linear toe branch, with `y < y(0) = -4.612620`.
  Negative scene values remain negative, ordered, and finite.
- `x = 0`: code value `-4.612620` (finite, not `-infinity`).
- `0 < x <= 0.02`: code value between `y(0)` and `y_toe`.
- `x > 0.02`: sign of `y` follows `x - 0.18`; `x = 0.18` gives exactly `0.0`.
- Encode and decode are strictly increasing over the whole real line. No
  value is clamped, folded to zero, or reflected.

## Operations inside FNWS

### Compatible: additive exposure

`fnws_add_stops(y, stops) = y + stops`. Above the toe, adding `+1` doubles the
decoded scene-linear value and `-1` halves it, exactly within floating
rounding. Adding the same stops to all channels preserves neutrality. Below
the toe the mapping is linear, so an additive stop is a constant code offset
rather than an exact multiplicative change; use the log region when exact
stop scaling matters.

### Compatible: slope contrast

`fnws_contrast(y, gamma, pivot=0.0) = pivot + (y - pivot) * gamma`.
`gamma = 1` is exact identity. `gamma > 1` increases the coordinate slope
around `pivot`, `0 < gamma < 1` decreases it, and `pivot = 0.0` is middle
grey. The operation is a straight line in the signed coordinate, not an RGB
gain. Negative or zero `gamma` are not validated or clamped; they fall
outside the meaningful positive-contrast range.

### Compatible: density shaping

`fnws_density(y, amount)` is an odd, strictly increasing, zero-preserving
smooth shaping around grey. `amount` must be finite and strictly greater
than `-1`; values at or below `-1`, and NaN/infinite values, raise
`ValueError` (rejected, not clamped). `amount = 0` returns `y` unchanged.

For `a = amount`, `k = |a|`:

```
a == 0:        f(y) = y
a > 0:         f(y) = asinh(a * y) / asinh(a)
-1 < a < 0:    s = -a,  f(y) = sinh(y * asinh(s)) / s
```

Properties:

- Odd: `f(-y) = -f(y)`; zero: `f(0) = 0`.
- Strictly monotonic with derivatives
  `a / (sqrt(1 + (a y)^2) asinh(a)) > 0` for `a > 0` and
  `cosh(y asinh(s)) * asinh(s) / s > 0` for `a < 0`.
- Smooth in `y` for fixed `amount`, and continuous through identity as
  `amount -> 0` from either side (both branches have derivative `1` at
  `y = 0` in the limit).
- Positive `amount` steepens the near-grey slope (derivative
  `a / asinh(a) > 1`) and compresses distant values; negative `amount`
  softens the near-grey slope (`asinh(s) / s < 1`) and expands distant
  values.

Implementation note: the literal form
`asinh(y * (1 + amount)) / asinh(1 + amount)` suggested as an example is not
identity at `amount = 0` (it equals `asinh(y) / asinh(1)`). The parameter
`k = |amount|` is used instead so the identity, continuity, and valid-range
contract hold.

### Incompatible operations

Ordinary RGB controls are not meaningful when applied to FNWS code values:

- Multiplicative RGB gain is not exposure in FNWS (exposure is additive stops).
- RGB offset, lift/gamma/gain, and arbitrary per-channel curves operate on
  scene-linear or video RGB, not on a log-like signed coordinate; they destroy
  the stop and neutrality relationships.
- Saturation, hue rotation, colour balance, RGB mixing, and matrix operations
  assume RGB channel values, not FNWS coordinates.
- LUTs, display transforms, legal-range clamps, and tools expecting 0…1
  clipped images do not apply; FNWS is unbounded and signed.

To use those operations, decode to scene-linear DWG with `fnws_decode` (or
`fnws_to_rec709_linear` when Rec.709 primaries are required), apply the
linear/scene operation, and encode again.

## What FNWS is not

- Not DNS (Digital Negative Space). DNS is the spectral 81-band density model;
  FNWS is a three-channel signed RGB working coordinate.
- Not a DaVinci Resolve timeline gamut or named colour space. It is not
  registered with Resolve and is not a display or output space. If used in a
  node graph, carry it as floating-point intermediate values, never label it as
  a timeline gamut and never insert it after a display transform.
- Not a stock-specific look or film emulation. It carries no stock curve,
  grain, halation, or measured spectral claim.
- Not a perceptual or uniform space and not an absolute photometric scale.
  It does not claim measured spectra, calibration accuracy, or metameric
  reproduction. Its only colour definition is the published DWG primaries and
  D65 white point, with the Rec.709 conversion provided by `filmlab.spaces`.
- Not a clamping container. It does not turn negative or super-white scene
  values into display-range values.

## Practical advantages over grading directly in scene-linear DWG

In scene-linear DWG, exposure is multiplicative gain and contrast is a power
or pivot operation whose strength changes with signal level. Small values and
negatives are awkward, and a plain logarithm would send black to `-infinity`.

FNWS makes those operations predictable:

- One unit equals one stop above the toe, so exposure is additive and
  independent of absolute level.
- Contrast is a straight slope around a chosen pivot, and `pivot = 0` is
  middle grey.
- The coordinate is signed and strictly monotonic, so below-grey and negative
  values survive and remain ordered.
- The linear toe keeps black finite with continuous value and slope, while
  round trips remain reversible and float32 transport stays within `1e-6`
  on the documented well-conditioned ranges.
- Ideal for intermediate node arithmetic (exposure, slope contrast, density
  shaping, difference/tracking in stop units). Display and native RGB grading
  belong outside FNWS, after decoding.

## Intentional clamps

None. `fnws_encode`, `fnws_decode`, `fnws_from_rec709_linear`,
`fnws_to_rec709_linear`, `fnws_add_stops`, and `fnws_contrast` do not clamp or
clip. `fnws_density` rejects invalid `amount` values (`<= -1`, NaN, or
infinite) with `ValueError` rather than clamping them. Implementations relying
on this contract must not add silent clamps.

## Verification

Run:

```
python3 -m unittest tests.test_fnws -v
```

The 18 tests check primaries and white point, exact middle grey, toe value
and slope continuity, strict monotonicity, signed/negative preservation,
neutral preservation, Rec.709 round trip, extreme finite values, float32
round-trip tolerances, additive stop scaling, contrast semantics, and density
identity/oddness/monotonicity/rejection/no-NaN behaviour.
