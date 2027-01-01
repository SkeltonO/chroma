# CHROMA 1.2.0 Premiere

Light and Lab include the process context, range controls and Look Amount. Counts include the source layer.

## Historical 1.1.1 checkpoint

The production baseline remains macos-1.1.0-r2. Resolve 21.1 mapped the accepted OFX executable (SHA-256 719dbbd655192fbcc87d77ee971a27613acc75e8ff2babf639a77dc36b1a27c9). Owner acceptance applies only to that build.

## Native Premiere trial

Premiere 26.5.4 on Apple Silicon discovered the installed Grain trial (047078078305ab8a676e04c43d84f23ff2c1e4cc99e053ca8876ad26853e38c9). In build/CHROMA111QA.prproj a static 960×540 24 fps neutral source produced 120 distinct decoded greyscale frames in animated.mxf and one distinct frame over 120 in frozen.mxf. Freeze persisted after reopening. Switching it off reproduced the entire ordered animated hash list in CHROMA_QA.mxf. These local MXF results test temporal behaviour only.

The current sources supersede that trial. With AE_SDK pointing to Adobe's SDK Examples directory, run bash premiere/build.sh and bash premiere/studio.sh on an Apple Silicon Mac. Staged Grain adds explicit colour space and dependent controls. Studio shares CPU processing and can use CHROMA Metal on eligible frames. Both passed SDK callback tests. Keep SDKs and project files private.

## Installed candidate 6543765

Premiere 26.5.4 mapped both ad hoc signed bundles from the user MediaCore folder. The prior Grain bundle is preserved under build/before-studio. Installed executable SHA-256 values follow.

- Grain d8983681ec19fce9575589703d6b6915d868ca376a867eb93ef390449a1a4a68
- Studio 5bec110b1b869b0bb8fb6f10be1872ba0488f500eb998536c5944cbd62e14a4d

In build/FlagshipTest.prproj, CHROMA_QA_1.mxf and CHROMA_QA_2.mxf matched every decoded grey16le frame hash from the earlier animated and frozen trials respectively. Stacking Studio with Photochemical cinema / Arc Light and Film Elements / 35mm Cinema after frozen Grain produced 120 distinct frames in CHROMA_QA_3.mxf. After saving, closing and reopening, CHROMA_QA_4.mxf reproduced all 120 hashes in order. This is one SDR synthetic sequence. It does not establish RGB parity, GPU execution, camera performance or complete preset coverage.

## Coverage and limits

| Capability | Implemented and tested | Remaining |
|---|---|---|
| Colour reference | Six encoding grey sweep, maximum absolute error 2.575e-5. Seven rates × 120 frames against shared CPU | Matched camera exports, full dependent-domain audit |
| Record separation | Opt-in two and three record approximations alongside existing modes | Measured filter sensitivities and reference comparisons |
| Dye absorption and interaction | Six-band transmission model. CPU versus Metal maxima 1.20e-7 and 1.79e-7 on 127×81 fixture | Independent print measurements, reference control and rendering parity |
| Interface | Partial adaptive controls, Studio factory and element recipe callback trials, Light/Lab Look Amount, preset serialization layer (host integration pending) | Remaining presets (host wiring), keyframes, remaining effects, full UI coverage |
| Delivery | python3 tools/maintain.py quick, paid maintenance disabled | Native Adobe GPU validation, performance, full CI, supporting assets and installer |

