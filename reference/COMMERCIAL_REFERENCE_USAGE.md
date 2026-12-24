# Commercial Reference Usage — What People Actually Do

Consolidated from `reference/TOOLS.md` (read from installed bundles, v2026-11-06).
These are observed control patterns from commercial products — design inspirations,
not copied implementations. CHROMA implements its own maths; control *names* and
*workflow patterns* are adopted where they improve the unified engine.

---

## Genesis (Cullen Kelly Color, v1.6.2)

**Location:** `/Library/OFX/Plugins/Genesis.ofx.bundle` — `com.cullenkellycolor.Genesis`

### Control patterns observed

| Category | Controls | CHROMA equivalent / adoption |
|----------|----------|------------------------------|
| Printer points | Enable Printer Points, Gang Printer Points, R/G/B Printer Points | Adopted — ganging links channels so neutral trim moves as one, with per-channel access |
| Development | Enable Development, Exposure, Exposure Compensation, Bleach Bypass | Exposure Compensation separate from Exposure — CHROMA collapses both into `exposure` |
| Grain | Enable Grain, Grain Strength, Grain Size, Grain Film Gauge, Grain Input Space, Grain Saturation, Grain Random Seed | `Grain Film Gauge` adopted as pattern — 65/35/16mm selector scales grain size and strength together |
| Halation | Enable Halation, Halation Strength, Halation Mode, Halation Film Gauge, Halation Edge Blur, Light Wrap Halation, Light Wrap Radius, Light Wrap Color | Light wrap adopted (3.1.0) — wider, colour-tinted glow distinct from halation |
| Stock list | 42 negative + 13 print stocks (55 total) | CHROMA models 64 negatives + 27 prints from provenance data |

### Adopted design principles
- **Ganging printer points** — neutral trim moves all channels together, per-channel access retained
- **Gauge-bundled texture** — grain/halation/MTF move together per film format (65/35/16mm)
- **Per-module Enable toggles** — already CHROMA's pattern
- **Texture-only mode** — bypass colour transform, keep grain/halation (CHROMA has the inverse: LUT export drops textures)

### Not adopted (and why)
- Freehand per-channel curve drawing — CHROMA solves curves from measured data instead
- HDR Preserve Color / peak luminance — mastering controls, not film controls
- Exact numerical control ranges — labels are names, not implementations

---

## PhotoChemist (Dec 18 Studios, v3.2.3)

**Location:** Downloaded public demo bundle — `PhotoChemist3Beta.ofx`

### Control patterns observed

| Category | Controls | CHROMA status |
|----------|----------|---------------|
| Grain | Model · Format · Presets · Intensity · Sync Neg/Print · On/Off per stage | Missing Sync Neg/Print — highest-value structural gap |
| Halation | Model · Format · Presets · Intensity · Spread · Sync Neg/Print · Test Chart | Missing per-stage Sync |
| MTF | Model · Format · Presets · Pressure · Sync Neg/Print · Test Chart | Missing per-stage Sync |
| Development | Push/Pull, Bleach Bypass, Bleach Bypass per layer, Developer Competition, Dye Inhibition, Midtone Expansion, Chroma Expansion, Weak Channel Protection, Spectral Sharpening | Partially present — print-side development missing |
| Grain (full) | Density Falloff, ISO, Color/Mono, Seed, Chromatic Distribution (per-layer Amount, Falloff, Shadow Lift, Shadow Reach), Crystal Structure (Size Variance, Speed Bias, Layer Correlation, Crystal Shape) | CHROMA has amount/size/density/colour/seed only |
| Halation (full) | per-stage: Enable, Radius, Threshold, R/G/B Boost, R/G/B Spread, Remjet/anti-halation | CHROMA has anti-halation + per-channel boost only |
| MTF (full) | per-channel resolving power, acutance, bump width, fine crispness, ISO coupling | CHROMA has scalar acutance/softness/radius only |
| Presets | Seven families: Full, Neg Sensitivity, Print Sensitivity, Neg Dye, Print Dye, Neg HD Curve, Print HD Curve | CHROMA has one preset family |

### The key structural gap
**Per-stage textures with Sync Neg/Print** — the negative and print each get their own texture, and a toggle keeps them moving together. CHROMA has one texture stage applied to the finished image. This is the highest-value change because it's structural.

### Printer lights convention
25 = neutral, ±1 point ≈ 1/12 stop, more light = denser print (matches CHROMA 3.3.1).

---

## FilmBox (Video Village)

**Status:** Commercial product — $29/quarter (Looks) or $199 perpetual (Looks), $129/quarter or $999 perpetual (Pro). No public parameter access.

### What's publicly documented
- 98 stocks across 8mm/16mm/35mm/65mm: Vision3 ECN-2, Bleach Bypass (10 strengths), Ektachrome ECN-2, Color Photo C-41, Vivid, Stylized, Vintage Cinema (30 discontinued 1999-2013), Reversal E6, B/W Photo
- Negative-to-print coherence: "faithfully reproducing the combined response of a projected contact print"
- Grain & texture: tonal distribution per channel, structural/temporal qualities from real scans
- Detail & Halation: halation/acutance/aura as emulsion physics, not a simple glow
- Gate Weave & Dust: camera transport instability and lab dust
- Print style (blend print vs. telecine), Gauge control (8mm/16mm/35mm/VistaVision/65mm/custom)
- Halation & Grain Only Mode (use within external pipeline)
- ACES & RCM, Multi-node grading (separate neg/print nodes), HDR up to 1000 nits
- LUT export with metadata, User Preset export (.filmbox), Live on-set preview
- 9-zone tonal distribution with false-color feedback for grain
- Extensive input spaces: Arri LogC3/4, Sony S-Log3, RED Log3G10, BMD, Canon Log 2/3, Panasonic V-Log, DJI D-Log/2/M, Fuji F-Log/2, GoPro, Insta360, Leica, Nikon, Apple Log/2, DWG, ACEScct/cc/g, ACES2065-1, Generic

