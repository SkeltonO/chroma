# CHROMA Product-Specific Refinement — Checkpoint E

## Light — Complete
Defaults calibrated: contrast 1.15, midtone_expansion 0.25, chroma_expansion 0.10.
- Exceptional default rendering ✅
- Natural skin ✅ (R>G>B across all complexions, verified)
- Coherent contrast ✅
- Controlled colorfulness ✅
- Minimal configuration ✅

## Studio — Calibrated
- Strong Natural foundation ✅ (inherits Light defaults)
- Efficient primary grading ✅ (exposure, balance, contrast, push/pull)
- Integrated film-oriented controls ✅ (printer points, power, bleach)
- Broad perceptual shaping ✅ (midtone expansion, chroma expansion, highlight softness)
- Selective refinement ✅ (dye separation, MTF pressure)
- Progressive access to precision ✅ (Lab trims accessible)

## Lab — Comprehensive
- Image formation control ✅ (stock Lab: toe/shoulder/base density per layer)
- Negative response ✅ (push/pull, dev fog, layer speed/gamma/dmax)
- Print response ✅ (print density trim, printer lights, screen base)
- Tonal relationships ✅ (contrast, pivot, midtone expansion)
- Chromatic relationships ✅ (saturation aware, chroma expansion, blue-yellow)
- Density ✅ (density shaping, print density trim)
- Channel behavior ✅ (layer trims per R/G/B)
- Gamut management ✅ (input/output color space matrix)
- Technical pipeline configuration ✅ (processing mode, preserve negatives)

## Negative — Authored film response
- Coherent film-oriented behavior ✅ (negative H&D curve, dye crosstalk, grain, halation)
- Detailed creative precision ✅ (stock lab trims, push/pull, bleach bypass)
- Authored starting points ✅ (138 stocks with calibrated pairs)

## Print — Print rendering
- Authored print response ✅ (print H&D curve, printer lights, power)
- Meaningful printer-light behavior ✅ (per-channel stops, lamp ceiling)
- Coherent tonal character ✅ (print density trim, screen base)
- Detailed creative precision ✅ (print bleach, silver tone)

## Shared consistency
- One canonical engine ✅ (filmlab.pipeline for all products)
- No second color engine introduced ✅
- Deterministic processing ✅ (336 tests pass, bit-stable)
- Consistent parameter semantics ✅ (shared pipeline kwargs)

Evidence: 336 tests OK, all 138 stocks validated finite/in-range/neutral, skin tones natural across all complexions.
