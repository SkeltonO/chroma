# CHROMA image formation audit

## Decision and scope

Keep existing grades on Legacy. Evaluate Natural v1 as an opt-in candidate.
Keep the current stock catalogue fixed. The first 5219/2383 refit made the
synthetic shadows darker and increased neutral drift. No comparative evidence
yet establishes that viewers prefer Natural, or that any version beats Genesis.

The baseline was the clean `main` checkout of [filmlab-dev](https://github.com/SkeltonO/filmlab-dev)
at `d7c8e2e974b6a44689e373fd4642be1306dcbe1d`, matching origin HEAD.
[filmlab](https://github.com/SkeltonO/filmlab) is the public distribution repository.
The system FilmLab.ofx.bundle reported 1.2.2 and its Mach-O SHA-256 was
`cc76d6dd588db8706d1956ae83cdfdd849971289ca665ce6231efb396f7be084`.
That identifies the installed file. A matching version alone cannot establish
source provenance. Development changes below belong to
`feature/image-formation-natural-v1`. Baseline line references use
`git show d7c8e2e:path`. Links open the current source.

This audit distinguishes source inspection, synthetic measurements and open
host questions. It does not certify every camera, preset, hidden control,
external dataset or Resolve configuration. No photographic preference scores
or competitor timings are inferred from code.

## Findings in priority order

| Priority and classification | Evidence and consequence | Disposition |
| --- | --- | --- |
| P0 · Architectural limitation, high confidence | Legacy [Python decode](../filmlab/pipeline.py) line 167 floors the result of the camera-to-709 matrix. [Native decodeCameraSpace](../ofx/src/filmlab_core.h) lines 419–470 can floor code, decoded values and transformed components when signed input is disabled. Different signed inputs can then become indistinguishable. DNS and signed working-space paths already have exceptions. | Preserve Legacy for recall. Test signed decoding through the exposure boundary in Natural. Compare negative components before and after every host conversion. |
| P0 · Unverified hypothesis | A graded print already contains a negative response, print response and projection controls. A second display shoulder may further compress highlights. The presence of a downstream CST alone does not prove double rendering. | Render the same wedge with output encoding fixed, changing only the display transform. Measure local slope, curvature and chroma before choosing defaults. |
| P0 · Scientific approximation, high confidence | [5219 and 2383](../filmlab/stocks.py) use modelled H&D curves. The [independent offline comparison](SPECTRAL_CALIBRATION_REPORT.md) moves −4 stops input from −5.348 to −7.370 stops output and maximum neutral channel spread from 0.086 to 0.666 stops when fitted curves are substituted. | Do not promote the fits. Verify axes, grey registration, Status M/A channels and dye data. The ±1 stop registration study is a sensitivity check. |
| P1 · Confirmed defect, high confidence | [Look Development](../ofx/src/filmlab_lookdev.h) previewed the split saturation selection before master saturation and hue while the grade used the later value. A fully desaturated red still showed selection 1. | Candidate preview now follows the grade. [Reproduction and 48 combinations](LOOK_DEVELOPMENT_VALIDATION.md) cover the CPU logic. Verify host overlays and export. |
| P1 · Confirmed isolated defect, high confidence | [couple_density](../filmlab/pipeline.py) chooses one weakest layer at a tie. The probe below jumps by 0.1 density for a 2e-8 input change. No production Python caller was found in the baseline. | Exclude this helper from explanations of the default image. Require smooth weights before integration. |
| P1 · Scientific approximation, high confidence | [interimage and printDevelopedDensity](../ofx/src/filmlab_core.h) increase matrix departure from identity and redistribute excess valve stops among all channels. Equal over-ceiling commands retain their common level. | Treat competition and spill as creative controls. Test one valve, equal valves and near-ceiling gradients separately. No calibrated chemical competition or absolute lamp limit is established. |
| P1 · Architectural limitation, high confidence | Python spectral_sharpening uses an unguarded matrix inverse and clips the result. neutralise requires an optional stock key and cites an absent generator. Neither helper participates in the baseline chain. | Check condition number and noise amplification before enabling compensation. Derive neutral tracking against independent data. |
| P1 · Intentional artistic decision | [Native grain and texture](OPTICS_AND_TEXTURE_VALIDATION.md) use shared noise, layer terms and a density envelope. Repeated film or diffusion passes can compound the effect. | Hold colour comparisons texture-free. Calibrate impulse, edge, frequency and temporal response separately. |
| P2 · Documentation discrepancy | Baseline [README](../README.md) lines 176–177 reports 16 modelled stocks. The [inventory](STOCK_PROVENANCE_REPORT.md) counts 162 modelled and three reported H&D fits. [Architecture](ARCHITECTURE.md) line 48 denies split processing despite its later split section. | Use generated inventory counts. Distinguish current OFX split, older DCTL transport and combined-only limitations explicitly. |

Reproduce the isolated Python discontinuity from the repository root.

```python
import numpy as np
from filmlab.pipeline import couple_density
for epsilon in (-1e-8, 1e-8):
    print(couple_density([1 + epsilon, 1, 2], .7*np.eye(3) + .1, weak_protection=1))
# [0.99999999 1.1        1.8       ]
# [1.10000001 1.         1.8       ]
```

## Signal path and interfaces

1. **Input and scene work.** Decode the transfer and transform primaries using
   [spaces.py](../filmlab/spaces.py) and the host's input selection. Preserve
   signed linear coordinates and values above one until a defined operation
   requires a limit. Linear 709 is the existing computational basis. A decision
   between that basis, DWG, AP1, AP0 and XYZ still needs matched reconstruction
   error and timing measurements. Lens and Diffusion are independent spatial
   effects. Look Development selective density changes gain in stops. It does
   not encode physical dye density.
2. **Capture and development.** [chain](../filmlab/pipeline.py) conditions
   exposure, applies enabled optical stages, maps 0.18-relative light to log2
   stops and evaluates [monotone analytic curves](../filmlab/curve.py).
   Positive exposure is required at the logarithm. In DNS the [preintegrated
   capture](../tools/gen_negative_space.py) precedes layer exposure. Its signed
   spectral basis cannot identify a unique emitter. Development, matrix mixing,
   bleach and texture interact before printing. The Python companion has its
   own RGB preview and cannot establish DNS parity.
3. **Transport.** Native classic Negative passes absolute density in float
   channels. DNS passes signed offsets from calibrated grey. The [optional
   bridge](DNS_GRADING_BRIDGE.md) changes coordinates only. Legacy stage
   DCTLs use density divided by four. Keep ordinary display transforms and
   clipping away from all three connections.
4. **Print.** Classic exposure includes −log2(10) times density. DNS integrates
   wavelength-dependent transmission twice, for exposing the print and
   observing it. CPU accumulates in double with float exponential evaluation.
   Metal groups float contributions. At 25 points the valve offset is zero.
   Adding 12 points adds one exposure stop before limiting and generally
   darkens the positive. Projector gain acts after development. [Printer and
   workflow evidence](colour-science.md) separates these operations.
5. **Output.** Print transmittance times gain is an image formed by the stock
   pair. Encoding this result as log does not undo development. Natural v1
   separates its fixed SDR shoulder from explicit extended outputs in
   [finish_display](../filmlab/pipeline.py) and the [native core](../ofx/src/filmlab_core.h).
   Test grey, bypass, partial blends, signed excursions and output gamut at the
   selected boundary. Neither linear output nor AP0 transport establishes HDR.
6. **Product surfaces.** Light, Studio and Lab share the [OFX renderer](../ofx/src/filmlab_ofx.cpp).
   Natural defaults off. [Portable looks](../filmlab/look.py) default missing
   rendering metadata to Legacy. [Panel](../filmlab/panel.py) stock sensitivity
   and dye controls project illustrative samples to RGB response matrices.
   Resolve frame capture may already include a grade. Check for double application.
   [Cube export](../filmlab/export_lut.py) samples a bounded colour lattice.
   [By-stock DCTL](../filmlab/dctl.py) floors exposure and clamps its result.
   Neither conveys temporal or full spatial processing. The [archived Premiere source](../premiere-archive/src/CHROMA.cpp)
   is not built, tested or distributed; any host trial would require independent
   validation before assuming shared core changes imply identical host behaviour.

## Research boundaries and licences

The [existing inventory](reference-controls.md) links Genesis, Contour,
PhotoChemist and SpektraFilm. Its 1,107 candidates include actions and state.
Only documented behaviour and authorised renders can support comparisons.
[Historical workflow notes](colour-science.md) also cover Film Negative Space CST.
Treat [Compass](https://cullenkellycolor.com/compass),
[Referent](https://cullenkellycolor.com/toolkit/referent),
[OpenDRT](https://tools.dec18studios.com/color-grading-tools/opendrt/),
[FilmBox](https://videovillage.com/filmbox/), [Scatter](https://videovillage.com/scatter/),
[MONONODES](https://mononodes.com/dctls/) and
[utility DCTLs](https://github.com/thatcherfreeman/utility-dctls)
as comparison targets wherever historical attribution is missing.

- Preserve [Apache-2.0](../LICENSE) and [third-party notices](../NOTICE).
  [SpektraFilm](https://github.com/andreavolpato/spektrafilm) identifies GPLv3
  code and separate terms for other assets. The [Apache Software Foundation's
  compatibility explanation](https://www.apache.org/licenses/GPL-compatibility.html)
  describes the direction of compatibility. No GPL implementation may be
  assumed redistributable under Apache alone. Keep comparison independent.
- Preserve [CIE data attribution and adaptation terms](digital-negative-space.md#data-attribution)
  for observer and illuminant tables. [Jakob and Hanika](https://rgl.epfl.ch/publications/Jakob2019Spectral)
  provide a bounded reconstruction research benchmark. CHROMA's signed
  preintegration differs. Do not infer measured reflectance or LED spectra.
- [Manufacturer references](../reference/SOURCES.md) document Kodak, Fujifilm
  and Ilford sources. Keep PDFs and extracted curves local. Review permissions
  for each data derivative before distributing any calibrated tables. The
  [5219 sheet](https://www.kodak.com/content/products-brochures/motion-picture/KODAK-VISION3-5219-7219-brochure.pdf)
  distinguishes sensitometry, sensitivity and dye response. Low fitting error
  on a single graph cannot certify the other two.

## Remaining approval gates

Reproduce the targeted tests linked above and preserve failed cases. Verify
official camera vectors, split versus combined, CPU versus Metal, look migration,
LUT interpolation and sustained multi-node performance before release. In Resolve,
compare cache off/on, relaunch, saved project recall and exported full-range frames.
Run blinded default and matched-lightness comparisons on authorised photographic
plates, including skin, practical lights, LEDs, dark fabric and speculars. Record
trial restrictions and unavailable reference renders as pending. Human acceptance
of those comparisons is required before any default change. Publishing, replacing
the production binary and merging require separate authorisation.
