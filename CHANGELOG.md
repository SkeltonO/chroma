# CHROMA releases

## 1.2.5 · 2027-01-01 — Two-Strip Technicolor Corrective

- **Fixed two-strip Technicolor dye transfer rendering defect** in v1.2.4 — restored `initialFilmParams()` OFX parameter loading (removed in v1.2.4, breaking all parameter loading)
- Fixed duplicate parameter assignments in two-strip mapping (`filmlab_core.h`)
- Added four new advanced two-strip controls in **Dye Transfer** page with identity defaults: **Dye Strength** (1.0), **Cross Bleed** (0.0), **Record Balance** (0.0), **Record Contrast BG** (1.0)
- Three-strip Process IV remains bit-identical to v1.2.4
- CPU/Metal numerical parity preserved (max Δ ≈ 2×10⁻¹⁶)
- Version corrected to 1.2.5 in Python package, OFX bundle (CFBundleShortVersionString), and kVersion
- All existing projects load automatically — no grade changes required

## 1.2.4

- Added Technicolor DRT (display rendering transform) model with two-stock and three-stock menus
- Exposed Record Trim (stops) for TwoStrip and ThreeStrip modes
- Metal dye transfer kernel added for two-strip and three-strip
- Known issue: two-strip rendering breaks when stock selected last due to missing parameter loading

## 1.2.0

- Choose Resolve, Premiere Pro or both in the macOS installer. Update and repair preserve backups of replaced files.
- Convert float BGRA footage with CHROMA CST in Premiere. Choose from 15 inputs and six output spaces. Zero amount and bypass preserve every pixel.
- Restore signed exposure conditioning, correct two-strip Metal rendering and keep split Process settings when exchanging grades.
- Expose transfer and photochemical pages in Resolve and update Premiere controls for the selected process.
- The Technicolor processes are estimates. Preview projects on a copy before migrating.

## 1.1.1

- Added Apple Silicon Premiere trials for ten native effects, including split negative and print processing.
- Added optional two-record and three-record dye models. Both use estimated coefficients.
- Shared the Metal capture pass with Studio and expanded manual Film Elements controls.
- Added SDK, catalogue, staging and camera comparison checks.

## 1.1.0 · Local release candidate · 2026-12-28

- Consolidate the QA7 selector, saved preset compatibility, Natural starting settings and Resolve placement guidance. The version bump leaves the colour engine and OFX identifiers unchanged.
- Validate the full DCTL catalogue by filename and retain the separate 54-tool macOS selection.
- Preserve the shared photography recipes and identifiers. Host RAW review remains open.

## 1.0.3 QA7 macOS Resolve candidate · 2026-12-28

- Combine creative looks, earlier workflows and personal entries in one Factory Looks & Presets section on applicable Resolve effects. Keep legacy choice indices for saved projects. Negative Space retains file presets.
- Respect stock, print, colour and texture locks when applying workflows. Derive Modified from creative values and ignore unrelated shot exposure.
- Verify shared grain presets and the nested Lightroom and Capture One archives. Add a reproducible local macOS package check.
- Light and Studio skip LAB-only parameter reads. Negative and Print refresh only their own panel controls and stock families. Existing IDs and rendering defaults are unchanged.
- Added deterministic synthetic checks across the stock registry and host checks for YRGB, managed YRGB, ACEScc and ACEScct. See [the release checkpoint](release/checkpoints/QA7.md).

## 1.0.3 private QA update · 2026-12-27

- Restored the 1.0.2 defaults for Negative and Print. Check [split migration](docs/SPLIT_CALIBRATION.md) for grades created with interim builds.
- Preserved all fourteen authored split pairs. Extended descriptor coverage to all nine OFX effects and their preset controls.
- Corrected Resolve DCTL parameter scope and labels without changing control IDs or slider values.

## [1.0.3] — Private candidate · 2026-12-26

- Added Tetra to Look Development and the standalone DCTL catalogue. Adjusted Tetra presets require the new reader. Older Look Development presets reset Tetra to identity.
- Corrected signed DCTL math and added a split calibration transfer utility.
- Added collection mappings for existing PowerGrade recipes. Native DRX files are outside this package.
- Windows and Linux builds await native validation. macOS uses ad hoc signing.

