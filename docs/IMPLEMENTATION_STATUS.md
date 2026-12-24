# Natural v1 development checkpoint · 22 December 2026

**Local development candidate. Production approval remains open.** Base d7c8e2e on filmlab-dev. Branch feature/image-formation-natural-v1. The production binary was checked before and after. No deployment, publication, merge or push.

## Evidence

All local artifacts are under build/natural, excluded from Git. The universal macOS ad-hoc signed candidate is CHROMA-Natural-v1-Dev.zip. It retains the original OFX IDs and version. Never install beside the production copy. The ZIP passed unzip integrity checks and its manifest verified.

- ZIP SHA-256 `46342f7eb7bf9164409c30077b04b01fe380bd03e76b8e144dc8251022628a1e`
- Development binary `8749eb2792e95828444bfa47303726ef2bbfb291cc32c1caf40f4fc2d72cc7e3`
- Installed 1.2.2 `cc76d6dd588db8706d1956ae83cdfdd849971289ca665ce6231efb396f7be084`

The original archive ran 208 tests with one failure because it lacked the ignored Portra 400 CSV. After restoring the correct curves directory that test passed separately. See baseline.log and baseline_retest.log. Candidate build.sh passed 214 tests, then a fresh source snapshot with five additional tests passed **219 tests** in 222.743 seconds (final_gate.log). Resource warnings and a Metal API deprecation remain. The checks do not require changing Resolve.

[Descriptor capture](../tools/ofx_defaults.cpp) compared all eight OFX effects. All 755 existing descriptor rows were preserved. Only five off-by-default naturalV1 rows were added. Compile against each snapshot with `clang++ -std=c++17 -O1 -Iofx/include -Iofx/src tools/ofx_defaults.cpp -o build/natural/defaults` and capture stdout as TSV. Empty defaults mean no explicit value was recorded.

## Scope and open gates

| Phase | Implemented and checked | Remaining |
| --- | --- | --- |
| 0 | [Audit](FILMLAB_FULL_AUDIT.md), [matrix](REFERENCE_PRODUCT_MATRIX.md), [architecture](IMAGE_FORMATION_ARCHITECTURE.md) | Complete external data rights review before reusing additional data |
| 1 | [Signed transport and display contracts](COLOUR_MANAGEMENT_CONTRACT.md), cube traversal and spatial isolation | Manufacturer vectors for every camera, extended colour boundaries and shapers |
| 2 | [Natural response, local plates and blind sheet](IMAGE_QUALITY_BENCHMARK.md), [provenance](STOCK_PROVENANCE_REPORT.md) | Human scoring and authorised competitor comparisons. Hold experimental 5219/2383 fits due to neutral drift |
| 3 | [Spectral table identities and offline fits](SPECTRAL_CALIBRATION_REPORT.md), editor provenance | Stock-specific sensitivities, dyes, viewing conditions, fully calibrated editor and live preview parity |
| 4 | [Look mask correction](LOOK_DEVELOPMENT_VALIDATION.md), [optional density bridge](DNS_GRADING_BRIDGE.md) | Resolve DCTL compilation, real grades and broader control isolation |
| 5 | [CPU optics tests](OPTICS_AND_TEXTURE_VALIDATION.md) | Measured profiles, motion sequences and further optical tuning after colour approval |
| 6 | [Performance](PERFORMANCE_REPORT.md), CPU/Metal parity, native preset versioning, Premiere source correction (archived, unsupported) | UHD speed, sustained load, [Resolve checks](RESOLVE_VALIDATION_GUIDE.md); non-Resolve hosts discontinued |
| 7 | Local development archive, [migration notes](MIGRATION_GUIDE.md) | Production corrections depend on photographic approval and host evidence |

The targeted resolution harness passed selected thin frames up to 16,384 and Lens / Metal checks from 1×1 to 4096×2304 (subset.log). The resolution suite passed in two runs. The first completed 32,640 thin and 4,096 small frames and reached 4320×7680 before interruption. The same harness resumed at 8192×4320 with completed loops skipped. The combined logs cover all 60 listed dimensions through 12288×6480 (resolutions.log and resume.log). The separate Metal tests passed (metal.log). Doctor reports 159 of 169 DCTLs current and no CHROMA load in the current Resolve log. Existing installed files were left untouched.

## 1.3.0 RC 1 preparation

The user installed and positively reviewed the earlier macOS development build. Resolve logged its load on 22 December 2026 at 16:05:23. This is initial user feedback, separate from the blind comparison and the repeatable validation of caching, reopening and delivery. The hashes above identify the earlier development snapshot only. RC 1 has a new version label, refreshed guide and separate extras. Use its release checksums.

The full stock sequence of 1,866 keys matches the 1.2.2 snapshot. The isolated macOS installer check loaded all eight effects and 159 DCTL files matched the package. The updated companion rendered the included JSON example. The source archive excludes local manufacturer curve files required by the datasheet integration test. Windows and Linux Resolve installations remain unverified.
