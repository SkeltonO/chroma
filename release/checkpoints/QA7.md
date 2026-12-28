# QA7 Resolve release checkpoint · 28 December 2026

## Decision

The owner approved the camera and portrait trials including Silver and requested promotion after validation. Keep the native macOS release in draft until outstanding mandatory evidence is available. Independent stock measurements and a clean second-machine installation remain outstanding. This Mac lacks valid Developer ID signing identities. The existing ZIP uses ad hoc signing. A separate professional reviewer qualification has not been established.

## Local flagship build · 28 December 2026

This build supersedes the earlier candidate on the QA Mac only. No public release, site update, repository visibility change or draft replacement was made. The public checkout remains at `e1d9971`. Keep the prior release evidence below separate.

| Item | Evidence |
| --- | --- |
| Resolve Studio | 21.1.0.14 on Apple M1 Pro, 16 GB |
| Source | OFX `40148eb`, photography checks `9287888`, guide `1d826e5`, packaging `5282026` |
| Installed universal OFX SHA-256 | `c0e03a5d1ad76f8b301c927e424cf57e405d8a69996ba54334926c931b2b1f74` |
| Local ZIP SHA-256 | `4506f1397e96bbc960c0e4d17c7b9b76a94cd9eb2dcb22587c544098ed5abb36` |
| Protected inventory | 2,747 paths including 1,146 DRX paths with copies. Before and after manifest SHA-256 `33c365a4c415fcbd2e56beb74f9d1ab184c0a54c538bf36958d0342cf3e1b7b2` |

### Reproduce and recover

From the private checkout, use `python3 tools/run_tests.py`, `python3 -m filmlab doctor`, `python3 tools/audit_qa7.py build/qa7/stage` and `python3 tools/qa7_photo_verify.py build/qa7/stage/Photography/CHROMA-Private-Photography.zip`. With the existing private staging inventory and matching installed bundle, run `python3 tools/package_qa7.py`. This writes or verifies the 61-entry local archive under `build/qa7/flagship/local`. Clean extraction passed strict signature checks and matched the installed binary. Rebuilding reproduced the ZIP checksum. The packager rejected a damaged DCTL fixture.

[Installation and recovery](../../packaging/QA7.md) apply to the local build. For this Mac, quit Resolve and move the installed bundle outside the OFX scan paths. Copy `build/qa7/flagship/previous.bundle` back as `/Library/OFX/Plugins/FilmLab.ofx.bundle`. Check the binary SHA-256 starts with `eab4b59da636c2ec`, restart and run the doctor. The original worktree changes are preserved in `initial.patch` and `initial.tgz` under the same evidence folder. Do not apply them over newer user edits.

### Controls and colour

Eight effect descriptors expose a single Factory Looks & Presets section. Negative Space retains file presets only. All nine retain file save and load. The callback harness matched 256 routes to earlier values across effects, including 145 workflow routes, 86 effect routes and 25 personal routes. These counts include repeated choices across products. Studio and Lab retain all 32 creative recipes. The private crosswalk contains local titles and stays out of the archive.

Resolve showed a descriptor issue in the initial fix. Locks remained visible when the section was closed. Corrected parent assignment at definition time. Studio screenshots in `build/qa7/flagship` show the original duplicate, collapsed and expanded sections, Fixed and Creative Only. See [preset behaviour](../../docs/Factory-Looks.md) and [placement](../../docs/Resolve-Stage-Setup.md). The engine, colour tables, approved starting trims and rendering kernels were left unchanged. No new neutralisation operation was introduced.

All 53 test modules passed in 205.2 seconds. The QA6 chart PNG and 13 portrait PNGs including Silver matched. YRGB, managed YRGB, ACEScc and ACEScct each matched the reference with processing active, changed on bypass and returned to the original result after re-enabling and reopening. The earlier CPU/Metal grid measured maximum absolute error 0.000004624 or less. The earlier stock screen covered 1,857 reachable indices and 22,284 deterministic finite probes. Neither test establishes measured film equivalence.

### Resolve export measurements

The 48-frame, 24 fps synthetic source was HD. The UHD timeline used the same source. ProRes 422 decoded frame streams matched by SHA-256 at both sizes. Earlier idle baseline and candidate wall times in seconds were 6.314 and 6.683 at HD, 22.171 and 22.700 at UHD. Concurrent work limits timing comparisons. No playback or speedup claim is supported. See `bench.log`, `hashes.txt`, `modes.log` and `host.log` in the private evidence folder.

### Private assets and remaining checks