## [1.0.2] — Local candidate · 2026-12-26

- Added 16 editable Factory Looks to Studio and Lab with intensity, two application modes, stock and texture locks, reset and preset file support.
- Moved Negative Space diagnostics out of rendering. Corrected stage guidance and OFX references in the Resolve recipes.
- Preserved camera transforms, stock tables, legacy presets and effect IDs. Host import and project playback review remain open.

## [1.0.1] — Release candidate

- Aligned the LogC3 EI 800 decoder breakpoint in Python and native processing.
- Corrected split exposure labels and isolated normal-exposure curves from push and pull plots in the offline sheet reader.
- Preserved existing stock parameters, presets and effect identifiers.

## [1.0.0] — 2026-12-24

Official CHROMA v1 release of the full bundle. Formerly FilmLab; renamed to CHROMA for release.

Major Resolve-exclusive release: Negative Space, Natural extraction, companion DCTL families and personal starting configurations.

- **Negative Space OFX** (ninth effect, `com.filmlab.ofx.negative_space`): dedicated FNWS stage with input/output colour-space choices, exposure/balance, contrast, odd asinh density shaping, saturation, opponent-plane hue rotation and printer lights/power. Shared colour math unchanged for existing eight effects.
- **FNWS specification** (`docs/FNWS_SPECIFICATION.md`) and validated Python contract; C++ `filmlab_fnws.h` matches the odd, continuous density curve and round-trips.
- **Natural extraction** (`filmlab/natural.py`, `docs/NATURAL_EXTRACTION.md`): exact float64 port of the core `naturalDisplay` SDR stage with C++ parity tests.
- **49 companion DCTLs** in three families, 208 total: 14 Essentials/Negative Space/Natural (`filmlab/dctl_companions.py`), 12 Science diagnostics (`filmlab/dctl_science.py`), 23 Precision grading tools (`filmlab/dctl_precision.py`). `FL — Edge` and spatial `FL — Halation` are deliberately omitted rather than faked, because standalone DCTL has no validated neighbour sampling. See `docs/COMPANION_DCTLS.md`.
- **Personal starting configurations**: 15 editable looks in `personal-looks/`, kept separate from factory presets (Natural Editorial, Direct Flash, Flash and Ambient Balance, Concert LED Control, Low-Light Documentary, Fashion Neutral, Fashion Density, Cinematic Natural, Controlled Colour Separation, Warm Print, Cool Urban, Monochrome Silver, Monochrome Graphic, Experimental Colour, Clean Digital Master).
- **Resolve-exclusive scope**: Premiere integrations moved to `premiere-archive/`; active docs, installers, packaging and Photo Exchange are Resolve-only.
- **Engineering**: parallel test runner (`tools/run_tests.py`), `build.sh --no-tests`, 208 DCTLs generated into the catalogue, 9 OFX effects.
- **Validation limits**: companion shaders are verified by C++ shim compilation and numerical parity, not by a live Resolve GPU session. Resolve host loading, UI controls, cube export, playback/export and Windows/Linux native runtime remain unverified. HDR and two-frame comparison are explicitly outside supported claims.

## [1.3.0] — 2026-12-23

Stable release of CHROMA 1.3.0, promoting the Natural v1 highlight controls from preview.

- Natural v1 adds three display-output controls: Natural highlight compression (shoulder), Skin balance and Shadow detail. Defaults are zero, so existing grades are unchanged.
- Shoulder lowers bright tones above middle grey on display outputs without clipping; shadow detail opens dark tones below middle grey without raising black; skin balance eases pink/orange casts in warm colours while preserving luminance.
- Control enabling follows Natural and relevant output selection; Highlight Softness is disabled when Natural is active.
- Pixel tests cover luma preservation, skin chroma correction, shadow toe lift and shoulder monotonicity.
- 159 DCTLs, rebuilt guide, all six packages and checksums included. Existing stock keys and saved parameter IDs are preserved.

