# Resolve validation guide

This is a test plan. Production approval requires actual host renders and human review. Keep the production bundle and original projects untouched. Use a separately authorised test host or isolated environment with one build of each OFX identifier visible. Two bundles with the same identifiers make attribution ambiguous. Record the resolved bundle path, hash, Resolve version, OS, GPU, timeline, proxy state, data levels and cache settings.

## Choose a signal path

These recipes assume **Natural v1** on the film nodes. Its extended outputs bypass the SDR shoulder. The film negative and print still change tone and colour. Use one explicit viewing path. Match the actual node input, which may already have passed through a project input transform. See [the OFX menus](../ofx/src/filmlab_ofx.cpp).

| Project | Node sequence for a test copy | Check |
| --- | --- | --- |
| Unmanaged DaVinci YRGB, camera input | Named camera input on a combined Light, Studio or Lab node → Rec.709 Gamma 2.4 output → calibrated SDR monitor. | No extra display CST, automatic output transform or grading LUT. Verify file tags separately. |
| Unmanaged YRGB, DWG timeline by explicit nodes | Camera CST to DaVinci Wide Gamut / Intermediate → CHROMA set to DaVinci Intermediate / Wide Gamut on both ends → a single documented DWG-to-display transform. | Record tone and gamut options on both CSTs. Avoid a second camera decode. |
| Resolve Colour Managed, DWG/Intermediate | Tag each source correctly. Set the timeline to DWG/Intermediate. Match both CHROMA menus to DaVinci Intermediate / Wide Gamut. Let the project handle display output. | Compare with the unmanaged recipe after matching mappings. The shorter DaVinci Intermediate menu entry assumes Rec.709 primaries. |
| ACEScct timeline | Appropriate project IDT → ACEScct / AP1 input and output → project output transform. | The short ACEScct input assumes Rec.709 primaries. Confirm node space before selecting AP1. |
| ACES2065-1 interchange or linear test | Supply actual ACES2065-1 / AP0 or linear Rec.709. Select the matching explicit output and transform once for viewing. | A linear or AP0 encoding alone supplies no display rendering. Check signed values before the display transform. |

When adding Lens, Diffusion or Look Development before film, match their input and return spaces. Use an explicit upstream conversion if a source encoding is unavailable. In split mode set Negative → Print at full strength with matching Natural and DNS states. Keep the link float and free of input or display transforms. For DNS grading follow the [paired recipe](DNS_GRADING_BRIDGE.md). For legacy split processing copy matching negative calibration into Print. Compare the same texture seeds and sync settings.

## Test procedure

1. Establish the old reference in a duplicate project. Export full-range float EXRs where supported and keep source and output metadata. Confirm range with black, grey and white patches. Do not assume Auto correctly interprets FFV1 MOV. Avoid 14-bit FFV1 for this check.
2. Start with 5219 and 2383. Disable grain, halation, light wrap, diffusion and sharpening. Render a neutral wedge from −12 through +12 stops around 0.18, gradients, signed colours, RGB and CMY, super-whites and an authorised colour chart. Capture before and after the downstream display stage. Log finite counts, clipping, neutral drift, local slope, hue and chroma at matched lightness. Account for the chosen display transfer before interpreting scope values.
3. Compare combined against split, DNS off then on, Natural off then on, and the identity bridge when DNS is on. Include partial amount separately on the combined effect. Check activation, bypass, reset, undo and preset loading. Use the same frame and full render resolution. Measure signed density before Print separately from viewed pixels.
4. Restore texture one stage at a time. Check edge impulses, slanted edges, sine patterns, flat fields, fabric and specular highlights at HD and UHD. Test paused repeats and consecutive frames. Inspect frame borders, grain motion, transparent edges and independent print texture.
5. Record CPU fallback and Metal separately when identifiable. Measure cold and warmed playback, 10-minute sustained runs, peak memory pressure, dropped frames, export duration and multi-node throughput. Keep caches disabled for timing. Then enable caching, change a parameter, invalidate and verify fresh output. Save, quit, reopen and re-export. Compare cached and fresh renders at matching precision.
6. Turn Reference chart to Off. Disable all Look Development plots, strips and Highlight Mode. Confirm overlays are absent in the **exported file**. Compare old and newly exported cubes on asymmetric patches and off-grid samples. Preserve the original LUTs.
7. Compare authorised reference renders in separate default, grey-matched, tone-matched and matched-lightness sets. Record edition and locked texture settings. Include diverse skin, daylight, tungsten, mixed lighting, saturated LEDs, flash, dark interiors, night and bright exteriors. Keep footage local. Randomise labels, record the key privately and score naturalness, dimensionality, skin, separation, shadows, highlights, coherence and grading latitude before revealing labels.

## Release gate

Attach hashes, settings, frame numbers, errors, crops, waveform captures, reviewer and pass or fail to each case. Missing renders remain pending. Unexpected legacy drift, nonfinite values, lost signed transport, stale cache, broken reopen or diagnostic contamination block acceptance. Apply the documented numerical budget for each domain and render precision. Establish any missing budget from baseline repeatability before inspecting candidate scores. Require human approval before changing defaults. SDR review provides no HDR certification.

## Film Elements review

Open **CHROMA FE Creative Review 1229** in Resolve. Use the Edit timeline at 100% viewer zoom with proxy scaling off. Step between markers.

- **01–04** show the clean ramp, grain and amplified residual, three patch residuals, then a camera reference and grain version. Judge the normal images for texture. The 8× residual exaggerates differences deliberately.
- **05–14** show Studio recipes. **15–24** show Lab in the same order. Compare clips ten positions apart. Optical Only follows Contemporary Film Scan and retains the current grain controls.
- These are baked previews. For the live check, use an ungraded copy of the source on a separate QA timeline. Add Studio or Lab, leave the texture lock off and choose Film Elements entries under Factory Looks & Presets. Step through each recipe. Change a control, reselect the recipe to restore its mapping, then toggle Enable Film Elements. Compare optical-only results with grain already enabled. Save, close and reopen to check the controls and image. Repeat with the other descriptor. Avoid stacking effects on the baked previews.

Record separate decisions for grain distribution and Studio/Lab appearance. See the [candidate evidence](releases/creative-closure.md).
