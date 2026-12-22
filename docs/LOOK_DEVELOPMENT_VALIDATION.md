# Look Development validation

## Split Sat Mask

The 1.2.2 implementation at public commit 4d16cb3 previewed source chroma before Master Sat and hue rotation. The split grade used chroma after both. In a standalone C++17 reproduction with linear red (1, 0, 0), Master Sat 0, Split strength 0.8, Sat Mask +1, Highlight Mode on and other settings at defaults, the old preview gave 1. The corrected preview gives 0. Desaturation leaves a neutral pixel with zero selection.

In [applyLookDev](../ofx/src/filmlab_lookdev.h), the preview and gain now use one selection value. Only the split preview changes. The grade keeps the existing order and all identifiers. The displayed weight describes Sat Mask alone. Split Balance, tonal windows and strength still modulate the final tint. If more than one highlight is enabled, saturation precedes density, hue and split in that order. [OFX render](../ofx/src/filmlab_lookdev_ofx.h) encodes the result back to the chosen signal. A half-weight mask can therefore differ from code value 0.5. Cube export clears masks. **Turn off Highlight Mode and chart previews before rendering footage.**

## Evidence

Run `python3 -B -m unittest discover -s tests -p test_image_controls.py`. The [native regression](../ofx/src/test_image_controls.cpp) passed 48 combinations of saturation, rotation, inversion and mask amount. It compares the actual grade with an unmasked split scaled by preview weight, with absolute RGB tolerance 0.000002 for float rounding. It separately checks the desaturated red endpoint, achromatic mask and bounds. The existing [control tests](../ofx/src/test_controls.cpp) passed in a standalone C++17 build.

## Interpretation and remaining checks

The tone curve uses a common linear Rec.709 luma gain with optional per-channel blending. Tonal masks therefore move when upstream exposure or contrast changes. Selective saturation and hue sample RGB sectors before rotation. Selective density samples after rotation and adjusts common gain in stops. This is creative density. It has no optical density units. Hue Focus attenuates the selective rotation near neutral. It does not attenuate the corresponding saturation trim.

Pending host checks include module bypass and reset on animated controls, preview overlays on cached exports, signed colour-space round trips, and comparing plate results at matched lightness. Sweep RGB sector ties and near-neutral chroma at multiple exposures before adjusting sector widths. No comparative Contour or MONONODES accuracy claim follows from these tests.
