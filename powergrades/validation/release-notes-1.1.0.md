# CHROMA 1.1.0 Release Candidate — Checkpoint H

## Release summary
CHROMA 1.1.0 — Natural calibration, saturation refinement, FNWS contextual adaptation, personal PowerGrade system.

## What changed

| Area | Change | Why | Evidence |
|------|--------|-----|----------|
| Light defaults | contrast 1.0→1.15, midtone_expansion 0→0.25, chroma_expansion 0→0.10 | Deeper tonal separation, Referent-like color richness | 336 tests OK, skin tones validated |
| Saturation default | FL_Saturation MODE 0 (additive)→2 (perceptual) | MODE 0 caused brightness inflation + hue shift on saturated colors | tests/test_saturation.py (8 tests) |
| FNWS | Chain-position contextual adaptation (7 positions, reject/passthrough/apply) | Prevent duplicate input/output transforms, double negative conversion | tests/test_chain_state.py (13 tests) |
| Pipeline guard | decode_transfer rejects non-RGB last axis | Prevent flat-list mis-decode of camera gamuts | filmlab/pipeline.py |
| PowerGrades | 6 master architectures + 12 production grades | Reduce repeated technical decisions | powergrades/ |
| Execution ledger | Persistent resumable state | Checkpoint protocol | execution-ledger.md |

## What did NOT change
- Legacy rendering: bit-identical for existing saved grades (`preserve_negatives=False`)
- Public interfaces: all existing parameters preserved
- Color engine: one canonical engine, no second engine introduced
- Plugin count: 9 OFX effects, 208 DCTLs (FL_Saturation regenerated)

## Migration
- Existing projects: load unchanged (OFX parameter persistence)
- New Light instances: deeper defaults; existing Light nodes keep original parameters
- FL_Saturation: new nodes default to MODE 2; saved nodes keep stored MODE

## Compatibility
- DaVinci Resolve (macOS M1 Pro): primary/authoritative, verified
- Premiere Pro / Final Cut Pro / Lightroom / Capture One: interchange/preview only (TIFF/LUT), no native plugin

## Known limitations
- Python reference engine is CPU-bound (UHD ~7.4s/frame); real-time playback uses C++/Metal OFX plugin
- Windows/Linux: packages cross-built, native Resolve testing pending
- macOS: ad-hoc signed, not notarized
- Browser-based CHROMA: not built (feasibility assessment deferred)

## Validation
- 336 tests pass (skipped=3)
- 138 stocks: 0 problems, all finite/in-range/neutral
- Skin tones: natural across 4 complexions × 4 stocks
- FNWS chain: correct at all 7 positions
- C++ OFX build + preset round-trip: OK