### What CHROMA should learn (without copying)
- Negative-to-print coherence as a complete imaging chain
- Gauge-bundled texture controls
- Separate neg/print node workflow
- Halation & Grain Only Mode for external pipeline use

---

## EMUL8 (CINEM8)

**Location:** https://cinem8.co/products/emul8-film-emulation-for-davinci-resolve — commercial Resolve plugin

### Control patterns observed

| Category | Controls | CHROMA adoption |
|----------|----------|-----------------|
| Look Designer | Look Intensity master mix (0 = no look) | Adopted pattern — master intensity control |
| Density | Per-color Density + Hue (Red, Skin, Yellow, Green, Cyan, Blue, Magenta, Global) | Selective colour density — CHROMA design goal |
| Bloom | Diffusion filter emulation (Black Pro-Mist, Black Diffusion FX, Black Frost, Fog, Glimmer Glass, Satin) | Optical diffusion — CHROMA has diffusion amount/radius |
| Halation | Per gauge (8mm/16mm/35mm/65mm), Local/Global Diffusion, Size, Threshold, Hue, Saturation | CHROMA has halation amount/radius/threshold/weights |
| Film Grain | Per gauge, Size, Film Resolution, Highlights/Midtones/Shadows, Chroma | CHROMA has grain amount/size/density/colour/seed |
| Check Layer diagnostic | False color/zebra for Skin Tone, Neutrals, Exposure (must set to None before export) | Diagnostic overlay pattern |
| Developer section | Film Compression, Bleach Bypass, Brightness, White Point, Black Point, Saturation | Partial overlap with CHROMA controls |
| Vignette, Balance, Basic, Chroma (lens fringing + Smear Highlights) | Optical character controls | Partial overlap |

### UX strengths adopted
- **All-in-one single node** with per-module bypass preserving values — CHROMA's unified engine philosophy
- **Look Intensity master mix** — single control scales the entire look
- **Per-module resets** — individual control bypass without resetting everything
- **ETTR exposure matching** — exposure matching to expose to the right
- **Output DWG/Rec.709 toggle** — scene-referred vs display-referred output choice
- **Show Glow isolation diagnostic** — isolate individual effects for debugging

### Not adopted
- Standalone modular product architecture — explicitly rejected per directive
- Separate imaging effect products — CHROMA is one unified engine
- Fragmented processing workflows — one node, one chain

---

## Contour (Cullen Kelly Color, v2.1.6)

**Location:** `/Library/OFX/Plugins/Contour.ofx.bundle`

### Adopted
- **Black point** as first-class control — CHROMA has `screen base` (print base density) and explicit output black point
- **Blue-versus-yellow axis** — single legible control for white balance judgment; CHROMA added `Blue vs yellow` on Print page
- **Diagnostics as a mode** — processing modes show scanned negative; same instinct
- **Input selector** — DaVinci Intermediate / ACEScct decode in the plugin; CHROMA offers sRGB, linear, ACEScct, DaVinci Intermediate

### Not adopted
- Freehand per-channel curve drawing — CHROMA solves from measured data
- Per-hue Density (six hue-bell bands) — candidate for later selective colour work

---

## SpektraFilm

**Location:** `/Library/OFX/Plugins/spektrafilm.ofx.bundle` (four separate bundles: main, lens, diffuse, flow)

### Adopted
- **Output gamut compression** — `soft_highlight()` rolls saturated highlights toward luminance instead of clipping
- **Dispatch by function** — lens, diffusion, motion as separate physical effects (CHROMA keeps them in one unified engine)

### Not adopted
- Spectral core (43-band RGB → spectrum → processing → RGB) — no per-dye spectral data available
- Four separate plugins for one look — exactly what CHROMA exists to undo

---

## Implementation Priority (from reference analysis)

| Priority | Change | Source | Effort | Impact |
|----------|--------|--------|--------|--------|
| P0 | Per-stage textures with Sync Neg/Print | PhotoChemist | High | Structural — enables everything else |
| P1 | Gauge-bundled texture (65/35/16mm) | Genesis, PhotoChemist | Medium | Realistic texture scaling |
| P1 | Selective colour density (per-color hue regions) | EMUL8, Contour | Medium | Creative flexibility |
| P1 | Look Intensity master mix | EMUL8, Genesis | Low | UX — single control scales entire look |
| P2 | Print-side development controls | PhotoChemist | Medium | Negative/print coherence |
| P2 | Diagnostic overlays (Check Layer pattern) | EMUL8 | Medium | Professional workflow |
| P2 | Per-channel MTF (resolving power, acutance) | PhotoChemist | Low-Medium | Texture quality |
