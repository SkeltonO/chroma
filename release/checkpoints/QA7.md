# QA7 Resolve release checkpoint · 28 December 2026

## Decision

The owner approved the camera and portrait trials including Silver and requested promotion after validation. Keep the native macOS release in draft until outstanding mandatory evidence is available. Independent stock measurements and a clean second-machine installation remain outstanding. This Mac lacks valid Developer ID signing identities. The existing ZIP uses ad hoc signing. A separate professional reviewer qualification has not been established.

## macOS candidate

- Installed OFX SHA-256 `e35098a176c2095bc3493eb96918b19223f1d068cdaf3d120014182063fc24c9`
- ZIP SHA-256 `6e8f7ed1ccde19291d90706c29060dbf86f43444770688abf544a61a6c1f3f7a`
- The extracted binary matches the installed file. Both architectures are present. The test host was Resolve 21.1.0.14 on Apple Silicon. Intel execution is unverified.
- The 61 archive entries comprise the bundle, 54 DCTL tools, three licence and notice files, and a README. All six linked libraries and frameworks are provided by macOS. No external DCTL includes, symlinks, private media, project files, or third-party effect binaries were found. The GitHub source archives reflect a separate public branch.
- Descriptor tests cover all nine effects. Light, Studio, LAB, Lens, Look Development, Negative, Print and Diffusion hide the legacy preset choice while retaining the stored indices. Negative Space has no such choice. File loading and saving remain available. Factory Look and stock menus retain their roles.
- The original Studio log reported 19 missing LAB controls. The updated code skips those reads, limits Light to its own control pages and checks split panel availability. The current Resolve log contained 0 unknown parameter handle messages after the trials.

## Host regression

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

## Recovery

Quit Resolve. Move the candidate outside the plugin scan path and restore the backed-up bundle. The local QA7 backup is under `build/qa7/release/qa7-original` and needs the bundle name `FilmLab.ofx.bundle`. The QA6 backup remains in `build/qa7/backup`. Preserve legacy DCTL paths for existing projects. Restart Resolve and run `python3 -m filmlab doctor`.
