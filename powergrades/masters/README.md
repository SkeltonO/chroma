# CHROMA · Four layers for Resolve Studio 21.1

## Starting work

1. From Project Manager or with Resolve closed, run **New CHROMA Project.command** and type a new project name. Keep the launcher beside start_project.py and CHROMA Four Layers.drp. The launcher requires local Resolve scripting, Python 3 and macOS. You can also import the DRP directly under a new name.
2. Set frame rate, resolution and colour management for your footage before adding media. Import your originals and create a timeline. The project starts with four clip layers. Each new clip starts neutral.
3. In Color, choose Gallery → CHROMA Masters. Right-click a still and choose **Apply Grade** on an ungraded clip or duplicate. **Apply Active Layer** transfers just the selected layer. A full grade can replace existing corrections. The same set appears in the CHROMA - Master Grades PowerGrade album in the original project library.
4. Choose a clip layer above the node graph. Balance the shot in layer 1, adjust CHROMA in layer 2, make local corrections in layer 3 and finish in layer 4. Only the CHROMA effects change the starting image. The remaining serial nodes are neutral. No tracking or colour management is applied automatically.

## Signal routing

Natural, Documentary, Live, Experimental and Nocturne take DaVinci Wide Gamut / Intermediate and produce Rec.709 gamma 2.4. Cinema stays in DWG / Intermediate. Editorial, Flash and Fidelity take and return sRGB. Silver and Master Lab take linear Rec.709 and produce Rec.709 gamma 2.4. Calibration takes and returns linear Rec.709. Apply a display transform only where required. For Silver, leave the connection from Negative to Print uninterrupted. Calibration provides named test stages and Lab with zero trims. Supply your own test charts.

## Scope

Private QA6 with CHROMA 1.0.3. The current set replaces the earlier QA editions. The available verification uses one synthetic chart at 01:00:00:12. Camera footage, visual approval and older Resolve versions remain untested.


## Post Group workflow

The project preset CHROMA - Post Group Masters uses four clip layers. The template includes 12 local stills. It starts in DaVinci YRGB at 1920 × 1080, 24 fps. Set the project format before importing footage. Global defaults are unchanged.

1. Prep and Balance has seven serial nodes for noise reduction, exposure, white balance, tint, shadow detail, highlight preparation and shot matching. They begin neutral.
2. Negative and Look holds the individual master recipe. Use the balance and trim slots here for the look itself. The integrated effect or Silver pair owns the film response.
3. Selective feeds skin, subject, background, sky and practical lights from a common input into a parallel mixer. Qualify or track these branches for the shot. Local contrast and edge control follow the mix.
4. Print and Finish runs after Group Post-Clip. Print trim, black floor and white point precede optional CHROMA Lens and Diffusion, then final trim and output guard. Lens and Diffusion are bypassed by default. Check the signal domain before enabling them. Output guard is a neutral adjustment slot.

Resolve Studio 21.1.0.14 applied each imported still to the Review timeline. The layer structure, tool names and PNG at 01:00:00:12 matched the designed graph and earlier source render. The JSON records the graph and PNG hash per grade. The chart test does not cover grouped footage, tracking, creative approval or other host versions. The DRP import routine was previously tested on a running host. Cold startup remains untested.

These are private native exports. Resolve can include local paths in its files. Do not publish them.
