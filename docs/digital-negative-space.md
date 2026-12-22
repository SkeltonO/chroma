# Digital Negative Space

Digital Negative Space (DNS) is an opt-in film process for FilmLab OFX. It models how a negative filters light before printing and how the resulting dyes look under daylight. It uses 81 wavelength samples between 380 and 780 nm. The switch defaults to off so existing projects retain their original rendering path.

## In Resolve

1. Use Light, Studio or Lab for a combined render. To separate the stages, put Negative directly before Print and enable DNS on **both**. Set the input space to match the pixels Resolve sends to the first node. Use the named gamut and transfer pair when working in a camera space.
2. Open **Digital Negative Space and Texture**. Turn on **Digital Negative Space (81 bands)**. Start with neutral trims and full look amount. In DNS the negative hands off density relative to its own grey reference. The print solves its own exposure anchor, so changing the negative does not require a second negative selection. Set shared trims on both nodes when comparing them to one combined effect.
3. Choose a negative for capture and a print for projection. The split connection carries three floating-point densities. A display transform, clip, LUT or ordinary RGB correction between those nodes will change the meaning of the densities.
4. Use **Reference chart** to check exposure, highlight spread or fine detail. The chart replaces the input. Set it to **Off** before judging footage or exporting. Check real skin, foliage, LEDs and deep shadows too.
5. Grain and halation trims scale the current strength. At −1 the effect is off, at zero it stays unchanged and at +1 it doubles. A reach change of one stop doubles the halo radius. **Scale radii from UHD** makes a 10-pixel UHD radius 5 pixels at 1920 pixels wide. Grain size has its own control.

6. Use **Dye separation** on the combined or Print node to adjust colour separation. At zero, overlapping spectral responses soften chroma. At one, the renderer compensates the linear part of that overlap around neutral grey. The stock’s own curves and mixing remain. Start at zero and check saturated areas as you increase it.
7. **Reset texture and colour trims** clears the new trims and reference chart while preserving stock choices, the DNS switch, UHD scaling and existing grade controls. In the split workflow reset each node separately.

## Changes from 1.1.1

| Before | FilmLab 1.2.0 |
| --- | --- |
| Film colour came from a three-channel density model. | The original model remains the default. DNS adds wavelength-dependent negative-to-print transmission and print observation. |
| Separate stock selectors already existed. Print relied on matching negative calibration. | DNS anchors grey in the negative node. Print receives the calibrated signal. |
| Lens and Diffusion offered linear or sRGB. | All eight effects can work with ACEScct / AP1, DaVinci Intermediate / Wide Gamut and ACES2065-1 / AP0. Choose the same named encoding at adjoining nodes. |
| Film controls had different labels between tiers. | Common controls have matching names. Master trims leave stock values intact. Studio, Lab and the relevant split nodes have RGB spread, grain mix and interimage adjustments. |
| Mid-grey calibration bands. | Added an exposure ramp, bright point and MTF sweep. |

For signed floating-point output select **ACES2065-1 / AP0**. DNS also bypasses the final display shoulder for explicit linear Rec.709, AP1 and Wide Gamut outputs. Use a downstream display transform. AP0 is a transport encoding. DNS itself is an internal process, so do not assign it as a Resolve timeline gamut.

DNS is implemented in the film OFX renderer. Lens, Diffusion and Look Development operate on images outside that film process. A DCTL or companion preview should not be used as a DNS reference.

## How a pixel is processed

| Stage | Calculation | Consequence |
| --- | --- | --- |
| Input | Decode the selected camera transfer and transform into linear Rec.709 coordinates, allowing signed components for the named camera matrices. | Some colours outside the Rec.709 triangle can reach the capture calculation without early channel clipping. |
| Capture | Fit a smooth signed spectral basis constrained by the CIE observer. Combine it with three model sensitivities once when generating the tables. | The per-pixel capture step needs only a matrix. Layer exposures are floored before taking logarithms. |
| Development | Apply FilmLab's stock curves, development controls, interlayer mixing and grain. | DNS negative output contains three signed density offsets relative to calibrated grey. |
| Printing | Use the incoming grey-relative densities. At each wavelength, compute transmission as ten raised to the negative sum of each layer density times its dye weight. Integrate against print sensitivities, apply printer light corrections, then develop print density. | Printer response depends on overlapping dyes. Equal layer densities give wavelength-independent attenuation because the dye weights sum to one. |
| Observation | Repeat transmission through print dyes and integrate under D65 with the CIE 1931 2° observer transformed into linear RGB. | The existing projection and output controls finish the image. |

The generator in [gen_negative_space.py](../tools/gen_negative_space.py) creates the shared [tables](../ofx/src/dns_tables.h). The [CPU renderer](../ofx/src/filmlab_core.h) supplies the pixel functions for the [Metal generator](../tools/gen_metal.py). Regenerate the tables from the repository root with `python3 tools/gen_negative_space.py` after changing model assumptions or input data.

## Precision and transport

Use a 32-bit float connection between Negative and Print. Each of the three signed density channels carries a float with 24 significant binary digits for normal values. Integer transport clips negative offsets and quantises the remaining signal. The precision of the source, host and final export still limits the result.

