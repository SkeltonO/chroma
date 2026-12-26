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

## 2026-12-26 · Private release candidates

This section supersedes earlier counts and experimental status. Packages in build/releases/CHROMA-v1.0.3. No upload or public tag. The new universal macOS OFX begins 3c9f7e7de74b. The running personal 1.0.3 OFX begins f73eee07d2f7 and predates integrated Tetra. Identify by hash. The standalone Tetra DCTL was added to the user catalogue.

| Work | Status | Evidence and next step |
|---|---|---|
| Candidate archives | VERIFIED | CHROMA_CROSS_DIR=build/heldout/cross python3 -m tools.package_release. All four SHA-256 checks passed. macOS install, strict signature verification and removal passed under build/heldout/install-test. Ad hoc signature only. |
| Windows and Linux | IMPLEMENTED-UNVERIFIED | Rebuilt 1.0.3 cross binaries and verified exports, version and nine IDs. See build/heldout/cross/manifest.json. Native install, render, saved-grade recall and uninstall NOT RUN. |
| Tetra | PARTIAL | Same geometry generator for Look Development and standalone. Initial host entry point failed. Standard p_R/p_G/p_B names fixed it. Resolve matrix red ×2 float EXR matched all pixels, all 210 shaders passed external Metal. Native mock v1/v4 preset tests passed. Exercise packaged OFX in a fresh node and old project duplicate before promotion. |
| Calibration | PARTIAL | Imported backup as CHROMA 103 Reference Recovery, duplicated timeline. Node 18 repeat exact. Nodes 5,6,7,8,10,11 isolated and rendered. No labels to distinguish user adjustment. Orca runtime_open_timeout. On duplicate select each Timeline node, open Preset files, choose distinct file names and Save preset. Record Genesis inspector settings separately. Never infer manual settings from renders. |
| Held-out frames | VERIFIED | python3 tools/reference_pair_metrics.py build/heldout 12 45 62 102 154. One 25 fps ProRes 4444 XQ clip, Auto levels, DaVinci YRGB, timeline DWG/Intermediate, output Rec.709-A. Signal error 0.069123 → 0.008741, aligned luma 0.084085 → 0.009545, shadow 0.056909 → 0.014753, highlight 0.099287 → 0.012004. Offline DWG input assumption. Independent footage and owner review still needed. |
| Split and creative modes | PARTIAL | See docs/SPLIT_CALIBRATION.md. 16 CPU configurations matched with calibration synchronized and source branch for partial mix. New preset sync CLI. 4,298,184 projection checks and 12,862,476 offline response samples. Photographic and Extended reduce flattening at cost of reach. Up to 21.42° cumulative hue drift. No production mode changes. |
| Spectral work | PARTIAL | Offline PCHIP, immutable profiles, filter loss, illumination and separate printer/projector inputs tested on synthetic data. Real licensed profiles, editor, native parity, texture and performance remain open. |
| PowerGrades and photography | PARTIAL | Ten collections mapped to existing recipes. No verified native DRX imports, Lightroom/ACR or Capture One host qualification. |
| Publication | BLOCKED | Owner approval, rights and privacy audit, target host qualification, distribution signing and notarization pending. Keep private source, footage and build evidence out of public mirror. |

### Packaging and host checkpoint

- PASS 43 modules in build/heldout/gate-final.log. The earlier concurrent build saw the filter tests before the matching implementation. The rerun passed. After the DCTL signature correction, 32 focused tests and the 210-file Metal check passed. Native preset regressions were also run separately.
- PASS four archive and three GUI setup checksums. The macOS package lists 210 DCTLs plus AppleDouble metadata. GUI installer execution remains unverified. The shell installer passed isolated installation and removal.
- PASS gallery import and readback of two existing native still pairs into CHROMA, Live EP Edit and Serial QA. Backed up the current project before import. No application to client clips. These are separate from the ten recipe collections.
- PASS regenerated 1.0.3 private photo packages and verified 64 installed files byte-for-byte. Lightroom Classic presets and profiles, Capture One styles and Film Grain presets, 16 each. Host recognition and RAW validation pending. No existing files replaced.
