# FilmLab Numerical Tolerances

Justified per-operation tolerances for backend parity testing. These are NOT
arbitrary — each is derived from the numerical properties of the operation.

## Tolerance philosophy

- float32 (C++/Metal/DCTL) vs float64 (Python engine): expect ~1e-7 relative
  error per operation; accumulated through the chain, worst-case ~1e-4
- Do NOT apply a single arbitrary Delta E threshold to unrelated domains
- Each tolerance is justified by the operation's numerical behavior

## Per-operation tolerances

### Negative H&D curve (curve.py::curve / filmlab_core.h::curveT)

| Quantity | Tolerance | Justification |
|---|---|---|
| Density | 1e-5 | Softmin/softmax with t=toe/shoulder (~0.15-0.2) has smooth derivatives; float32 rounding accumulates to ~1e-6 per evaluation |
| Speed solve (calibrate_speed) | 1e-4 | Bisection over 60 iterations; float32 vs float64 in the curve evaluation |

### Print H&D curve

| Quantity | Tolerance | Justification |
|---|---|---|
| Density | 1e-5 | Same softmin/softmax structure as negative curve |
| Print speed (calibrate_speed) | 1e-4 | Bisection; print gamma ~0.78 makes curve less steep than negative |

### Dye crosstalk matrix

| Quantity | Tolerance | Justification |
|---|---|---|
| Density after crosstalk | 1e-6 | Row-normalised 3x3 matrix multiply; float32 rounding ~1e-7 per element |

### Grain

| Quantity | Tolerance | Justification |
|---|---|---|
| Amplitude (std dev) | 5% | Stochastic — compared as distribution, not per-pixel; 4096 samples gives ~1.1% std error on std dev |
| Envelope | 1e-6 | Deterministic polynomial in density |

### Halation (blur)

| Quantity | Tolerance | Justification |
|---|---|---|
| CPU vs Metal | 2e-5 | Same separable Gaussian kernel; Metal uses simd float4, CPU uses float; kernel normalisation ensures sum=1 |
| CPU vs CPU (different implementations) | 1e-6 | Same algorithm, different loop ordering |

### Soft highlight

| Quantity | Tolerance | Justification |
|---|---|---|
| Output RGB | 1e-5 | Piecewise linear blend toward luminance; clamp at [0,1] is exact |

### Natural display (natural_v1)

| Quantity | Tolerance | Justification |
|---|---|---|
| Output RGB | 1e-12 | Analytic chroma compression; float32 vs float64 but operations are well-conditioned |

### Print transmittance → display encode

| Quantity | Tolerance | Justification |
|---|---|---|
| sRGB encode | 1e-6 | pow(x, 1/2.4) is well-conditioned for x in [0, 10] |
| Rec.709 gamma 2.4 | 1e-6 | pow(x, 1/2.4) |
| ACEScct encode | 1e-6 | Logarithmic with linear toe |

### DCTL shader (2-decimal codegen rounding)

| Quantity | Tolerance | Justification |
|---|---|---|
| Output RGB | 2e-5 | Constants are rounded to 7 significant digits in codegen; shader math matches engine |

## Backend parity test summary

| Test | Comparison | Tolerance | Probes |
|---|---|---|---|
| test_ofx_parity.py | Python engine vs C++ core | 5e-4 | Standard probes + camera space decodes |
| test_extended_parity.py | Python engine vs C++ core | 5e-4 | HDR, negative RGB, wide-gamut |
| test_dctl_agreement.py | Python engine vs DCTL shader | 2e-5 | Linear output range + saturation |
| test_metal.sh → test_metal.mm | CPU blur vs Metal blur | 2e-5 | Random + HDR + negative values, multiple sizes/sigmas |

## Test fixtures

- Standard probes: [0, 0.05, 0.18, 0.5, 1.0, 0.8/0.2/0.1, 0.1/0.3/0.7, ...]
- Extended probes: HDR [4, 16, 10], negative [-0.5, -0.2, 0.2, -0.01], wide-gamut [0.1/1.8/0.2, ...]
- 13 camera space decode grey codes (ACES, DI Wide, LogC3, S-Log3, Log3G10)

## Determinism

- Grain uses seeded RNG: `np.random.default_rng(seed)` in Python, hash-based lattice in C++
- Same seed produces statistically equivalent (not identical) results
- Metal blur is deterministic for the same input and kernel
