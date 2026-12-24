# CHROMA v1.0.0

Official v1 release of the full CHROMA bundle. Formerly FilmLab; renamed to CHROMA for release.

CHROMA models negative development, print exposure, projection and texture with open math for DaVinci Resolve. This release is Resolve-exclusive.

## Contents

- **208 DCTLs**: the full stock catalogue plus 49 companion tools in three families — Essentials / Negative Space / Natural (14), Science diagnostics (12) and Precision grading tools (23).
- **9 OpenFX effects**: Light, Studio, Lab, Lens, Look Development, Negative, Print, Diffusion and the new **Negative Space** stage.
- **Natural v1**: signed camera decoding, fixed SDR highlight shoulder and chroma fit across Light, Studio, Lab, Negative and Print, plus the Natural extraction reference module.
- **Negative Space (FNWS)**: dedicated OFX effect with input/output colour-space choices, exposure and balance, contrast, odd asinh density shaping, saturation, opponent-plane hue rotation and printer lights/power; Python contract and C++ parity tests included.
- **15 personal starting looks** in `personal-looks/`, kept separate from factory presets.
- **Companion docs**: `docs/FNWS_SPECIFICATION.md`, `docs/NATURAL_EXTRACTION.md`, `docs/COMPANION_DCTLS.md`, colour science and DNS notes, and the rebuilt photographic grading guide (`FilmLab-Guide.pdf`).
- **Packaging**: macOS universal, Windows x64 and Linux x86-64 ZIPs, optional Natural extras ZIP, unsigned graphical installers for macOS (`.pkg`), Windows (`Setup.zip`) and Linux (`Setup.tar.gz`), with SHA-256 checksums for every artifact.

## Changes

- Resolve-exclusive scope: Premiere prototype material moved to `premiere-archive/` and is not built, tested or distributed.
- User-visible branding is CHROMA. Legacy technical identifiers (`FilmLab.ofx.bundle`, `com.filmlab.ofx.*` plugin IDs, `filmlab` Python package and CLI) are retained for compatibility with existing projects and presets.
- Version set to 1.0.0 across the engine, OFX bundle, installers, guide and documentation.
- Parallel test runner (`tools/run_tests.py`) covers the full test suite.

## Validation and limits

- Full Python/OFX test gate passed for the release sources.
- Companion DCTLs and FNWS math are verified by C++ shim compilation, numerical parity and unit tests.
- Live Resolve Studio validation was performed on macOS (Apple Silicon): the OFX bundle loads all nine effects and a Negative Space encode DCTL rendered in the host.
- Spatial `FL — Halation` and `FL — Edge` companion DCTLs are deliberately omitted rather than faked because standalone DCTL has no validated neighbour sampling.
- Graphical installers are unsigned. Windows and Linux installers are cross-built; native desktop/host testing of those installers remains pending.
- Resolve host playback, project reopening and all-effects live GPU behaviour are not claimed beyond the checks above. Back up your projects and presets before testing.

## Upgrading from FilmLab

Back up your existing bundle, presets and projects. Install CHROMA, restart Resolve, and refresh LUTs in Project Settings. Existing grades and native presets retain their legacy technical identifiers and load through the CHROMA nodes.
