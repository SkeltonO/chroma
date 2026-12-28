# CHROMA QA7 private preview

Open **CHROMA QA7 Start** in Resolve on the test Mac. For a fresh copy, close the active project, then run **New QA7 Project.command** from the extracted preview beside Ready 1080.drp. Choose a new project name. Manual fallback is Import Project in Resolve. The launcher needs Resolve local scripting and Python 3.

The starter uses the full clip stack at 1920 × 1080, 24 fps. Keep the chart clip as a reference. Add media to the existing timeline and apply a foundation to the new shot. Relink the included test movie if the chart is offline. Set camera normalization yourself. A neutral IDT does not convert log footage.

## Working order

1. IDT handles camera input and gamut. PRIMARY handles shot balance. COLOUR holds density, hue, complexion, separation and chroma.
2. SHAPING contains parallel branches. In local grades, QT Skin Compressor v1.0 handles skin, Contour 2.1.6 handles subject contrast, and QT Color Compressor v1.0 handles background colour. Draw and track masks as needed. After the mixer, spektrafilm lens 0.4.1 precedes MONO Edge Blur v2.0. These controls start disabled. Film Match and PhotoChemist are excluded.
3. CHARACTER carries the saved CHROMA look. FINISH holds shot trims and inspection. All added DCTLs use Resolve FX DCTL nodes. Check each tool's domain before enabling it. Scene-linear Rec.709 tools need conversion around them when working in DWG/Intermediate. Avoid duplicate lens, texture or display processing.
4. Use 01 FOUNDATIONS for whole clips in the starter. The 02 FILM STOCKS candidates are single-stage scene-linear Rec.709 in and out. Use Apply Active Layer on CHARACTER with matching input and output conversions. Do not stack them over a second film response. Use 03 UTILITIES for individual layers. The split utility is an alternative film chain.

## Other templates

Projects contains 512 × 288 chart demonstrations. Default places Studio Natural on the timeline. Master places it on the clip. Group places it in Group Post-Clip with camera normalization in Group Pre-Clip. Camera A and B use the same chart. Local versions include the extra shaping effects. Use the DRPs to preserve timeline and group structure. Workflow clip stills alone cannot transfer those settings. Use the Gallery directory for CHROMA-only grades and Local for optional replacements.

## Validation and rollback

Resolve 21.1 hosted QA6 1.0.3 for these tests. The QA7 UI build remains staged. No production installer is enabled. The 12 local and 12 portable masters matched their own QA6 reference charts after DRX reimport. All 45 stock candidates repeated their own exports. The 44 with older reference frames have pixel differences. Three-strip lacked a paired reference. Camera originals, full-resolution delivery, mixed lighting, licensing beyond the owner's confirmation and live QA7 UI regression remain unverified.

Keep the working QA6 installation and both DCTL locations unchanged. The preview contains 54 CHROMA tools. Its DCTL inventory lists 197 retirement candidates still present on the Mac. Existing projects may refer to them. No third-party binaries are supplied. To revert, reopen the original project and leave the new test projects unused. Local backup at build/qa7/backup includes the original plugin, DCTLs, Gallery pairs and Reference.drp. If later restoration is needed, quit Resolve, restore only matching missing originals from backup/dctl to the user Resolve LUT folder and the same files with ZZ_CHROMA_ prefixes to the system Resolve LUT folder. Verify hashes against dctl.csv and restart Resolve.
