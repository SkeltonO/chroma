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
