# How FilmLab fits together

One engine, one look format, several hosts. This page is the map: what each
piece owns, what flows between them, and where the seams are.

## The shape of it

```
                     filmlab/stocks.py          presets/*.json
                     (measured film data)       (named looks)
                              │                       │
                              └───────────┬───────────┘
                                          ▼
                                  filmlab/look.py
                              the portable look document
                                          │
        ┌─────────────────┬───────────────┼───────────────┬──────────────┐
        ▼                 ▼               ▼               ▼              ▼
  filmlab/pipeline.py  filmlab/dctl.py  ofx/           premiere/      filmlab/cli.py
  the reference        codegen          native plugin   native plugin  batch + stills
  engine (Python)
        │                 │               │               │
        ▼                 ▼               ▼               ▼
     tests/          Resolve GPU      Resolve CPU     Premiere
   parity gate
```

Every arrow is checked. The engine is the reference; the hosts are ports of it,
and there is a test that fails if a port drifts.

## The chain

Five stages, in the order light actually takes them.

| Stage | What it does | Where the numbers come from |
| --- | --- | --- |
| **Negative** | Scene light → log exposure → density through the H&D curve. Exposure, push/pull development, the negative's own halation and grain. | Fitted to the manufacturer's plotted curve; 0.002–0.005 density RMSE |
| **Print** | Negative density → transmittance → print density. Printer lights, contrast, bleach bypass, then the print's own grain and halation. | Print-density aim from the datasheet (0.82 paper, 1.06 projected) |
| **Halation** | Highlights scatter in the base and re-expose the emulsion. Red-weighted, edge-padded. Runs on the negative *and* on the print. A separate, wider, tinted **light wrap** sits beside it: diffusion around an edge, not bleed through the base. | Modelled; amount and radius are controls |
| **MTF** | The emulsion's modulation response: adjacency overshoot then roll-off. Also per stage. | Modelled; acutance, softness and radius are controls |
| **Grain** | Density-dependent, channel-correlated noise, in negative density and again in print density. | Modelled; amount and size are controls |
| **Output** | Transmittance → linear or sRGB, blended against the source by `amount`. | — |

Processing mode 3 is the **digital path**: it skips every film stage and sends the
conditioned scene light to the finishing controls, with its own `digital_contrast`
about a `digital_pivot`. Same node, same finishing pass, no photochemistry.

Negative and print are one node and cannot be split apart in the plugins,
because a print stock is defined against a negative's density. Halation and
grain are additive and can be switched off independently, per stage.

Each stage carries its own texture, as real stock does. `texture_sync` gangs
the two so one set is applied — in the negative, which is where it is judged —
and turning it off gives the print its own grain, halation and MTF as well. The
print's halation is spatial, so it cannot live in the per-pixel function:
`pipeline.chain(stop_after="print_linear")` hands out print transmittance and
`pipeline.finish_display()` runs the second pass. The C++ core mirrors that with
`renderPixel()` and `finishFrame()`.

## The look document

`filmlab/look.py` defines `filmlab.look/2`. It holds the stock pairing, the two
development stages and the texture on each side of the film:

```json
{
  "format": "filmlab.look/2",
  "name": "Vision3 500T on 3510",
  "stock": {"negative": "vision3_500t", "print": "fuji_3510"},
  "stages": {
    "negative": {"enabled": true, "exposure": 0.0, "push": 0.0},
    "print":    {"enabled": true, "contrast": 1.0, "printer": [0, 0, 0], "power": 0.0}
  },
  "textures": {
    "sync": true,
    "negative": {
      "halation": {"enabled": true, "amount": 0.26, "radius": 9.0, "threshold": 0.55},
      "grain":    {"enabled": true, "amount": 0.2, "size": 0.8, "seed": 0}
    },
    "print": {
      "halation": {"enabled": true, "amount": 0.26, "radius": 9.0, "threshold": 0.55},
      "grain":    {"enabled": true, "amount": 0.2, "size": 0.8, "seed": 1}
    }
  },
  "bleach": 0.0,
  "saturation": 1.0,
  "amount": 1.0,
  "input": "srgb"
}
```

`filmlab.look/1` files still load: the single halation and grain stage they
carry is read as the negative's, and the print's starts as a copy with Sync on,
which is exactly the render they always described. `validate()` returns the
upgraded document and `save()` writes it, so a library migrates itself.

