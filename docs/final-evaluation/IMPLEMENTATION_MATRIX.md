# Unified master and subsequent acceptance gates

| Requirement | Implementation and evidence | Status |
|---|---|---|
| §1 Baseline and inventory | [Repository reconciliation](REPOSITORY_SYNC.md), [artifact hashes](DELIVERABLE_MANIFEST.json), [QA7](../../release/checkpoints/QA7.md) | Verified source and installation. Different inventory scopes are listed separately. |
| §2 Frame invariants, transforms, inactive paths | ofx/src/filmlab_ofx.cpp calibrates before pixel dispatch. CPU uses filmlab_rows.h. Existing colour stages retained. | Reference matched. No exhaustive inactive-stage cost attribution. |
| §2 GPU reuse, grain, halation, precision | ofx/src/metal_pixel.mm, filmlab_metal.mm and test_pixel.mm. One idle buffer per pipeline up to UHD. | Measured Natural colour stage. Full texture stack, tiles and HDR edge timing open. |
| §3 UI, stock discovery, locking, project migration | ofx/src/factory.h, stock_search.h, filmlab_personal.h and test_presets.h | [Catalogue](PRESET_CATALOGUE.md). UI latency, cancellation and concurrent teardown not fully exercised. |
| §3 RAW workflows and adapters | tools/photo_private.py and tools/qa7_photo_verify.py | Offline integrity only. Other editors unchanged. |
| §4 Generators, packaging, install, rollback | build.sh, tools/package_qa7.py, tools/package_release.py, [isolated evidence](isolated-recheck.json) | Build and isolated bundle replacement passed. Full installer interruption and clean hardware open. |
| §5 Fidelity, regressions and endurance | [Integrity](COLOR_INTEGRITY_REPORT.md), [timings](PERFORMANCE_REPORT.md) | Matched chart and portraits. Sustained native path distinct from host playback. |
| §6 Ownership, recovery and coordination | Separate repository histories and private recovery manifest. No changes to identity assets. | Checkpointed |
| §7 Package, user documentation and evidence | [Guide](../FilmLab-Guide.pdf), manifest, evaluation index, candidate checksums | Local ad hoc candidate only |
| §8 HD through 12K, HFR and memory | [Measured matrix](benchmarks.json), [benchmark source](bench.cpp) | Up to 8192×4320. No 12K or high-frame-rate host certification. |
| §9 Roofline, transfer, cache, pass and cost analysis | [Performance report](PERFORMANCE_REPORT.md) | Partial. No hardware counters, per-stage stack profile or controlled host-only decode comparison. |
| §10 Integration, DCTL, power grades and compatibility | [Host validation](HOST_VALIDATION.md), [placement results](placement-evidence.json) | Previous 36 placements retained. Per-tool compilation and native host grid incomplete. |
| Addenda, release and cleanup | [Repository sync](REPOSITORY_SYNC.md), [catalogue](PRESET_CATALOGUE.md) | Source checkpoint. Outstanding distribution gates documented. |
