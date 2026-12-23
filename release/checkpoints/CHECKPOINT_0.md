# FilmLab Release Checkpoint 0 — 2026-12-22

## Session summary

Phase 0 — Baseline and protection: complete.
Phase 1 — Scientific correctness: started, T-101 implemented.

## What was done

1. **Repository baseline captured** (`release/BASELINE.md`): commit `4f3a12a`, engine v1.3.0, OFX plugin v1.3.0, 159/169 DCTLs, all architecture/features/hosts/regressions/performance/quality/blockers/deps documented.

2. **Recoverable checkpoint created**: branch `release/v1.3.0` from `main` at commit `4f3a12a`.

3. **Existing functionality verified**: `./build.sh` gate passed — 219 tests OK in 217.086s. Evidence in `release/evidence/BUILD_GATE.log`.

4. **T-101 implemented — Rec.709 clamp of negative wide-gamut RGB**:
   - Added `preserve_negatives=False` parameter to `pipeline.chain()` (default False preserves Legacy bit-identical behavior)
   - When True, negative RGB values survive input decode and the pre-curve clamp (line 1123-1124)
   - `natural_v1=True` implies `preserve_negatives=True` (signed decode already used there)
   - Same change applied to C++ core (`ofx/src/filmlab_core.h`: `Params.preserveNegatives`, clamp at line ~876 conditioned on it)
   - Same change applied to DCTL (`filmlab/dctl.py`: `PRESERVE_NEGATIVES` UI slider, `NATURAL_V1` define, clamp conditioned on both)
   - Same change applied to look preset format (`filmlab/look.py`: `preserve_negatives` field, validation, chain_kwargs mapping)
   - Same change applied to stock table codegen (`tools/gen_stocks.py`: `FilmPreset.preserveNegatives` field)
   - Same change applied to OFX plugin (`filmlab_ofx.cpp`: parameter def, page entries, preset load/save; `filmlab_cube.h`: decode signed flag)
   - `stocks_generated.h` regenerated

5. **Release management structure created**:
   - `release/tasks/TASKS.md` — 39 tasks across 8 phases (T-001 to T-803)
   - `release/gates/GATES.md` — 12 mandatory release gates (G0-G12)
   - `release/evidence/` — BUILD_GATE.log, PHASE1_FINDINGS.md
   - `release/checkpoints/` — this file

## Test status

Full test suite (`python3 -m unittest discover -s tests`) running in background (PID 64872). Quick subset (62 tests: dctl_agreement, math, contracts) passed.

## Next steps

1. Wait for full test suite results — confirm no regressions from T-101 changes
2. T-102: Audit input gamut conversion and scene-linear processing
3. T-103: Define scene-referred/density-referred/print-referred/display-referred stage contracts
4. T-003: Establish regression fixtures (identity transforms, ramps, sweeps, edge cases)

## State

```
git branch: release/v1.3.0
git log --oneline -1: 4f3a12a (plus uncommitted changes for T-101)
git status: modified files (see below)
```

Modified files:
- filmlab/pipeline.py — preserve_negatives parameter
- filmlab/look.py — preserve_negatives in preset format
- filmlab/dctl.py — PRESERVE_NEGATIVES / NATURAL_V1 DCTL params
- ofx/src/filmlab_core.h — preserveNegatives in Params struct
- ofx/src/filmlab_ofx.cpp — parameter def, pages, preset IO
- ofx/src/filmlab_cube.h — decode signed flag
- tools/gen_stocks.py — FilmPreset.preserveNegatives field
- ofx/src/stocks_generated.h — regenerated

## Release gates

| Gate | Status |
| --- | --- |
| G0 Baseline captured | done |
| G1 Colour-management contracts | in-progress (T-101 implemented) |
| G2-G12 | pending |
