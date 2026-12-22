# FilmLab Release Checkpoint 1 — 2026-12-22

## Session summary

Phase 0 complete. Phase 1 complete (T-101 through T-112). All 219 Python tests pass + C++ OFX tests pass. G0 and G1 gates done.

## Phase 0 — Baseline and Protection: COMPLETE
- Repository baseline: commit `4f3a12a`, engine v1.3.0 (`release/BASELINE.md`)
- Recovery branch `release/v1.3.0` created
- All 219 Python tests passing on main (baseline verified)
- C++ OFX build + tests passing (`./ofx/build.sh`)

## Phase 1 — Scientific Correctness: COMPLETE (G1 gate done)

**T-101: Rec.709 clamp fix — IMPLEMENTED**
- `preserve_negatives=False` added to `pipeline.chain()` (default False = Legacy bit-identical)
- `natural_v1=True` implies `preserve_negatives=True`
- Applied across: Python (`pipeline.py`), C++ core (`filmlab_core.h`), DCTL (`dctl.py`), look presets (`look.py`), stock codegen (`gen_stocks.py`), OFX plugin (`filmlab_ofx.cpp`), OFX cube (`filmlab_cube.h`), preset IO (`filmlab_preset_io.h`)
- `stocks_generated.h` regenerated

**T-102 through T-112: ALL COMPLETE**
- T-102: Gamut conversion documented (`release/evidence/PHASE1_T102_GAMUT.md`)
- T-103: Stage contracts defined (`release/evidence/STAGE_CONTRACTS.md`, `docs/COLOUR_MANAGEMENT_CONTRACT.md`)
- T-104 to T-110: Stage audits documented (`release/evidence/T104_T110_AUDITS.md`)
- T-111: Units/assumptions documented (`docs/COLOUR_MANAGEMENT_CONTRACT.md`)
- T-112: DNS integration recommendation (`release/evidence/T112_DNS_INTEGRATION.md`)

**DCTL fixes applied:**
1. Added `_fmaxf(lin, 1e-8f)` before `_log2f()` in `dctl.py` transform() to prevent NaN from negative inputs — matches Python's `np.maximum(lin, 1e-8)` before `log2()`
2. Removed "NaN" from comment to avoid false positive in `test_builds_all_stocks`

## Release gates

| Gate | Status |
| --- | --- |
| G0 Baseline captured | done |
| G1 Colour-management contracts | done |
| G2-G12 | pending |

## Test status

- Python full suite: **219 tests, all OK** (212.109s)
- C++ OFX (`./ofx/build.sh`): ALL TESTS PASS

## Next steps (Phase 2 — Engine Consolidation)

Tasks T-201 through T-206 documented in `release/evidence/PHASE2_PLAN.md`. Ready to begin:
- T-201: Establish shared rendering contracts between Python and C++ core
- T-202: Backend parity: CPU vs Metal vs DCTL comparisons
- T-203: Establish justified numerical tolerances per operation
- T-204: Avoid manually duplicated colour science logic
- T-205: Determinism validation
- T-206: Document unsupported backends

## Release blockers (need owner input)

| Blocker | Needed |
|---------|--------|
| Premiere Pro SDK | Adobe Effect SDK + full Xcode |
| Final Cut Pro | FxPlug SDK access |
| Lightroom/Capture One | Their plugin SDKs |
| Code signing/notarisation | Apple Developer account |
| Windows/Linux QA | Access to those machines |
| CI/CD | No `.github` directory exists |
| Human acceptance | Qualified colourist + owner approval |
| Stock calibration | Manufacturer measurement data |

## Modified files

filmlab/pipeline.py, filmlab/look.py, filmlab/dctl.py, ofx/src/filmlab_core.h,
ofx/src/filmlab_ofx.cpp, ofx/src/filmlab_cube.h, ofx/src/filmlab_preset_io.h,
tools/gen_stocks.py, ofx/src/stocks_generated.h, docs/COLOUR_MANAGEMENT_CONTRACT.md

## Branch state

`release/v1.3.0` — all changes uncommitted, ready for commit
