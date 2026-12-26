# CHROMA private validation checkpoint · 2026-12-26

## Reproduction

Run from the project root on the reference Mac with Python 3.14.7, NumPy 2.5.4, SciPy 1.18.1 and Colour 0.4.7. PyOpenColorIO is absent. No package installation was needed.

```sh
python3 -m validation.run --sheets --native
```

The default run verifies the snapshot, produces a per-stock queue, tests the reference operations and ten production decoders, generates a 16-bit plate and runs the focused tests. Reports land in `build/omega/`. The optional flags exercise private vector extraction and the project build including native parity. Recheck network links separately with `python3 -m validation.acquire`. It skips completed receipts and appends failures. HEAD checks indicate availability only. Do not ship this directory or the private cache. The publication allowlist is empty.

## Recovery and evidence

The supplied plan matches the archive handoff byte for byte. All seven manifest hashes verified. Baseline 148c309 contained untracked Nemotron work, preserved in 7d32c79. The package imported a missing module. The oracle now imports on its own. Production adapters in the CLI and fitter remain outside reference operations. The archive names an earlier tree. All 165 stage/key pairs match despite that difference. The 200 source leads, 37 production references and 38 expansion candidates stay separate. Film appearances are restricted to contextual review.

| Scope | Evidence | Remaining work |
|---|---|---|
| 47 P0 records | 31 documented identities, 16 explicit holds in holds.json | Resolve generation, process and gauge before fitting |
| All 165 | 33 E1 identity records, 132 E0 under this review | No new independently validated physical grades |
| 49 P0 source links | 47 HTTP successes, A06 TLS failure, I03 HTTP 404 | Alternate HP200 sheet obtained. A05 manual available. HEAD does not validate content |
| Acquisition | 36 successful GET records, 35 distinct hashes across discovery and supplemental URLs | K15 and E4050 share a payload. Review rights per derivative |
| Curves | 866 vector points across E-4050, E-4051, E-4046 and E-4040, 12 layer fits | Training errors only. No independent strips, digitizer review or physical promotion |
| Reference checks | 15 transfer entries including aliases, 8 primary matrices, CAT02/16, CIEDE2000, ICtCp, LUT, spectral and density tests | Full Sharma set, signed extremes, OCIO, calibrated spectral and spatial data |
| Production | 8,210 codes per decoder. Maximum absolute difference 5.69e-13 or less. EI 800 LogC3 cutoff fixed in Python and both native paths | Renderer-wide stage comparisons, full host matrix and new installed build |
| Natural | Existing three-stock evaluation rerun under build/reports/starting-point | No new aesthetic defaults, skin validation or blind approval |
| Texture | Grain flat fields, straight-edge MTF and impulse energy implemented for isolated linear planes | No measured per-stock texture or calibrated scanner response |

Each identity entry contains product, process, source ID, location and qualification. Legacy controls and preset indices remain fixed. The three historical green-layer fits in reference/SOURCES.md retain their original provenance. The new independent identity count does not supersede historical fit status. Gold 200 failed unambiguous plot recovery. VISION3, 2383 and VERITA need reviewed raster extraction or independent physical measurements. Do not derive dye spectra from sensitivity or final scans.

## Calibration and promotion

The offline tool `python3 -m validation fit-observations --input pair.json` accepts two reviewed negative records under the supplied schema with train and validation splits. The current implementation covers the four identified VISION3 camera negatives. Use stops relative to an identified reference and Status density, units `stops,D`, with arrays named stops, red, green and blue. Hash compact JSON of values with sorted keys. Require verified review, authorized rights and a permission reference, quantified uncertainty, distinct upstream identifiers, split groups, rolls, batches, instruments and labs. Metadata assertions still require human verification. The fitter reuses filmlab.fit.fit_negative. The validation error is absolute density RMS, without recentering. No automatic promotion. A synthetic test exercises the plumbing and rejection of shared lineage.

The separate `calibrate-strip` command accepts exploratory CSV columns stops,density,holdout for a bounded SciPy fit. Its within-strip diagnostics cannot establish independence. The grain, mtf and halation commands take a 2D linear .npy plane via --input. Real production material requires separate scene and processing attribution.

## Native verification

Resolve 21.1.0.14, unmanaged DaVinci YRGB, DaVinci WG/Intermediate timeline, Rec.709-A output, 25 fps. The existing QA timeline with CHROMA Studio 1.0.0 yielded two byte-identical 1080×1920 8-bit PNG still exports at frame 12. The original QA timeline and prior position of the sampled timeline were restored. Private captures are in build/resolve-omega. This verifies repeatability only. The installed binary differs from the new build. Three installed DCTLs differ. No installation or release was performed.

To verify the new version, install the approved build, restart Resolve and verify its binary digest. Use an isolated 1920×1080 DaVinci YRGB timeline, full data levels and no input, output or display LUT baked into the render. Import build/resolve-omega/CHROMA-technical.png, render bypass and explicit transforms at 16-bit RGB TIFF full range, and check bypass against the source before comparing transforms. Repeat in separately configured managed, ACES and HDR projects. Preserve project, node and render settings with the outputs.

M1 Pro Natural benchmark under concurrent load gave Metal medians of 14.821, 46.999, 105.424 and 152.895 ms for 1080p, UHD, 6144×3456 and 7680×4320. Peak CPU/Metal discrepancy was 5.96e-7. No speed improvement claim follows from these single-run measurements.
