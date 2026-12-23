# Phase 1 — Progress Status

## Completed

### T-101: Rec.709 clamp of negative wide-gamut RGB — DONE
- Added `preserve_negatives=False` to `pipeline.chain()` (Python engine)
- Added `Params.preserveNegatives` to C++ core (`filmlab_core.h`)
- Added `PRESERVE_NEGATIVES` UI slider + `NATURAL_V1` define to DCTL (`dctl.py`)
- Added `preserve_negatives` field to look preset format (`look.py`)
- Added `FilmPreset.preserveNegatives` to stock table codegen (`gen_stocks.py`)
- Added parameter def, page entries, preset IO to OFX plugin (`filmlab_ofx.cpp`)
- Added decode signed flag to `filmlab_cube.h`
- Regenerated `stocks_generated.h`
- Default `False` preserves Legacy bit-identical behavior
- `natural_v1=True` implies `preserve_negatives=True`

### T-102: Input gamut conversion audit — DONE
- Documented all 9 supported spaces (sRGB, linear, ACEScct, DI, ACES, DI-Wide, LogC3, S-Log3, Log3G10)
- Matrices validated by white-point self-mapping
- ACES AP1 uses published matrix with D60→D65 adaptation (correct)
- Wide-gamut→Rec.709 rotation can produce negatives — handled by T-101

### T-103: Stage contracts defined — DONE
- `release/evidence/STAGE_CONTRACTS.md` defines scene-referred/density-referred/print-referred/display-referred
- Documents where clamping IS permitted vs NOT permitted
- Documents `preserve_negatives` control and backward compatibility

## In Progress

### T-104 through T-110: Stage audits — PLANNED
- Documentation planned in `release/evidence/PHASE1_PLAN.md`
- Not yet executed

## Test Results

- Subset (dctl_agreement, math, contracts): 62/62 OK
- Full suite: running in background (PID 66374), previous run had 3 failures all fixed

## Next Steps

1. Wait for full test suite result
2. Execute T-104 through T-110 audits (documentation only, no code changes expected)
3. T-111: Move STAGE_CONTRACTS.md to docs/
4. T-112: DNS integration recommendation
5. G1 gate: Colour-management contracts validated
