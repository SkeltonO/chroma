# How CHROMA fits together

One engine, one look format, one supported host: DaVinci Resolve. This page is
the map: what each piece owns, what flows between them, and where the seams are.

## The shape of it

```
                     filmlab/stocks.py          presets/*.json
                     (fits and models)          (named looks)
                              │                       │
                              └───────────┬───────────┘
                                          ▼
                                  filmlab/look.py
                              the portable look document
                                          │
        ┌─────────────────┬───────────────┼───────────────┐
        ▼                 ▼               ▼               ▼
  filmlab/pipeline.py  filmlab/dctl.py  ofx/           filmlab/cli.py
  the reference        codegen          native plugin  batch + stills
  engine (Python)
        │                 │               │
        ▼                 ▼               ▼
     tests/          Resolve GPU      CPU / Metal
   parity gate
```

The discontinued Premiere source is preserved under `premiere-archive/` as
archived, unsupported reference; it is not built, tested or distributed.

See [image formation](IMAGE_FORMATION_ARCHITECTURE.md) for the native processing
order and [colour management](COLOUR_MANAGEMENT_CONTRACT.md) for signal boundaries.
The Python and native paths share selected tests. Supported host coverage is
DaVinci Resolve.

## The chain

The table groups related operations. Spatial effects run at several points in the chain.

| Stage | What it does | Where the numbers come from |
| --- | --- | --- |
| **Negative** | Scene light → log exposure → density through the H&D curve. Exposure, push/pull development, the negative's own halation and grain. | Three reported fits, remaining entries modelled |
| **Print** | Negative density → transmittance → print density. Printer lights, contrast, bleach bypass, then the print's own grain and halation. | Stock-dependent design targets |
| **Halation** | Highlights scatter in the base and re-expose the emulsion. Red-weighted, edge-padded. Runs on the negative *and* on the print. A separate, wider, tinted **light wrap** sits beside it: diffusion around an edge, not bleed through the base. | Modelled; amount and radius are controls |
| **MTF** | The emulsion's modulation response: adjacency overshoot then roll-off. Also per stage. | Modelled; acutance, softness and radius are controls |
| **Grain** | Density-dependent, channel-correlated noise, in negative density and again in print density. | Modelled; amount and size are controls |
| **Output** | Print light → projection and finishing → optional source mix → output encoding. | — |

Processing mode 3 is the **digital path**: it skips every film stage and sends the
conditioned scene light to the finishing controls, with its own `digital_contrast`
about a `digital_pivot`. Same node, same finishing pass, no photochemistry.

OFX supports a combined node or a Negative → Print pair. The pair carries
floating-point density. Match both stages and avoid intervening colour transforms.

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

The optional top-level `rendering` field accepts `legacy` or `natural-v1` in the Python engine.
OFX uses a separate typed preset file for native parameters. An editor preview and a
Resolve frame can differ in texture order, working encoding and DNS processing.

## Presets

`presets/*.json` is the library. It is plain look files, so:

```bash
# edit or add one
$EDITOR presets/my-look.json
python3 tools/make_presets.py     # validate + regenerate the shipped set
python3 tools/gen_stocks.py       # bake them into the plugin
./ofx/build.sh                    # rebuild
```

The built-in menu applies the controls represented in its preset table.
The explicit Natural and DNS switches remain independent. Native file presets
capture those switches. Older files select legacy rendering when loaded.

## Colour management

Use the [input and output table](COLOUR_MANAGEMENT_CONTRACT.md) for OFX. Legacy
routing follows the historical linear switch. Explicit settings allow Rec.709,
AP1, DWG and AP0 delivery. Generated DCTLs have individual signal contracts,
including a separate density/4 convention for the legacy NEG and PRINT pair.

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

## Host boundaries

- The Python engine supports portable look documents and still rendering.
- Generated DCTLs contain selected colour operations and baked calibration.
  They omit spatial effects. Existing film DCTLs do not implement Natural v1.
- Native OFX shares film functions between CPU and generated Metal. It also
  supports the optional [DNS process](digital-negative-space.md).
- Historical Premiere source is archived under
  [`premiere-archive/`](../premiere-archive/). It is not built, tested or
  distributed.

## Verification

Use `tests/test_math.py` for curve behaviour, `tests/test_dctl_agreement.py` for
shader constants and `tests/test_ofx_parity.py` for Python versus native probes.
The mock OFX suite exercises descriptor visibility and native preset migration.
Run `./ofx/test_metal.sh` on supported hardware. Host playback, cached renders and
project reopening require separate verification.

## Where the data comes from

The [stock inventory](STOCK_PROVENANCE_REPORT.md) separates reported characteristic
curve fits from modelled records. [Source notes](../reference/SOURCES.md) explain
individual targets. The stock table generator is `tools/gen_stocks.py`.
