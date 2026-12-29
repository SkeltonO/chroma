# 250D / 2383 reference

On a fresh Light, Studio or Lab node, choose **250D / 2383 reference** in Camera and Film. Feed it DaVinci Wide Gamut / Intermediate. It produces Rec.709 Gamma 2.4. Bypass any downstream display transform for this comparison. Keep the same upstream grade and data levels on both branches.

The button selects Vision3 5207 250D and Vision Color 2383. Natural v1 is on. Exposure, push, bleach, expansion and halation are zero, interlayer coupling and look amount are one, and printer points are 25 each. The fitted settings are −1.10 stops of output compensation, 1.25 contrast, 0.83 print saturation and 0.23 Natural highlight compression. Grain is unchanged. Switch it off for texture-free comparisons. Custom stock curves and unrelated trims on an existing node can affect the result.

## Scope

The fit uses seven Rec.709 signal luma percentiles and three RGB channel-span percentiles. It preserves CHROMA's colour model. One frame was used for fitting and three more from the same performance for validation. Across four 16-bit TIFF pairs, the mean absolute difference across those ten statistics fell from 0.07157 to 0.00894. This describes one scene and does not measure hue accuracy, physical film response or other stock pairs. The host comparison used a duplicated timeline and the installed Genesis 1.6.2 node. Its controls were identified from the supplied screenshot. Resolve scripting cannot confirm the individual plug-in values. CHROMA used its standalone CPU colour path with texture off.

## Compatibility

Fresh combined Light, Studio and Lab nodes start on DWG/Intermediate and 250D/2383 with Natural v1 and a Rec.709 Gamma 2.4 output. The [split pair](SPLIT_CALIBRATION.md) retains its 1.0.2 defaults. Negative hands developed density to Print without a display transform. Print receives that intermediate directly. The reference correction is opt-in. Light exposes the previously implicit expansion controls. For older Light grades, verify 0.18 midtone expansion, 0.08 chroma expansion and 1.08 contrast before comparing saved renders. Previous unconfigured nodes used 500T, sRGB input, Legacy output and halation on. Existing saved values take precedence.

The archived [Eastman 5294 high-speed negative](https://filmcolors.org/timeline-entry/1409/) is distinct from the newer Ektachrome reversal bearing the same number. The negative uses a log-speed interpolation of CHROMA's 250T and 500T models. It has no measured fit. The [Kodak chronology](https://www.kodak.com/en/motion/page/chronology-of-film/) supports the historical identity. Catalogue overlap with [Genesis](https://cullenkellycolor.com/genesis) does not confer vendor validation or include its proprietary curves.
