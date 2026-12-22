# Optics and texture validation

## Native CPU measurements

Run `python3 -B -m unittest discover -s tests -p test_image_controls.py` from the project root. The [test](../ofx/src/test_image_controls.cpp) compiles the production headers with C++17 and runs synthetic probes in a temporary directory. These measurements describe procedural settings in this checkout.

| Input and operation | Result |
| --- | --- |
| Opaque 129 × 129 black field, centred linear RGB impulse of 8, Diffusion amount 1, radius 4 px, emphasis 0 | Integrated red output/input 1.00000041. Horizontal RMS spread 3.96265 px. Transpose symmetry within 0.000001. |
| Unit step edge displaced one column per eight rows, same settings | All 97 interior scanlines monotonic within 0.000001. Both sides softened two columns from the edge. |
| 512 × 512 normalised grain lattice, size 1, seed 42 | Mean 0.009192 and second moment 1.000316. Mean product with seed 43 was −0.004211 and with offset (7919, 104729) was 0.004373. |

The energy tolerance of 0.00001 allows float convolution rounding. The lattice checks flag departures greater than 0.01 from zero mean, unit second moment or zero cross-product. These are deterministic regression bounds. Interpolation correlates neighbouring samples. The product probes precede the shared colour component and density envelope, so they cannot establish final grain covariance or temporal quality.

Standalone [lens](../ofx/src/test_lens.cpp) and [diffusion](../ofx/src/test_diffusion.cpp) tests also passed. Reproduce with the following commands.

```sh
mkdir -p build/validation-controls
for kind in lens diffusion controls; do
    c++ -std=c++17 -O2 -Iofx/include -Iofx/src "ofx/src/test_$kind.cpp" -o "build/validation-controls/$kind" &&
    "build/validation-controls/$kind" || exit 1
done
```

## Calibration boundaries

[Lens](../ofx/src/filmlab_lens.h) implements radial geometry, field-dependent sampling, fringe and frequency adjustments. Existing tests probe 24, 8 and 2.7 px sinusoidal wavelengths, flat fields with alpha, aperture and highlight response. [Diffusion](../ofx/src/filmlab_diffusion.h) blends wide and fine scatter with optional veil and tint. The impulse test isolates a linear case. Highlight emphasis, veil and tint change the response. Preset names identify creative approximations. Physical lens, diffuser and stock calibration remain unverified.

[Native film grain](../ofx/src/filmlab_core.h) combines shared and channel-specific noise with a density envelope. Leave texture sync engaged for a single negative texture pass. For a controlled comparison, disable standalone diffusion when testing film diffusion and isolate negative and print halation separately.

Before changing defaults, measure radial impulse energy and edge spread across field positions, resolution and formats. Capture per-channel noise spectra, covariance and adjacent-frame correlation on flat exposures through the actual host. Check stationary frames, moving fabric, alpha edges, caches, split and combined nodes, CPU and Metal. Optical tuning and photographic approval remain pending.
