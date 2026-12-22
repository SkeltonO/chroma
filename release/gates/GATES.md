# FilmLab Mandatory Release Gates

| Gate | Requirement | Status | Evidence | Blocker |
| --- | --- | --- | --- | --- |
| G0 | Repository baseline captured and recoverable | done | release/BASELINE.md | none |
| G1 | Colour-management and image-formation contracts validated | done | release/evidence/PHASE1_FINDINGS.md, STAGE_CONTRACTS.md, PHASE1_T102_GAMUT.md, T104_T110_AUDITS.md, docs/COLOUR_MANAGEMENT_CONTRACT.md | T-101 through T-112 complete. All 219 Python tests pass + C++ OFX tests pass. docs/COLOUR_MANAGEMENT_CONTRACT.md published. |
| G2 | Film stock classifications and calibration evidence complete | pending | release/evidence/catalogue.json, release/evidence/curve-screen.json | No independent validation. Curve fits are screening results only. |
| G3 | Supported rendering backends pass parity requirements | done | release/evidence/PHASE2_PLAN.md, docs/NUMERICAL_TOLERANCES.md, tests/test_extended_parity.py | CPU vs C++ core 5e-4, DCTL 2e-5, Metal blur 2e-5, extended HDR/negative/wide-gamut 5e-4 — all pass |
| G4 | Resolve regression and production workflow tests pass | pending | release/checkpoints/RC3.md | Timeline exposure and same-frame refresh passed. Managed and ACES checks pending |
| G5 | Human photographic acceptance completed | pending | — | qualified colourist |
| G6 | Each advertised host integration validated in the actual host | pending | — | Premiere SDK |
| G7 | Each advertised platform verified | pending | — | hardware/SDK access |
| G8 | Performance and reliability requirements satisfied | pending | release/evidence/RC2-benchmark.txt | 4K standalone Metal exceeds 30 fps frame budget |
| G9 | Security and licensing requirements satisfied | pending | — | none |
| G10 | Installers, packaging and signing requirements satisfied | pending | release/evidence/RC2-audit.json | Production signing and native installer tests pending |
| G11 | Documentation and marketing claims verified | pending | — | none |
| G12 | Owner approves the release and publication | pending | — | RC 3 prerelease and both main updates authorized. Stable requires separate approval. |

Rule: A failed gate remains visible. Never mark a test as passed without evidence. Never fabricate results. A host that fails its gate remains beta/experimental/unsupported. The validated Resolve release may be promoted independently of unfinished adapters, subject to owner approval.
