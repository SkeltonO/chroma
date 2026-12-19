# The other tools on this machine

FilmLab is not the only film tool installed. This file records what the others
are, what they do that we do not, and what we deliberately did **not** copy.
Reference, not endorsement.

## SpektraFilm

Four separate bundles under `/Library/OFX/Plugins`:

```
spektrafilm.ofx.bundle          the main renderer
spektrafilm_lens.ofx.bundle     lens character
spektrafilm_diffuse.ofx.bundle  diffusion / mist
spektrafilm_flow.ofx.bundle     motion
```

Four plugins for one look is exactly the split FilmLab exists to undo — one
plugin, one node, the whole chain.

What is inside the main bundle, from its own resources:

```
SpektraHanatos2025Spectra.f32          spectral basis, 2025 Hanatos dataset
SpektraSpectralUpsampling.f32          RGB -> spectrum
SpektraOutputGamutCompression.f32      wide gamut -> display
SpektraFilm.metallib                   GPU kernels
manual.pdf                             shipped manual
```

That is a genuinely spectral renderer: it upsamples RGB into a spectrum, works
there, and compresses the result back into the output gamut. It also ships a
per-camera-log input list (ACEScct, ACEScc, ARRI LogC3/LogC4, ADX10/ADX16, and
the rest).

**What we take from it**

- *Output gamut compression.* We implemented the same idea from a different
  direction: `soft_highlight()` rolls saturated highlights toward their own
  luminance instead of clipping, because a hard clip shifts hue.
- *The dispatch by function* — lens, diffusion and motion are separate physical
  effects, not one slider. We had halation but not diffusion proper: 3.8.0 adds
  **optical diffusion** (a wide neutral blur mixed back in, which lifts the
  blacks and softens local contrast, with no colour of its own), on the film
  path and the digital path alike. Lens character and motion are still absent,
  and motion is temporal anyway.

**What we do not take**

- The spectral core. We have no per-dye spectral data: the datasheets publish
  combined neutral density, not cyan/magenta/yellow absorption curves. Building
  a 43-band model on invented spectra would be precision without accuracy. The
  moment real per-dye data exists, this becomes worth doing.

## Contour

`com.cullenkellycolor.Contour`, version 2.1.6, by Cullen Kelly Color. Billed as
an "advanced look dev plugin". Its own strings give the control set:

```
Black Point
Blue vs Yellow
Curve Start   Curve End
Density
CHANNEL   CURVE
Diagnostics
DaVinci Intermediate / ACEScct
```

So it is a curve tool: per-channel curves with a density axis, a black point, a
blue-versus-yellow balance axis, and a diagnostics view. Not a film chain — a
look-development surface that sits around one.

**What we take from it**

- *Black point* as a first-class control. We had it as `screen base` (print base
  density); it is now also an explicit output black point, because that is how
  people reach for it.
- *A blue-versus-yellow axis.* It is a single, legible control that moves the
  whole image along the axis colourists actually judge white balance on. We
  added `Blue vs yellow` on the Print page rather than a three-channel gain.
- *Diagnostics as a mode, not a node.* Our Processing Mode already shows the
  scanned negative; that is the same instinct.

**What we do not take**

- Freehand per-channel curve drawing. `filmlab.fit` solves the curve from
  measured data instead, which is slower to author and harder to get wrong.

## Contour v2.1.6 — read from the installed bundle, 2026-11-06

`/Library/OFX/Plugins/Contour.ofx.bundle`, 4.2 MB, **arm64 only**, version 2.1.6
by Cullen Kelly Color. Unlike the other references this one ships its own Metal
shader **source as readable text inside the binary**, comments included, so the
question "what does this control do" can be answered from the artifact rather
than from its marketing.

**The control set**, from its labels: Curve Start, Curve End, Pivot,
Toe Length, Toe Strength, Shoulder Length, Shoulder Strength, Black Point,
Blue vs Yellow, Density, Channel, Curve, Diagnostics, Output, and an input
selector offering DaVinci Intermediate and ACEScct.

**What the source shows about how they work** (behaviour, in plain terms):

