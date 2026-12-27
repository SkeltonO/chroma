# Matching Negative and Print in CHROMA 1.0.3

Use a duplicate timeline for comparisons. Start with a fresh **Negative → Print** pair and a separate combined node at **Look amount 1.0**. Feed both branches the same input. The procedure below covers cinema negative and print pairs.

## Saved grades and defaults

Negative and Print retain the 1.0.2 defaults because Resolve can inherit new defaults on reopening a saved grade. Combined Light, Studio and Lab keep the 1.0.3 starting point.

| Control | Split default | To reproduce the earlier 1.0.3 QA default |
|---|---|---|
| Negative stock on both stages | 500T (5219) | 250D (5207) |
| Print stock | 2383 | 2383 |
| Natural v1 on both stages | Off | On |
| Negative input | sRGB | DWG/Intermediate |
| Print output | Legacy | Rec.709 Gamma 2.4 |
| Negative midtone expansion | 0.18 | 0 |
| Print chroma expansion | 0.08 | 0 |
| Negative and print halation switches | On | Off |

If a grade was created with the earlier 1.0.3 QA build, export both node presets and a reference frame with that build before upgrading. On a duplicate, load the saved pair and compare the frame. Check the last column only for controls left at their defaults. Preserve intentional edits and keyframes. All fourteen matched pairs explicitly store their settings.

## Match the two nodes

1. For the simplest check, select Kodak Vision3 5207 250D on both branches and Kodak Vision Color 2383. On the development build, verify **Active pair** on both nodes. Both display the active pair. Use **Set matching negative** in Print and **Set matching print** in Negative to apply the corresponding stock by name or code. Browse buttons preview the selection. Apply commits it. Check both names after each application. Editing the search text alone does not grade the image. Each node remains independent. On older builds apply the same preset to both and compare exported settings. Fixed-finish still stocks ignore the print menu.
2. Set the input colour space on Negative and the output colour space on Print. Use the same Natural v1 and Digital Negative Space settings on both nodes as on the combined reference. Keep the connection between them floating point, without a CST, LUT, display transform, clipping or resizing. RGB mode carries developed density. Digital Negative Space (DNS) carries density relative to the negative's own mid-grey.
3. In RGB mode, copy the following controls from **Negative → Negative Development** to **Print → Negative Calibration**. Repeat for changes or keyframes. These controls let Print reconstruct the negative's grey reference. They do not apply development twice.

| Controls to match | Initial values |
|---|---|
| Print contrast, Push / pull (stops) | 1, 0 |
| Developer fog, Developer competition | 0, 0 |
| Layer speed R/G/B | 0 each |
| Layer gamma R/G/B, Layer dmax R/G/B | 1 each |
| Neg toe softness, Neg shoulder softness, Neg base density | 1, 1, 0 |

4. Match the reference's negative exposure, filters, development and negative textures on Negative. Match printer points, print aim, print curve, print development, diffusion, projection and output on Print. **Print push / pull** changes print development independently of the **Push / pull** field in Negative Calibration.
5. Match **Use negative texture only** on Print to **Sync neg / print** on the combined node. Enabled suppresses the second grain, halation and MTF pass. For independent textures, disable it and reproduce the print settings. Match frame dimensions, pixel coordinates and seeds for pixel comparisons.

## Transfer calibration using saved presets

In each node, open **Preset files**, choose a different file name and click **Save preset**. From the repository root, run the following command with the Negative snapshot first and the Print snapshot second.

```sh
python3 tools/sync_split_calibration.py negative.flpreset print.flpreset matched.flpreset
```

On a duplicate Print node, choose the new file and click **Load preset**. The [transfer tool](../tools/sync_split_calibration.py) copies the hidden negative stock, the 16 controls above, DNS and Natural v1 from Negative. The Print snapshot supplies the print stock, printer lights, print push, texture settings, master curves, projection and output. Check both nodes visually after loading. This is a single snapshot. It does not track keyframes or later edits.

The tool accepts complete CHROMAPreset1 and CHROMAPreset2 split exports from this build. The output follows Negative's Natural v1 format. Fixed-finish still negatives and existing output paths are rejected. Limit inputs to presets exported by this build. The tool checks the schema and calibration ranges. The host loader performs the full parameter range check. The [compatibility tests](../tests/test_split_calibration.py) use native preset export and import in a headless OFX harness. A Resolve import remains unverified.

## Why mismatches occur

The [OFX wrapper](../ofx/src/filmlab_ofx.cpp) calls `selectedStock` and `calibrate` separately for every instance. The hidden negative selector starts at index 3 and the print selector at 0. The index 3 fallback in `selectedStock` is for missing or invalid negative choices. Built-in `applyPreset` writes both indices for a valid stock. The two split effects expose the full development calibration groups through `stagePages`.

In [the native core](../ofx/src/filmlab_core.h), RGB printing uses the calibrated balance and speed. The historically named **Print contrast** scales the negative slope. DNS subtracts the negative's mid-density before transport, then uses the print's own anchor. This removes the dependence on Print's copy of negative contrast and push in the measured DNS cases. The print stock and print aim still matter. Switching DNS on changes the rendering model.

For **Look amount below 1**, use a combined node for an exact match. Negative exports three density channels. Print cannot recover the source branch from them. Combined processing blends projected colour with a source captured after negative spatial processing, filtering, range conditioning, white balance and exposure, before timeline encoding. A simple mix with the untouched camera input can differ. The combined path also applies mode-dependent source and output bounds. Split presets labelled “full strength in split” retain the full effect.

[Cube export](../ofx/src/filmlab_cube.h) uses the same calibration and combined-only blend logic. Its colour grid omits spatial processing and grain. Compare actual rendered frames for texture or partial mixes involving spatial effects.

## Reproduce the CPU check

From the repository root, run

```sh
mkdir -p build
c++ -std=c++17 -O2 -Iofx/src tools/split_probe.cpp -o build/split_probe
build/split_probe > build/split.csv
```

The [probe](../tools/split_probe.cpp) uses a 23 × 17 synthetic signed and HDR chart, nonzero grain, halation, light wrap, MTF and diffusion. It covers legacy and Natural v1, RGB and DNS, both texture settings and bounded and extended output. All values below are peak absolute channel differences before timeline encoding.

| Comparison across 16 configurations | Measured peak |
|---|---:|
| Full chain vs split with matching calibration | 0 |
| Combined vs split with the captured source branch at amounts 0, 0.25, 0.5 and 0.75 | 0 |
| Negative contrast 1.2 and push +0.75, Print calibration left at 1 and 0, RGB bounded | 0.871674 |
| Same mismatch, RGB extended | 1.273516 |
| Same mismatch, DNS | 0 |

The half-mix comparison without a source branch differed in every configuration. The probe checks the CPU core and mirrors the wrapper's spatial order. It does not instantiate OFX controls, exercise Metal, validate Resolve node transport or certify other stock pairs. The calibration mismatch is deliberately measured as a diagnostic, without requiring future RGB engines to retain that error.
