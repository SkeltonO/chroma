# FilmLab Release Task Register

Format: `T-### | title | priority | owner | deps | status | evidence | blockers`
Status values: open, in-progress, blocked, done, verified
Owner: A=colour-science, B=spectral, C=engine, D=resolve, E=cross-host, F=qa-perf, G=security-build, H=docs-launch

## Phase 0 — Baseline and protection

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-001 | Capture repository baseline (commit, architecture, features, hosts, regressions, performance, quality, blockers, deps/licences) | Critical | C | — | done | release/BASELINE.md | none |
| T-002 | Create recoverable checkpoint (branch, tag, backup) | Critical | C | T-001 | done | branch release/v1.3.0 | none |
| T-003 | Establish regression fixtures (identity transforms, ramps, sweeps, edge cases) | Critical | F | T-001 | done | tests/test_ofx_parity.py, tests/test_dctl_agreement.py | Parity harness already established |
| T-004 | Verify existing functionality (build.sh gate, 219 tests) | Critical | F | T-001 | done | release/evidence/BUILD_GATE.log | Full suite passes post-change |

## Phase 1 — Scientific correctness

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-101 | Audit input transfer-function decoding (Rec.709 clamp of negative wide-gamut RGB) | Critical | A | T-001 | done | release/evidence/PHASE1_FINDINGS.md | All tests pass (Python + C++ OFX) |
| T-102 | Audit input gamut conversion and scene-linear processing | Critical | A | T-101 | done | release/evidence/PHASE1_T102_GAMUT.md | none |
| T-103 | Define scene-referred / density-referred / print-referred / display-referred stage contracts | Critical | A | T-102 | done | release/evidence/STAGE_CONTRACTS.md | none |
| T-104 | Audit chromatic adaptation, exposure placement, middle-grey handling | High | A | T-103 | done | release/evidence/T104_T110_AUDITS.md | none |
| T-105 | Audit negative RGB values, wide-gamut excursions, highlight reconstruction | High | A | T-104 | done | release/evidence/T104_T110_AUDITS.md | none |
| T-106 | Audit tonal scale formation, shadow/highlight colour stability | High | A | T-105 | done | release/evidence/T104_T110_AUDITS.md | none |
| T-107 | Audit hue-dependent and luminance-dependent saturation | High | A | T-106 | done | release/evidence/T104_T110_AUDITS.md | none |
| T-108 | Audit colour-volume compression, perceptual gamut mapping | High | A | T-107 | done | release/evidence/T104_T110_AUDITS.md | Gap identified: Legacy has no perceptual gamut mapping |
| T-109 | Audit negative-domain and print-domain processing | High | A | T-108 | done | release/evidence/T104_T110_AUDITS.md | none |
| T-110 | Audit viewing-transform behaviour and output transfer functions | High | A | T-109 | done | release/evidence/T104_T110_AUDITS.md | none |
| T-111 | Document all units, assumptions, reference white points, encoding domains, valid ranges | High | H | T-110 | done | docs/COLOUR_MANAGEMENT_CONTRACT.md | none |
| T-112 | Evaluate density/negative-space integration into rendering modes vs optional effect | Medium | A | T-110 | done | release/evidence/T112_DNS_INTEGRATION.md | Keep DNS optional, no code change |
| T-113 | Record evidence and residuals for every analytic model and independently validate flagship stocks | Critical | B | T-102 | blocked | release/evidence/catalogue.json, release/evidence/curve-screen.json | Independent measurements and review required |

## Phase 2 — Engine consolidation

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-201 | Establish shared rendering contracts between Python and C++ core | Critical | C | T-111 | done | docs/RENDERING_CONTRACT.md | Complete parameter mapping documented |
| T-202 | Backend parity: CPU vs Metal vs DCTL comparisons | Critical | C | T-201 | done | release/evidence/PHASE2_PLAN.md, tests/test_extended_parity.py, docs/NUMERICAL_TOLERANCES.md | Metal blur 2e-5, DCTL 2e-5, C++ vs Python 5e-4, extended HDR/negative/wide-gamut covered |
| T-203 | Establish justified numerical tolerances per operation | High | F | T-202 | done | docs/NUMERICAL_TOLERANCES.md | Per-operation tolerances documented with justification |
| T-204 | Avoid manually duplicated colour science logic | High | C | T-201 | done | docs/RENDERING_CONTRACT.md, docs/NUMERICAL_TOLERANCES.md | H&D curve, softmin/softmax, grain, soft_highlight identical across Python/C++/DCTL; parity tests catch drift |
| T-205 | Determinism validation | High | F | T-202 | done | tests/test_dctl_agreement.py, tests/test_ofx_parity.py | Seeded grain RNG, deterministic probes, Metal blur deterministic |
| T-206 | Document unsupported / reduced-functionality backends | Medium | C | T-202 | done | docs/RENDERING_CONTRACT.md | CUDA/OpenCL unsupported; DCTL has no spatial effects |