- **Curve Start / Curve End** are the curve's black and white points: the input
  is mapped from that window into 0..1 before the curve runs (their comments say
  "Map 0-1 space to curve's black/white point space"). So they are a levels-style
  window, not a contrast control.
- **Pivot** is where the S-curve hinges; toe and shoulder are placed **relative
  to the pivot**, not to the frame edges — the toe centre is interpolated from
  curve start toward the pivot, the shoulder centre from the pivot toward curve
  end.
- **Toe Strength / Shoulder Strength** shape the ends, and they are **coupled to
  Contrast**: their code clamps how far the ceiling and floor may move by a
  fraction of contrast and scales shoulder strength by `(contrast - 0.5) * 2`,
  so at contrast 1 the shoulder is unchanged and it fades out as contrast falls.
  Their toe/shoulder also carry a "subtractive" mode that offsets all three
  channels together when one would leave 0..1.
- **Density** is **not** a global density: it is six hue-bell bands (red,
  magenta, blue, cyan, green, yellow) each with a width and a weight, applied as
  a gain. A colour-density tool, not a film-density one.
- **Diagnostics** is a display mode, the same instinct as our processing modes.
- **Input selector**: DaVinci Intermediate / ACEScct, i.e. it decodes a log
  timeline itself rather than requiring a node before it.

**Adopted in 3.3.0**: the input selector. Our plugin now takes sRGB,
scene-linear, **ACEScct** or **DaVinci Intermediate** and decodes in the plugin,
so a log timeline needs no CST node. The decode maths is not theirs: ACEScct is
ACES S-2016-001 and DaVinci Intermediate is Blackmagic's published pair, checked
against the `MONO-RGB-Split-Tone` DCTL already in this machine's Resolve LUT
folder (`a=0.0075, b=7, c=0.07329248, m=10.44426855`).

**Read but not adopted**: Curve Start/End, Pivot, and Toe/Shoulder shaping. Our
tone comes from the stock's fitted H&D curve and its own toe and shoulder, and a
second display-side S-curve would be a duplicate contrast stage with its own
pivot — a design decision, not an oversight. Per-hue Density is a colour tool we
may want later; it is recorded here as a candidate.

**What this does not give us**: their *rendered* colour. Same limit as Genesis
and PhotoChemist - no host, no frame - so their maths is understood, not
certified against ours.

## How they fit together

Typical look development on this machine is Contour for the curve, SpektraFilm
for the spectral film look, and separate tools for lens and diffusion. FilmLab
is meant to be the single node that covers the film chain: negative, print,
development, halation, grain, MTF and projection, with the measured stock data
baked in.

What it cannot replace yet:

| Tool | Keeps its job because |
| --- | --- |
| SpektraFilm | spectral rendering, and lens/diffusion/motion as separate effects |
| Contour | freehand curve sculpting and its diagnostics overlay |

Everything else in the chain is in one plugin.

## Genesis (Cullen Kelly Color), v1.6.2

Installed at `/Library/OFX/Plugins/Genesis.ofx.bundle` (v1.6.2, root:wheel,
`codesign --verify --deep --strict` passes, and it loads as
`com.cullenkellycolor.Genesis`).

Read from the installer at `~/Downloads/Genesis_v1.6.2_win_mac`. The Windows
PE is 63 MB and strings out as noise, so the macOS payload inside `Mac.pkg` was
expanded instead (`pkgutil --expand-full`); its bundled `Genesis.ofx` carries
readable labels. Observed strings, not a decompilation.

**Printer points**

```
Enable Printer Points    Gang Printer Points
Red / Green / Blue Printer Points
```

Ganging the three is the one piece of UI here worth copying outright: it links
the channels so a neutral trim moves as one, without losing per-channel access.

**Development**

```
Enable Development   Exposure   Exposure Compensation   Bleach Bypass
```

`Exposure Compensation` is separate from `Exposure` — one is the scene dial, the
other re-exposes after development. We collapse both into `exposure`.

**Grain**

```
Enable Grain   Grain Strength   Grain Size   Grain Film Gauge
Grain Input Space   Grain Saturation   Grain Random Seed
Always Randomize Seed   Generate Grain Seed
```

