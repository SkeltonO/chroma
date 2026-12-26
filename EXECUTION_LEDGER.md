# CHROMA execution ledger · 2026-12-26

Private baseline b23e2cb on feature/nemotron-scientific-validation, 19 commits ahead of local main and zero behind. Public checkout cda87cf891486cdb558b2b4396aea856f5cd8430. The calibration branch 244bd87 already supplied Quick Grade and the reference button. This checkpoint supersedes the host blockers in FINAL_RELEASE_STATE.md. No public release or default changes.

## Requirement matrix

| Work | Status | Evidence and next decision |
|---|---|---|
| Personal install and Balance P0 | VERIFIED | Resolve loaded 1.0.3 on M1 Pro, SHA-256 f73eee07d2f7a2c83ab3a5717943bb15a46a27f2c59fb9b0f06daaa898faab39. 209 flat files and five aliases match. Historical 211 count superseded. |
| Other catalogue shaders in Resolve | IMPLEMENTED-UNVERIFIED | 209 external Metal passes. Resolve node LUT tested for Balance only. CUDA/OpenCL NOT RUN. |
| 250D/2383 split colour path | VERIFIED | Full mix CPU, legacy and Natural, RGB and spectral. Split peak zero. Partial mix, spatial processing and host controls outside this sweep. |
| Genesis and adjusted reference | PARTIAL | Four existing private TIFF pairs from one performance. Recover actual adjusted parameter values on a duplicate before promotion. Compare held-out scenes and seek visual approval. |
| Saturation | PARTIAL | Python Precision default now agrees with DCTL mode 2. Projection and developer coupling swept separately. Legacy display changes luminance. Identify worst patches and measure hue continuity before testing new range modes. |
| Extended and Unrestricted creative response | MISSING | No validated three-mode selector. Preserve legacy recall. |
| Stock spectra, illumination, texture, editor | PARTIAL | Keep 81-band baseline. Registry entries are discovery leads. Verify licensing and source registration before changing tables. |
| Native grades and photo assets | PARTIAL | Existing definitions and archives. Native import validation pending. Avoid repeating the prior DRX crash on a production project. |
| Public release and default promotion | BLOCKED | Requires approval, platform checks and licensing review. |

## Reproduction and private evidence

All paths below are local. Keep build/resume and build/master private.

- PASS `./build.sh` on baseline, 40 modules in 199.0s. PASS `python3 -m unittest tests.test_saturation tests.test_precision_dctls` after reference fix, 18 tests. The omitted-mode regression failed before correction with peak error 1.81771804. No generated shader or native rendering change.
- PASS `swift tools/dctl_metal.swift build/dctl` in build/resume/metal.json. Seven vectors plus explicit signed cube roots and Balance identity.
- PASS `python3 -m filmlab doctor` and strict codesign verification. Local backup and hashes in build/resume/rollback/manifest.json. With Resolve closed, `python3 build/resume/deploy.py restore` restores the saved 1.0.2 files after checking hashes.
- PASS `python3 build/resume/check.py`. CHROMA 103 Balance Probe, DaVinci YRGB, 1920×1080 full-range RGB float ZIP EXR. Resolve node LUT bypass, installed Balance and temporary red gain 2 each matched expected pixels exactly, including negative values and 64 becoming 128. Removed test LUT and restored installed Balance. See render.log and pixels.log. OFX DCTL picker separately untested.
- PASS `build/saturation_sweep` after compiling as documented in tools/saturation_sweep.cpp. See build/resume/sweep.csv. 106,920 projections over 11 patches. Linear luminance peak drift 9.54e-7. After display, legacy RGB 0.539799 and spectral 0.370638, Natural both 2.38e-7. Peak absolute differences relative to print saturation 1. These are synthetic stress cases.
- PASS `python3 build/resume/verify.py` with fit.cpp recompiled against current headers. Mean absolute difference across seven luma and three RGB-span percentiles on frames 7, 3, 5, 1 fell from 0.071572 to 0.008940. Natural v1, 250D/2383, contrast 1.25, print saturation 0.83, shoulder 0.23, compensation −1.10 stops. Offline settings from reference button, no live user parameter readback. Same footage used for fitting, no claim of generalization.