## [1.3.0-rc.1] — 2026-12-22

Natural v1 adds opt-in signed camera decoding and a new SDR shoulder to the five film effects. Existing grades default to Legacy. Native presets with Natural enabled require the new reader. The companion adds rendering selection and stock evidence labels. Split mask previews follow the applied grade. Python cube exports exclude spatial effects and use red-first traversal. The optional extras contain a colour-only 500T/2383 example and a DNS grading bridge.

This prerelease retains the modelled catalogue. macOS has initial user feedback. Windows and Linux are cross-built. Host playback, export, project reopening and photographic comparisons remain under evaluation. Back up your projects and presets before testing.

## [1.2.2] — 2026-12-22

CHROMA 1.2.2 expands the reference catalogue with Fuji Eterna 8563 250D, Ilford Ilfobrom Galerie FB 1K and eleven still finishes: Kodak Portra 800 Push 1 and Push 2, Kodak Verita 200D, Fujifilm C200, Fujifilm X-Tra 400, Kodak Ektachrome 100, Violet Shift, Kodak Chrome 100, Fuji Velvet 100, Fuji Chrome 100F and Eastman XX / Kodak 2302. Selectors group stocks by family with readable labels and search, and the stock editor lists every still film. The stock editor labels preview-only sessions so a disconnected editor is obvious; live stock updates require launching it from a CHROMA node on the active clip. Look Development updates the Split, Split Saturation, Density, Saturation and Hue controls. Existing 817 stock keys and saved parameter IDs are preserved.

- Updated the guide, package metadata and 159 DCTLs.

## [1.2.1] — 2026-12-22

CHROMA 1.2.1 adds live stock editing on macOS. Open Film Stock Editor from a connected CHROMA film node. Leave Live stock checked to send curves, stock choices, exposure and printer power. The local preview is independent. Windows and Linux retain Copy master curves. Look Development adds revised Curve, Split, Saturation and Hue controls. Existing stocks are grouped by family in the editor.

## [1.2.0] — 2026-12-22

CHROMA 1.2.0 adds optional 81-band Digital Negative Space, a responsive stock editor and reusable grades.

- **Look Development** adds contrast markers, Preserve Color, chroma ranges, colour strips, hue focus and mask previews. Turn off charts, curve previews and Highlight mode before rendering.
- **Stock editor** updates the local master as you drag. Choose Copy master curves and paste into Master curves on the matching node to transfer negative and print H&D, sensitivity and dye adjustments. The editor uses RGB approximations and a still image. It does not follow playback.
- **Preset files** saves and restores settings on all eight OFX effects. Choose a file name and Save preset. Load on the same effect. Keyframe tracks stay in Resolve.
- **Export 33³ LUT** saves colour from a film or Look Development node. For a portable spectral look, use a combined node. Lens, Diffusion, grain and other spatial effects require presets. The companion also offers 17³, 33³ and 65³ .cube downloads.
- **Digital Negative Space** uses 32-bit float links between Negative and Print. CPU spectral sums use double precision. Keep the two nodes adjacent with DNS enabled on both.

macOS builds are ad-hoc signed. Windows and Linux binaries are cross-compiled. Native Resolve testing of this release remains pending. Back up projects and restart Resolve after installation.

## [1.1.1] — 2026-12-21

- Choose **Negative stock** and **Print stock** independently. Negative offers negative stocks only, Print offers print stocks only, and Light, Studio and Lab offer both. Saved choices and parameter indices are preserved.
- Expanded the catalogue to 63 camera profiles, 26 prints and 63 fixed photo finishes, with independently modelled CHROMA approximations alongside the original profiles.
- Grouped Look Development into collapsible sections with Enable bypass, Reset section, signed masks, axes, split tone, split saturation and output curve display.
- Refined Lens profiles and aperture controls. Corrected Diffusion energy conservation. Retired CHROMA Glass.
- Updated the guide, package metadata and 147 DCTLs. The 1.1.1 build replaces 1.1.0.

## [1.0.8] — 2026-12-20