`Grain Film Gauge` is the good idea: a 65 / 35 / 16 mm selector that scales grain
size and strength together, because those move as a set in real stock. Ours
exposes size and amount independently.

**Halation**

```
Enable Halation   Halation Strength   Halation Mode   Halation Film Gauge
Halation Edge Blur   Halation Edge Blur Edge Radius
Light Wrap Halation   Light Wrap Radius   Light Wrap Color
```

**Light wrap**, re-read from the same bundle on 2026-11-06: a second, wider,
colour-tinted glow distinct from halation, with `Light Wrap Halation`,
`Light Wrap Radius`, `Light Wrap Colour`, `Light Wrap Sensitivity` and
`Light Wrap Aspect`. It reads as the highlight bleeding around an edge rather
than blooming through the base.

**Adopted in 3.1.0**: `light_wrap_amount/radius/threshold/colour` in the engine
and `Light wrap on/amount/radius/tint R/G/B` in Light, Studio and Lab. It is the
same bloom maths as halation with a wider radius and a tint instead of
per-channel weights. `Aspect` (an elliptical wrap) is not implemented: our blur
is isotropic. The threshold stands in for `Sensitivity`.

**Also read, not adopted**: `Halation Mode`, `Halation Edge Blur` with its own
radius and sensitivity, `Halation Film Gauge` (adopted as the halation gauge —
radius and strength together), `Grain Input Space`, `Grain Saturation`,
`Grain Film Gauge` (adopted), `Exposure Compensation`, `HDR Preserve Color` and
`HDR Peak Luminance` (our soft highlight covers the idea; peak luminance is a
mastering control, not a film one), and the per-module `Enable ...` toggles
(already our pattern).

**Stock list, re-read**: the binary names 42 negative and print stocks,
including Eastman 538x, Fuji Eterna-CP 3513D/3523XD and Reala 8592. We model what
`filmlab/provenance.py` records; the rest stay candidates, not gaps to invent.

**Print stocks named in the binary**

```
Eastman Color Print 5380 LC / 5381 (1950, 1972) / 5382 / 5383
Eastman Color Print 5384 (1982, 1992) / 5385 (1962)
Eastman EXR Color Print 5386
Kodak Vision Color 2383   Kodak Vision Premier Color 2393
Kodak B&W Print Film 2302   Fuji Color A 8518 250T
```

We ship 2383, 2393 and 2302. The Eastman 538x family and Fuji 8518 are print
stocks we do not model — candidates, not gaps to invent.

Also present: `HDR Preserve Color`, and an `Enable ...` toggle per module, which
is the pattern we already follow.

**Not established by this:** what any control actually does numerically. Labels
are names, not implementations. Everything adopted from here is a design choice
informed by a control name, and is documented as such.

## PhotoChemist Lite v3.2.3 (read from the shipped demo binary)

Downloaded the public macOS demo bundle
(`PhotoChemistDemo_macOS_universal_portable.zip`, `PhotoChemist3Beta.ofx`) and
read its control strings. Observations, not decompilation.

**The structural idea we are missing.** Every texture subsystem is a *module*,
not a slider group. Each one carries the same five things:

```
Grain     : Model · Format · Presets · Intensity · Sync Neg/Print · On/Off per stage
Halation  : Model · Format · Presets · Intensity · Spread · Sync Neg/Print · Test Chart
MTF       : Model · Format · Presets · Pressure  · Sync Neg/Print · Test Chart
```

`Sync Neg/Print` is the important one: the negative and the print each get their
own texture, and a toggle keeps them moving together. We have one texture stage
applied to the finished image. That is the real difference here, not the slider
count.

**Development (confirmed present)**
```
Push/Pull · Bleach Bypass · Bleach Bypass adjustment per layer
Developer Competition · Dye Inhibition
Midtone Expansion · Chroma Expansion · Weak Channel Protection · Spectral Sharpening
```

**Grain, in full**
```
Grain Model · Grain Format · Grain Presets · Grain Intensity · Grain On/Off
Density Falloff · ISO · Color/Mono · Seed · Grain Sync Neg/Print
Chromatic Distribution: per-layer Amount, Falloff, Shadow Lift, Shadow Reach
Crystal Structure: Size Variance, Speed Bias, Layer Correlation, Crystal Shape
```

