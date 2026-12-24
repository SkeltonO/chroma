# Curve Extraction Status — Measured Sensitometric Curves

## Extracted (vector curves, specdig-compatible)

| Stock | Datasheet | Publication | Status | Log H Ref | Notes |
|-------|-----------|-------------|--------|-----------|-------|
| Kodak Portra 400 | `reference/datasheets/e4050.pdf` | E-4050, Jan 2025 | ✅ Extracted | −1.44 | B/G/R curves extracted via `filmlab.specdig` |

## Not Extractable (raster curves)

| Stock | Datasheet | Publication | Status | Blocker |
|-------|-----------|-------------|--------|---------|
| Kodak Vision3 500T 5219 | `reference/datasheets/kodak-vision3-500t-5219.pdf` | H-1-5219t | ⏳ Pending | Characteristic curves are raster images in the PDF; `specdig` only reads vector paths |
| Kodak Vision3 250D 5207 | `reference/datasheets/kodak-vision3-250d-5207.pdf` | H-1-5207t | ⏳ Pending | Same as above |
| Kodak Vision3 50D 5203 | `reference/datasheets/kodak-vision3-50d-5203.pdf` | H-1-5203t | ⏳ Pending | Same as above |
| Kodak Vision3 200T 5213 | `reference/datasheets/kodak-vision3-200t-5213.pdf` | H-1-5213t | ⏳ Pending | Same as above |
| Kodak Vision Color Print 2383 | `reference/datasheets/kodak-2383-print.pdf` | H-1-2383t | ⏳ Pending | Same as above |
| Fujifilm Pro 400H | `reference/datasheets/fuji-pro-400h.pdf` | Fujifilm EMEA datasheet, 2020 | ⏳ Pending | Same as above |
| Ilford HP5 Plus | `reference/datasheets/ilford-hp5-plus.pdf` | Ilford technical information | ⏳ Pending | Same as above |

## Next Steps for Measured Curves

1. **Vector extraction (done where possible)**: Run `python3 -m filmlab.specdig <pdf>` on datasheets with vector curves. Extracted CSVs go to `reference/datasheets/curves/<stock>/` and are consumed by `filmlab.fit`.

2. **Raster digitization**: For 5219, 2383, and other raster-curve stocks, the characteristic curves must be digitized from the PDF images. Options:
   - Use a raster-to-vector tool (e.g., Inkscape trace, Adobe Illustrator Image Trace) to convert curve plots to vector paths, then run specdig
   - Manual digitization: read curve points from the plotted graph and record as CSV with columns `logH,density`
   - Third-party digitized data may already exist in `curves/` (gitignored, see SOURCES.md)

3. **Fit to engine model**: Once CSV data exists, `filmlab.fit` solves for H&D curve parameters (gamma, dmin, dmax, toe, shoulder, speed) per layer. Replace modelled values in `filmlab/stocks.py` with fitted values.

4. **Validation**: Compare fitted curve output against the original datasheet plot using RMSE per layer. Target: <0.005 density RMSE (matching the four stills stocks already fitted).

## Do Not Fabricate

Per the directive: never invent spectral measurements or physical calibration data. Modelled values in `filmlab/stocks.py` remain in place with `validation_status="modelled"` until measured fits are available. Do not market modelled profiles as scientifically accurate replicas.
