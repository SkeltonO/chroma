# Natural v1 extras · 1.3.0 release candidate 1

The main OFX installer already contains the Natural v1 switch. These examples are optional. Back up your project before testing. The example stock pair is the existing modelled Vision3 500T and 2383. Grain and halation start off for colour evaluation.

- **Natural-v1.json**. Load this portable look in the updated FilmLab companion. An older reader may ignore the rendering field.
- **Natural-33.cube** and **Natural-65.cube**. Use one on sRGB input for sRGB output. Both sample the unit cube. Keep spatial processing separate. The 65-point version reduces interpolation error. Neither is calibrated for HDR or camera monitoring.
- **Natural-v1.dctl**. Supply linear Rec.709 RGB. Output is bounded display-linear Rec.709. Apply the target display encoding once. This is a subset of the film controls.
- **FilmLab_DNS_v1_Enter.dctl** and **FilmLab_DNS_v1_Exit.dctl**. Use only as a pair between DNS Negative and DNS Print. See DNS_GRADING_BRIDGE.md. This is an experimental grading coordinate conversion.

To test DCTLs or cubes, put the desired files in a separate subfolder inside the Resolve LUT directory and refresh the LUT list. Preserve the originals. The standalone DCTL and cubes are alternatives to the combined film effect. Stacking them will apply the look twice. DCTL arithmetic was checked outside Resolve. Validate actual compilation and output on your host before delivery.
