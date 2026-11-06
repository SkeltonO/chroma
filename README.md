# FilmLab

Pure-math film emulation. No LUTs, no lookup tables, no cube files. Every pixel
is evaluated against the physical chain — negative emulsion, dye crosstalk,
printer lights, print stock, halation, grain — so every stage is a knob you can
turn instead of a preset you accept.

## What it does

```
linear light
  ├─ halation        light scattered in the base, re-exposed, red-weighted
  ├─ log exposure    stops from 18% grey
  ├─ negative H&D    toe / straight line / shoulder, per layer speed
  ├─ crosstalk       dye layers bleeding into each other (3×3)
  ├─ grain           density-dependent, clumped, channel-correlated
  ├─ printer lights  per-channel print exposure
  ├─ print H&D       the contrast and roll-off of the print stock
  └─ transmittance   → display encode
```

The H&D curve is a straight line soft-clipped at both ends:

```
straight = gamma * (x - speed)
D        = softmax(softmin(straight, dmax, shoulder), dmin, toe)
```

Softmin/softmax of a rising function against a constant can only rise, so the
curve is monotone by construction — no wiggles, no inversions, no fitted tables.
`tests/test_math.py` proves it over 4000 samples per random parameter set.

## Quick start

```bash
python3 -m filmlab list
python3 -m filmlab apply shot.png out.png --stock portra400 --exposure 0.3
python3 -m filmlab dctl portra400 build/dctl/
python3 examples/chart.py          # contact sheet of every stock
```

Dependencies: numpy. Nothing else — the PNG codec is stdlib.

## The controls

| Flag | What it moves |
| --- | --- |
| `--stock` | the whole stock model (curve, crosstalk, halation, grain) |
| `--exposure` | scene stops, the box-speed dial |
| `--contrast` | negative straight-line slope — the real contrast, not a gamma hack |
| `--printer R,G,B` | printer lights, per-channel print exposure |
| `--wb R,G,B` | white balance in scene linear, before the film |
| `--saturation` | pulls the dye crosstalk apart or pushes it together |
| `--halation` / `--halation-radius` | bleed amount and spread |
| `--grain` / `--seed` | grain strength; seed picks the grain field |

Python API, same knobs by name:

```python
from filmlab import pipeline, stocks
out = pipeline.chain(img, stocks.get("vision3_500t"), exposure=0.3, printer=(0, 0, 0.15))
```

## Stocks

`portra400`, `portra160`, `ektar100`, `gold200`, `pro400h`, `superia400`,
`vision3_250d`, `vision3_500t`, `hp5`.

These are modelled from published characteristic curves and printer points, not
fitted to your scans. Changing them is data, not code: every number in
`filmlab/stocks.py` is read by the pipeline. To fit a stock to your own scans,
solve for `gamma`, `dmin`, `dmax`, `toe`, `shoulder` and the crosstalk matrix
against a shot of a grey ramp plus colour patches.

## DaVinci Resolve

`python3 -m filmlab dctl <stock> build/dctl/` writes a DCTL with the stock baked
in and live sliders for exposure, contrast, printer lights, dye saturation,
grain and seed. Input and output are scene-linear, so it replaces your display
transform mid-chain — put your display transform after it.

Point Resolve at the folder: Preferences → System → General → DCTL, or drop the
files in `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/DCTL/`.

**Halation in Resolve.** A DCTL cannot read neighbouring pixels, so bleed is a
node, not a shader: duplicate the plate, subtract 0.55 with a Levels clip,
blur it 8–12 px, tint it toward red (gain 1.0 / 0.55 / 0.25), add at ~35% under
the DCTL node. The engine does this exactly; the node is the GPU approximation.

## What is not built yet

Honest status of "works with all my tools":

| Host | Path | State |
| --- | --- | --- |
| Resolve Studio | DCTL, full chain minus halation | built, needs a render test in Resolve |
| Lightroom Classic | ICC/DCP profile: curve + matrix only, no halation, no grain | not built |
| Capture One | ICC profile, same limits | not built |
| Premiere Pro | no pure-math pixel plugin without a C++ SDK build; roundtrip or engine pass | not built |
| Anywhere / batch | the engine itself, ffmpeg filter wrapper | engine built, wrapper not built |

Lightroom and Capture One cannot run a pixel plugin at all — their math surface
is a profile, which covers tone and colour but not bleed or grain. That is a
platform limit, not a shortcut taken here.

## Tests

```bash
python3 -m unittest discover -s tests
```

Covers curve monotonicity, neutral-in/neutral-out, tone monotonicity, bounded
and finite output, grain determinism, monochrome purity, PNG roundtrip at 8 and
16 bit, and that every stock builds a DCTL.
