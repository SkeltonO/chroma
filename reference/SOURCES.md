# Reference sources

The looks in this project are calibrated against manufacturer data, not against
somebody else's LUT. This file records exactly which document said what, so a
value in `filmlab/stocks.py` can be traced back to a page.

The PDFs themselves are **not committed**. They are copyrighted by Kodak Alaris,
Eastman Kodak, Fujifilm and Ilford. Run `./fetch-datasheets.sh` to download
them, then `python3 -m filmlab.pdftext <file>.pdf` to read them.

## What was taken from each sheet

| Stock | Publication | Gives us | In the code |
| --- | --- | --- | --- |
| Kodak Portra 400 | **E-4050**, Jan 2025 | EI 400 daylight / 125 photolamp / 100 tungsten. Grey card reads **0.77–0.87** density. Log H Ref **−1.44**. Curve axes 0.0–4.0 density over −4.0…1.0 log H. | `print_density = 0.82` (midpoint of the grey-card aim) |
| Kodak Portra 160 | **E-4051**, Feb 2016 | Same grey-card aim. The E-4051 characteristic plot reads Log H Ref −1.051. | `print_density = 0.82` |
| Kodak Ektar 100 | **E-4046**, Feb 2016 | ISO 100. Higher contrast and saturation than Portra. | `print_density = 0.80`, `neg.gamma = 0.21` |
| Fujicolor Pro 400H | Fujifilm EMEA datasheet, 2020 | Fourth cyan-sensitive layer; "negative density level unified with other PRO series films". | `print_density = 0.82`, low `neg.gamma` |
| Kodak Vision3 50D | 5203/7203 technical information | EI 50 daylight (5500 K). | `vision3_50d` |
| Kodak Vision3 200T | 5213/7213 technical information | EI 200 tungsten. | `vision3_200t` |
| Kodak Vision3 250D | 5207/7207 technical information | EI 250 daylight (5500 K). | `vision3_250d` |
| Kodak Vision3 500T | 5219/7219 technical information | EI 500 tungsten / 320 daylight with 85 filter. **2 stops extended highlight latitude.** LAD patch prints to a **neutral 1.0 visual density**. | `vision3_500t`, and `print_density ≈ 1.06` for the print stocks |
| Kodak Vision 2383 / 3383 | H-1-2383t | Print film, Status A. Rich blacks, matched toes. | `PRINT["kodak_2383"]` |
| Ilford HP5 Plus | Ilford technical information | ISO 400/27°, usable to EI 3200 with extended development. | `hp5`, `neg.gamma = 0.24` |

## The two calibrations that matter

**Stills** sit on a reflection print, so mid-grey is a *paper* density of about
0.82 — Kodak states the grey card reads 0.77–0.87.

**Cinema** sits on a projected print, so mid-grey is a *print* density of about
1.06 — the LAD patch prints to a neutral 1.0 visual density, and 2383's Status A
aims are 1.09 / 1.06 / 1.03.

That single number is why a Vision3 look looks nothing like a Portra look even
before any colour work: the print stage is being asked for a different density
range. It is stored as `print_density` and it is a measured value, not a taste
knob.

## What is now measured rather than modelled

Three stills stocks have their negative curve fitted directly to the sheet:

| Stock | Layer | Density RMSE |
| --- | --- | --- |
| Portra 400 | green (reference) | 0.0020 |
| Portra 160 | green | 0.0028 |
| Ektar 100 | green | 0.0023 |

Kodak Gold 200 is modelled, not fitted: no Gold 200 datasheet is present in
`reference/datasheets/` and `filmlab/provenance.py` records it as `modelled`
with no publication. Its curve and layer balance are family approximations.

A few thousandths of a density unit, solved by Levenberg-Marquardt against the
plotted curve. The layer speed offsets in `speed_balance` are measured from
where each layer's normalised curve crosses 55% of its density range, not
guessed.

The per-layer curves are fitted too, and the code supports them end to end, but
the shipped stocks use one shared curve plus measured layer speeds. Baking three
different negative curves into a model whose print stage is a single curve
produces a 0.03 crossover cast in shadows — the print cannot compensate for a
difference the negative introduces. Per-layer negatives need per-layer print
curves before they are worth turning on.

## Curve extraction

`filmlab/specdig.py` reads the characteristic curves straight out of the PDF:
it finds the plot frame, calibrates both axes from the tick marks, and takes the
three monotone polylines as B, G and R. Calibration is cross-checked against the
frame corners and refused if it does not land.

The private re-extraction on 2026-12-26 used the pinned E-4050, E-4051
and E-4046 files below. Run `python3 -m validation.datasheets` from the root.
The extractor combines split exposure labels and uses the graph edges after
checking the density labels. A 0.1 PDF point maximum drawdown allows minor
Bézier tangent variations. The chart samples still need independent review.

| Sheet | Log H Ref | Green training RMS, density units |
| --- | ---: | ---: |
| E-4050 | −1.44 | 0.002364 |
| E-4051 | −1.051 | 0.002782 |
| E-4046 | −0.84 | 0.002253 |
| E-4040, EI 800 | −1.74 | 0.002091 |

These fits use the sheet itself for training. They do not reproduce every
historical residual above or establish independent stock accuracy. Existing
profiles remain unchanged. The current vector reader could not extract the
four VISION3 sheets, 2383 or VERITA. No third-party curve directory was
present in the recovered checkout.

## File hashes

Verified against the downloads on 2026-11-06:

```
70b15171673c5d01505f58ace448995ad72acbe5e401d1966563a61ac0712838  e4050.pdf
1f3430cd8e1b4ad370d8bbf8c648f6f5871a9911dfd5794613e9bbf3bbf9cb82  kodak-portra-160-e4051.pdf
38a41d47ad006cd563793033f83c8f9ef6cdd3c8300695c31facfc71d368f8db  kodak-ektar-100-e4046.pdf
9a2ca2d506cf57c7747ae5b9557d34a6102a76c009b2bb4eaedde829615205d6  fuji-pro-400h.pdf
b4613661abed641671329eff3bd7d5686b268eb26b954ef1c27ea68f363caca6  kodak-vision3-50d-5203.pdf
6208b3938416434bb74fc628d102b59cd60cb1704510202496b46197796ec624  kodak-vision3-200t-5213.pdf
70adb298a7aabb285d986b720e07c87c27eb2361f0925aea2b15903c08282e16  kodak-vision3-250d-5207.pdf
6d037d8090373ee50d10bedfff3df14777a575dd107c50edcafc7ec5862d0972  kodak-vision3-500t-5219.pdf
181eecf54c11da2dab995ffc230a549d675883bd30cced41e7d823302c2c4db2  kodak-2383-print.pdf
169b9706444e283275ed8ebcae5d4c6d384b64dbfeac01abd867788d38db9279  ilford-hp5-plus.pdf
```

If a hash differs, the manufacturer updated the sheet. Read the new one before
trusting the old numbers.

## Trademarks

Kodak, Portra, Ektar, Gold, Vision, Vision3, 2383 are trademarks of Eastman Kodak
Company, used by Kodak Alaris under licence. Fujicolor, Pro 400H, Eterna are
trademarks of Fujifilm. HP5 is a trademark of Harman Technology. Names are used
here to identify which document a number came from. This project is not
affiliated with, endorsed by, or licensed by any of them.