Both 81-band integration stages use double-precision accumulation on the CPU. Dye weights, exponential evaluation and returned values remain float32. Metal accumulates four interleaved groups in float32 and reduces them in pairs, then includes the 81st sample. Equal dye densities have an analytic solution, so both implementations calculate a single neutral transmission in that case. The core tests compare each stage against a double-precision reference, including signed densities and observer weights. The Metal tests separately compare full pixels and split stages.

## What the references establish

[Dec. 18 Studios’ PhotoChemist guide](https://tools.dec18studios.com/color-grading-tools/photochemist/complete-guide/) describes a 360–780 nm grid at 10 nm spacing, with separate negative and print development controls. FilmLab samples 380–780 nm at 5 nm spacing. It omits the shortest wavelengths in that comparison and folds spectral reconstruction and capture into one linear matrix. The sample counts give no evidence of the precision of a plugin’s internal arithmetic.

[SpektraFilm’s process description](https://github.com/andreavolpato/spektrafilm) follows negative transmission through a filtered enlarger to paper, then scans reflected light. FilmLab models a print viewed by transmission. A comparison should align the input, grey anchor and viewing transform first. Measure neutral drift and saturated-patch errors before adding spatial effects. Matching printer settings alone cannot make a reflective paper and a projected print equivalent.

## Limits and reference models

- **Spectral resolution and colour gamut measure different things.** The 81 samples describe a numerical integration grid. The source still has three channels, and many physical spectra produce the same RGB. This smooth fit can have negative values. It does not recover measured reflectances. [Jakob and Hanika](https://rgl.epfl.ch/publications/Jakob2019Spectral) describe a different, bounded approach to spectral upsampling.
- **Output remains subject to projection.** FilmLab's standard highlight processing limits the display result. DNS has no independent RGB primaries or transfer function to select in Resolve's colour management. [ACES2065-1](https://docs.acescentral.com/encodings/aces2065-1/) specifies those for AP0. Claiming a larger gamut based on sample count would be misleading.
- **Stock data have limits.** Stock-specific sensitometry and colour mixing feed a shared model of layer sensitivities and dye absorption. The model uses generic smooth lobes. A measured comparison needs independent sensitivity and dye data for each emulsion, such as the curves published in [Kodak's 5219 data sheet](https://www.kodak.com/content/products-brochures/motion-picture/KODAK-VISION3-5219-7219-brochure.pdf). The model does not simulate all chemical reactions.
- **Reference plugins offer different evidence.** [PhotoChemist's guide](https://tools.dec18studios.com/color-grading-tools/photochemist/complete-guide/) describes a 43-band pipeline. [SpektraFilm](https://github.com/andreavolpato/spektrafilm) describes spectral negative-to-paper transmission. [Genesis](https://cullenkellycolor.com/genesis) separates film stocks and processing choices. [Contour](https://cullenkellycolor.com/contour) provides a perceptual look-development workflow. These references support workflow comparisons. They do not establish numerical equivalence between products.
- **Validate each stage.** Compare combined and split renders at full strength with identical seeds, calibration, input and output encodings. Inspect the neutral ramp first, then saturated patches and the halo around a highlight. Compare CPU and Metal at the same render size. More wavelength samples alone do not establish accuracy or playback speed.

## Data attribution

The [sampled data](../tools/data/cie_d65_5nm.csv) combine CIE 2019 [colour-matching functions](https://doi.org/10.25039/CIE.DS.xvudnb9b) and [standard illuminant D65](https://doi.org/10.25039/CIE.DS.hjfjmt59). The source data were cropped to 380–780 nm, sampled at 5 nm and combined into one CSV. The generated tables transform these values into normalised weights. The adapted data are distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

## Stock editor workflow

Choose **Use Resolve frame** to capture a still from the active timeline with local scripting enabled. It includes the viewer grade. Bypass any processing you do not want baked into the still. **Open still** works without Resolve. Drag a control to update the local preview and release for the full preview. Use Original or Split to compare.

On macOS, launch **Open Film Stock Editor** from a FilmLab node on the active clip's node tree for live updates. **Live stock** sends stock, curves, exposure and printer power to that node while the editor's local preview stays independent. If the toolbar says **Preview only**, the editor was started from Tools directly and cannot reach Resolve. If it says **Node not responding**, check that the launching FilmLab node is on the active timeline and that the playhead is over its clip. Switch the editor or timeline only if you need that node's monitor output; otherwise Copy master curves still transfers edits manually.

- **Save preset** stores an editable look under `~/.filmlab/presets`. Saving the same personal name replaces it. Reload from **Load look**.
- **Export JSON** writes an editable look to `~/Downloads/FilmLab-<name>.json`. A recipient can use **Import JSON** to add it to their own library.
- **Export to Resolve** writes a colour LUT. Refresh the Resolve LUT list to see it. A LUT cannot carry spatial effects such as halation and grain.

**Copy master curves** copies the negative and print H&D offsets plus the sensitivity and dye adjustments projected into RGB matrices. Paste into **Master curves** on the same stock pair in Resolve. For a split grade paste into both nodes. Each uses its own stage. Clearing the field restores stock defaults. The field carries curve edits only. Match stock selection and other settings separately.

Use **Preset files → Save preset** on the node to retain the transferred values with the node settings. The editor’s **Save preset** stores editable points in a separate JSON library. Its preview uses the companion renderer and a still. For spectral colour, export a LUT from the combined OFX effect. See the [workflow comparison](colour-science.md).
