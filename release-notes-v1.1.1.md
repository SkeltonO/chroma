# CHROMA v1.1.1

## Stabilization Release

This release prioritizes stability, cross-host compatibility, and verified numerical correctness over new adaptive UI features.

### Core Rendering (Verified)
- **Metal GPU Parity**: 33/33 configurations pass, maximum error ~3.3e-6
- **Metal Transfer Reference**: 12/12 configurations pass, maximum error ~2.3e-12
- **OFX Bundle**: 9 plugins load correctly; all 6 test suites pass (test_load, test_depth, test_controls, test_fnws, test_lens, test_diffusion)
- **Record Exposure**: TwoStrip/ThreeStrip recordTrim wired to dye-transfer exposure fields; CPU sensitivity verified

### Premiere Pro (Stabilized)
- **Adaptive UI removed**: Dynamic parameter hiding/greying replaced with static registration for host compatibility
- **LookAmount**: Exact-zero bypass via host buffer; partial/full blend in scene-linear domain
- **Process Modes**: All 5 modes (Stock, TwoStrip, ThreeStrip, Process III, Process IV) render correctly
- **Transfer Controls**: Record1/2/3, TransferDensity, TransferChroma functional where applicable

### Preserved Functionality
- All established colour science, film emulation, and photographic response
- Technicolor TwoStrip/ThreeStrip and dye-transfer Process III/IV
- Factory Looks, DCTLs (260+), PowerGrades (12), presets (30+)
- Temporal grain, Freeze Grain, optical effects
- Negative/Print split workflows, Negative Working Space
- Negative/Print stock tables, printer points, developer controls

### Platform Support
- macOS: Universal .pkg installer, .zip archive
- Windows: x64 Setup.zip and portable .zip
- Linux: x86_64 Setup.tar.gz and portable .zip
- DaVinci Resolve (OFX): FilmLab.ofx.bundle with 9 effect plugins
- Premiere Pro: CHROMAGrain.plugin, CHROMAStudio.plugin

### Checksums
See SHA256SUMS.txt for all asset verification.