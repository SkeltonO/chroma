# Colour management contract

This describes the development code, including the opt-in Natural v1 experiment. It targets SDR evaluation. No HDR output or reference display match has been established.

## Input and transport

Choose the signal arriving at the node. A camera clip converted by Resolve into a timeline space already carries the timeline encoding.

| OFX film input | Interpretation |
| --- | --- |
| sRGB (Rec.709), Scene-linear | Rec.709 primaries with sRGB decoding or linear values |
| ACEScct, DaVinci Intermediate without a gamut suffix | Historical transfer-only options with Rec.709 primaries |
| ACEScct / AP1, DaVinci Intermediate / Wide Gamut | Decode the log and apply the named primary conversion |
| LogC3 EI 800 / AWG3, S-Log3 / S-Gamut3.Cine, Log3G10 / REDWideGamutRGB | Decode and convert using the selected camera matrix |
| ACES2065-1 / AP0 | Linear AP0 converted with the native AP0 matrix |

The working coordinates are linear Rec.709, with 0.18 as the nominal grey reference. Retaining these coordinates preserves the existing matrix, luma and calibration conventions. A controlled comparison against AP1, DWG, XYZ and other bases remains open. Signed RGB describes a coordinate outside a basis triangle and can pass through matrix operations. It does not identify the spectrum of a light source.

[Native decoding](../ofx/src/filmlab_cube.h) allows signed named camera values before and after the matrix when DNS or Natural is on. Legacy RGB clamps those values at both boundaries. AP0 uses a separate signed transform. With Natural, optional exposure conditioning follows the magnitude of each component and restores its sign. The luminance-based gain uses unity for absolute luminance at or below 1e−8. Digital mode keeps input headroom. Layer exposure is floored at 1e−8 for the film logarithm. This floor, development and display compression can all lose information. A wide-gamut output cannot recover it.

## Output

| OFX film setting | Result |
| --- | --- |
| Legacy | Combined returns linear for Scene-linear input and otherwise sRGB. Split Print follows its legacy linear switch. Legacy routing retains the bounded finishing pass. |
| sRGB or Rec.709 Gamma 2.4 | Bounded linear light followed by the selected encoding. Gamma 2.4 uses a simple power law. |
| Explicit Linear Rec.709, ACEScct / AP1 or DaVinci Intermediate / Wide Gamut | DNS or Natural skips the final display shoulder. Original RGB processing retains bounded finishing. Log options convert primaries before encoding. |
| ACES2065-1 / AP0 | Extended linear transport. Earlier processing can still limit the signal. |
| Separate Negative | Unencoded float density, regardless of display choice. Use Print to interpret it. |

A print already carries the negative and positive film curves. Returning it in a timeline encoding does not reconstruct the photographed scene. Compare the print through a single known viewing transform before judging contrast.

## Natural v1 display model

This is an artistic mapping implemented in [naturalDisplay](../ofx/src/filmlab_core.h) and [natural_display](../filmlab/pipeline.py). It replaces the legacy highlight softness control on bounded output. For Rec.709 linear luminance Y = 0.2126 R + 0.7152 G + 0.0722 B, map nonpositive Y to black. Leave positive Y through 0.18 unchanged. Above 0.18 use

```
t = Y − 0.18
M = 0.18 + 0.82 t / (0.82 + t)
```

Scale RGB by M/Y. Shorten the vector from neutral (M, M, M) towards this colour by the largest common factor in [0, 1] that fits the unit cube. This preserves mapped linear luminance before mixing, within rounding. It does not guarantee constant perceptual hue. The join has unit slope, and input white at 1 maps to 0.59. Check that substantial change on real footage. This model has no peak-nit or viewing-surround calibration.

## Resolve recipes to validate

- **Unmanaged YRGB, direct SDR.** Select the actual input encoding on a combined effect and Rec.709 Gamma 2.4 output. Do not append another display rendering transform. When the source is unsupported, first convert to a known film input.
- **Managed DWG timeline.** Use DaVinci Intermediate / Wide Gamut at both ends. Keep the project display transform. If working manually in YRGB, supply the timeline conversion upstream and the intended viewing transform downstream.
- **ACEScct timeline.** Use ACEScct / AP1 at both ends. Keep the project’s ACES output transform. Use AP0 only at a genuine linear AP0 boundary.
- **Split.** Match stock pair, calibration, rendering version and DNS. Connect Negative directly to Print in float. Keep ordinary RGB operations before Negative or after Print. The optional [DNS bridge](DNS_GRADING_BRIDGE.md) changes signed density coordinates only. Disable diagnostics before output.
- **Lens, Diffusion and Look Development.** Match each effect’s working encoding to adjacent nodes. Check stacked diffusion, grain and halation before enabling another texture stage.

The Python look field is `"rendering": "natural-v1"`. Missing values select legacy behaviour. Use an explicit Python output when testing extended linear or log delivery. The native AP0 option and the DNS film model are outside this Python RGB contract. Test 32-bit floating-point paths before relying on signed interchange. Integer intermediates and monitoring LUTs may discard excursions.
