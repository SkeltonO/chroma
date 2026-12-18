# FilmLab releases

## [1.0.0] — 2026-12-18

First stable release. Earlier releases, including those numbered 3.x, were betas.

**Upgrading from a beta** — Back up your projects and existing bundle before replacing it. The OFX major version resets to 1. Resolve may require you to recreate beta nodes. Keep only one FilmLab bundle in the plugin search path.

### Added

- Seven OpenFX effects including Lens, Look Development, Negative and Print. Use the split stages with a floating-point link.
- Metal processing on Apple Silicon for eligible film color, grain, projection, output encoding and blur passes. Intel Macs, Windows and Linux use CPU processing.
- 29 DCTL files, nine reference looks and a PDF guide.

### Changed

- Reduced CPU blur work and limited parallel render workers on macOS.
- Split effects skip lookups for controls belonging to the other stage.

### Verification and limitations

The macOS build passed the native loader and CPU and Metal tests on Apple Silicon. Windows and Linux x86-64 builds were cross-compiled and checked for OFX exports. Native host playback on those systems remains unverified. The packages are not notarized. Full-resolution real-time playback depends on media, effects and hardware.
