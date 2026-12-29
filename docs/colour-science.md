# Reading a digital negative

A colourist needs to know what a node receives. A log-encoded scene, a viewable scan of a negative and a set of dye densities can all look flat on a monitor. The same adjustment does a different job in each.

## Three workflows to distinguish

Three ways of handling the negative-to-print boundary produce different results:

| Workflow | What passes between stages | Consequence for CHROMA |
| --- | --- | --- |
| Combined node | One effect applies negative development, print and output in a single pass. | Simplest workflow; all stages share one stock pair and one set of controls. |
| Split pair | Negative writes density; Print reads it and applies print controls. | Negative and Print each expose their own stage. Use an uninterrupted float connection; a normal clamp loses everything below reference density. |
| CHROMA DNS | Negative writes signed log-density offsets relative to its own calibrated grey. Print interprets zero as that reference. | Use Digital Negative Space on both nodes. Monitor after Print to inspect the result. |

## What each control actually changes

1. **Conditioning changes exposure before capture.** CHROMA scales log exposure around a pivot. For a pivot of 0.18 and a 16-to-8 stop mapping, 0.72 starts two stops above grey and lands one stop above it at 0.36. Grey stays put. This mapping cannot recover a clipped source.

2. **Sensitivity, development and dye absorption are different curves.** Characteristic curves relate log exposure to developed density. Spectral sensitivity describes response to wavelength. Dye density describes the developed material's attenuation by wavelength. A red-sensitive layer produces cyan dye that preferentially absorbs red. Moving its sensitometric toe changes shadow response without redefining which wavelengths enter the layer.

3. **Density changes transmission exponentially.** For an ideal layer, transmission is 10 raised to minus density. Adding 0.30103 density halves light. Two layers add density, so two such changes pass one quarter as much light. A negative density *offset* below zero means greater transmission relative to grey, which is physically distinct from absolute negative absorption.

4. **Print exposure and projection have different effects.** In CHROMA, adding 12 points to each printer valve doubles print exposure before limiting. More exposed positive material develops denser and looks darker. Raising projector intensity instead brightens an already developed print. Test the sign with a grey card before judging colour. The 12-point convention belongs to CHROMA.

5. **Texture depends on its position.** Blur before a nonlinear curve differs from blur after it. Test a low-contrast sine sweep at several mean exposures with grain disabled. Measure modulation as the difference between peak and trough divided by their sum. Divide output modulation by input modulation, normalising against the low-frequency result. A hard edge alone mixes sharpness, halo and clipping.

## What can be inferred from three channels

The CIE observer reduces a spectrum to three tristimulus values. Many spectra therefore share the same colour for that observer. CHROMA uses a signed basis that can be combined with sensitivities ahead of time. A reconstructed RGB patch cannot establish how a real emulsion would respond to a narrow-band LED.

CHROMA integrates print transmission under CIE D65. Exact pixel agreement with another renderer would require compatible illuminants, media, stock measurements and display processing.

## Evidence and limits

The numerical examples above follow CHROMA's equations or the definition of optical density. No measurements of proprietary implementations or source-code equivalence are implied.
