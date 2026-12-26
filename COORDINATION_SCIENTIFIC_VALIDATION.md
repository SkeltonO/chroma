# CHROMA — Scientific Validation Coordination Record

**Role:** Nemotron — independent principal colour scientist / scientific validation agent (independent of the production engine).
**Integration authority:** GPT-6.3 Astra (T3 Code). Parallel agent: Orca (DeepSeek).
**Repository:** ~/PROJECTS/Plugins/filmlab
**Production baseline commit:** 148c3094c099e32ebb4d955da701d69889499297 (`feature/consolidation-1.0.0`, clean)
**Validation branch:** feature/nemotron-scientific-validation (isolated, created from 148c309, not pushed)
**Primary calibration environment:** DaVinci Resolve Studio on Apple Silicon (M1 Pro, 16 GB unified memory); no local CUDA.
**Reference stack:** Python 3.14, NumPy 2.5.4 (float64). SciPy / Colour Science for Python / OpenColorIO are NOT installed and will not be added without a dependency request; cross-checks against them are recorded as pending where relevant.

## Mandate (directive sections 0–30)

Establish the scientific infrastructure that lets CHROMA independently determine whether its maths, colour reproduction, photochemical approximations, perceptual rendering and optical simulations are accurate — without depending on a commercial plugin to certify its own mathematics.

Do NOT: rebuild the production engine, expand feature count, introduce another production architecture, overwrite another agent's branch, reset/rebase/force-push/merge another agent's branch, make uncontrolled production modifications, report planned work as implemented, fabricate evidence, silently modify production profiles, or claim untested capabilities as certified.

## Responsibilities registered (this agent)

| # | Responsibility | Directive section | Status |
|---|----------------|-------------------|--------|
| 1 | Synchronize with active master operation; register coordination | 1, 24 | IN PROGRESS |
| 2 | Independent mathematical reference engine (oracle), NumPy float64 | 5 | STARTED |
| 3 | Colour-domain contract registry (every production stage) | 6 | PENDING |
| 4 | Scientific evidence manifest (sources, provenance, licensing, uncertainty) | 4 | PENDING |
| 5 | Reference dataset registry (≥5,000 diagnostic samples) | 9 | PENDING |
| 6 | Spectral & sensitometric photochemical reference model | 7 | PENDING |
| 7 | ColourMatch-style transform-fitting framework | 8 | PENDING |
| 8 | Film negative validator | 14 | PENDING |
| 9 | Film print validator | 14 | PENDING |
| 10 | Natural starting-point validator | 12 | PENDING |
| 11 | Skin-tone validator | 13 | PENDING |
| 12 | Grain / MTF / halation characterization tools | 15 | PENDING |
| 13 | Parameter interaction tests | 16 | PENDING |
| 14 | PowerGrade & FNWS workflow verification | 17 | PENDING |
| 15 | CPU & GPU parity testing | 18 | PENDING |
| 16 | Cross-host validation | 18 | PENDING |
| 17 | Mutation testing (defect detection) | 5 | STARTED (with oracle) |
| 18 | Uncertainty & confidence reporting | 22 | PENDING |
| 19 | Automated visual diagnostics | 20 | PENDING |
| 20 | Bounded calibration candidate generation | 23 | PENDING |
| 21 | Cross-agent defect & evidence exchange | 24 | PENDING |
| 22 | Deterministic validation CLI (full suite + smoke + targeted) | 25 | PENDING |
| 23 | CI integration | 25 | PENDING |
| 24 | Release-readiness report | 25, 29 | PENDING |

## Evidence & confidence tiers (section 11)

Tier A — direct physical film/print measurements; Tier B — published scientific measurements; Tier C — lawfully obtained paired references; Tier D — commercial reference renders; Tier E — synthetic numerical/structural validation.

No synthetic test certifies exact physical film reproduction. No CPU test certifies unexecuted GPU/host behaviour. Unexecuted host/GPU tests are never marked passed.

## Severity classifications (section 24)

P0 — critical maths error / invalid transform / data corruption / release-blocking instability.
P1 — material colour, Natural rendering, skin-tone, film-characterization or host-parity defect.
P2 — localized calibration / workflow / perceptual deficiency.
P3 — non-critical refinement or documentation issue.

## Exchange protocol (section 24)

Every defect: unique ID, related requirement ID, production commit, affected stage, severity, reproduction command, input dataset ID, expected result, actual result, numerical residual, visual diagnostic, evidence tier, confidence, probable root cause, suggested correction, regression risks, acceptance test, owner, verification status.

Escalate unresolved scientific disagreements with reproducible evidence and stated assumptions. Do not create endless review cycles.

## Coordination rules

- The independent oracle must NOT call the production operation under validation (no circular validation).
- Shared interfaces/data schemas/published constants permitted; shared implementation code for operations under validation is NOT permitted.
- Every validation report identifies the exact production commit tested.
- Caches keyed by production commit + dataset version + config hash + reference version + environment.
- Deterministic results only.

## Open items / blockers

- SciPy, Colour Science for Python, PyOpenColorIO not installed (cross-checks pending; NumPy-only oracle proceeds).
- No local CUDA host; Metal/GPU parity only where hardware available.
- No commercial reference plugin access; FilmMatch methodology investigated from public docs only (no protected code/LUTs/datasets).
- Measured film sensitometric/dye data: modelled in production; independent fits are candidates only, not promoted (see docs/SPECTRAL_CALIBRATION_REPORT.md).

## Session log (newest first)

- 2026-12-25 — Branch feature/nemotron-scientific-validation created from 148c309; coordination record created; environment audited (NumPy only). Beginning Phase 0/1: oracle + mutation tests.

## Integration checkpoint 2026-12-26

| Owner and task | Baseline and files | Result and next dependency |
|---|---|---|
| Codex recovery | 148c309 to 7d32c79, validation/ | Original files preserved locally. Missing import removed. No claim of independent agent review |
| Codex science | validation/, tests/test_omega.py | Colour and synthetic checks passed. See research/README.md for limits |
| Codex calibration | filmlab/specdig.py, research/, reference/SOURCES.md | 165 reconciled. 31 documented P0 identities, 16 holds. Four private vector candidates await independent review and holdout strips |
| Codex integration | filmlab/spaces.py and two OFX headers | LogC3 comparison passed. 38 local modules passed. Installed Resolve binary still differs |
| External attempts | Isolated metrics and matrix tasks | Kiro quota exhausted, Cline returned no work, Claude connection refused. OpenBot local scripts unavailable. No child changes integrated |
| Release preparation | private 1d67bad and public 4b8b6d5 | Isolated 1.0.1 proposal in build/ship-omega. Product patch applies to each base. No push, tag or live install |