`validate()` is strict and specific: an out-of-range number raises with the
field name and the allowed range, and a host that cannot parse a look should
refuse it rather than half-apply it.

This is the whole point of the design. A look authored in the CLI opens in
Resolve with the same numbers; a preset you tweak in the plugin is the same
document you can batch-render. No re-authoring, no translation table.

## Presets

`presets/*.json` is the library. It is plain look files, so:

```bash
# edit or add one
$EDITOR presets/my-look.json
python3 tools/make_presets.py     # validate + regenerate the shipped set
python3 tools/gen_stocks.py       # bake them into the plugin
./ofx/build.sh                    # rebuild
```

The plugin menu, the CLI (`filmlab look list`) and the DCTL generator all read
the same library. A preset is a starting point: choosing one sets every
parameter, and every parameter stays editable afterwards.

## Colour management

The engine works in **scene-linear light**, mid-grey at 0.18. That is the
contract.

- **Resolve, OFX**: select the encoding and primaries of the pixels entering
  the node under *Input colour space*. The first four choices keep the historical
  Rec.709-primary behavior. Five additional choices decode the camera or
  working-space log and convert its primaries to FilmLab's linear Rec.709
  working space. They are ACEScct/AP1, DaVinci Intermediate/Wide Gamut, ARRI
  LogC3 EI 800/AWG3, Sony S-Log3/S-Gamut3.Cine, and RED Log3G10/REDWideGamutRGB.
  Set **Output encoding** to linear Rec.709 or sRGB. The legacy option follows
  the input choice as earlier builds did.
- **DCTL**: always scene-linear in and out. It replaces the display transform
  mid-chain, so the display transform goes after it.
- **CLI / stills**: images arrive sRGB-encoded; the engine converts on the way
  in and back on the way out.

Getting this wrong is the single most common way a film emulation looks
"washed out" or "crushed". It is a choice, not a bug, and it is exposed rather
than guessed.

### Serial OFX handoff

Lens keeps its selected scene encoding. Negative writes developed density to
the red, green and blue channels as raw float density without dividing by four,
after negative grain,
interimage and bleach. Print consumes those channels directly. It skips
scene decoding and negative processing, then uses the selected stock and
Negative Calibration values to compute printer speed and balance. An
intermediate CST or integer image buffer would change the density values.
Use matching negative stock and calibration settings for the same print response
as the combined path. The native parity harness compares combined processing
against the two stages for each stock combination.

## What each host can actually do

| | CLI | DCTL | OFX | Premiere |
| --- | --- | --- | --- | --- |
| Full chain | yes | mostly | yes | yes |
| Halation | yes | no — no neighbour pixels | yes | yes |
| Grain | yes | yes | yes | yes |
| Push / pull | yes | regenerated, not a slider | yes | yes |
| Bleach bypass | yes | yes | yes | yes |
| Look amount | yes | yes | yes | yes |
| Contrast re-solve | yes | no — per pixel | yes — per render | yes |
| Presets | yes | one per file | menu | menu |

The DCTL's two gaps are structural, not unfinished work. A shader evaluates one
pixel and cannot see its neighbours, and it cannot run a bisection solve per
pixel. Everything the shader *can* do, it does with the same formulas — checked
to 2e-5 by `tests/test_dctl_agreement.py`.

## Verification

Three independent gates, because a colour bug is invisible until it is in front
of someone:

1. **`tests/test_math.py`** — the curve is monotone, neutrals stay neutral,
   output is bounded. Pure maths, no host.
2. **`tests/test_dctl_agreement.py`** — re-evaluates the generated shader from
   the constants baked into the file and compares against the engine.
3. **`tests/test_ofx_parity.py`** — compiles `ofx/src/filmlab_core.h`, runs it,
   and compares against the engine across every stock, five control scenarios
   and ten probes. Worst error 1e-4, which is a tenth of one 10-bit code value.

The stock table itself is generated (`tools/gen_stocks.py`) and a test fails if
the checked-in header is stale. So the plugins cannot silently disagree with the
engine about what "Portra 400" means.

## Where the data comes from

`reference/SOURCES.md` maps every calibrated number to the datasheet it came
from. Two of those numbers do most of the work:

- **Stills print on paper**, so mid-grey is a paper density of **0.82**.
- **Cinema prints on film**, so mid-grey is **1.06**, because the LAD patch
  prints to a neutral 1.0 visual density.

That single difference is why a Vision3 look does not resemble a Portra look
before anyone touches a colour wheel.
