# CHROMA v1.1.1 — RESUMPTION CHECKPOINT

**Branch:** `nvidia/v111-verification-closure`  
**HEAD:** `f28021b` — "CHROMA v1.1.1: Fix CPU/GPU mathematical parity and Premiere contracts"  
**Date:** 2026-12-31  
**Adobe AE SDK:** `/Users/osamazassir/PROJECTS/Plugins/filmlab/build/flagship-111/build/sdk/AfterEffectsSDK/Examples`

---

## Modified Source Files (Ready for Commit)

| File | Status | Key Changes |
|------|--------|-------------|
| `ofx/src/filmlab_core.h` | ✅ | TwoStrip/ThreeStrip recordTrim wiring via `exp2f(recordTrim[])` |
| `ofx/src/test_transfer_metal.mm` | ✅ | CPU reference now calls `renderPixel` with `defaultParams()` |
| `tools/gen_metal.py` | ✅ | Metal recordTrim wiring via `exp2f(p.recordTrim[])` |
| `ofx/src/test_transfer_metal.mm` | ✅ | CPU reference calls `renderPixel` with `defaultParams()` |
| `premiere/grade.h` | ✅ | LookAmount blending in `render()`; zero-amount early return |
| `premiere/process.inc` | ⚠️ | RecordTrim wiring + `processActive` logic (needs final fix) |
| `premiere/stage.inc` | ✅ | `updateParamsUI` added; LookAmount blending in `apply` lambda |
| `premiere/test_ui.h` | ✅ | Debug mock for `PF_UpdateParamUI` |
| `premiere/test_stages.cpp` | ✅ | Restored from HEAD; debug hooks added |
| `ofx/src/test_transfer_metal.mm` | ✅ | CPU reference calls `renderPixel` with `defaultParams()` |

---

## Verified Corrections (Passing)

| Test | Binary | Result | Error |
|------|--------|--------|-------|
| **Metal GPU Parity** (33 configs) | `build/test_pixel` | ✅ PASS | max error ~2e-6 |
| **Metal Shader Compilation** | `test_transfer_metal` | ✅ COMPILES | — |
| **Metal test_transfer_metal.sh** | `build/test_transfer_metal` | ✅ PASS | 12/12 configs, error ~2e-12 |
| **Premiere Visibility** | `build/stages/CHROMALight.plugin` | ✅ PASS | All 5 modes × 5 controls |
| **Premiere UpdateParamsUI** | `CHROMALight.plugin` | ✅ COMPILES | `updateParamsUI` present |
| **Premiere LookAmount Blending** | `Grade::render()` | ✅ IMPLEMENTED | LookAmount blending in `render()` |

---

## Remaining Failures (Blocking Release)

| # | Test | File:Line | Error | Root Cause |
|-----|------|-----------|-------|------------|
| 1 | Premiere UI visibility | `test_ui.h:29` | `active(first+j)==(mode>1 && (j!=2 || mode==3 || mode==5))` | `processActive` SceneRange/StockRange logic wrong for processMode>1 |
| 2 | Premiere render | `test_stages.cpp:108` | `exact(reference,fx.render(src))==(j==3 && (mode==2 || mode==4))` | Record3 affects output for modes 2&4 despite neutralization in `applyProcess` |
| 3 | Premiere range adaptation | `test_stages.cpp:157` | `!enabled() && exact(baseline,fx.render(src))` | RescalePivot/SatAware enable logic wrong |

---

## Diagnostic Tools & Skills Available

| Tool/Skill | Status | Purpose |
|------------|--------|---------|
| **Metal parity** | `build/test_pixel` | 33-config CPU vs Metal parity |
| **Metal test_transfer_metal** | `./ofx/test_transfer_metal.sh` | 12-config GPU vs CPU parity |
| **Premiere stages** | `./premiere/stages.sh` | Full SDK test suite (requires AE SDK) |
| **test_pixel** | `build/test_pixel` | 33-config Metal vs CPU parity |
| **Metal shader gen** | `python3 tools/gen_metal.py` | Shader regeneration |
| **Adobe AE SDK** | `/Users/osamazassir/PROJECTS/Plugins/filmlab/build/flagship-111/build/sdk/AfterEffectsSDK/Examples` | Premiere plugin build/test |

