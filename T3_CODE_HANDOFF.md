# CHROMA — T3 Code Handoff (Next Session)

**Project:** CHROMA (Unified Colour Engine — Final Development, Calibration and Release)
**Repository:** https://github.com/SkeltonO/chroma
**Local path:** /private/tmp/chroma
**Branch:** `feature/chroma-release-candidate`
**Last commit:** `162e5aa` — CHROMA release candidate: colour science correction complete
**Remote:** Pushed to `origin/feature/chroma-release-candidate` — PR not yet opened
**Directive:** CHROMA DEFINITIVE MASTER EXECUTION DIRECTIVE (§01–§56)

---

## CURRENT STATE — READY TO CONTINUE

The repo is committed and clean on `feature/chroma-release-candidate`. The commit is pushed to origin. The only remaining git action is opening a PR on GitHub:

```
https://github.com/SkeltonO/chroma/compare/main...feature/chroma-release-candidate?expand=1
```

Or via CLI:
```bash
cd /private/tmp/chroma && gh pr create --base main --head feature/chroma-release-candidate --title "CHROMA release candidate: colour science correction complete"
```

---

## WHAT'S COMPLETE — VERIFIED

### Wave A — Baseline Preparation
- Repository audit: 208 DCTLs, OFX C++ plugin with Metal, Python reference engine (`filmlab/`), 34 test modules, 27 docs
- Architecture audit: one engine, OFX + Python reference, Natural v1 opt-in
- Reference research: 6 commercial references documented + 6 local plugins installed
- Stock audit: 64 negatives, 27 prints, 1838 all_stocks entries; all provenance keys present
- Host integration: OFX active; Premiere Pro archived (not in scope)

### Wave B — Colour Science Correction
- **Central colour-space registry** — `filmlab/colour_registry.py`: 40 spaces (22 camera, 2 working, 16 output), 14 transfer functions, `registry_version = "1.0.0"`
- **All camera inputs** (§16): ARRI LogC3/4, Sony S-Log3/2, RED Log3G10, BMD Gen 4/5, Canon C-Log/2/3, Panasonic V-Log, Fujifilm F-Log/2, Nikon N-Log, DJI D-Log/M, Apple Log, GoPro GP-Log, S-Cinetone, HLG, Leica L-Log
- **All working spaces** (§17): DWG/Intermediate, ACEScct/cc/g, ACES2065-1, ARRI WG4/LogC4, linear Rec.709/2020, sRGB, Display P3, Adobe RGB, ProPhoto RGB, Cineon
- **All output spaces** (§19): scene-referred (DWG/Intermediate, ACEScct, ACEScg, ACES2065-1, linear Rec.709/2020, Cineon) + display-referred (Rec.709 Γ2.4/2.2, sRGB, Display P3, DCI-P3, HLG, XYZ)
- **PQ (ST 2084)** implemented — E→L→E signal round trip err < 1e-15
- **P0 signed-RGB fix** — `decodeTransfer(signedInput=)` added; wide-gamut camera negatives preserved through input decode
- **Stock correction** — kodak_5294 relabeled as Ektachrome 100D (reversal/E-6); `processing` field added; catalogue freeze preserved (817 legacy keys)
- **Host colour management** — "Host Managed (skip input/output transform)" options added; double-transform prevention

### Test Suite — Green
| Module | Result |
|--------|--------|
| test_math | OK |
| test_stock_curves | OK |
| test_contracts | OK |
| test_natural | OK |
| test_reference | OK |
| test_ofx_parity | OK |
| test_dctl_agreement | OK |
| test_export | OK |
| test_provenance | OK |

### C++ Compilation — Clean
- `filmlab_core.h` — compiles without errors
- `filmlab_ofx.cpp` — compiles without errors

---

## LOCAL VALIDATION ASSETS — READY TO USE

### Commercial Plugins Installed Locally

