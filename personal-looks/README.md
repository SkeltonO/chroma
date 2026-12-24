# Personal starting configurations

These fifteen `filmlab.look/2` documents are editable starting points for the
owner's photographic and cinematographic workflows (master mandate §15). They
are deliberately kept out of `presets/`, the release DCTL catalogue and the
factory defaults: none of them is installed or imposed on public users.

| File | Name | Base stock | Intent |
| --- | --- | --- | --- |
| `01-natural-editorial.json` | Natural Editorial | Vision3 250D / 2383 | Clean neutral editorial photography with restrained texture. |
| `02-direct-flash.json` | Direct Flash | Vision3 500T / 2383 | Controlled flash highlights and slightly firmer print contrast. |
| `03-flash-and-ambient-balance.json` | Flash and Ambient Balance | Vision3 500T / 3510 | Balances mixed flash and ambient light with light diffusion. |
| `04-concert-led-control.json` | Concert LED Control | Vision3 500T / 2383 | Tames saturated LED highlights with soft shoulder roll-off. |
| `05-low-light-documentary.json` | Low-Light Documentary | Vision3 500T / 2383 (push 0.5) | Readable shadows and organic grain without crushed blacks. |
| `06-fashion-neutral.json` | Fashion Neutral | Portra 400 | Neutral skin and clean neutrals, light texture. |
| `07-fashion-density.json` | Fashion Density | Portra 160 | Slightly richer complexion density and chroma separation. |
| `08-cinematic-natural.json` | Cinematic Natural | Vision3 500T / 2383 | Restrained cinematic natural with soft highlights and halation. |
| `09-controlled-colour-separation.json` | Controlled Colour Separation | Ektar 100 | Restrained saturation and controlled warm/cool separation. |
| `10-warm-print.json` | Warm Print | Vision3 250D / 2393 | Warm print balance via a gentle projector light tint. |
| `11-cool-urban.json` | Cool Urban | Superia 400 | Cooler urban balance with moderate grain. |
| `12-monochrome-silver.json` | Monochrome Silver | Ilford HP5 Plus | Silver-toned monochrome with grain and halation. |
| `13-monochrome-graphic.json` | Monochrome Graphic | Tri-X 400 | Higher-contrast graphic monochrome with cleaner grain. |
| `14-experimental-colour.json` | Experimental Colour | CineStill 800T | Bleach-bypass colour with diffusion and expanded colour. |
| `15-clean-digital-master.json` | Clean Digital Master | Vision3 250D / 2383 | Minimal texture and clean tone for final mastering. |

## Using them

- Load or edit any file with CHROMA's look pipeline (`filmlab.look.load`).
- Render a starting point to a standalone Resolve DCTL with:

  ```python
  from pathlib import Path
  from filmlab import dctl, look

  doc = look.load("personal-looks/01-natural-editorial.json")
  Path("natural-editorial.dctl").write_text(dctl.build_preset(doc), encoding="utf-8")
  ```

- Regenerate the checked-in JSON files with `python3 tools/make_personal_looks.py`.
- `tests/test_personal_looks.py` checks the count, names, separation from the
  factory `presets/` catalogue and that each document validates and renders.
