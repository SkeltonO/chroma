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
  effects, not one slider. We have diffusion-shaped control (halation) but not
  lens character or motion.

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

**Light wrap is the one we do not have at all**: a second, wider, colour-tinted
glow distinct from halation. It reads as the highlight bleeding around an edge
rather than blooming through the base, and it is a different control with its
own radius and colour.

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
