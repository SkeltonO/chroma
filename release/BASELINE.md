# FilmLab Release Baseline — v1.3.0 RC 1

## Repository identity

- Path: `/Users/osamazassir/PROJECTS/Plugins/filmlab`
- Branch: `main` (also tracking `remotes/origin/main`, `remotes/public/main`)
- Current commit: `4f3a12a` — "Package FilmLab 1.3.0 RC 1 and optional Natural examples"
- Working tree: clean
- Engine version: `1.3.0` (filmlab/__init__.py)
- Stable tag: `v1.2.2`; RC tag `1.3.0-rc.1`
- OFX plugin version: `1.3.0`
- DCTLs: `159/169` at 1.3.0

## Architecture inventory

| Layer | Location | Status |
| --- | --- | --- |
| Host-independent mathematical core | `filmlab/pipeline.py`, `filmlab/curve.py`, `filmlab/spaces.py`, `filmlab/stocks.py` | Implemented (Python) |
| C++ shared core (OFX + Premiere) | `ofx/src/filmlab_core.h`, `ofx/src/stocks_generated.h` | Implemented, header-only |
| Colour space / transfer decoding | `filmlab/spaces.py`, `filmlab/pipeline.py` | Implemented |
| Image-formation chain (neg→print→display) | `filmlab/pipeline.py::chain()` | Implemented |
| Spectral / photochemical modelling | `filmlab/curve.py::response_basis()`, `apply_response()` | Approximate (RGB lobes, 40 nm sampling) |
| Film stock database | `filmlab/stocks.py` | Implemented; ~165+ stocks, mostly approximations |
| Creative processing layer | `finish_display()`, halation, grain, MTF, diffusion | Implemented |
| Compute backend abstraction | CPU (Python/C++), Metal (`filmlab_metal.*`), DCTL | CPU + Metal + DCTL; CUDA/OpenCL not present |
| Parameter/preset serialization | `presets/*.json`, `ofx/src/filmlab_preset_io.h` | Implemented |
| Host adapter interfaces | OFX (`filmlab_ofx.cpp`), DCTL (`dctl.py`), Premiere (`premiere/src/FilmLab.cpp`) | OFX built; DCTL generated; Premiere uncompiled |
| Diagnostics / validation | `tests/` | 219 tests |

## Feature inventory

| Feature | Status |
| --- | --- |
| Seven OpenFX effects (Light, Studio, Lab, Negative, Print, Look Development, etc.) | Built, ad-hoc signed macOS |
| 159 DCTLs + legacy DCTLs | Generated from stocks.py |
| Natural v1 image formation (opt-in) | Branch `feature/image-formation-natural-v1`, dev ZIP only |
| Digital Negative Space (81-band) | Implemented, DNS bridge |
| Stock editor (live preview, curves) | macOS, from FilmLab node only |
| Preset save/load (OFX) | Implemented |
| LUT export (17³/33³/65³ cube) | Implemented |
| Input transfers: sRGB, linear, ACEScct, DI, ACES, DI Wide, LogC3, S-Log3, Log3G10 | Implemented |
| Output spaces: sRGB, linear, Rec.709 gamma 2.4, DI, ACEScct | Implemented |
| Premiere Pro integration | Source only, NOT compiled |
| Final Cut Pro integration | Not present |
| Lightroom Classic integration | Not present |
| Capture One integration | Not present |

## Host compatibility inventory

| Host | Platform | Status |
| --- | --- | --- |
| DaVinci Resolve (OFX) | macOS | Loaded at 16:05:23 on 2026-12-22; restart pending after RC1 install |
| DaVinci Resolve (DCTL) | macOS | 159/169 DCTLs current |
| Premiere Pro | macOS/Windows | Not compiled; Adobe SDK not available |
| Final Cut Pro | macOS | Not implemented |
| Lightroom Classic | macOS/Windows | Not implemented |
| Capture One | macOS/Windows | Not implemented |
| Generic OFX hosts (Nuke, Fusion, Baselight) | — | Not tested |

## Known regressions / issues

- 14-bit FFV1 misread as 8-bit by Resolve; do not use as QA source (workaround documented)
- 12-bit FFV1 MOV Data Level Auto reads limited range; set Full or encode MKV with pc range
- Doctor reports 10 extra legacy DCTLs (stale, harmless)
- Stock editor live monitor only works when launched from FilmLab node on active clip
- Offline 5219/2383 fit increased neutral drift (held experimental)
- No Premiere SDK validation; Premiere plugin not compiled
- No native Windows/Linux QA (cross-built only)
- No code signing / notarization pipeline
- No CI/CD (no .github directory)

## Current performance measurements

- Native CPU peak error vs DCTL: 4.231e-6 (float32-appropriate)
- UHD Metal median: 42.856 ms (no host claim)
- 48 frames exported in 18.4s (live Resolve QA)
- Thin frames through 12288×6480 tested; 8K subset reached

## Current image-quality measurements

- No independent colour-accuracy validation completed
- No blind comparison completed (blind-key.json unrevealed)
- No licensed comparison renders
- No Premiere SDK validation

## Existing release blockers

| Blocker | Section | Severity |
| --- | --- | --- |
| Premiere plugin not compiled | G6 | High |
| No Final Cut Pro / Lightroom Classic / Capture One integration | G6 | High (if advertised) |
| No code signing / notarization | G10 | High |
| No CI/CD | G22 | High |
| No independent colour-accuracy validation | G5, G24 | Medium |
| Windows/Linux native QA pending | G7 | Medium |
| Stock catalogue mostly approximations (not measured) | G2 | Medium |
| Rec.709 conversion may prematurely clamp negative wide-gamut RGB | G1 | High (per directive) |

## Dependency and licence inventory

| Item | Licence | Notes |
| --- | --- | --- |
| FilmLab source | BSD-style (LICENSE) | Existing open-source commitment maintained |
| OFX SDK headers | in `ofx/include/` | Redistribution restrictions apply |
| Adobe Effect SDK | Not vendored, not installed | Premiere plugin blocked without it |
| defusedxml | bundled | XMP parsing |
| Manufacturer datasheets | Copyrighted | Not redistributed; fetched locally |

## Reconciliation notes

- Previous audit reported ~3 curve-fitted stocks out of 165 → verified: most stocks are modelled approximations, not measured sensitometry
- Vision3 500T and Kodak 2383 calibration incomplete → confirmed: both are approximate, awaiting validation
- Rec.709 clamp issue identified → needs investigation in pipeline.py `decode_transfer`/`encode_output` path
- Natural v1 is opt-in; Legacy modes preserved → backward compatibility maintained
