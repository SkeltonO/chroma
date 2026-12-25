# CHROMA 1.0.0 implementation status

**Release status: CHROMA 1.0.0, official v1 release of the full bundle (24 December 2026).**

## Current release

- **Version:** engine, OFX bundle, installers and guide report `1.0.0`.
- **OFX effects:** 9 — Light, Studio, Lab, Lens, Look Development, Negative, Print, Diffusion and Negative Space (`com.filmlab.ofx.*` IDs retained for compatibility).
- **DCTLs:** 208 in `dctl/` — 3 by stage, 63 stock/look entries, 5 film looks and 49 companion tools in three families.
- **Companion docs:** [FNWS specification](FNWS_SPECIFICATION.md), [Natural extraction](NATURAL_EXTRACTION.md), [companion DCTLs](COMPANION_DCTLS.md), colour-science, DNS and validation notes, plus `docs/FilmLab-Guide.pdf`.
- **Personal looks:** 15 starting configurations in `personal-looks/`, separate from factory presets.
- **Host scope:** DaVinci Resolve only. The Premiere prototype is archived under `premiere-archive/` and is not built, tested or distributed.

## Verification

Run the complete gate with:

```sh
python3 tools/run_tests.py
```

The release candidate passed **34/34 test modules** in about 199 seconds with 8 workers. The gate covers Python engine parity, OFX C++ parity, FNWS, Natural extraction, companion DCTL arithmetic, packaging and installer behaviour. It requires Python 3 with NumPy and a C++17 compiler; Apple Metal tests require macOS.

Live macOS validation was completed on DaVinci Resolve Studio 21.1.0.14 on Apple Silicon:

- `ofx/test_load` and the Resolve log confirmed all 9 OFX plugin identifiers loaded, including `com.filmlab.ofx.negative_space`.
- `MCP/FL_Negative_Space_Encode.dctl` compiled and rendered in the host on a temporary grade version.
- `python3 -m filmlab doctor` reported engine `1.0.0`, plugin `1.0.0`, **208/208 DCTL exact matches**, 0 additional files and verdict consistent.

## Release artifacts

- 4 ZIPs: macOS universal, Windows x64, Linux x86-64 and Natural extras.
- 3 unsigned graphical installers: macOS `.pkg`, Windows `Setup.zip`, Linux `Setup.tar.gz`.
- `SHA256SUMS.txt`, `GUI-SHA256SUMS.txt`, `FilmLab-Guide.pdf`.
- All checksums are verified before publication. macOS builds are ad-hoc signed. Windows and Linux binaries are cross-compiled with Zig.

## Known limits and open gates

| Area | Current limit | Next validation or improvement |
| --- | --- | --- |
| Companion DCTLs | Arithmetic checked by C++ shim/parity; not all 208 loaded and rendered live in Resolve | Live Resolve compile/precision pass across all companion DCTL families |
| Spatial DCTLs | `FL — Halation` and `FL — Edge` omitted because standalone DCTL has no neighbour sampling | Keep spatial halation in OFX, or ship validated OFX helpers; never fake a per-pixel proxy |
| Windows/Linux hosts | Packages cross-built; native Resolve desktop/installer testing pending | Native Resolve install, load and render checks on Windows and Linux |
| macOS distribution | Ad-hoc signed, not notarized | Developer ID signing and notarization |
| Performance | M1 Pro UHD Metal median about 42.9 ms, slightly over the 24 fps budget; multi-node, cache and sustained behaviour not measured | Profile buffer transfer/dispatch, reduce allocations, test playback and thermal load |
| Visual calibration | Stock curves combine fits, family models and approximations; no blind human scoring against references | Stock-specific measured sensitivities/dyes/MTF, matched plates and blind scoring |
| Live editor | Companion preview is a still image using RGB approximations; live stock editing requires macOS local scripting | Renderer-exact preview and cross-platform live control |
| HDR and long-form checks | HDR, two-frame comparisons and full-resolution Resolve playback remain outside supported claims | Add host evidence before making these claims |
