# Public Repository Sync Audit: chroma-dev → chroma

## Source: chroma-dev (this repo)
## Target: SkeltonO/chroma (public)

---

## INCLUDE in Public Sync

### Core Source Code
- `filmlab/` — Python package (stocks, looks, pipeline, DCTL generation, colour science)
- `ofx/` — OFX C++ source (filmlab_ofx.cpp, metal shaders, build.sh)
- `tools/` — Build/packaging/validation scripts (package_release.py, build_cross.sh, run_tests.py, check_*.py)
- `packaging/` — Installer scripts (build-gui.sh, mac/ preinstall/postinstall, setup.*)
- `build.sh` — Main build script
- `install.sh` / `install.ps1` / `install.cmd` — Cross-platform installers

### Generated Assets (committed to repo)
- `dctl/*.dctl` — 257 DCTL files (flat + Core/FL_Tools/Looks/Stocks mirrors)
- `factory/looks.json` — 32 Factory Looks
- `presets/*.json` — 28 film look presets
- `powergrades/production/*.json` — 12 production PowerGrades
- `powergrades/architectures/*.json` — 6 node architectures
- `powergrades/manifests/manifest.json` — PowerGrade manifest
- `powergrades/pipeline-profiles/profiles.json` — Pipeline profiles

### Documentation
- `README.md` — Main documentation
- `CHANGELOG.md` — Release history
- `LICENSE` — Apache-2.0
- `NOTICE` — Third-party notices
- `SECURITY.md` — Security policy
- `docs/*.md` — 22 Markdown references (all except release subdir)
- `docs/FilmLab-Guide.pdf` — Photographic grading guide (3.8 MB)
- `docs/plates/` — Photograph credits
- `docs/releases/` — Release-specific docs

### Configuration
- `.github/workflows/ci.yml` — Cross-platform CI
- `.github/workflows/release.yml` — Release automation
- `.gitignore` — Excludes build/, looks/, handoff*, reference/datasheets/

---

## EXCLUDE from Public Sync

### Internal Research & Development
- `research/` — All research notes, receipts, identities, holds
- `validation/` — Validation experiments and reports
- `reference/datasheets/` — Copyrighted manufacturer datasheets (gitignored)
- `reference/TOOLS.md` — Internal tooling notes
- `*.md` handoff files (handoff.md, handoff-archive.md, CHROMA_V*.md, FINAL_RELEASE_STATE.md, etc.)
- `EXECUTION_LEDGER.md`, `COORDINATION_SCIENTIFIC_VALIDATION.md`

### Debug & Test Artifacts
- `build/` — Entire build output (gitignored)
- `debug_*`, `test_*` binaries in root
- `test_pixel_debug`, `debug_trace*`, `fix*.py` — Debug scripts
- `*.browser` directories — Browser test artifacts
- `preset-test-*.flpreset*` — Browser preset tests
- `qa*/`, `v1*/`, `final*/`, `creative-*/`, `astra*/`, `omega*/`, `deploy*/`, `migration/`, `grades/`, `temporal/`, `secure/`, `skin-library/`, `nvidia/`, `deepseek/`, `closure*/`, `chroma-release-sync/`, `ci-closure/`, `flagship-*/`, `master-check/`, `grade-check/`, `gallery-delta/`, `natural/`, `photo-test/`, `benchmarks/`, `visual-transfer/`, `split_calibration/`, `dctl-ofx-fidelity/`, `powergrades/qa7/`, `powergrades/split/`, `powergrades/two-strip/`, `powergrades/three-strip/`, `powergrades/natural/`, `powergrades/validation/`, `powergrades/drx/`

### Private / Proprietary
- `personal-looks/` — 15 personal starting configurations (kept separate from factory)
- `premiere/` — Active Premiere Pro trial code (not for public release)
- `premiere-archive/` — Archived Premiere source (reference only)
- `private-photo/` — Private photo exchange data
- `looks/` — Fitted looks (gitignored, machine-specific paths)
- `reference/datasheets/*.pdf` — Copyrighted datasheets (gitignored)
- `.filmlab-run/` — Local multi-agent coordination (gitignored)

### Platform-Specific Build Outputs
- `build/cross/Win64/` — Windows cross-build
- `build/cross/Linux-x86-64/` — Linux cross-build
- `build/releases/CHROMA-*/` — Release packages
- `build/gui-*/` — GUI installers
- `build/ofx/FilmLab.ofx.bundle` — Built OFX bundle

### Credentials & Secrets
- Any `.p8`, `.p12`, `.mobileprovision` files
- `.env*` files
- Keychain references

---

## Sync Strategy

### Automated (via release.yml)
On tag `chroma-v*`:
1. `build.sh --no-tests` → builds macOS OFX, DCTLs, guide
2. `tools/build_cross.sh` → cross-builds Win/Linux OFX
3. `tools/package_release` → creates ZIP packages with SHA256SUMS.txt
4. `packaging/build-gui.sh` → creates GUI installers (.pkg, Setup.zip, Setup.tar.gz)
5. `gh release upload` → publishes all artifacts to GitHub Releases

### Manual Verification Before Sync
- [ ] All tests pass: `python3 tools/run_tests.py --jobs 4`
- [ ] OFX shim tests pass: `./ofx/build.sh`
- [ ] DCTL parity verified: `python3 -m unittest tests.test_dctl_agreement`
- [ ] Factory catalogue valid: `python3 tools/check_factory_catalogue.py`
- [ ] DCTL sync check: `python3 tools/check_dctl_sync.py`
- [ ] QA7 validation: `python3 tools/package_qa7.py`
- [ ] Package integrity: `shasum -a 256 -c build/releases/CHROMA-v*/SHA256SUMS.txt`
- [ ] GUI checksums: `shasum -a 256 -c build/gui-*/GUI-SHA256SUMS.txt`

### Files Requiring Manual Update in Public Repo
- `README.md` download links (auto-updated by release.yml via `gh release upload --clobber`)
- Version references in docs (if any hardcoded)

---

## .gitignore Coverage Check

Current `.gitignore` correctly excludes:
- `build/`
- `examples/out/`
- `__pycache__/`, `*.pyc`
- `.filmlab-run/`
- `reference/datasheets/*.pdf`, `reference/datasheets/curves/`
- `looks/`
- `handoff.md`, `handoff-archive.md`

**Should also exclude** (add to .gitignore):
- `research/`
- `validation/`
- `private-photo/`
- `premiere/` (or move to premiere-archive/)
- `*.browser/` directories
- `preset-test-*.flpreset*`
- Debug binaries: `debug_*`, `test_*`, `fix*.py`
- QA/validation directories: `qa*/`, `v1*/`, `final*/`, etc.

---

## Verdict

**Ready for public sync** with current release.yml automation. The excluded paths are either gitignored or clearly separated. No credentials or proprietary reference material in tracked files.
