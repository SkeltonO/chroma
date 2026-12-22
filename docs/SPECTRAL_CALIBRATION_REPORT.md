# Spectral calibration and flagship curve checks

## Existing DNS tables

Run `python3 tools/audit_stocks.py --dns`. The audit reads the compiled constants from
[the shared header](../ofx/src/dns_tables.h), rounds each to float32 and evaluates
the formulas in float64 independently of the renderer. With the current tables the
three-stage neutral derivative has condition number 2.75524, maximum elementwise
inverse residual 4.75e-8 and capture white error 1.49e-8. Across 33 equal-density
triplets from −4 to +4, maximum relative transmission error is 1.10e-7 against
10 raised to minus density. Negative values here represent relative offsets.
The regression budget of four float32 epsilons allows for coefficient rounding
and accumulation across multiple matrices. It applies only to these table identities.

[Generation](../tools/gen_negative_space.py) uses the CIE observer and D65
[with separate data attribution](digital-negative-space.md#data-attribution).
The signed basis is integrated into the 3×3 capture matrix. Spectral sensitivities,
printer weighting and dye absorption use shared Gaussian approximations.
The two 81-band transmission stages normalise dye weights at each wavelength.
These checks cannot validate LED spectra, stock-specific masking, projected colour,
actual GPU arithmetic or photographic quality. Keep the existing DNS opt-in pending
independent film measurements and host comparisons.

## Local 5219 and 2383 analysis

Run `python3 tools/audit_stocks.py --curves reference/datasheets/curves` with
authorised local CSVs. The JSON includes input SHA-256, the log exposure origin,
six fitted coefficients per channel and validation errors. Files are outside Git.
No manufacturer curves or new runtime coefficients are distributed here.

Local extraction notes in each stock's SOURCE.md identify Kodak H-1-5219t
(November 2007, 3200 K, 1/50 s, ECN-2, Status M) and H-1-2383t
(March 2005, p. 5, filtered tungsten, 1/500 s, ECP-2D, Status A).
The 2383-v3 extraction uses corrected plot-frame axes. The older 2383 green
CSV starts at −0.006 density versus +0.04749 in v3. Verify the plot registration
against the original before promotion. The 2383 notes distinguish 1.09/1.06/1.03
Status A LAD aims from the visual neutral. The shipped scalar 1.06 is a simplification.

Stock and layer | Samples | Analytic RMSE | Linear RMSE | SHA-256 prefix
---|---:|---:|---:|---
5219 R | 95 | 0.002034 | 0.000337 | 40e0d46c48b0
5219 G | 95 | 0.002943 | 0.000394 | e6d716b908cc
5219 B | 625 | 0.004568 | 0.000011 | 9000dd32ed83
2383-v3 R | 69 | 0.009717 | 0.003370 | d8aae9ff3073
2383-v3 G | 67 | 0.005372 | 0.002963 | 36965474cdb5
2383-v3 B | 71 | 0.016040 | 0.004107 | 08725c4c5536

Errors are optical density units on alternate held-out points from the same
digitisation. Fit the remaining points including both endpoints. Subtract
the log10 exposure interval midpoint and divide by log10(2) to obtain stops.
That origin is arbitrary. The analytic candidate uses the existing soft-clipped
line and bounded multistart solver. Linear interpolation uses monotone knots
with cumulative maximum. No descending segments occurred. Closely spaced
samples favour interpolation, especially the densely sampled 5219 blue plot.
These are new candidate fits, independent of the current modelled stock parameters.

The original plot resolution, exposure registration and sample correlations
prevent an independent uncertainty estimate. Check extraction licences, confirm
camera grey and LAD, compare uniformly sampled slopes, verify sensitivity and
dye labels against the corrected sheets, and validate separate film samples
before selecting a model or changing the catalogue. See the
[full inventory](STOCK_PROVENANCE_REPORT.md).

## Should the fitted pair replace the shipped pair?

**Keep the shipped pair.** The fitted candidate has substantially darker shadows
and greater neutral drift in this controlled experiment. The difference warrants
a registration study before judging either rendition on photographs.

Run `python3 tools/compare_flagship.py reference/datasheets/curves`. This uses only
local CSVs and keeps fitted coefficients in memory. The independently evaluated
legacy path agrees with the texture-free Python chain at `print_linear` on 45
seeded RGB samples (`tests/test_compare_flagship.py`, relative tolerance 1e-9,
absolute 1e-12). This isolates the H&D stages and existing dye mixing before
projection, display encoding and external colour management.

The fitted pair shares the same absolute log10 H axis across negative channels
after undoing each fit's centring. Match green density above fitted base at 18%
to the legacy green density above base. This gives log10 H = −1.64421, an
**assumed** registration. Independently balance each printer channel to density
1.06 at that grey and normalise the resulting transmission to 0.18. This
deliberately holds the engine's common aim fixed. A ±1 stop shift in negative
registration with fresh printer balance is a sensitivity check, not a confidence
interval. Extreme exposures extrapolate the analytic model beyond the data.

On a −12 to +12 stop neutral wedge at 1/8-stop spacing, all four responses
increase strictly. Output columns below are log2(Y / 0.18), with linear Rec.709
Y. Slope is the centred derivative at grey. Spread is the largest within-patch
range of log2 RGB over the wedge.

Pair | −4 in | −2 in | +2 in | +4 in | Slope | Spread (stops) | Colour RMS
---|---:|---:|---:|---:|---:|---:|---:
Legacy | −5.348 | −3.121 | 2.619 | 3.284 | 1.565 | 0.086 | 0
Fitted −1 | −6.575 | −3.887 | 2.287 | 3.064 | 1.659 | 0.573 | 0.318
Fitted | −7.370 | −4.057 | 2.288 | 3.060 | 1.675 | 0.666 | 0.389
Fitted +1 | −7.704 | −4.109 | 2.281 | 3.047 | 1.676 | 0.657 | 0.413

Colour RMS compares RGB divided by each output's Y against legacy across
RGB and CMY patches (0.9 high, 0.1 low, scaled to Y = 0.18 then exposed at
−2, 0 and +2 stops). This measures relative channel changes at equalised Y.
It cannot establish perceptual error, preferred skin rendition or stock accuracy.

### Channel checks and remaining uncertainty

The local cyan-, magenta- and yellow-forming sensitivity CSV maxima occur at
650.8, 548.5 and 402.2 nm for 5219 and 691.6, 548.0 and 465.0 nm for 2383.
Their order supports the red, green and blue layer assignment. Sensitivity
is distinct from dye absorption. The 5219 extraction notes flag swapped cyan
and yellow dye labels on the older plot. The local files contain only midscale
neutral and minimum density dye curves for 5219 and no separate 2383 dye curves.
The available CSVs cannot independently resolve that label issue. No dye data
were inferred or substituted. Until the source plots and viewing conditions
are verified, the fitted comparison remains a three-channel experiment.
