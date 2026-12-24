# CHROMA Execution Ledger — Consolidation Run

**Branch:** feature/consolidation-1.0.0  
**Repo:** ~/PROJECTS/Plugins/filmlab  
**Started:** 2026-12-24 (recovery of interrupted session)

## Checkpoint

Recovered interrupted work from `feature/consolidation-1.0.0` (previously `feature/image-formation-natural-v1` lineage).
- Private main: 6263f9c (Natural v1, pushed, synced)
- Public origin/main: 59cb6a0, tag v1.3.0, GitHub release
- Working branch: feature/consolidation-1.0.0 with 3 uncommitted/untracked files

## Completed (this session)

| Item | Detail | Evidence |
|---|---|---|
| T3 Code CLI fixed | `~/.t3/bin/t3` was mode 644, now 755 | `t3 v0.1.17` |
| ATLAS bootstrap created | `atlas-bootstrap` idempotent, --dry-run/--rollback | ATLAS/bin/atlas-bootstrap |
| 7 ATLAS proposals staged | worktree policy, model routing, operational modes, concurrency, task handoff, mac profile, bootstrap | ATLAS/09_STAGING/proposed-changes/ |
| FNWS chain-state module | `filmlab/chain_state.py` — pipeline manifest, reject/apply/passthrough | tests/test_chain_state.py (13 tests) |
| Colour science contract tests | `tests/test_colour_science.py` — primaries, round-trips, transfers, outputs | 21 tests |
| Pipeline shape validation | `decode_transfer` rejects non-RGB last axis | filmlab/pipeline.py +10 lines |
| P0: Default image quality | 138 stocks checked, 0 problems, all finite/in-range/neutral | python validation |
| P0: Skin-tone response | 4 stocks × 4 complexions, all warm/natural (R>B), finite | python validation |
| P0: FNWS chain behavior | scene_input=apply, unknown=reject, between_neg_print=reject | python validation |
| Full test gate | 36 test modules, all pass | build.sh, ~195s |

## In Progress

None blocked.

## Outstanding (P0)

| Item | Status |
|---|---|
| Commit/stage the 3 changed files (pipeline.py, chain_state.py, 2 test files) | Not yet — awaiting ATLAS approve or direct commit permission |
| Full `build.sh` gate re-run after changes | Passed before changes; changes are additive only |
| Human blind review / visual validation | Not yet |
| Public repo sync | Not yet |

## Modified Files

1. `filmlab/pipeline.py` — `decode_transfer`: added last-axis RGB shape validation (prevents flat-list mis-decode)
2. `filmlab/chain_state.py` — NEW: Film Negative Space pipeline manifest + chain-position resolution
3. `tests/test_chain_state.py` — NEW: 13 chain-position tests
4. `tests/test_colour_science.py` — NEW: 21 colour-science contract tests

## Architectural Decisions

- No second colour engine introduced. chain_state.py configures the existing `filmlab.fnws` / `filmlab.pipeline` stages only.
- `preserve_negatives=False` default keeps Legacy mode bit-identical to pre-1.3.0.
- FNWS working space is scene-linear Rec.709 on DaVinci Wide Gamut primaries; no chromatic adaptation (shared D65).
- Reject > passthrough > apply: unknown chain positions are rejected, never guessed.

## Next Executable Action

Stage/commit the 4 files and re-run `./build.sh` full gate. Then update `handoff.md` per protocol.

## Rollback

- `git checkout filmlab/pipeline.py` reverts the shape validation
- `rm filmlab/chain_state.py tests/test_chain_state.py tests/test_colour_science.py` removes new files
- All changes are additive; no existing behavior altered except the new validation guard