**Halation, in full**
```
Halation Model · Format · Presets · Intensity · Spread · Sync · Test Chart
per stage: Enable, Radius, Threshold, R/G/B Boost, R/G/B Spread, Remjet/anti-halation
```

**MTF, in full**
```
MTF Model · Format · Presets · Intensity · Pressure · Sync · Test Chart
per stage: R/G/B Resolving Power, R/G/B Acutance, Bump Width, Fine Crispness, ISO Coupling
```

**Film Motion**
```
Film Breath: Global Strength, Frequency, Coherence, Enable Negative Mechanical,
  Enable Print Mechanical, Enable Chemical Variations, Enable Emulsion Drift,
  Developer Variation, Bleach-Fix Variation, Cyan/Magenta/Yellow peak drift
Gate Weave: Horizontal, Vertical, Rotation, Scale Pump, Neg Gate Width (mm)
```

**Presets are seven families, not one list**
```
Full Preset · Neg Sensitivity · Print Sensitivity · Neg Dye · Print Dye
Neg HD Curve · Print HD Curve
```

**Still missing from ours**

| PhotoChemist | Ours |
|---|---|
| Per-stage textures with Sync Neg/Print | one texture stage, after the print |
| Texture Format (gauge) per subsystem | grain gauge only |
| Texture Presets per subsystem | none |
| Crystal model, shadow lift/reach | amount, size, colour, density |
| Halation Remjet + per-channel spread | anti-halation + per-channel boost only |
| MTF per-channel resolving power / acutance | scalar acutance / softness / radius |
| Film Breath, Gate Weave | absent (temporal) |
| Seven preset families | one preset family |
| Film Stock Editor, Textures Editor | absent |
| Test charts per subsystem | one mid-grey pattern |

The honest ordering: per-stage textures with Sync is the highest-value change
because it is structural, and it is the one that makes the rest of the list
possible. Sliders bolted onto a single texture stage would not get there.

## PhotoChemist 2.3 beta — from the author's own walkthroughs

Two videos by the author (Greg / Happy Little Node Trees) walk through the tool
as shipped in the 2.3 beta. Spoken walkthrough, not a binary read: **what he
says the tool does**, with no numbers recovered from the executable. Both were
transcribed on 2026-11-06.

- `youtube.com/watch?v=nc-QBcXVxN8` — "The Quick Processing Tools"
- `youtube.com/watch?v=B_3JehJ40U0` — "Achieving Authentic Film Looks"

### The chain, in his words

He describes the model as "various colours stacked against each other", with a
light that has a colour temperature and tint and a power factor, and asks how
much of it is transmitted through the stacked emulsions. What survives is what
you see. Then, in order:

1. **Printer power** — the light through the negative that activates the print.
   More power, more activation, denser print; less gives a thinner, more faded
   image.
2. **Printer lights** (R/G/B) — colour timing of that print light, "a linear
   gaining system per colour", in the 25-point convention.
3. **Projector power** — the final light through the print to the screen. More
   power is brighter, the opposite direction from printer power. He targets the
   brightest part of the image near the top, 1.2–1.4 on his 120-nit monitor.
4. **Projector lights** (R/G/B) — the lamp's own tint, "triplet 1,1,1 is pure
   white", set once as look development, not shot to shot.
5. **Theater screen sim** — raises the black point evenly across channels: the
   ambient spill you get from a big light on a reflective screen.

That is our order. We already had 2–5; **printer power is the one control we
did not have**, and 3.2.0 adds it as a scalar added to all three printer stops.

### View modes he names

Scan negative, final print, negative developed density, negative dye absorption,
negative dye transmission, print transmission. Ours has three (neg→print,
scanned negative, print only). The extra modes are diagnostics; each one would
need identical maths in both engines to stay inside the parity contract, so it
is a scoped job rather than a slider.

### The 43-band spectral model — and a correction to our own notes