- Both editors open the stock selected in Resolve. Print opens on its own tab.
- Drag HD controls on two axes with a live preview and a full render on release.
- Refined archive contrast, colour separation and roll-off. Direct stock selection loads grain and halation amounts.

## [1.0.7] — 2026-12-20

- Added 38 camera negatives and 12 prints as independently tuned approximations. Earlier menu positions stay fixed.
- Added Daylight 2383, Tungsten Premier, Eterna Chrome, Night 3510, Eterna Pastel and Silver 2302.
- Open a still and drag a split across the photographic preview to compare grades.
- Dock the curve controls beside the viewer in wide windows.

## [1.0.6] — 2026-12-20

- Open the nine-page panel from five film effects, with a floating macOS window.
- Edit RGB negative and print density curves, save looks and export colour LUTs.
- Preview and save output colour spaces in look documents.

## [1.0.5] — 2026-12-19

- Grouped Camera and Film, Development, Print and Output, and texture controls.
- Disabled inactive sliders and reduced linked texture updates during drags.

## [1.0.4] — 2026-12-19

- Added internal output colour transforms to Light, Studio, Lab and Print.
- Exposed Light input colour space and preserved legacy output choices.

## [1.0.3] — 2026-12-19

- Focused the OFX sliders on everyday adjustments and refined numeric steps.
  Parameter IDs, stored values, choice positions and numeric limits stay intact.
- Renamed the look presets and nine matching DCTL files. Keep older DCTLs
  when opening projects that use their original filenames.
- Included the photographic grading guide with labelled comparisons in all installers.

## [1.0.3] — Private candidate · 2026-12-26

- Added Tetra to Look Development and the standalone DCTL catalogue. Adjusted Tetra presets require the new reader. Older Look Development presets reset Tetra to identity.
- Corrected signed DCTL math and added a split calibration transfer utility.
- Added collection mappings for existing PowerGrade recipes. Native DRX files are outside this package.
- Windows and Linux builds await native validation. macOS uses ad hoc signing.

## [1.0.2] — 2026-12-19

- Hardened Lightroom XMP import with bundled defusedxml. Presets over 4 MiB,
  document types, entity declarations and external references are rejected.
- Included the parser and its license with the companion tools on all platforms.
- Updated installation instructions and added XMP regression tests.

## [1.0.1] — 2026-12-18

- Grade with separate exposure compensation and print saturation. Primary grading controls are grouped together. Linked printer points follow any RGB slider.
- Partial look mixes stay on Metal for compatible combined looks. Spatial print effects can still require the CPU.
- Fixed animated parameter sampling, combined-effect transparency and image cleanup on errors. Added bounds checks for gauge selections.
- Grain size now changes the texture on both stages. Check older grades with sizes other than 0.8 before delivery.
- macOS universal, Windows x64 and Linux x86-64 builds. Windows and Linux were cross-compiled and checked for OFX exports. Native host tests there and full-resolution playback in Resolve remain unverified.

## [1.0.0] — 2026-12-18

First stable release. Earlier releases, including those numbered 3.x, were betas.

**Upgrading from a beta** — Back up your projects and existing bundle before replacing it. The OFX major version resets to 1. Resolve may require you to recreate beta nodes. Keep only one CHROMA bundle in the plugin search path.

### Added

- Seven OpenFX effects including Lens, Look Development, Negative and Print. Use the split stages with a floating-point link.
- Metal processing on Apple Silicon for eligible film color, grain, projection, output encoding and blur passes. Intel Macs, Windows and Linux use CPU processing.
- 29 DCTL files, nine reference looks and a PDF guide.

### Changed

- Reduced CPU blur work and limited parallel render workers on macOS.
- Split effects skip lookups for controls belonging to the other stage.

### Verification and limitations

The macOS build passed the native loader and CPU and Metal tests on Apple Silicon. Windows and Linux x86-64 builds were cross-compiled and checked for OFX exports. Native host playback on those systems remains unverified. The packages are not notarized. Full-resolution real-time playback depends on media, effects and hardware.
