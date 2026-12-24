# CHROMA Execution Ledger — Consolidation Run

**Branch:** feature/consolidation-1.0.0  
**Repo:** ~/PROJECTS/Plugins/filmlab  
**Started:** 2026-12-24 (recovery of interrupted session)  
**Last updated:** 2026-12-24 (Checkpoint C complete)

## Checkpoint Status

| Checkpoint | Status | Summary |
|---|---|---|
| A — Recovery | COMPLETE | Interrupted session recovered, ledger created, baseline established |
| B — Research/Architecture | COMPLETE | Saturation audit, FNWS chain-state, colour science contract tests |
| C — Image Formation | COMPLETE | Natural calibration complete, Light defaults set for depth |
| D — Context/Controls | PENDING | Film Negative Space refinement, Develop refinement |
| E — Product Refinement | PENDING | Light/Studio/Lab/Negative/Print calibration |
| F — Personal PowerGrades | PENDING | PowerGrade authoring |
| G — Integration | PENDING | Regression suites, benchmarks, compatibility |
| H — Release | PENDING | Release candidate, packaging |

## Commits (this session)

| Commit | Message | Files |
|---|---|---|
| f2b0a3c | CHECKPOINT A: Recover interrupted CHROMA session | pipeline.py, chain_state.py, test_chain_state.py, test_colour_science.py, execution-ledger.md |
| c92bd37 | CHECKPOINT B: Saturation audit complete | test_saturation.py |
| a7bf4b4 | CHECKPOINT C: Natural calibration + P0 fixes | look.py, ofx/filmlab_ofx.cpp, dctl_precision.py, dctl/FL_Saturation.dctl, test_look.py, test_natural.py |

## Completed P0 Work

| Item | Detail | Evidence |
|---|---|---|
| T3 Code CLI fixed | `~/.t3/bin/t3` mode 644→755 | `t3 v0.1.17` |
| FNWS chain-state | `filmlab/chain_state.py` — pipeline manifest, reject/apply/passthrough | tests/test_chain_state.py (13 tests) |
| Colour science contract | `tests/test_colour_science.py` — primaries, round-trips, transfers, outputs | 21 tests |
| Pipeline shape guard | `decode_transfer` rejects non-RGB last axis | filmlab/pipeline.py |
| Saturation audit | MODE 0 (additive): luminance inflation + hue shift on saturated colors; MODE 2 (perceptual): luminance-preserving, hue-continuous. MODE default changed 0→2. | tests/test_saturation.py (8 tests) |
| Default image quality | 138 stocks: 0 problems, all finite/in-range/neutral. Skin tones natural (R>G>B) across all complexions. | python validation |
| Natural calibration | Light default: contrast 1.0→1.15, mid_expansion 0→0.25, chroma_expansion 0→0.10. Deeper, Referent-like tonal separation and color richness without breaking Legacy. | look.py, ofx/filmlab_ofx.cpp |
| Full test gate | 336 tests OK (skipped=3) | build.sh, ~243s |

## Modified Files (committed)

1. `filmlab/pipeline.py` — decode_transfer last-axis RGB validation
2. `filmlab/chain_state.py` — NEW: FNWS pipeline manifest + chain-position resolution
3. `tests/test_chain_state.py` — NEW: 13 chain-position tests
4. `tests/test_colour_science.py` — NEW: 21 colour-science contract tests
5. `tests/test_saturation.py` — NEW: 8 saturation behavior tests
6. `filmlab/look.py` — from_stock defaults: contrast=1.15, mid_expansion=0.25, chroma_expansion=0.10
7. `ofx/src/filmlab_ofx.cpp` — Light P_CONTRAST default 1.0→1.15 (P_MIDEXP/P_CHREXP kept out of Light page to avoid stageParent assertion)
8. `filmlab/dctl_precision.py` — FL_Saturation MODE default 0→2
9. `dctl/FL_Saturation.dctl` — regenerated from template
10. `tests/test_look.py` — chain call updated for new defaults
11. `tests/test_natural.py` — chain call updated for new defaults
12. `execution-ledger.md` — this file

## Architectural Decisions

- No second colour engine introduced. All changes configure existing `filmlab.fnws`/`filmlab.pipeline` stages.
- `preserve_negatives=False` default keeps Legacy mode bit-identical to pre-1.3.0.
- FNWS working space: scene-linear Rec.709 on DaVinci Wide Gamut primaries, no chromatic adaptation (shared D65).
- Reject > passthrough > apply: unknown chain positions rejected, never guessed.
- Saturation MODE 2 (perceptual/luminance-preserving) is the new default for new nodes; MODE 0 (additive) preserved for backward compatibility with saved grades.
- Light calibration changes only affect NEW instances; existing saved grades retain their original parameters via OFX parameter persistence.

## Next Executable Action (P0 — Checkpoint D)

Refine Film Negative Space contextual adaptation and Develop perceptual controls:
1. Verify FNWS plugin adapts to chain position (already have chain_state.py manifest — verify DCTL/OFX integration)
2. Audit Develop controls against Contour reference (smooth overlapping response, neutral stability)
3. Establish shared parameter contracts (exposure/balance/contrast/density/saturation/hue/luminance)
4. Validate control interactions (exposure×saturation, contrast×density, etc.)

## Rollback

- `git reset --hard f2b0a3c` reverts all Checkpoint B+C changes
- Individual files can be reverted with `git checkout <commit> -- <file>`
- All changes are backward-compatible; Legacy behavior preserved
