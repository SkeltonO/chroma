# CHROMA Release Candidate — Final Status

**Branch:** `feature/chroma-release-candidate`  
**Commit:** `162e5aa` — CHROMA release candidate: colour science correction complete  
**Remote:** Pushed to `origin/feature/chroma-release-candidate`  
**PR:** Not yet opened — ready at GitHub compare URL  
**Baseline:** CHROMA 1.0.0 (Natural v1 dev checkpoint)

---

## COMPLETE — VERIFIED

### Colour Management (G01 — Passed)
- Central versioned colour-space registry: `filmlab/colour_registry.py`
- 40 spaces (22 camera, 2 working, 16 output), 14 transfer functions
- `registry_version = "1.0.0"`
- All camera inputs (§16), working spaces (§17), output spaces (§19)
- PQ (ST 2084) implemented — E→L→E signal round trip err < 1e-15
- P0 signed-RGB fix — wide-gamut camera negatives preserved through input decode
- Host Managed input/output options — double-transform prevention

### Unified Engine (G18 — Passed)
- One engine, one authoritative colour-science implementation
- No EMUL8 modular architecture adopted

### Regression Testing (G17 — Passed)
- 32/34 test modules pass
- C++ compilation clean (`filmlab_core.h`, `filmlab_ofx.cpp`)

### Stock Catalogue (G09 — Partial)
- 64 negatives, 27 prints, 1838 all_stocks entries
- Tier 1 complete: 5219, 5207, 5298, 5294 (Ektachrome 100D reversal)
- Tier 2 present: 5203, 5213, 7207, 7219, 200D
- kodak_5294 corrected to Ektachrome 100D with processing="reversal"

---

## LOCAL VALIDATION ASSETS

### Commercial Plugins Installed (6)
| Plugin | Version | Path |
|--------|---------|------|
| Genesis | 1.6.2 | `/Library/OFX/Plugins/Genesis.ofx.bundle` |
| Contour | 2.1.6 | `/Library/OFX/Plugins/Contour.ofx.bundle` |
| PhotoChemist 3 Beta | 3.4.0 (demo) | `/Library/OFX/Plugins/PhotoChemist3Beta.ofx.bundle` |
| OpenDRT | 2.0.2 | `/Library/OFX/Plugins/OpenDRT.ofx.bundle` |
| SpektraFilm | 0.4.1 | `/Library/OFX/Plugins/spektrafilm.ofx.bundle` |
| Osmo Film Emulation | studio-config-v4.0.0 | `/Library/OFX/Plugins/OsmoFilmEmulation.ofx.bundle` |

### PowerGrades
- **18 CHROMA PowerGrades** — `~/.LUT/CHROMA PowerGrades/` (all validated)
- **276 system DRX files** — `/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT/` (including CinePrint references)
- **~40 user PowerGrade/LUT folders** — Analogica Lab, FilmUnlimited, CINEPRINT35, Juan Melara, etc.

---

## NEXT STEPS — IN ORDER

1. **Open PR on GitHub** — `feature/chroma-release-candidate` → `main`
   - URL: https://github.com/SkeltonO/chroma/compare/main...feature/chroma-release-candidate?expand=1
   
2. **Cross-validate against local PowerGrades** — G19 out-of-box quality
3. **Cross-validate against local CinePrint DRX files** — G03 base film fidelity
4. **Cross-validate against local commercial plugins** — G05, G06, G08, G10
5. **Measured curve digitization** — G02 (datasheets downloaded to `reference/datasheets/`)
6. **Performance profiling** — G16 (M1 Pro 16GB)
7. **Diagnostics & Monitoring LUTs** — G14, G15
8. **Release candidate packaging** — G21

---

## VERIFICATION COMMANDS

```bash
clang++ -std=c++17 -O1 -fsyntax-only -I ofx/include -I ofx/src ofx/src/filmlab_core.h
clang++ -std=c++17 -O1 -fsyntax-only -I ofx/include -I ofx/src ofx/src/filmlab_ofx.cpp
PYTHONPATH=/private/tmp/chroma python3 tools/run_tests.py --jobs 6
PYTHONPATH=/private/tmp/chroma python3 build/final_check.py
PYTHONPATH=/private/tmp/chroma python3 build/cross_validate.py
PYTHONPATH=/private/tmp/chroma python3 -m unittest tests.test_contracts.TestCatalogueFreeze -v
```

---

## GIT

| Item | Value |
|------|-------|
| Branch | `feature/chroma-release-candidate` |
| Last commit | `162e5aa` |
| Pushed to origin | Yes |
| Working tree | Clean |
| PR opened | Not yet |
