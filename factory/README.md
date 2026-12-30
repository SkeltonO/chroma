# CHROMA factory looks

Studio and Lab share an append-only Factory Looks menu. The first 32 choices retain their saved positions. Each entry in [looks.json](looks.json) gives a working note, the source stock pair or still stock and the actual creative settings. The named preset supplies the stock selection only. All 34 looks are creative recipes. Slide Projector uses a negative and print pair, and Dye Theatre interprets a historical palette.

Technicolor Process III and IV follow the workflow presets in Studio and Lab. Fixed mode recalls the six-band two-colour or three-colour model. These are unverified interpretations. The stock pair provides a fallback when you switch back to normal processing. Photo translations carry creative adjustments only and cannot reproduce the dye model.

Start on a fresh combined node with one input decode and one output transform. Balance upstream and leave exposure at zero for the first comparison. Use Fixed with locks off to recall stock and Natural v1. Creative Only keeps the existing stock and rendering profile. Adjust Creative intensity before fine trims. Zero intensity leaves the selected stock active. Reset to factory restores full intensity and respects current locks. A stock lock also protects the print. The print lock alone allows the negative to change. Check the resulting pair because still stocks have no independent print.

For a split Negative and Print grade use the separate stage recipes. Stacking a combined factory look on developed density would apply film response again.

## Offline checks

Run `python3 tools/factory_smoke.py` after building. The probe uses FFmpeg for image I/O and native CPU code for sRGB decoding, monochrome folding, halation, film response, grain, diffusion and projection. The 14 guide illustrations include two software captures and previously graded images. These stress the pipeline but repeated grading can exaggerate skin colour and crush shadows.

Run `python3 tools/factory_smoke.py --gallery build/gallery-delta/previews` to render the portrait and street plates. Append `--dwg` followed by private DWG/Intermediate TIFF paths for additional footage. Open the generated index.html locally. The output uses sRGB, fixed grain seed, RGB film processing and pixel radii at thumbnail size. Check texture, faces and highlights again on ungraded footage at full resolution in Resolve. The gallery contains derived imagery and should stay outside distributions.