[Reference capabilities](https://dec18studios.com/color-grading-tools/technicolordrt) informed the comparison. The demo failed strict signature verification and licence clearance was unavailable. It was never run. [FilmColors](https://filmcolors.org/timeline-entry/1300/), [historical process records](https://filmcolors.org/timeline-entry/1301/) and [patent literature](https://patents.google.com/patent/US2387914A/en) provide historical context. Record weights, curves and dye coefficients are estimates. Numerical agreement tests implementation consistency only. No historical calibration or commercial equivalence is established.

## Additional private checks on the installed candidate

Decoded all six prior MXFs to gbrp16le with FFmpeg framehash SHA-256. All
120 ordered RGB hashes matched for each pair (animated vs QA 1, frozen vs
QA 2, stack QA 3 vs reopened QA 4). Unique counts were 120, 1 and 120.

After staging Studio, run `bash premiere/camera_reference.sh <HD-DWG-movies...>`.
On the first frames of nine local QA7 DWG/Intermediate exports, five Studio
processes each, maximum absolute encoded RGB difference between the staged
SDK callback and shared CPU Grade was 2.683e-7 or less. Metal logged a film
kernel per movie. This does not establish acceleration of every process or
agreement between host colour pipelines.

The SDK harness accepts `--bench` after the executable path. M1 Pro medians
in ms for five warm callbacks at HD and UHD respectively were Grain 28.64
and 100.38, Studio default 14.28 and 42.24, Studio with factory and elements
100.86 and 395.94. These synthetic callbacks exclude host overhead.

## Private ten-effect staging

Run `bash premiere/build.sh`, `bash premiere/studio.sh`, then
`bash premiere/stages.sh` and `python3 tools/verify_premiere.py`.
The eight additions use CPU processing and a subset of OFX controls. Their
SDK tests cover parameter changes, float frames, alpha and bypass. Negative
followed by Print matched Light exactly on a synthetic 32×16 frame for
167 film selections × 27 print selections × six spaces. Stocks that do
not take a print use their fixed pairing. This tests internal consistency.

`python3 -m unittest tests.test_premiere_frame tests.test_premiere_contract`
runs offline: the CPU frame boundary test and the preset serialization
contract test. Neither requires an Adobe installation.


Rebuilt Grain and Studio differ from the installed trial. The camera check
again measured peak 2.683e-7 or less over 45 comparisons. During concurrent
testing the staged callback medians were 29.43/110.67 ms for Grain,
14.92/47.10 for Studio and 139.15/408.03 for Studio with factory and elements
(HD/UHD). Live validation, full controls and performance acceptance remain open.

## 1.1.1 expanded trial, 30 December

Premiere 26.5.4 mapped all ten binaries. Studio now exposes 67 controls,
including 40 Film Elements controls. Light, Lab, Look Development and Negative
Space gained 83 controls combined. The split SDK matrix passed again.
The Studio Metal capture path matched the former implementation on ten
synthetic recipes. With Arc Light and 35mm Cinema the SDK medians fell from
139.15 to 23.62 ms HD and 408.03 to 92.40 ms UHD. Default Studio took
14.54 and 43.92 ms. These are five warm callbacks, not playback rates.

In the separate Controls111 project, Arc Light with Clean 35mm gave 120
distinct RGB frame hashes, identical in sequence after reopening (QA 6/7).
Arc Light with 35mm Cinema (QA 8) differed from the earlier QA 4 export
(38.10 dB average PSNR). The saved source project changed after QA 4.
With frozen Grain restored before Studio, QA 28 matched all 120 decoded
RGB frames of QA 4. Grain alone matched QA 2 in all 120 frames (QA 29).

On 31 December, Premiere 2026 exported 120 frames per process with nonzero
exposure, contrast, record and transfer trims. Lab matched Negative followed
by Print exactly for Process III (QA 24/30) and Process IV (QA 26/31).
The XML fixture lists the effects in reverse of their visible execution order.
Selecting III disabled Record 3 and selecting IV enabled it again. After
reopening a saved copy, Record 1 animated from +0.24 to +0.75 stops across
frames 5–38 with 34 distinct exported frames and constant endpoints (QA 32).
These were grey fixtures. Camera comparisons used the compiled SDK callbacks.

Run `python3 -m tools.premiere_trial --install` only for a private trial with
Premiere closed. Keep the printed recovery directory. Use
`python3 -m tools.premiere_trial --restore "<recovery directory>"` with
Premiere closed to restore the previous set. Local rollback was exercised
in a temporary MediaCore copy. The approved Resolve installation remains 1.1.0.

## Staged process controls, 30 December

Studio, Light and Lab expose two estimated strip processes and two modelled
dye transfers. Record exposures, transfer density and transfer chroma follow
the existing controls so their saved IDs stay intact. Studio's first process
choice follows the factory look, falling back to stock development. Explicit
process choices take precedence. For split development, select the
same process on Negative and Print. The default uses matching stock and
paper selections. Process III and IV exchange raw record densities. Adjust
exposure, contrast and record stops on Negative, then transfer density and
chroma on Print. Keep the intermediate signal in float without a colour
transform between effects.

All ten staged bundles passed the SDK callback harness. The simulated UI
switched between stock, two-record and three-record controls. Both new
Studio factory looks matched explicit process selections. Light and Lab
responded to each enabled transfer trim, ignored the third record for
two-record processes and restored the stock baseline. All 27,054 stock comparisons matched.
The 24 split Process III and IV comparisons against Light had zero peak
RGB error across six encodings and two trim settings. Premiere UI refresh, keyframing and
saved-project compatibility still need a live host check for this revision.

## Transfer controls

Process III and IV are estimated models. Studio, Light and Lab support
record exposure trims in stops, transfer density in log10 units and
transfer chroma. Process III uses two records. The third trim is inactive.
Studio supports 34 factory selections. Existing indices remain fixed.

For split processing, select the same transfer process on Negative and
Print. Place Negative first. The connection carries matrix densities.
Avoid tone curves, colour transforms or clamping between the two effects.
The ordinary negative and print chain remains the default. Adobe SDK
tests cover all 27,054 ordinary selections and 24 transfer comparisons.

## Appended range, pivot and split saturation controls, 31 December

Commit 6b5fa8b appends controls after the existing ones so saved parameter
positions remain fixed. Light, Lab, Negative and Studio add four controls:

- Scene range (stops): 0–20, default 0 (`inputRange`)
- Stock range (stops): 0–14, default 0 (`targetRange`)
- Rescale pivot (linear): 0.01–1, default 0.18 (`conditionPivot`)
- Saturation awareness: 0–1, default 1 (`saturationAware`)

They follow Transfer chroma on Light, Lab and Studio, and Record 3 on Negative.
Print does not receive them. Both ranges are active only above zero; Rescale
pivot and Saturation awareness are disabled until both ranges are greater than
zero. When enabled, the ranges condition exposure before the film chain.

Look Development adds three split saturation controls after Highlights B:
Split sat strength (0–2, default 1; `splitSatGain`), Split sat pivot (0–1,
default 0.5; `splitSatPivot`) and Split sat lo vs hi (0–1, default 0.5;
`splitSatLoHi`).

The SDK callback harness now expects these parameter counts including the input
layer: Light 52, Lab 92, Negative 20, Print 13 (unchanged), Look Development 61
and Studio 77 (76 controls). Light and Lab each gained appended controls
after the existing range trims:

- Look amount (0–1, default 1; `lookAmount`): blends the processed result
  back over the source. Always active, never greyed by process mode.
- Midtone expansion (0–1, default 0.18; `midtoneExpansion`)
- Chroma expansion (0–1, default 0.08; `chromaExpansion`)
- MTF pressure (0–3, default 1.0; `mtfPressure`)
- Light wrap amount (0–1.5, default 0.25; `lightWrapAmount`)
- Light wrap radius (0–120, default 28; `lightWrapRadius`)
- Light wrap threshold (0–2, default 0.55; `lightWrapThreshold`)
- Light wrap colour R/G/B (0–2, defaults 1.0/0.85/0.65; `lightWrapColour`)

Lab only additionally gained:

- Layer speed R/G/B (-1–1, default 0; `layerSpeed`)
- Layer gamma R/G/B (0.5–1.6, default 1; `layerGamma`)
- Halation weights R/G/B (0–2, defaults 1.0/0.55/0.25; `halationWeights`)
- Print halation weights R/G/B (0–2, defaults 1.0/0.55/0.25; `prtHalationWeights`)
- Print grain density (0–2, default 1; `prtGrainDensity`)
- Print grain colour (0–1, default 0.35; `prtGrainColour`)
- Anti-halation (0–1, default 0; `antiHalation`)
- Highlight softness (0–1, default 0.35; `highlightSoftness`)
- Projector power (0–2, default 1; `projectorPower`)
- Projector R/G/B (0–2, default 1; `projectorLight`)
- Output black (-0.2–0.2, default 0; `outputBlack`)
- Developer competition (0–2, default 0; `developerCompetition`)
- Bleach bias R/G/B (0–2, default 1; `bleachBias`)

The regressions in test_stages.cpp and test_bundle.cpp are SDK verification
only: they dlopen the compiled bundles, drive EffectMain with synthetic frames
and a simulated parameter-UI suite, and check range gating, baseline
restoration, pivot/strength response, Look Development's three split
saturation controls across six buffer spaces, Studio's 77-parameter layout,
and Light/Lab Look Amount blending. They do not involve an Adobe Premiere
host. Live host UI refresh, keyframing, frame rendering and saved-project
compatibility for these appended controls remain unverified in Premiere.

## Preset / persistence serialization

`premiere/preset.h` implements a host-independent, testable serialization
layer for saved preset / load / save parameter round-trip:

- every parameter is serialized by position ID and value, regardless of
  whether it is currently adaptive/greyed, so saved values are never dropped
- a version header (kPresetVersion=1) lets older projects load with defaults
  for newly appended controls; unknown-version buffers are rejected
- little-endian binary layout: [version u32][count u32][entries...],
  each entry [id i32][type i32][value f64]
- `tests/test_premiere_contract.py` compiles and runs
  `premiere/test_preset.cpp`, covering round-trip equality, empty presets,
  version-mismatch rejection, truncation rejection, non-finite rejection,
  greyed-control value preservation, and saved-project compatibility (an
  older buffer without the Look Amount entry loads cleanly)

The Adobe host's own project-file persistence (reading/writing PF_ParamDef
values through the host's parameter suite) cannot be exercised without an
installed Premiere and remains host-only. The serialization layer mirrors
that contract so it is ready to wire into the host when the integration is
done.


## Private archive packaging

`python3 tools/package_premiere.py [archive]` (or `-o/--output`) packages the ten
already-staged bundles from `build/premiere` (Grain, Studio) and `build/stages`
(Light, Lab, Negative, Print, Negative Space, Look Development, Lens,
Diffusion). The default output is
`build/private-111/CHROMA-1.1.1-Premiere-arm64.zip`; `--stage` and `--stages`
override the source directories.

Before writing, it runs verify_premiere's inventory and bundle checks, requires
exactly the four expected files per bundle, rejects symlinks, unexpected files
and duplicate executable content, and records staged binary hashes. It writes
entries in sorted order with fixed timestamps and fixed Unix modes, then extracts
the temporary archive and re-verifies file set, permissions, path safety, bundle
metadata, code signatures and binary hashes against the staged digests before
atomically replacing the output. This
is local archive integrity verification only: it does not build the bundles,
install them, run Premiere, or establish publisher identity, notarization or
host acceptance.