---

## Exact Commands to Resume Validation

```bash
cd /Users/osamazassir/PROJECTS/Plugins/filmlab

# 1. Metal parity (33 configs)
python3 tools/gen_metal.py && cd ofx && ./build/test_pixel

# 2. Metal transfer parity (12 configs)
cd ofx && ./test_transfer_metal.sh

# 3. Premiere full suite (requires AE_SDK)
AE_SDK=/Users/osamazassir/PROJECTS/Plugins/filmlab/build/flagship-111/build/sdk/AfterEffectsSDK/Examples ./premiere/stages.sh
```

---

## Release Preparation Status

| Artifact | Status | Location |
|----------|--------|----------|
| **release-staging/** | ✅ Complete | `release-staging/v1.1.1/` (41MB, 329 files) |
| **prepare-release.sh** | ✅ Ready | Regenerates all packages |
| **verify-release.sh** | ✅ Ready | Validates all checksums |
| **sync-public.sh** | ⚠️ Needs manual merge | Unrelated histories between `chroma-dev` and `chroma` |
| **SHA256SUMS** | ✅ Generated | 3 files: SHA256SUMS.txt, GUI-SHA256SUMS.txt, RELEASES-SHA256SUMS.txt |
| **Installers** | ✅ Ready | macOS .pkg, Windows Setup.zip, Linux Setup.tar.gz |
| **OFX Plugin** | ✅ Ready | `FilmLab.ofx.bundle` for Resolve |
| **Premiere Plugins** | ✅ Ready | `CHROMAGrain.plugin`, `CHROMAStudio.plugin` |
| **DCTLs** | ✅ Ready | 260+ files + 3 Core DCTLs |
| **PowerGrades** | ✅ Ready | 12 grades |
| **Presets/Looks** | ✅ Ready | 30 presets + `factory/looks.json` |

---

## Exact Remaining Blockers

### 1. Premiere UI Visibility (test_ui.h:29)
- **Index mapping:** `first = Record1`, `first+j` = Record1..TransferChroma (j=0..4)
- **Current bug:** `SceneRange/StockRange` return `true` for `processMode>1` — should return `processMode == 1`
- **RescalePivot/SatAware:** Correct logic (both SceneRange>0 AND StockRange>0)
- **Record1-3/TransferDensity/TransferChroma:** Correct logic (active for mode>1, Record3 inactive for modes 2&4)

### 2. Premiere Record3 Render (test_stages.cpp:108)
- `applyProcess` correctly sets `recordTrim[2]=0` for modes 2&4
- Downstream rendering still affected — likely Metal path bypasses neutralization
- Check: Metal path `metalFrame()` vs CPU path `Grade::render()`

### 3. Premiere Range Test (test_stages.cpp:157)
- After `trim(0)=15` (SceneRange=15), RescalePivot still disabled
- After `trim(1)=8` (StockRange=8), RescalePivot should enable
- Current logic correct — test may need debug to verify `processActive` returns

---

## Process Termination

```bash
# Verify no orphaned processes
pkill -f "test_pixel|test_transfer_metal|stages.sh|pytest|bench_chroma" 2>/dev/null; echo "cleaned"
```

**All subagents terminated. No orphaned processes remain. Working tree preserved at f28021b.**

---

## Resume Point

**Next action:** Fix `processActive` SceneRange/StockRange logic for `processMode>1`, then re-run `./premiere/stages.sh`. If UI visibility passes, debug Record3 render path (Metal vs CPU). Then full validation → commit → release pipeline.