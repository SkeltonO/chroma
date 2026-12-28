# CHROMA PowerGrade System

- **Architectures (6)**: 01-light-essential, 02-studio-professional, 03-lab-integrated, 04-modular-photochemical, 05-documentary, 06-calibration
- **Production Grades (12)**: 01-natural, 02-documentary, 03-cinema, 04-editorial, 05-flash, 06-live, 07-experimental, 08-silver, 09-nocturne, 10-fidelity, 11-master-lab, 12-calibration
- **Manifest**: `manifests/manifest.json`
- **Pipeline Profiles**: `pipeline-profiles/profiles.json`

## Four-layer workflow in Resolve Studio 21.1

Start with an empty project. In **Project Settings → General Options → Color**, set **Node Stack Layers** to four, enter the layer names below and enable **Post Group Node Stack Layer**. Save a project settings preset for future projects. This saves the layer layout. The corrections themselves belong in a Gallery still.

| Layer | Structure |
| --- | --- |
| 1 · Prep and Balance | Noise reduction → Exposure → White balance → Tint → Shadow detail → Highlight prep → Shot match |
| 2 · Negative and Look | Choose a recipe from the table below. Keep shot matching in layer 1. |
| 3 · Selective | Feed Skin, Subject, Background, Sky and Practical lights from one input into a parallel mixer. Follow the mixer with Local contrast → Edge control. |
| 4 · Print and Finish | Print trim → Black floor → White point → Lens → Diffusion → Final trim → Output guard |

Leave shot adjustments neutral until you have footage. Build keys and tracking for each shot. Keep optional Lens and Diffusion effects bypassed until needed. With Post Group enabled, layer 4 follows the Group Post-Clip graph. Check the signal arriving there before enabling texture. Assign the display transform to one stage only.

### Layer 2 recipes

| Recipe | Node order | Total nodes including mixer |
| --- | --- | ---: |
| [Natural](../production/01-natural.json) | White balance → Exposure → CHROMA Light → Final trim | 26 |
| [Documentary](../production/02-documentary.json) | Balance → CHROMA Light → Shared look → Shot trim | 26 |
| [Cinema](../production/03-cinema.json) | Balance → CHROMA Studio → Selective → Final trim | 26 |
| [Editorial](../production/04-editorial.json) | Balance → CHROMA Studio → Final trim | 25 |
| [Flash](../production/05-flash.json) | Balance → CHROMA Light → Final trim | 25 |
| [Live](../production/06-live.json) | Balance → CHROMA Studio → Selective → Final trim | 26 |
| [Experimental](../production/07-experimental.json) | Balance → CHROMA Lab → Develop → Texture | 26 |
| [Silver](../production/08-silver.json) | Balance → CHROMA Negative Space → CHROMA Negative → CHROMA Print → Texture | 27 |
| [Nocturne](../production/09-nocturne.json) | Balance → CHROMA Studio → Shadows → Final trim | 26 |
| [Fidelity](../production/10-fidelity.json) | Balance → CHROMA Studio → Final trim | 25 |
| [Master Lab](../production/11-master-lab.json) | Balance → CHROMA Negative Space → CHROMA Lab → Final trim | 26 |
| [Calibration](../production/12-calibration.json) | Exposure ramps → Grayscale → Hue sweeps → Chroma sweeps → Density grids → Gamut stress → CHROMA Lab | 29 |

Silver uses scene-linear Rec.709 through Negative Space into Negative. Connect Negative directly to Print without an intervening transform. Master Lab uses the integrated Lab effect after Negative Space. Calibration needs a test chart as input. Its last node hosts Lab for skin rendering.

Grab a still in a PowerGrade album once the graph is built. On a duplicate clip, select **Apply Grade** to transfer the full stack. **Apply Active Layer** transfers only the selected layer. Check all four graphs and compare the same frame before using the grade on a sequence.

**Timeline caution for Resolve 21.1** — Applying a clip-authored still directly to a timeline can clear its graph. Work on a duplicate timeline. For a serial look, copy each source node to a corresponding timeline node in order. Disable the source look before comparing the render. Check the labels and effects after reopening, and keep only one display transform. Parallel branches and mixers require separate checks.

These are construction instructions. The repository's JSON recipes describe the intended looks and cannot be imported as native Resolve stills.
