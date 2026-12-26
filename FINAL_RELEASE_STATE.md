# CHROMA / FilmLab — Final Release Execution State

**Repo:** `~/PROJECTS/Plugins/filmlab`
**Branch:** `feature/nemotron-scientific-validation` (clean tree)
**Commits:** `4db9087` → `0575a7f` → `2f27f32` (all local, not pushed — `git push` denied to agents; owner pushes)
**Machine:** Apple MacBook Pro M1 Pro, 16 GB unified memory, DaVinci Resolve Studio 21.1.0.14
**Date:** 26 December 2026

## Current phase
**Phase B — Critical repairs (P0 DCTL fix).** Source fix complete, build + tests green. Blocked on Resolve host validation (Resolve occupied by a concurrent session; stale CHROMA binary mapped; requires restart before anything inside Resolve can be trusted).

Phases C–I (calibration, performance, PowerGrades, cross-host, release) not yet executed.

## Completed work (this session)

**P0 — DCTL compilation repair (§5).**
- `filmlab/dctl_math.py` (new): portable `fl_abs` (`_fmaxf(x,-x)`) and signed `fl_cbrt` (`_powf(fl_abs(x),1/3)` with sign preserved; handles negative, zero, HDR, out-of-gamut). Replaces undeclared `_fabsf` and `_cbrtf`→`NOT_DEFINED`.
- `tests/test_dctl_inventory.py::test_portable_catalogue`: asserts no `_fabsf`/`_cbrtf` can regress into any DCTL.
- All generated DCTLs regenerated from the helpers; version header bumped to 1.0.3.
- Commit `4db9087` P0: replace `_fabsf`/`_cbrtf` with portable `fl_abs`/`fl_cbrt` for Resolve Metal (414 files).

**Engine / OFX / validation / tetra (§13, §14, §24).**
- `filmlab/dctl_tetra.py` (new): 21 adjustable RGB vertex coefficients (Red/Green/Blue/Cyan/Magenta/Yellow/White), amount, neutral protection, luminance preservation, 3×3 matrix, identity bypass at AMOUNT=0. No clipping/display transform.
- `ofx/src/factory.h`, `factory_rows.inc`, `stock_search.h` (new); `filmlab_core.h`, `metal_pixel.mm`, `stocks_generated.h`, etc. updated.
- `validation/` overhauled: `calibration.py`, `registry.py`, `acquire.py`, `sheet_holdout.py`, `spatial.py`, `resolve_target.py`, `run.py`, plus `__main__.py`, `datasheets.py`.
- Research registry ingested under `research/2026-12-26/`: `stock_registry.csv` (165), `source_registry.csv` (200), `production_registry.csv` (37), `expansion_candidates.csv` (38), `evidence_schema.json`, `holds.json`, `identities.json`, `receipts.jsonl`, `summary.json`. **Discovery backlog only — not measured truth, not promoted as calibrated coefficients.**
- New docs: `docs/250D-Reference.md`, `docs/Factory-Looks.md`, `docs/Resolve-Stage-Setup.md`; `factory/looks.json`; `powergrades/drx/`; `.github/workflows/ci.yml` + `release.yml`.
- Commit `0575a7f` engine/OFX/validation wiring; `2f27f32` research/docs/tools.

**Build gate: GREEN.**
- `./build.sh --no-tests`: presets → tables → DCTLs (211) → guide → OFX bundle (9 plugins) all OK. No downloads.
- `./build.sh` (40 test modules, 4 workers): **40/40 passed in 198.2s**, including `test_dctl_inventory`, `test_tetra`, `test_calibration_delta`, `test_ofx_parity` (192s), `test_precision_dctls`.

## Remaining work (not executable without Resolve)

| Phase | Work | Evidence needed |
|-------|------|-----------------|
| B (cont.) | **Resolve host validation:** `./build.sh --install`, restart Resolve, `python3 -m filmlab doctor`, confirm `FL_Balance` compiles in Metal and behaves for negative/zero/HDR/extreme chromatic values. **Release blocker.** | Resolve access |
| C | Negative→Print correctness; independent negative-stage and print-stage behavior; intermediate encoding contract | Resolve access + controlled footage |
| C | Genesis starting-point calibration: controlled 250D/2383 → 500T/2383 comparisons (luminance ramps, neutral scales, chroma distributions); lock defaults into factory presets/PowerGrades with migration | Resolve access + reference footage |
| D | Develop density/Tetra/selectors/diagnostics integration | Resolve access |
| E | Film stock calibration fits from research registry (E0–E4 evidence grades; independent holdout required before promotion) | None (offline fitting possible) |
| F | HD 1080p real-time performance benchmark at max quality (24/25/30 fps) | Resolve access + footage |
| G | PowerGrades finalised, Resolve templates, install/rollback | Resolve access |
| H | Lightroom/Capture One/Premiere/FCP deliverables verified inside hosts | Host access |
| I | Release packaging, release notes, rollback bundle | None (after above) |

## Modified files
All committed in the 3 commits above; tree is clean. No uncommitted changes. `opencode.json` is skip-worktree (not shown in `git status`).

## Build status
- `./build.sh --no-tests`: OK (DCTLs + OFX bundle, 9 plugins)
- `./build.sh` full: OK (40/40 test modules, 198.2s)
- `doctor` (last known, stale): engine 1.0.2, plugin 1.0.2, DCTLs 209/209 exact, host log has no CHROMA load entry, Resolve has a stale binary mapped → **restart Resolve required**

## Test results
40 test modules passed, 0 failed, 198.2s. Key modules: `test_dctl_inventory` (portable-catalogue assertion), `test_tetra` (identity/vertex/neutral/luminance), `test_calibration_delta`, `test_ofx_parity`, `test_precision_dctls`.

## Calibration decisions
None locked yet. Genesis starting-point calibration (Phase C) is pending Resolve access. Research registry evidence grades are E0–E4 classifications only; no coefficients promoted.

## Known blockers
1. **Resolve host is occupied** by a concurrent session; cannot run Metal compilation check inside Resolve. Handoff log notes "Resolve still running prior binary" and "Concurrent session owns Resolve. No further live work here."
2. Stale CHROMA binary mapped in Resolve; `doctor` reports "restart Resolve".
3. No local CUDA; Metal/GPU parity only on M1 Pro (available once Resolve is free).
4. SciPy / Colour Science / PyOpenColorIO not installed; NumPy-only oracle proceeds (cross-checks pending per coordination record).
5. Nothing pushed — `git push` denied to agents; owner must push `feature/nemotron-scientific-validation` to `origin`/`shared`.

## Next executable action (for the next agent / DeepSeek / Astra)

1. Free/restart DaVinci Resolve Studio 21.
2. Run `./build.sh --install` from `~/PROJECTS/Plugins/filmlab` (copies DCTLs to Resolve LUT dir, stages OFX bundle; finish system install via the printed `osascript` command, then restart Resolve).
3. Run `python3 -m filmlab doctor` and confirm: engine/plugin/DCTLs current, CHROMA load entry present in host log, verdict not "stale".
4. Verify `FL_Balance` compiles in Metal and renders correctly for negative, zero, HDR and extreme chromatic RGB values (P0 acceptance).
5. Once P0 host-validated, proceed Phase C: Negative/Print correctness then Genesis starting-point calibration (250D/2383 controlled comparison).
6. When ready to publish: owner pushes branch and tags a release; do not push private research assets or unverified claims.

## Handoff file
See `handoff.md` (this repo) — updated at end of session per protocol. The next chat should read `handoff.md` and `FINAL_RELEASE_STATE.md`, then continue from "Next steps" there.