- 82 staged DRX/DPX pairs passed the dependency scan, comprising 15 foundations, 45 stocks and nine utilities plus 13 local variants. Prior single-layer replay covered 67 grades without LUTs. All 46 available references matched. The other 21 had no reference.
- The 12 original four-layer masters and the six-layer project variants remain separate. Architecture JSON describes construction. It is not a native grade. All 36 placements matched their reference graph and survived save and reopen. Each of the 12 looks produced the same chart PNG across all three placements. The 12 resulting hashes were distinct. See `build/qa7/flagship/placement-evidence.json`. Clip and group evidence uses the preceding build. Timeline evidence uses this build with individual serial nodes copied and the source disabled. Direct Apply Active Layer from a clip still can clear the timeline. Never use that route on a working grade.
- 32 Lightroom presets, 32 creative profiles, 32 Capture One styles and 22 grain presets passed the shared catalogue, XML and hash checks. Repeated grain references share the same file. Earlier installation checks matched 55 additions. No new camera ICC or DCP was inferred. Host discovery and representative RAW rendering remain open.
- Complete the interactive test matrix for all effects, including undo/redo, editor sync, personal preset operations, concurrent instances and older saved projects. Studio inspection and callback coverage do not establish all host behaviours. Verify local third-party grades in their full stacks. Keep legacy DCTL paths for previously saved grades until dependency migration is proven.
- Pending release checks include sustained playback, independent stock evidence, licensing, production signing, notarisation, Intel execution and clean-machine install/rollback. Premiere and Final Cut were unchanged. No public site source was present in this checkout.

## Earlier draft evidence

### Earlier macOS candidate

- Installed OFX SHA-256 `e35098a176c2095bc3493eb96918b19223f1d068cdaf3d120014182063fc24c9`
- ZIP SHA-256 `6e8f7ed1ccde19291d90706c29060dbf86f43444770688abf544a61a6c1f3f7a`
- The extracted binary matches the installed file. Both architectures are present. The test host was Resolve 21.1.0.14 on Apple Silicon. Intel execution is unverified.
- The 61 archive entries comprise the bundle, 54 DCTL tools, three licence and notice files, and a README. All six linked libraries and frameworks are provided by macOS. No external DCTL includes, symlinks, private media, project files, or third-party effect binaries were found. The GitHub source archives reflect a separate public branch.
- Descriptor tests cover all nine effects. Light, Studio, LAB, Lens, Look Development, Negative, Print and Diffusion hide the legacy preset choice while retaining the stored indices. Negative Space has no such choice. File loading and saving remain available. Factory Look and stock menus retain their roles.
- The original Studio log reported 19 missing LAB controls. The updated code skips those reads, limits Light to its own control pages and checks split panel availability. The current Resolve log contained 0 unknown parameter handle messages after the trials.

### Earlier host regression

On an isolated copy of the six-layer starter, select frame 12, export with Studio Natural enabled, bypass the Studio node, enable it again, save and reopen. Compare decoded RGB24 SHA-256 values. Bypass changed every result. Restoring and reopening matched the original within each mode and the preceding build. No cross-mode equivalence is expected.

| Mode | Enabled, restored and reopened | Bypassed |
| --- | --- | --- |
| davinciYRGBColorManaged | `364bc8cf6a33be8e389712001e34e51cdfe8ecbd7374a84b50a181c9c585a224` | `f7b90164a97db0b3e619bcd1b4336e9ca4d74470aa178d9405e439ef1db4965e` |
| acescct | `6e7873dac935299f5a9e4d0692f691e413fa9b63a783a3ead509578777eb5e55` | `56dbe8de7e2c08f9a6332283a31222fa201909449782cc329897e6bf380ee4fb` |
| acescc | `d3e17ee0da2d6db81beea62cec4eb08669ff37d90e231164e018ea1d6bfa6bd6` | `56dbe8de7e2c08f9a6332283a31222fa201909449782cc329897e6bf380ee4fb` |
| davinciYRGB | `4fa9477e405d880d91bc0e1292539104c8d8c46adfeccae1aa2bf15a72d96b0a` | `d48a5b4af05c0aa93fdc7ad92c91022aef18a6be003b6f26e126e758b7452c19` |

The starter retained 12 foundations, 45 film stocks and 10 utilities. All 13 portrait comparisons including the neutral Silver alternative matched the reference. The 48-frame ProRes 422 verification exports matched the decoded QA6 reference hashes.

| Export | Elapsed seconds | Decoded SHA-256 |
| --- | ---: | --- |
| 1920 × 1080 | 7.03 | `7e9e1fa8884239a32be42aff63289e2e992149e24f4079ffcf57d7bfd537dc22` |
| 3840 × 2160 | 23.65 | `18ba38263d933a87248145cca6e8522e246255246759761f0b5718e510f2a6b8` |

The export source is a 1080p synthetic clip at 24 fps. Other tests ran concurrently. These timings establish neither playback performance nor a speedup. The earlier standalone Natural Metal measurement was 26.262 ms median, 29.925 ms p95 and 37.270 ms maximum at UHD. It excludes host transfers, spatial effects and decoding. Sustained real-time playback remains unverified.

The fixed-seed screen checks 167 stock definitions for repeatability, finite values and non-flat neutral response with a ramp, six synthetic warm swatches and primary and secondary colours. It cannot validate real film response. Keep the modelled classifications and the independent evidence gate open.

### Earlier recovery

Quit Resolve. Move the candidate outside the plugin scan path and restore the backed-up bundle. The local QA7 backup is under `build/qa7/release/qa7-original` and needs the bundle name `FilmLab.ofx.bundle`. The QA6 backup remains in `build/qa7/backup`. Preserve legacy DCTL paths for existing projects. Restart Resolve and run `python3 -m filmlab doctor`.
