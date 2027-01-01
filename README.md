# CHROMA

**CHROMA 1.2.5** brings Resolve and Premiere Pro into a single macOS installer. Choose either host or both.

CHROMA models negative development, print exposure, projection and texture.
The stock curves combine published fits, family models and creative variants.
The optional spectral path uses shared response models.

**CHROMA v1.2.5** includes Metal acceleration on Apple Silicon for film color,
grain and larger spatial blurs. The plugin falls back to CPU processing when
Metal is unavailable. Run `./ofx/test_metal.sh` to check GPU output against the CPU.
See the [colour science notes](docs/colour-science.md) for the reference
workflows and [Digital Negative Space](docs/digital-negative-space.md) for setup.

**Metal GPU Parity**: 33/33 configurations pass, maximum error ~3.3×10⁻⁶.
**Metal Transfer Reference**: 12/12 configurations pass, maximum error ~2.3×10⁻¹².

## v1.2.5 Corrective Release — Two-Strip Technicolor Fix

**v1.2.5** corrects the Technicolor two-strip dye transfer rendering defect reported in v1.2.4.

- Restored OFX parameter loading (`initialFilmParams`) — the root cause of the two-strip image break
- Fixed duplicate parameter assignments in two-strip mapping
- Added four new advanced two-strip controls with identity defaults: **Dye Strength**, **Cross Bleed**, **Record Balance**, **Record Contrast BG**
- Three-strip Process IV remains bit-identical to v1.2.4
- All CPU/Metal numerical parity preserved (max Δ ≈ 2×10⁻¹⁶)

If you encountered broken two-strip rendering in v1.2.4, update to v1.2.5. No project changes required — the correction is automatic.

## Natural v1

This release adds **Natural v1** to Light, Studio, Lab, Negative and Print.
It starts off. Enable it on both nodes of a split pair. DNS remains a separate choice.
For a direct SDR comparison use the same input, stock, exposure and texture settings
and select Rec.709 Gamma 2.4 without a second display transform.
Natural preserves signed camera coordinates through decoding and replaces bounded
highlight softness with a fixed shoulder and chroma fit. Explicit linear, AP1, DWG
and AP0 outputs bypass this shoulder. The film curves remain active in film modes.

The Python panel exposes **Rendering**. Portable looks use `"rendering": "natural-v1"`.
Native preset files saved with Natural enabled load in this release.
Loading an earlier native preset selects legacy rendering. Keep an original copy of
your grade. Verified in Resolve on macOS.
See the [signal contract](docs/COLOUR_MANAGEMENT_CONTRACT.md) and
[processing order](docs/IMAGE_FORMATION_ARCHITECTURE.md) before comparing images.

[Signal and installation notes](docs/NATURAL_EXTRAS.md)

## Record Exposure Controls

TwoStrip and ThreeStrip expose **Record 1**, **Record 2**, and **Record 3** trim controls
in stops. These adjust the captured separation exposures before development.
- **TwoStrip** (Process II): Record 1 and Record 2 active
- **ThreeStrip** (Process III): Record 1, Record 2, and Record 3 active
- **Process III/IV** (dye-transfer): All three record trims active where applicable

## Two-Strip Advanced Controls (New in v1.2.5)

Technicolor two-strip mode (Process II) now exposes four additional creative controls in the **Dye Transfer** page:

| Control | Range | Default | Effect |
|---------|-------|---------|--------|
| **Dye Strength** | 0–2 | 1.0 | Overall dye separation strength |
| **Cross Bleed** | 0–1 | 0.0 | Inter-dye contamination |
| **Record Balance** | −2 to +2 stops | 0.0 | Red-orange vs blue-green balance |
| **Record Contrast BG** | 0.2–3.0 | 1.0 | Blue-green record contrast |

All defaults preserve the v1.2.4 look. Zero `Dye Strength` collapses to monochrome density; zero `Cross Bleed` removes inter-dye contamination.

## Camera & Output Transforms and PowerGrades

- **Verified Python Transfers** (`filmlab/spaces.py`): ARRI LogC4, Panasonic V-Log, Fujifilm F-Log & F-Log2, DJI D-Log, Apple Log, and SMPTE ST 2084 PQ (unit-tested against published vectors).
- **PowerGrade System** (`powergrades/`): 6 node architectures and 12 production PowerGrades with [manifest](powergrades/manifests/manifest.json), [pipeline profiles](powergrades/pipeline-profiles/profiles.json), and [PowerGrade docs](powergrades/docs/README.md).