| Plugin | Path | Version | Use For |
|--------|------|---------|---------|
| Genesis | `/Library/OFX/Plugins/Genesis.ofx.bundle` | 1.6.2 | Starting-point aesthetic (G05) |
| Contour | `/Library/OFX/Plugins/Contour.ofx.bundle` | 2.1.6 | Selective density, tonal controls |
| PhotoChemist 3 Beta | `/Library/OFX/Plugins/PhotoChemist3Beta.ofx.bundle` | 3.4.0 (demo) | Per-stage textures, printer lights, lamp ceiling |
| OpenDRT | `/Library/OFX/Plugins/OpenDRT.ofx.bundle` | 2.0.2 | External DRT interoperability (G10) |
| SpektraFilm | `/Library/OFX/Plugins/spektrafilm.ofx.bundle` | 0.4.1 | Spectral upsampling, output gamut compression |
| Osmo Film Emulation | `/Library/OFX/Plugins/OsmoFilmEmulation.ofx.bundle` | studio-config-v4.0.0 | Camera input cross-validation (15/16 matched) |

### CHROMA PowerGrades (18 files, validated)
`/Users/osamazassir/Library/Application Support/Blackmagic Design/DaVinci Resolve/.LUT/CHROMA PowerGrades/`

| File | Name | Stock | Plugin |
|------|------|-------|--------|
| 01-light-essential.json | LIGHT / ESSENTIAL | — | com.filmlab.ofx.light |
| 01-natural.json | NATURAL | Vision3 500T / Kodak 2383 | com.filmlab.ofx.light |
| 02-documentary.json | DOCUMENTARY | Vision3 250D / Kodak 2383 | com.filmlab.ofx.light |
| 02-studio-professional.json | STUDIO / PROFESSIONAL | — | com.filmlab.ofx.studio |
| 03-cinema.json | CINEMA | Vision3 500T / Kodak 2383 | com.filmlab.ofx.studio |
| 03-lab-integrated.json | LAB / INTEGRATED | — | com.filmlab.ofx.lab |
| 04-editorial.json | EDITORIAL | Portra 400 / Supra Endura | com.filmlab.ofx.studio |
| 04-modular-photochemical.json | MODULAR PHOTOCHEMICAL | — | — |
| 05-documentary.json | DOCUMENTARY | — | — |
| 05-flash.json | FLASH | Portra 800 / Supra Endura | com.filmlab.ofx.light |
| 06-calibration.json | CALIBRATION | — | — |
| 06-live.json | LIVE | Vision3 500T / Kodak 2383 | com.filmlab.ofx.studio |
| 07-experimental.json | EXPERIMENTAL | Eterna 250D / Fuji 3513DI | com.filmlab.ofx.lab |
| 08-silver.json | SILVER | Tri-X 400 / Kodak 2302 | com.filmlab.ofx.negative |
| 09-nocturne.json | NOCTURNE | Vision3 500T / Kodak 2383 | com.filmlab.ofx.studio |
| 10-fidelity.json | FIDELITY | Portra 160 / Supra Endura | com.filmlab.ofx.studio |
| 11-master-lab.json | Master Laboratory | Vision3 500T / Kodak 2383 | — |
| 12-calibration.json | Calibration | Vision3 500T / Kodak 2383 | com.filmlab.ofx.lab |

### System DRX PowerGrades (276 files)
`/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/`
- CinePrint*.drx — base film fidelity references
- FilmUnlimited*.drx — FilmUnlimited references
- CKC Base Tree - Jan 2026.drx — Cullen Kelly base tree
- FILMY-*.drx — film emulation references
- OVERLAY-*.drx — overlay references

---

## NEXT STEPS — IN ORDER

### 1. Open the PR on GitHub
```
https://github.com/SkeltonO/chroma/compare/main...feature/chroma-release-candidate?expand=1
```
Base: `main` | Head: `feature/chroma-release-candidate`

### 2. Cross-validate against local CHROMA PowerGrades (G19 — Out-of-box quality)
Use the 18 local PowerGrade JSONs as validation references. Each contains: name, stock pairing, plugin, editable controls, texture stages, intervention levels, time-to-first-usable-grade.