We said in this file that a 43-band model was not attempted because "no per-dye
spectral data exists". **That is no longer true as a statement of fact.** He
describes exactly where his data comes from: public data sheets and spectral
datasets on GitHub, "43 bands at 10 nanometres" across the visible spectrum,
per-layer silver sensitivity and per-layer dye curves, now **asymmetric** left
and right, peak-normalised, with the old simple Gaussian retained as a legacy
fallback for stocks that have no 43-band data.

So the honest position changes from *no data exists* to *data exists, and the
job is a separate release*: spectral upsampling from RGB, sensitivity
integration across 43 bands, dye-density curves, and a return to display RGB.
It also breaks the current porting story — a DCTL cannot carry 43 bands — so it
is an architecture change, not a feature.

**What we take**: the two-stage grain he describes ("I always wanted it to be
negative and positive print") is what 3.0.0 built, so the direction is
corroborated by its author. The tungsten-stock behaviour he demonstrates (a
500T stock is blue under daylight until an 85 filter is upstream) is what our
`film_filter` already does, including the day-for-night route through the
printer lights.

**What we do not take**: the invented stock names (Seneca, Genesee, Sakura). He
is explicit that they are *interpretations* of data sheets and that "anyone who
tells you this is the definitive 2383 is wrong". Our stocks keep their measured
provenance instead, and `filmlab/provenance.py` states what each one is.

### Open questions this raises

- **Printer point units.** He says printer points are "a quarter stop value";
  the Kodak convention we implement is 1/12 stop per point. Spoken aside, not a
  measurement. If it matters, it needs a binary read, not a transcript.
- **HD curves.** Theirs is one curve set shared by negative and print today,
  with per-stage control planned. Ours has been per-stage since 2.5.0.
- **168 parameters** in 1.01, by his count. Our Lab is ~78.

## PhotoChemist — the publisher's own documentation (read 2026-11-06)

Two pages from Dec 18 Studios, the author's own reference, fetched in full:
`tools.dec18studios.com/color-grading-tools/photochemist/complete-guide/` and
`.../Workflows/`. This is the authoritative statement of the control set, where
the earlier notes here came from a demo binary and two video transcripts.

### What it confirms about our own work

- **Printer lights**: "25 = neutral and ±1 point ≈ 1/12 stop... more light = more
  print exposure = a denser (darker) print, so you **lower** a printer light to
  print **brighter**." That is exactly the convention 3.3.1 restored after the
  engine had the sign inverted.
- **Processing modes** are the three we implement: Neg to Print, Neg Scan, Print
  Only.
- **Input Mode** is DaVinci Intermediate / Linear. We offer those two plus sRGB
  and ACEScct, which is a superset rather than a difference.
- Halation and MTF act on both stages, in density/transmission space, which is
  the 3.0 restructure.

### The chain, in their words (17+ stages)

Exposure → latent image (`P = 1 − exp(−k·H)`) → **grain before the curve, in
density** → H&D per layer → dye formation, Beer-Lambert → developer competition
→ **negative halation, in density** → scan → print (own grain, H&D, interimage,
halation) → projection against print Dmin. Printer lights ride between the
negative and the print; MTF rides in exposure space on both stages.

Ours differs in two structural ways, both deliberate and documented: we do not
carry 43 bands, and our negative halation runs on scene light rather than in
density (theirs is after dye formation). If the spectral engine is ever built,
the halation space has to move with it.

### Controls they have and we do not — the gap register

Ordered by how much they change a look, not by how easy they are:

1. **View Mode, nine stages** (Scanned Negative, Final Print, Negative/Print
   Developed Density as 2×2 splits, Negative/Print Dye Absorption and
   Transmission, Halation Brightness Map) plus a separate **Diagnostic Mode**
   overlay. Ours has processing modes only.
2. **Printer Link input + a second factory** (PhotoChemist Printer Lights): a
   feeder node whose output is decoded as printer points (0.5 = neutral, one
   stop = +12 points), so windows and qualifiers become local printer lights.
3. **Print-side development**: push/pull, bleach, developer competition, dye
   inhibition, midtone/chroma expansion, retained-silver bias, per print stage.
   We have print *texture* but print development is still negative-only.
4. **Dye Inhibition**, **Weak Channel Protection**, **Spectral Sharpening**,
   **Saturation Awareness**, **Exposure Offset** in Input Condition.
5. **Lamp Ceiling and Ceiling Softness** (Printer Calibration) — one white lamp
   split into R/G/B valves, so a pinned valve rolls toward white. *Adopted in
   3.3.1.*
6. **Grain**: ISO 100..3200, per-layer mix/falloff, shadow lift and reach, crystal
   size variance, speed bias, layer correlation, crystal shape. Ours is
   amount/size/density/colour/seed.
7. **MTF**: per-channel resolving power in lp/mm, ISO coupling, per-channel
   acutance, bump width, fine crispness, a master Pressure; print side gentler
   than negative at the same value. Ours is scalar acutance/softness/radius.
8. **Textures master Format** (Off/65/35/16) that seeds grain, halation and MTF
   together, plus per-subsystem Format. We have per-subsystem gauges.
9. **The Film Stock Editor** draws sensitivity and dye curves as 9-point
   splines per channel. Our **Stock Lab** (3.7.0) is the shape half of it: toe,
   shoulder and base density per stage. The spectral half needs the 43-band
   engine.
10. **Preset families** (Silver Sensitivity, Dye Formation, HD Curves, Full, Neg
   and Print Sensitivity, Neg and Print Dye) and the **Film Stock Editor** with
   9-point spline drawing per channel.
10. **Film Breath and Gate Weave** — temporal, and explicitly out of scope for a
    single-frame filter.
11. **LUT Export with Make LUT-Ready** — we have `export-lut`; the guide confirms
    textures cannot survive a cube, which is how ours works already.

### Their defaults worth matching where we can

Bleach Bypass 0.10, Developer Competition 0.1, Dye Inhibition 0.05, halation
threshold 0.85 with red/green/blue boosts 1.2/0.6/0.2, per-channel halo spread
0.88/1.0/1.18, print halation radius 5.0 vs negative 7.0, MTF acutance 0.9 with
warnings not to lower it, grain amount 0.5 with a useful range of 0..2, print
base (Theater Screen Sim) 0.040.

Ours start elsewhere on purpose (halation threshold 0.55, boosts 1/0.55/0.25),
because they are set against our stock table rather than theirs. Adopting their
numbers wholesale would be copying a look, not a model.

## Genesis — the publisher's page (read 2026-11-06)

`cullenkellycolor.com/genesis`. Marketing, not documentation: no control table,
no ranges. It is still worth recording because it states the processes the tool
is built from, and two of them settle our own gaps.

**What it claims** (their words, condensed): 42 negative and 13 print stocks,
"each modeled from the original design intent"; processes are Printer Points,
Push/Pull, **Bleach Bypass on both the negative and the print**, Interlayer,
Neutralize Curves, Grain (credited to Steve Yedlin, ASC, gauges 8/16/35/65mm)
and Halation; LUT export at 33 and 65 points; HDR outputs; "use it with your
favorite working color space - ACES, RCM, LogC, RED, S-Log3"; and a
**Texture-only Mode**.

**What it corroborates in ours**

- *Bleach bypass on both stages* - we had it only on the negative until 3.4.0.
- *Printer points that behave like the lab* - the direction we corrected in
  3.3.1 (higher point = more light = denser print).
- *Gauge as a set* - grain, halation and MTF moving together per gauge is what
  our new texture Format does.
- *Interlayer* - our `saturation` / Interlayer coupling, same idea; it is in
  Light as of 3.5.0, so Light now carries every Genesis process we model
  (printer points, push/pull, bleach bypass, interlayer, grain, halation).

**What it has that we do not**

1. **Neutralize Curves** - their process for neutralising a stock's cast, next
   to our printer calibration. Ours works through calibration offsets and a test
   pattern; theirs is a curve operation.
2. **Texture-only Mode** - bypass the colour transform and keep grain/halation.
   We have the inverse (LUT export drops textures); the texture-only case is a
   genuinely useful split for finishing.
3. **Camera working spaces** - ACES, RCM, LogC, RED, S-Log3. We decode sRGB,
   linear, ACEScct and DaVinci Intermediate; the rest need their primaries, not
   just a transfer function.
4. **55 stocks** to our 14 negatives and 5 prints. Hard rule: we only model a
   stock we have a datasheet for (`filmlab/provenance.py`), so this is a
   coverage gap that closes one sheet at a time, not a coding gap.
5. **The grain model.** Theirs is a named, film-credited algorithm with gauge
   structure; ours is density-weighted noise with a colour mix. Ours is honest
   but simpler.
6. **8mm gauge**, HDR outputs, 65-point LUTs, PowerGrades.

**What we should not copy**: their grain and halation are third-party credited
algorithms, and their stock models are their design intent. We read behaviour
from shipped artifacts and implement our own maths; nothing from this page is
code, and nothing from it was pasted into the engine.

## LensNode 2.2.1 — Video Village guide

The [individual controls guide](https://videovillage.com/learn/lensnode/full-guide/characteristics/overview)
documents eight separately adjustable effects: distortion, coma, chromatic
aberration, highlight fringing, shaped bokeh, bloom, vignetting and spatial
colour cast. FilmLab currently has diffusion, halation and film MTF. The lens
stage still needs its own controls and should operate on scene light before
negative exposure, where optical effects can influence how the film develops.

The [creative controls](https://videovillage.com/learn/lensnode/full-guide/settings-quality/creative)
and [release notes](https://videovillage.com/lensnode/releasenotes) add an
animatable optical centre, depth-driven or flat-input bokeh, brightness and
swirl, and three bands of contrast response. The
[full guide](https://videovillage.com/learn/lensnode/) also describes sensor
size, f-stop sharpening, a master blend and per-characteristic profile
selection. Matching named lenses requires measured distortion, falloff, cast
and point-spread data across the frame.

## Comparing the colour to Genesis and PhotoChemist

Use separate Genesis and PhotoChemist targets. Their same-stock comparisons
already show visibly different renders. Start with Vision3 250D to Kodak 2383
and identical scene-linear inputs. Record the plugin versions, negative and
print selections, input gamut, output transform, printer lights, development
settings and any automatic exposure controls. Compare neutral ramps, exposure
steps, skin and saturated patches with textures disabled, then compare textures
on a chart and real footage. Repeat on held-out shots before treating a
calibrated stock pair as matched.

Use lossless exports with a shared output encoding. Measure the tone-curve
residual on the neutral ramp and CIEDE2000 on corresponding patch interiors for
SDR. Compare grain by variance and spatial spectrum, halation by channel and
distance from the source, and lens effects with edge and point-source charts.
FilmLab's Python/OFX parity test measures implementation agreement. There are
currently no paired lossless reference exports for a numerical match.

Dec. 18 Studios publishes a [same-source comparison and a reusable linear EXR
chart](https://tools.dec18studios.com/color-grading-tools/film-looks/). The pack
includes known patch values and positions and was verified locally. The
published comparison is useful for visual triage. Use controlled lossless
outputs to measure colour error against each tool.

## Other current look-development tools

- Scatter's scene-linear diffusion workflow adds filter profiles, highlight
  recovery and frame-edge behavior. FilmLab Lens has an adjustable artistic
  bloom and fringing stage. [Scatter guide](https://videovillage.com/learn/scatter/)
- SpektraFilm separates lenses, diffusion and film. ARRI Film Lab adds multiple
  gauges, grain detail and anamorphic texture, while Dehancer spans gate weave,
  breath, dust and damage. These inform the remaining film texture work.
  [SpektraFilm](https://spektrafilm.114c.de/)
  [ARRI Film Lab 1.5](https://www.arri.com/en/company/press/press-releases-2026/new-arri-film-lab-1-5-update)
  [Dehancer features](https://www.dehancer.com/features)
- Contour's selective density and tonal controls inform the standalone FilmLab
  Look Development node. Compass and Filmbox Pro define additional workflow
  targets for print LUTs and scans, HDR, and working-space output.
  [Contour](https://cullenkellycolor.com/contour)
  [Compass](https://cullenkellycolor.com/compass)
  [Filmbox Pro](https://videovillage.com/blog/2025/08/18/filmbox-pro)