## Save a grade or export a LUT

CHROMA v1.2.5 retains the existing stock catalogue, adds Natural v1 highlight controls, corrects two-strip Technicolor, and adds record exposure for Technicolor emulations.

- **Look Development** adds contrast markers, Preserve Color, chroma ranges, colour strips, hue focus and mask previews. Turn off charts, curve previews and Highlight mode before rendering.
- **Stock editor** sends stocks, curves, exposure and printer power directly to the launching CHROMA node on macOS. Open **Film Stock Editor** from the active Clip or Timeline graph and keep **Live stock** checked. Pause on the Color page with local scripting enabled for automatic viewer refresh. The standalone panel shows **Preview only**. The editor uses RGB approximations and a still image. It does not follow playback.
- **Factory Looks & Presets** lists workflows and effect presets in one menu. Studio and Lab also include creative looks. [Preset scope and migration](docs/Factory-Looks.md) explain which settings change. Negative Space uses file presets only.
- **Preset files** saves and restores settings on all nine OFX effects. Choose a file name and Save preset. Load on the same effect. Keyframe tracks stay in Resolve.
- **Export 33³ LUT** saves colour from a film or Look Development node. For a portable spectral look, use a combined node. Lens, Diffusion, grain and other spatial effects require presets. The companion also offers 17³, 33³ and 65³ .cube downloads.
- **Digital Negative Space** uses 32-bit float links between Negative and Print. CPU spectral sums use double precision. Keep the two nodes adjacent with DNS enabled on both.

macOS builds are ad-hoc signed. Windows and Linux binaries are cross-compiled. Back up projects and restart Resolve after installation.

The **File** field in **Preset files** supplies the base name for both actions.
Saving again replaces the .flpreset. LUT export requires a fresh name.
A node preset includes preview switches and requires the same effect and control
layout. The editor’s editable JSON library is separate. Use **Save preset** for
later edits or **Export JSON** to share the source curves.

OFX cubes sample the node at the current time, red changing fastest. The default
input range is 0–1. Print expects density, with a 0–4 range in classic mode and
−4 to +4 in DNS. Negative can output signed values. Readers that clip or ignore
the input range cannot reproduce that split. Use Light, Studio or Lab for a
single LUT, and set the working space to match the source.

## Grading with the OFX controls

Start with Exposure to set the light reaching the negative. Use Exposure
compensation to adjust brightness after development. One stop doubles the
projected light before highlight handling. Print saturation changes chroma
around luminance. Interlayer coupling controls how the film layers interact.

With Gang printer points enabled, moving any RGB printer point moves all three.
Turning it on aligns green and blue to red. Grain size 0.8 preserves the original
pixel pattern. Larger sizes soften and enlarge the grain. Existing grades with
other sizes can change appearance. Lowering Look amount now keeps eligible
combined looks on Metal when no separate print spatial pass is required.

## What it does

```
linear light
  ├─ neg halation    light scattered in the base, re-exposed, red-weighted
  ├─ light wrap      a wider, tinted glow around an edge (off by default)
  ├─ log exposure    stops from 18% grey
  ├─ negative H&D    toe / straight line / shoulder, per layer speed
  ├─ neg grain       density-dependent, clumped, channel-correlated
  ├─ crosstalk       dye layers bleeding into each other (3×3)
  ├─ printer lights  per-channel print exposure
  ├─ print H&D       the contrast and roll-off of the print stock
  ├─ prt grain       the print's own texture, in print density
  ├─ prt halation    the print's own bleed, on print transmittance
  └─ transmittance   projector, display controls, encode
```

The negative and the print each carry their own texture — grain in density,
halation on the light that reaches the emulsion — and `Sync Neg/Print` gangs
them so one set does the work. The print's halation is spatial, so it runs as a
second whole-frame pass rather than inside the per-pixel function.

The H&D curve is a straight line soft-clipped at both ends:

```
straight = gamma * (x - speed)
D        = softmax(softmin(straight, dmax, shoulder), dmin, toe)
```

