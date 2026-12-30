# Flagship 1.1.1 private development checkpoint

The production baseline remains macos-1.1.0-r2. Resolve 21.1 mapped the accepted OFX executable (SHA-256 719dbbd655192fbcc87d77ee971a27613acc75e8ff2babf639a77dc36b1a27c9). Owner acceptance applies only to that build.

## Native Premiere trial

Premiere 26.5.4 on Apple Silicon discovered the installed Grain trial (047078078305ab8a676e04c43d84f23ff2c1e4cc99e053ca8876ad26853e38c9). In build/CHROMA111QA.prproj a static 960×540 24 fps neutral source produced 120 distinct decoded greyscale frames in animated.mxf and one distinct frame over 120 in frozen.mxf. Freeze persisted after reopening. Switching it off reproduced the entire ordered animated hash list in CHROMA_QA.mxf. These local MXF results test temporal behaviour only.

The current sources supersede that trial. With AE_SDK pointing to Adobe's SDK Examples directory, run bash premiere/build.sh and bash premiere/studio.sh on an Apple Silicon Mac. Staged Grain adds explicit colour space and dependent controls. Studio shares CPU processing and can use CHROMA Metal on eligible frames. Both passed SDK callback tests only. Keep SDKs and project files private. Retest both bundles after a safe host restart. Preserve unsaved work.

## Coverage and limits

| Capability | Implemented and tested | Remaining |
|---|---|---|
| Colour reference | Six encoding grey sweep, maximum absolute error 2.575e-5. Seven rates × 120 frames against shared CPU | Matched camera exports, full dependent-domain audit |
| Record separation | Opt-in two and three record approximations alongside existing modes | Measured filter sensitivities and reference comparisons |
| Dye absorption and interaction | Six-band transmission model. CPU versus Metal maxima 1.20e-7 and 1.79e-7 on 127×81 fixture | Independent print measurements, reference control and rendering parity |
| Interface | Partial adaptive controls, Studio factory and element recipe callback trials | Live preset switching, keyframes, remaining effects, full UI coverage |
| Delivery | python3 tools/maintain.py quick, paid maintenance disabled | Native Adobe GPU validation, performance, full CI, supporting assets and installer |

[Reference capabilities](https://dec18studios.com/color-grading-tools/technicolordrt) informed the comparison. The demo failed strict signature verification and licence clearance was unavailable. It was never run. [FilmColors](https://filmcolors.org/timeline-entry/1300/), [historical process records](https://filmcolors.org/timeline-entry/1301/) and [patent literature](https://patents.google.com/patent/US2387914A/en) provide historical context. Record weights, curves and dye coefficients are estimates. Numerical agreement tests implementation consistency only. No historical calibration or commercial equivalence is established.