## Phase 3 — Resolve production validation

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-301 | Validate OFX against supported Resolve versions (colour-managed, non-CM, ACES) | Critical | D | T-202 | in-progress | release/evidence/RC2-host.md | Resolve restarted and binary mapped. Managed, ACES and node render tests pending in an isolated project |
| T-302 | Test serial/parallel nodes, group/timeline nodes, multiple instances, duplication, copy/paste | High | D | T-301 | open | — | none |
| T-303 | Test stills, PowerGrade, preset loading, parameter animation, save/reopen, migration, undo/redo | High | D | T-301 | open | — | none |
| T-304 | Test playback, scrubbing, render cache, proxy, offline/final export, resolutions, frame rates, alpha | High | D | T-301 | open | — | none |
| T-305 | Test GPU resource management, multi-GPU | Medium | D | T-301 | open | — | multi-GPU hardware |
| T-306 | Human photographic acceptance test package | Critical | H | T-301..T-305 | in-progress | release/evidence/RC2-host.md | Local blind packet prepared. Independent review and broader coverage pending |

## Phase 4 — Cross-host integration

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-401 | Premiere Pro: obtain Adobe SDK, compile, install, exercise inside Premiere | Critical | E | T-202 | blocked | — | Adobe SDK not available; Xcode full install needed |
| T-402 | Premiere: colour management, sequence working spaces, log footage, HDR/SDR, Lumetri, keyframes, playback, AME export | High | E | T-401 | blocked | — | T-401 |
| T-403 | Final Cut Pro: FxPlug SDK, Metal, Motion template integration | High | E | T-202 | blocked | release/evidence/RC2-host.md | Final Cut and FxPlug development environment unavailable |
| T-404 | Lightroom Classic: plugin architecture, external editor round-trip, TIFF exchange | Medium | E | T-202 | in-progress | release/evidence/RC2-host.md | TIFF exchange tested standalone. Lightroom Classic round trip pending |
| T-405 | Capture One: plugin API, external editor, ICC characterisation, styles | Medium | E | T-202 | in-progress | release/evidence/RC2-host.md | TIFF exchange tested standalone. Capture One round trip pending |

## Phase 5 — Cross-platform hardening

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-501 | macOS Apple Silicon build verified | High | G | T-202 | verified | release/evidence/RC2-host.md | Apple Silicon build and load only |
| T-502 | macOS Intel build verified | High | G | T-202 | in-progress | release/evidence/RC2-host.md | Universal binary checked. Intel hardware required |
| T-503 | Windows x64 build verified | High | G | T-202 | in-progress | release/evidence/RC2-audit.json | Windows x64 cross-built. Native run pending |
| T-504 | Windows ARM build (if justified) | Medium | G | T-503 | open | — | ARM hardware |
| T-505 | Linux x86-64 build verified | High | G | T-202 | in-progress | release/evidence/RC2-audit.json | Linux x86-64 cross-built. Native run pending |
| T-506 | Generic OFX host evaluation (Nuke, Fusion, Baselight, VEGAS) | Medium | E | T-501 | open | — | host licences |
| T-507 | Performance benchmarking (1080p/4K/6K/8K, CPU/GPU, memory, latency, startup) | High | F | T-501 | in-progress | release/evidence/RC2-benchmark.txt | Standalone 1080p through 8K measured. In-host throughput open |
| T-508 | Security audit (dependency scanning, licence compatibility, SBOM, secrets) | Critical | G | T-501 | in-progress | release/evidence/RC2-audit.json | Payload checks only. Full dependency review open |
| T-509 | Reliability engineering (NaN/inf, div by zero, buffer bounds, alpha, threads, GPU loss, cancellation) | High | F | T-501 | in-progress | release/evidence/RC2-host.md | Four sanitizer programs passed. Cancellation and GPU loss open |

## Phase 6 — Documentation and release candidate

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-601 | Consolidate documentation (README, quick-start, install, host matrix, CM guide, user manual, tech arch, math spec, calibration, provenance, preset spec, dev guide, build, testing, benchmarks, troubleshooting, limitations, security, contributing, changelog, release notes, migration) | Critical | H | T-111 | open | — | none |
| T-602 | Prepare installation packages for each platform/host | High | G | T-501..T-505 | in-progress | release/evidence/RC2-audit.json | Resolve RC 3 packages verified. Signing and native testing open |
| T-603 | Generate checksums and release manifests | High | G | T-602 | in-progress | release/evidence/RC3-manifest.json | RC 3 package digests verified. Regenerate for stable |
| T-604 | Produce release candidate | High | C | T-601..T-603 | in-progress | release/evidence/RC2.md | RC 3 prepared for testing. Production gates open |

## Phase 7 — Independent and human acceptance

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-701 | Prepare independent reviewer package (installers, reference images, workflows, methodology, limitations, feedback forms, benchmark instructions) | High | H | T-604 | in-progress | release/evidence/RC2-host.md | Local packet only. Approval required before distribution |
| T-702 | Human photographic acceptance completed (qualified colourist) | Critical | H | T-306, T-701 | open | — | owner approval to engage colourist |
| T-703 | Independent assessment outreach (owner approval required before contact) | Medium | H | T-701 | open | — | owner approval |

## Phase 8 — Stable release promotion

| ID | Title | Priority | Owner | Deps | Status | Evidence | Blockers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T-801 | Owner approves release and publication | Critical | — | T-702 | open | — | owner decision |
| T-802 | Publish release artifacts, sign, notarize where available | Critical | G | T-801 | open | — | signing credentials |
| T-803 | Publish launch materials, website, announcements | Medium | H | T-802 | open | — | owner approval |
