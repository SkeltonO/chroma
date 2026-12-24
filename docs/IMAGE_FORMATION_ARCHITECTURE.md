# Image formation in the development build

Light, Studio and Lab expose different controls over the same film renderer. Negative and Print expose a boundary inside that renderer. Lens, Diffusion and Look Development can each run independently. The four decisions below should be made separately.

| Decision | Current implementation | Consequence |
| --- | --- | --- |
| Creative processing | Look Development, or Digital mode in the film effects | Look Development returns its chosen working encoding. Digital mode bypasses sensitometry but still uses the finishing pass. |
| Film model | Three-channel by default, optional Digital Negative Space (DNS) | DNS changes capture, the density reference and both transmission integrations. |
| Rendering version | Legacy by default, optional Natural v1 | Natural changes input range handling and the bounded output curve. It does not select a stock or enable DNS. |
| Delivery | Explicit timeline or display encoding, or Legacy routing | Encoding determines whether the host should supply a downstream display transform. See the [signal contract](COLOUR_MANAGEMENT_CONTRACT.md). |

## Native processing order

The entry point is [render in filmlab_ofx.cpp](../ofx/src/filmlab_ofx.cpp). Pixel functions below live in [filmlab_core.h](../ofx/src/filmlab_core.h).

1. Read the host frame and alpha. A selected chart replaces the image. Otherwise, decode RGB with the same input helper as [OFX cube export](../ofx/src/filmlab_cube.h). Fold monochrome stock to luma. Apply negative halation, optional wider light wrap and MTF before the per-pixel film filter and exposure controls. Consequently the exposure slider does not move an upstream halation threshold.
2. In `renderPixel`, multiply by filter gains, condition exposure around a pivot if ranges are active, then apply white balance and exposure in stops. This is also the source for a partial mix. Digital mode hands this signal to finishing. Scanned-negative input instead interprets a bounded code as density divided by four.
3. DNS first projects RGB onto three capture responses. Apply any capture response edit and use positive layer exposures for the log. The H&D curve uses log2 exposure relative to 0.18 plus layer offsets. The historical **Print contrast** control scales the negative slope. Push, fog, per-layer trims and master curve offsets modify the result. The solver in `calibrate` establishes the neutral reference separately from creative finishing.
4. Apply dye edits, interimage mixing, bleach, negative grain and midtone expansion. The negative-view mode uses base-10 transmission. The separate Negative effect instead returns developed density, subtracting calibrated mid-density only for DNS. Print starts here, without another camera transform.
5. In `printDevelopedDensity`, combine printer offsets and calibration in stops. A point contributes 1/12 stop relative to 25. The lamp model redistributes mean overflow, so it does not cap an equal increase to all three lights. The RGB path converts density to log2 transmission using −log2(10) times density. DNS integrates wavelength-dependent transmission before the log. Apply the print curve, edits, print interactions and independent print grain where enabled. Convert to print light with the calibrated gain. See [spectral limitations](SPECTRAL_CALIBRATION_REPORT.md).
6. In `finishFrame`, apply digital contrast when selected, diffusion, then independent print halation and MTF where eligible. Texture sync leaves the print texture off. In `projectPixel`, apply projector gains, print saturation, chroma expansion, blue/yellow balance, black adjustment and the selected display treatment. Blend on combined nodes, encode and restore alpha. Zero amount can still include input preparation. Bypass the node to compare with the original signal.

Developed density skips the finishing pass. The negative-view option also returns early and has its own output handling. A split pair cannot reproduce partial mixing without a separate source branch.

## Execution and scope

[Metal code generation](../tools/gen_metal.py) extracts shared C++ functions. OFX prepares pixels before GPU dispatch. Eligible frames of at least 65,536 pixels can use [metalPixels](../ofx/src/metal_pixel.mm). Projection can fuse when a later spatial pass is unnecessary. CPU rows handle unsupported or failed dispatches. [Blur acceleration](../ofx/src/filmlab_metal.mm) is selected independently. Frame copies, host conversion and spatial processing affect playback.

The [Python pipeline](../filmlab/pipeline.py) provides an RGB reference. It conditions input before negative spatial effects, unlike this native path. Compare colour with textures disabled first. The editor uses the Python preview and illustrative RGB projections. OFX DNS and generated film DCTLs have different capabilities. The [archived Premiere source](../premiere-archive/src/CHROMA.cpp) is kept for reference only, not built, tested or distributed. The Natural option does not establish equivalence between any of them.

[Core probes](../ofx/src/test_core.cpp) cover the display law, signed signals and combined versus split processing. [Pixel tests](../ofx/src/test_pixel.mm) exercise the GPU against CPU. These tests cannot determine viewer preference, the validity of a stock model or Resolve playback speed. The [stock inventory](STOCK_PROVENANCE_REPORT.md) records the separate evidence for film curves.