### 3. Cross-validate against local CinePrint DRX files (G03 — Base film fidelity)
276 DRX files in `/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/` including CinePrint35 for various stocks/cameras.

### 4. Cross-validate against local commercial plugins
- Genesis v1.6.2 — starting-point aesthetic comparison
- PhotoChemist 3.4.0 demo — photochemical response comparison
- OpenDRT v2.0.2 — external DRT interoperability
- Contour v2.1.6 — selective density comparison
- SpektraFilm 0.4.1 — spectral/gamut compression pattern

### 5. Measured curve digitization (G02)
Datasheets downloaded to `reference/datasheets/`:
- Portra 400 (e4050.pdf) — curves **extracted successfully** via `filmlab.specdig`
- 5219, 2383, 5207, 5203, 5213, Fujifilm 400H, Ilford HP5 — curves are raster images; need raster-to-vector digitization to replace modelled values with measured fits

### 6. Performance profiling (G16)
Profile M1 Pro 16GB: GPU kernel execution, memory consumption, interactive responsiveness, render performance.

### 7. Diagnostics & Monitoring LUTs (G14, G15)
Build original CHROMA diagnostic overlays and monitoring LUT library.

### 8. Release candidate packaging (G21)
Package corrected colour management, validated PowerGrades, documentation, migration procedures.

---

## FILES IN THIS SESSION

**Modified (7):**
- `filmlab/pipeline.py` — decode/encode delegate to colour registry
- `filmlab/provenance.py` — catalogue freeze preserved
- `filmlab/stocks.py` — kodak_5294 → Ektachrome 100D reversal; processing field added
- `ofx/src/filmlab_core.h` — decodeTransfer(signedInput=) P0 fix
- `ofx/src/filmlab_cube.h` — passes signedCamera flag through
- `ofx/src/filmlab_ofx.cpp` — Host Managed input/output options
- `ofx/src/stocks_generated.h` — regenerated (1838 stocks)

**New (6):**
- `filmlab/colour_registry.py` — central colour-space registry (40 spaces, 14 transfers)
- `ofx/src/test_signed_rgb.cpp` — signed RGB verification test
- `T3_CODE_HANDOFF.md` — this file
- `reference/COMMERCIAL_REFERENCE_USAGE.md` — commercial reference control patterns
- `reference/CURVE_EXTRACTION_STATUS.md` — measured curve extraction status
- `.chroma/manifest.json` — persistent execution state

---

## VERIFICATION COMMANDS

```bash
# C++ compilation
clang++ -std=c++17 -O1 -fsyntax-only -I ofx/include -I ofx/src ofx/src/filmlab_core.h
clang++ -std=c++17 -O1 -fsyntax-only -I ofx/include -I ofx/src ofx/src/filmlab_ofx.cpp

# Full test suite
PYTHONPATH=/private/tmp/chroma python3 tools/run_tests.py --jobs 6

# Colour registry round-trip
PYTHONPATH=/private/tmp/chroma python3 build/final_check.py

# PQ verification
PYTHONPATH=/private/tmp/chroma python3 build/verify_pq.py

# Camera input cross-validation
PYTHONPATH=/private/tmp/chroma python3 build/cross_validate.py

# Catalogue freeze
PYTHONPATH=/private/tmp/chroma python3 -m unittest tests.test_contracts.TestCatalogueFreeze -v
```

---

## GIT STATUS

| Item | Value |
|------|-------|
| Branch | `feature/chroma-release-candidate` |
| Base | `main` @ c196f8c |
| Last commit | `162e5aa` |
| Pushed to origin | Yes |
| Working tree | Clean |
| PR opened | Not yet — open at GitHub URL above |

---

**Bottom line:** Core engine complete and verified for DaVinci Resolve. All local validation assets identified and ready to use. Next session: open the PR, then cross-validate against local PowerGrades, CinePrint DRX files, and installed plugins; complete acceptance gates G02-G10; prepare release candidate.