Softmin/softmax of a rising function against a constant can only rise, so the
curve is monotone by construction — no wiggles, no inversions, no fitted tables.
`tests/test_math.py` proves it over 4000 samples per random parameter set.

## Install from GitHub

The optional companion tools and stock presets install under `Tools` in the
CHROMA data folder below. Launch CHROMA Panel there, or run
`python3 -m filmlab panel` from that folder. These tools need Python 3 and
NumPy. Resolve effects and DCTLs work without Python.


### 1.2.5 downloads

- [Unified macOS installer](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-v1.2.5-Installer-macOS.zip)
- [Resolve for macOS](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-v1.2.5-macOS-universal.zip)
- [Premiere Pro for Apple Silicon](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-1.2.5-Premiere-arm64.zip)
- [Windows x64](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-v1.2.5-Windows-x64.zip)
- [Windows setup](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-v1.2.5-Windows-x64-Setup.zip)
- [Linux x86-64](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-v1.2.5-Linux-x86_64.zip)
- [Linux setup](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/CHROMA-v1.2.5-Linux-x86_64-Setup.tar.gz)
- [Photographic grading guide](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/FilmLab-Guide.pdf)
- [Checksums](https://github.com/SkeltonO/chroma/releases/download/chroma-v1.2.5/SHA256SUMS.txt)

Quit both editors before running **CHROMA Installer**. Choose the detected host,
then Install, Update, Repair or Uninstall. Updates back up replaced files under
`~/Library/Application Support/CHROMA/Backups`. Keep your own project backups.
Premiere requires Apple Silicon. For manual installation, copy the eleven
.plugin bundles to `~/Library/Application Support/Adobe/Common/Plug-ins/7.0/MediaCore`.
Avoid duplicates in the system MediaCore folder. Open a copy of your project
and check the grade before overwriting the original.

The macOS builds use ad hoc signatures. Windows and Linux are cross-builds.
Verify the archives with `shasum -a 256 -c SHA256SUMS.txt` in the download folder
with all listed files present.

[Previous release 1.2.4](https://github.com/SkeltonO/chroma/releases/tag/v1.2.4) ·
[All releases](https://github.com/SkeltonO/chroma/releases) ·
[Photograph credits](docs/plates/README.md)

The original ZIP installer copies the OpenFX bundle, the DCTLs and the guide to the
folders Resolve reads, backs up a bundle it replaces, and verifies the copies
afterwards.

```bash
cd CHROMA-v1.2.5
./install.sh              # OpenFX bundle (asks for your password), DCTLs and guide
./install.sh --user       # DCTLs and guide only, no password
./install.sh --dry-run    # show what would be copied, change nothing
./install.sh --uninstall  # remove the files the installer placed
```

On Windows, double-click `install.cmd` after unzipping, or run from an
administrator PowerShell:

```powershell
cd CHROMA-v1.2.5
powershell -ExecutionPolicy Bypass -File install.ps1
powershell -ExecutionPolicy Bypass -File install.ps1 -User     # DCTLs only, no admin
powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall
```

Quit Resolve and back up the existing bundle before installing. Earlier
numbered builds were betas; see the [changelog](CHANGELOG.md) before opening
beta projects.

The original ZIP installer copies the OpenFX bundle, the 210 DCTLs and the guide to the
folders Resolve reads, backs up a bundle it replaces, and verifies the copies
afterwards.

```bash
cd CHROMA-v1.2.5
./install.sh              # OpenFX bundle (asks for your password), DCTLs and guide
./install.sh --user       # DCTLs and guide only, no password
./install.sh --dry-run    # show what would be copied, change nothing
./install.sh --uninstall  # remove the files the installer placed
```

On Windows, double-click `install.cmd` after unzipping, or run from an
administrator PowerShell:

```powershell
cd CHROMA-v1.2.5
powershell -ExecutionPolicy Bypass -File install.ps1
powershell -ExecutionPolicy Bypass -File install.ps1 -User     # DCTLs only, no admin
powershell -ExecutionPolicy Bypass -File install.ps1 -Uninstall
```

| What | macOS | Windows | Linux |
|---|---|---|---|
| OpenFX bundle | `/Library/OFX/Plugins` | `C:\Program Files\Common Files\OFX\Plugins` | `/usr/OFX/Plugins` |
| DCTLs | `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT` | `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\LUT` | `~/.local/share/DaVinciResolve/LUT` |
| Guide and licence | `~/Library/Application Support/CHROMA` | `%LOCALAPPDATA%\CHROMA` | `~/.local/share/CHROMA` |

If Resolve is installed somewhere else, set `FILMLAB_OFX_DIR`, `FILMLAB_LUT_DIR`
and `FILMLAB_DATA_DIR` before running the installer.

Then restart DaVinci Resolve. The PDF guide is also in `docs/FilmLab-Guide.pdf`,
and the DCTLs are in `dctl/` if you only want those.

Manual install, if you prefer:

```bash
sudo cp -R FilmLab.ofx.bundle /Library/OFX/Plugins/
cp dctl/*.dctl ~/Library/Application\ Support/Blackmagic\ Design/DaVinci\ Resolve/LUT/
```

## Quick start

```bash
python3 -m filmlab list
python3 -m filmlab apply shot.png out.png --stock portra400 --exposure 0.3
python3 -m filmlab dctl portra400 build/dctl/
python3 examples/chart.py          # contact sheet of every stock
```

Install NumPy for the Python tools. The XMP reader includes defusedxml 0.7.1.

## Where the numbers come from

The [stock inventory](docs/STOCK_PROVENANCE_REPORT.md) covers 165 stock entries.
Three have reported characteristic-curve fits, Portra 400, Portra 160 and Ektar 100.
The other 162 are modelled. Across the catalogue, 148 entries lack a publication ID.
These counts describe stock records, independent of the number of possible pairings.

Vision3 500T and Kodak 2383 remain modelled. The [source notes](reference/SOURCES.md)
explain why the model uses 0.82 for the Portra grey aim and about 1.06 for the
2383 print aim. These are design targets derived from published information.
A fit to one characteristic curve does not establish spectral or colour accuracy.
See the [spectral assessment](docs/SPECTRAL_CALIBRATION_REPORT.md) for missing data.

## The controls

| Flag | What it moves |
| --- | --- |
| `--stock` | the whole stock model (curve, crosstalk, halation, grain) |
| `--exposure` | scene stops, the box-speed dial |
| `--contrast` | negative straight-line slope — the real contrast, not a gamma hack |
| `--printer R,G,B` | printer lights, per-channel print exposure |
| `--printer-power` | the whole print light under those lights: denser, darker print |
| `--input-transfer` | `srgb` (default), `linear`, `acescct`, `davinci_intermediate` |
| `--wb R,G,B` | white balance in scene linear, before the film |
| `--saturation` | pulls the dye crosstalk apart or pushes it together |
| `--halation` / `--halation-radius` | bleed amount and spread |
| `--grain` / `--seed` | grain strength; seed picks the grain field |

Python API, same knobs by name:

```python
from filmlab import pipeline, stocks
out = pipeline.chain(img, stocks.get("vision3_500t@fuji_3510"), exposure=0.3)
```

## Stocks

Choose **Negative stock** first, then **Print stock**. On separate nodes, choose
the negative on Negative and the print on Print. CHROMA offers 64 camera
profiles including filtered variants, 27 prints and papers, and 74 fixed
photo finishes. A fixed finish disables the print menu.

The expanded catalog uses independent CHROMA approximations. Stock names come
from CHROMA's own stock menus. These profiles do not reproduce vendor
transforms. Photo, slide and instant finishes use simplified
variations of CHROMA's Portra and HP5 models. Run `python3 -m filmlab list`
for the full list. The original choices are

```
negatives:   vision3_50d  vision3_200t  vision3_250d  vision3_500t
             eterna_250d  eterna_500t   eterna_vivid_250d
print stocks: kodak_2383  kodak_2393  fuji_3510  fuji_3513di  kodak_2302
```

Pick a pair with `@`:

```bash
python3 -m filmlab apply shot.png out.png --stock vision3_500t@fuji_3510
python3 -m filmlab dctl vision3_250d@kodak_2393 build/dctl/
```

Bare `vision3_500t` uses its default print. Any negative on any print is legal —
that is the point of splitting them.

Stock parameters live in `filmlab/stocks.py`. Record the measurement conditions,
reference and residuals whenever replacing a modelled curve with a fit.

## How it fits together

`docs/ARCHITECTURE.md` is the map. The short version:

```
stocks.py + presets/*.json → look.py (portable look) → pipeline / DCTL / OFX / CLI
```

One stock table, one look document, one supported host: DaVinci Resolve.
Every port is checked against the Python engine by a test that fails if it drifts.

## The look document

A look is the whole chain — negative, print, halation, grain, plus how much of
the result to keep — stored as one JSON file:

```bash
python3 -m filmlab look list                 # the preset library
python3 -m filmlab look show portra-400      # dump one
python3 -m filmlab look new --stock vision3_500t@fuji_3510 --out my-look.json
python3 -m filmlab apply in.png out.png --look presets/portra-400.json
```

Drop your own file in `presets/`, run `python3 tools/make_presets.py` and
`python3 tools/gen_stocks.py`, rebuild the plugin, and it appears in the menu.
Validation is strict: a bad field raises with its name and allowed range rather
than half-applying.

## The plugin UI — three depths

One bundle, three plugins, one render path. Pick the one that matches how much
you want to think about the chemistry.

| Plugin | Controls | For |
| --- | --- | --- |
| **CHROMA Light** | 32 | Pick a stock and adjust: exposure, development, printer points, halation with CHROMA light wrap, grain. CHROMA's four processing modules plus printer lights: printer points, push/pull, bleach, interlayer, grain, halation. |
| **CHROMA Studio** | 94 | Two paths in one node: the photochemical chain (negative, print, two texture blocks) and a fully digital look-dev path. |
| **CHROMA Lab** | 114 | The process itself: per-layer trims, developer fog, print aim, silver tone, bleed weights, grain density. |

A Light render and a Lab render of the same settings are the same pixels —
Light simply does not expose the extra parameters and the render path falls back
to their defaults.

**Studio** is the chain, laid out the way the photochemical plugins group it:

| Page | Controls |
| --- | --- |
Pages are numbered in the order light travels through the lab, so the panel and the plugin read the same way from top to bottom. The plugin's pages are:

| **1 · Quick Processing** | Preset, pairing, look amount, interlayer coupling, developer competition, printer power, printer points, calibration, lamp ceiling and softness, gang, screen base, highlight softness, midtone and chroma expansion, projector power and tint, black point, blue vs yellow |
| **2 · Input Condition** | Scene and stock range, rescale pivot, saturation awareness |
| **3 · Film Development** | Exposure, push/pull, developer fog, layer speed/gamma/dmax, bleach, retained silver |
| **4 · Print** | Print contrast, printer lights R/G/B, print bleach, print aim trim, silver tone |
| **5 · Textures** | Texture format, MTF pressure, sync neg/print, negative halation/gauge/light wrap/grain/MTF/anti-halation, print halation/gauge/grain/MTF |
| **6 · Diffusion** | Optical mist amount and radius |
| **7 · Stock Lab** | Toe, shoulder and base density per stage |
| **8 · Digital Look** | Digital contrast and pivot |
| **9 · Input / Output** | Input transfer, processing mode, camera filter, test pattern |
| **Printer calibration** (Quick Processing) | Calibration R/G/B, lamp ceiling, ceiling softness |

Printer lights use the lab convention: **25 is neutral and one point is 1/12
stop**, and because more light means more print exposure, *lower prints
brighter*. Calibration sits outside the grading lights so balancing a stock
costs you nothing.

**Lab** adds, on the same pages:

| Page | Added in Lab |
| --- | --- |
| **Film Development** | Developer fog, layer speed R/G/B, layer gamma R/G/B, layer density ceiling R/G/B |
| **Print** | Print aim trim, silver tone |
| **Textures** | Bleed weight R/G/B and grain density response, per stage |

Every trim is folded into the print calibration, so moving a layer gamma changes
the colour without dragging mid-grey with it.

Halation and grain switch off independently because they are additive stages, and
now each side of the film has its own pair. **Sync neg / print** gangs them: on,
one texture set is applied in the negative and the print block mirrors it; off,
the print runs its own, in print density and on print transmittance. Negative and
print do not switch off, because a print stock is defined against a negative's
density — "print off" has no meaning.

## The panel

Click **Open Film Stock Editor** or **Open Texture Editor** in Light, Studio,
Lab, Negative or Print. Both editors start on the selected negative and print. Print opens on its own tab. Selecting a stock directly loads its grain and halation amounts. The companion uses a floating macOS window or your
browser. Install Python 3 and NumPy before launching. You can also run
`python3 -m filmlab panel --editor stock` in Tools, which is preview-only: live
updates require opening the editor from a CHROMA node on the active Clip or Timeline graph.
On macOS, leave **Live stock** enabled. No paste is needed. **Frame rendered**
means the launching node processed a frame with the edited curves. It cannot
confirm the final display after downstream nodes. **Edit received** means the
host stored the change. If the viewer stays still, confirm local scripting is
available, pause on the Color page and check node bypass and cache settings.
The refresh helper reselects the same timecode only while the original project
and timeline are active and the playhead appears stationary. If you change
timelines, reopen the editor from the intended node. **Preview only** indicates
a standalone session. Windows and Linux still require manual curve transfer.

Use **+ New** to save the current editor settings under a new name. Saved looks appear first under **My presets**. Select a personal look to update, rename or delete it. Deletion requires a second click. The Resolve **Preset** menu appends personal entries after the factory list. Selecting one applies stock, curves, exposure and printer power, then returns to Custom so projects retain the actual controls. The node keeps its colour-space and texture settings. Restart Resolve if it caches the old list. Native preset files remain separate.

Choose the base stock first. Select Negative or Print and a colour layer.
Choose Sensitivity, Dye or HD. The first two project nine response samples
onto RGB using illustrative wavelength bands. They do not model measured
spectra. HD edits density directly. Drag handles vertically, or use the
layer sliders for height, slope and shift. Enable Preview to see the picture. Save a named preset to reopen it.
Use **Open still** for a local image or drag across **Split** to compare the original with the grade. The default preview uses the night signs photograph credited in docs/plates. When live-linked on macOS, it updates the launching node; otherwise it does not touch the timeline.
Use **Export to Resolve** with a new name, refresh LUTs and apply the resulting
CHROMA LUT to a clean node. This bakes the colour response into a 33-point cube
with a 0–1 domain. Spatial effects and grain stay separate. Use
`--image plate.png` for a custom preview.

## DaVinci Resolve — two builds

Same maths, two delivery mechanisms, because they are good at different things.

| | DCTL | OFX |
| --- | --- | --- |
| Runs | GPU, inside Resolve's OFX-free shader path | CPU, native plugin |
| Halation | **no** — a shader cannot read neighbours | **yes**, computed from the whole frame |
| Contrast | **no** — see below | **yes**, calibration re-solved per render |
| Grain | hash noise, matched statistics | hash noise, identical formula |
| Install | a text file in the DCTL folder | `.ofx.bundle` in `/Library/OFX/Plugins` |

Use the OFX build when you want the actual film chain, halation included. Use
the DCTL when you want it on the GPU on a machine with no compiler.

### DCTL — two sets, by stage and by stock

**By stage**, for node work. Each one is a stage you can place, reorder, and
grade between:

| File | In → out |
| --- | --- |
| `FilmLab_NEG` | scene-linear → negative density (0..1 = density / 4) |
| `FilmLab_PRINT` | negative density → scene-linear |
| `FilmLab_GRAIN` | scene-linear → scene-linear, with grain |

NEG and PRINT are a matched pair. The negative carries no print timing, so
mid-grey is trimmed with the printer lights, exactly like a real printer. That
is a working workflow, not a calibrated one — for an exact render that matches
the engine, use a by-stock DCTL or the OFX plugin.

Halation has no by-stage DCTL on purpose: a shader sees one pixel and cannot
fake a bloom. It stays a node recipe.

**By stock**, one node for the whole look:

`python3 -m filmlab dctl <stock> build/dctl/` writes a DCTL with the stock baked
in and live sliders for exposure, printer lights, dye saturation, bleach, look
amount, grain and seed.

Point Resolve at the folder: Preferences → System → General → DCTL, or drop the
files in `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/DCTL/`.

**There is no Contrast slider, deliberately.** Scaling the negative's gamma
moves where mid-grey lands, and the engine re-solves the print speed and printer
balance for every contrast value. A shader cannot do that solve per pixel, so a
contrast slider would silently drag mid-grey by a third of a stop. Use Resolve's
own exposure and contrast upstream instead.

`tests/test_dctl_agreement.py` re-evaluates the generated shader in numpy from
the constants baked into the file and checks it against the engine to within
2e-5 — which is the five-decimal rounding of those constants, about 0.02 of one
code value in 10-bit.

**Halation in the DCTL.** A shader cannot read neighbouring pixels, so bleed is
a node, not a shader: duplicate the plate, subtract 0.55 with a Levels clip,
blur it 8–12 px, tint it toward red (gain 1.0 / 0.55 / 0.25), add at ~35% under
the DCTL node. The engine does this exactly; the node is the GPU approximation.
The OFX build does it properly.

### OFX

```bash
./ofx/build.sh
sudo cp -R build/ofx/FilmLab.ofx.bundle /Library/OFX/Plugins/
```

Restart Resolve and find the effects in the **CHROMA** OpenFX group.
For a modular look, use these consecutive Color nodes:

1. **CHROMA Lens** shapes the optical image before film exposure. Start with the
   neutral controls and add distortion, lateral colour separation, vignetting,
   edge cast, coma, bokeh, bloom, fringing, or optical contrast. Set its encoding to the incoming scene-linear
   Rec.709 or sRGB signal. For camera log footage, use an upstream CST to linear
   Rec.709 when the Lens effect is active.

   Under **Aperture**, use Full-frame defocus to soften the centre and Edge
   bokeh to increase blur toward the corners. Aspect ratio stretches bright
   points horizontally above 1 and vertically below 1. Cat-eye compression
   flattens the aperture radially toward the edges. Highlight emphasis gives
   bright points more weight. Detail levels 0, 1 and 2 use 12, 24 and 48
   samples per pixel. Use 0 for previews. Distortion crop compensation at
   100% scales the frame to cover outward radial displacement. The optics
   are procedural approximations and do not require a depth map.

2. **CHROMA Look Development** is an optional grade before negative exposure.
   Match Working space to the clip transfer curve. Balance and Curve handle
   exposure, warmth, tint, contrast, pivot, toe, shoulder and endpoints. Split
   tone controls the two hues, transition, neutral width, curve start/end,
   floor/peak divergence, subtractive highlights, invertible saturation mask and
   shadow/highlight subtraction, with Highlight Mode. Split saturation targets
   shadows, midtones and highlights with Strength, Pivot and Lo vs Hi controls.
   Saturation targets low, medium and high chroma independently.
   Saturation and Density combine opposing colour axes with six individual
   trims; Density has a master beside Exposure. Hue rotates the full image or
   individual colours. The three RGB trim sections remain independent. Signed
   masks favour lows below zero and highs above zero. Zero applies the adjustment across the range.

   Collapse a section to save space. Its Enable switch bypasses the section
   without changing the sliders. Reset section restores its defaults.
   **Turn off all curve previews and Highlight mode before export.** The live RGB traces are drawn into
   the output. Net RGB and Contrast use a grey ramp. Saturation, Density and
   Hue use a colour sweep. Log settings preserve the input primaries and
   change the transfer function only.
3. **CHROMA Negative** develops the image and applies the negative's grain,
   halation, and MTF. Set its input to match the signal from Lens. Its output is
   developed density carried in float RGB.
4. **CHROMA Print** reads that density and applies stock, printer lights, print
   texture, projection, and output controls. Choose the print stock and copy any modified Negative Calibration settings from the Negative node.
   Print defaults to using the upstream negative texture only. Disable **Use
   negative texture only** to enable independent print texture. Enable **Linear
   Rec.709 output** when a downstream transform expects linear light.

Connect Negative directly to Print on a floating-point path. Put grading
operations that expect an ordinary colour image before Negative or after Print.
Use a combined effect for partial-strength presets that blend with the original scene.
The existing CHROMA Light, Studio, and Lab effects remain available for saved grades
and single-node workflows.

Contrast is a real control here. Scaling the negative's gamma moves where
mid-grey lands, so the plugin re-solves the print speed and the printer balance
once per render, in double precision. A DCTL computes per pixel and cannot do
that solve, which is why the DCTL build has no Contrast slider at all.

### Internal output transform

Use CHROMA Studio, Light or Lab for a single node. Choose a preset first,
then match **Input colour space** to the signal arriving at the node.
For a DaVinci Wide Gamut timeline, choose **DaVinci Intermediate / Wide Gamut**
for both input and output. For ACEScct, use **ACEScct / AP1** on both sides.
For a direct SDR display with no downstream transform, choose **Rec.709 Gamma 2.4**.

In the split workflow set the input on Negative and **Output colour space**
on Print. Keep their density connection intact. Legacy preserves the previous
behaviour, including the Print linear switch. Explicit output settings override it.
Bypass a redundant output CST only. Keep the project's display transform when
returning to the timeline space. Encoding alone adds no tone mapping. The bounded Natural path applies its shoulder before encoding.

## Security

See [security notes](SECURITY.md) for the native plugin, local panel,
installer permissions and file handling. The release includes Apache-2.0
terms and the OpenFX BSD-3-Clause notice.

## Resolve-Exclusive Strategy

**CHROMA is a DaVinci Resolve-exclusive colour science ecosystem.** Active development and distribution for Adobe Premiere Pro, Adobe Lightroom Classic, Capture One, Final Cut Pro, and other non-Resolve hosts has been discontinued. The Premiere Pro source code is preserved in `premiere-archive/` for reference but is not built, tested, or distributed.

This focus enables:
- Deeper OFX integration with Resolve's native pipeline
- Full Metal acceleration on Apple Silicon
- Consistent signal contracts across DCTL and OFX
- Faster iteration on the flagship image-formation chain

## Tests

```bash
python3 -m unittest discover -s tests
```

219 tests. Alongside the maths (curve monotonicity, neutral-in/neutral-out, tone
monotonicity, bounded output) and the reference parsers, `tests/test_contracts.py`
pins the failures a review found in the first build: halation must not wrap round
the frame, crosstalk rows must sum to one so mid-grey actually lands on the
stock's print density, the PNG writer must not mangle 16-bit input, the reader
must reject corrupt and bomb-shaped files, and no knob may have its sensible
value at its worst setting.

## Known limits

- The PNG reader decodes filters 1 and 2 with numpy, but filters 3 (Average) and
  4 (Paeth) are a sequential prediction along each row and stay in Python. A
  24 MP Paeth-filtered PNG takes a few seconds; our own writer emits filter 0.
- Halation in the DCTL is a node recipe; in the OFX build it is code.
- Metal acceleration is measured against the CPU path at 720p, 1080p and 4K.
  Intel Macs, Windows and Linux run the CPU path. Native Windows and Linux
  Resolve installations, and full-resolution Resolve playback, remain unverified.
- Flagship cinema stocks still need independent sensitometric and photographic validation.

### Film presets

Start with Fine Grain for a subtle texture or Small Format for coarser grain.
Warm Print shifts the printer lights, while Dual Emulsion gives the negative
and print separate textures. Select the same preset in Negative and Print
when using two nodes. Lens and Look Development have independent presets
for optics, diffusion, colour timing and selective density.

The corresponding film `*-look.dctl` files are scene-linear variants with
editable colour and grain amount controls. Use OFX for spatial optics,
halation and independent print texture. The DCTL variants omit those effects
and use their native grain model. Vendor look and lens-profile matching require
paired reference renders or measured profiles.

## License

CHROMA is released under the Apache License 2.0. See [LICENSE](LICENSE) for the
full text and [NOTICE](NOTICE) for third-party components.

You may use CHROMA for commercial work, embed it in a facility pipeline, and
redistribute it, provided the license and notice files travel with it. The
Apache 2.0 patent grant covers this code; it says nothing about the host
application you run it in.

### Resolve DCTL picker on macOS

If the DCTL effect lists only five CHROMA tools, run
`python3 Tools/sync_resolve_dctls.py` from the extracted macOS archive.
The script backs up changed CHROMA copies and adds the full catalogue with
the existing `ZZ_CHROMA_` prefix in Resolve’s system LUT folder. It requires
write access to that folder. Refresh the LUT list under Project Settings →
Colour Management and reopen the DCTL selector. Existing node selections
keep their names.
