# FilmLab Mandatory Release Gates

| Gate | Requirement | Status | Evidence | Blocker |
| --- | --- | --- | --- | --- |
| G0 | Repository baseline captured and recoverable | done | release/BASELINE.md | none |
| G1 | Colour-management and image-formation contracts validated | done | release/evidence/PHASE1_FINDINGS.md, STAGE_CONTRACTS.md, PHASE1_T102_GAMUT.md, T104_T110_AUDITS.md, docs/COLOUR_MANAGEMENT_CONTRACT.md | T-101 through T-112 complete. All 219 Python tests pass + C++ OFX tests pass. docs/COLOUR_MANAGEMENT_CONTRACT.md published. |
| G2 | Film stock classifications and calibration evidence complete | pending | release/evidence/catalogue.json, release/evidence/curve-screen.json | No independent validation. Curve fits are screening results only. |
| G3 | Supported rendering backends pass parity requirements | done | release/evidence/PHASE2_PLAN.md, docs/NUMERICAL_TOLERANCES.md, tests/test_extended_parity.py | CPU vs C++ core 5e-4, DCTL 2e-5, Metal blur 2e-5, extended HDR/negative/wide-gamut 5e-4 — all pass |
| G4 | Resolve regression and production workflow tests pass | done for tested macOS configuration | release/checkpoints/QA7.md | Four modes passed on Apple Silicon, no cross-mode colour equivalence claim |
| G5 | Human photographic acceptance completed | owner accepted | release/checkpoints/QA7.md | Camera trials and Silver accepted. No separate colourist credential attested |
| G6 | Each advertised host integration validated in the actual host | pending | — | Premiere SDK |
| G7 | Each advertised platform verified | pending | — | hardware/SDK access |
| G8 | Performance and reliability requirements satisfied | partial | release/checkpoints/QA7.md | Standalone UHD Natural median and p95 under 33.33 ms. Maximum exceeds budget. Sustained playback unverified |
| G9 | Security and licensing requirements satisfied | native payload checked | release/checkpoints/QA7.md | Native archive includes notices and only system dependencies. Broader installer review excluded |
| G10 | Installers, packaging and signing requirements satisfied | pending | release/checkpoints/QA7.md | Ad hoc ZIP verified. Production signing and clean second-machine verification outstanding |
| G11 | Documentation and marketing claims verified | done for native ZIP | release/checkpoints/QA7.md | Scope and limitations disclosed in archive and draft |
| G12 | Owner approves the release and publication | authorised subject to gates | release/checkpoints/QA7.md | Stable promotion requested after remaining checks pass |

Rule: A failed gate remains visible. Never mark a test as passed without evidence. Never fabricate results. A host that fails its gate remains beta/experimental/unsupported. The validated Resolve release may be promoted independently of unfinished adapters, subject to owner approval.
