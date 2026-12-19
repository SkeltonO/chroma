"""One look file that every host understands.

A look is the whole chain, not a single slider: which negative, which print,
how it was developed, how much texture on each side of the film, and how much
of the result to blend over the source. Storing that as one JSON document is
what lets the same look move from the CLI to Resolve to Premiere without being
re-authored, and it is what a preset picker in a plugin actually stores.

The file is deliberately flat and boring: no pointers, no expressions, no
version-specific tricks. A host that cannot parse it should reject it rather
than half-apply it, so `validate` is strict.

    {
      "format": "filmlab.look/2",
      "name": "Vision3 500T on 3510",
      "stock": {"negative": "vision3_500t", "print": "fuji_3510"},
      "stages": {
        "negative": {"enabled": true, "exposure": 0.0, "push": 0.0},
        "print":    {"enabled": true, "contrast": 1.0, "printer": [0,0,0], "power": 0.0}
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
      "diffusion": {"amount": 0.0, "radius": 40.0},
      "saturation": 1.0,
      "amount": 1.0,
      "input": "srgb"
    }

`filmlab.look/1` files still load: their one halation and grain stage is read
as the negative's, and the print's starts as a copy of it with Sync on, which
is the render they always described.
"""

import json

from . import pipeline, stocks

FORMAT = "filmlab.look/2"
LEGACY_FORMAT = "filmlab.look/1"
STAGES = ("negative", "print")
TEXTURES = ("halation", "grain")


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= float(v) <= hi


def _texture_block(stock, seed):
    """The stock's own texture as one stage's block."""
    return {
        "halation": {
            "enabled": True,
            "amount": float(stock["halation"]),
            "radius": 9.0,
            "threshold": 0.55,
        },
        "grain": {
            "enabled": True,
            "amount": float(stock["grain"]),
            "size": 0.8,
            "seed": int(seed),
        },
    }


def from_stock(stock_name, name=None):
    """A neutral look for one stock: every stage at its own default."""
    stock = stocks.get(stock_name)
    neg = stock.get("negative")
    prt = stock.get("print_stock")
    if neg and prt:
        pair = {"negative": neg, "print": prt}
    else:
        pair = {"still": stock_name}
    return {
        "format": FORMAT,
        "name": name or stock["label"],
        "stock": pair,
        "stages": {
            "negative": {"enabled": True, "exposure": 0.0, "push": 0.0,
                         "toe_scale": 1.0, "shoulder_scale": 1.0, "base_density": 0.0},
            "print": {"enabled": True, "contrast": 1.0,
                      "printer": [0.0, 0.0, 0.0], "power": 0.0, "bleach": 0.0,
                      "toe_scale": 1.0, "shoulder_scale": 1.0, "base_density": 0.0},
        },
        "textures": {
            "sync": True,
            "negative": _texture_block(stock, 0),
            # the print's starts as a copy with its own seed, so un-ticking Sync
            # gives a second texture rather than the same one twice
            "print": _texture_block(stock, 1),
        },
        "bleach": 0.0,
        "diffusion": {"amount": 0.0, "radius": 40.0},
        "saturation": 1.0,
        "amount": 1.0,
        "input": "srgb",
    }


def stock_name(look):
    """The stock key this look resolves to, including `neg@print` form."""
    stock = look["stock"]
    if "still" in stock:
        return stock["still"]
    return f"{stock['negative']}@{stock['print']}"


def _upgrade(look):
    """Read a filmlab.look/1 document as /2.

    Version 1 had one halation and one grain stage. They were applied in the
    negative, so that is where they belong; the print's block starts as a copy
    with Sync on, which is exactly what a v1 render did.
    """
    if not isinstance(look, dict) or look.get("format") != LEGACY_FORMAT:
        return look
    out = json.loads(json.dumps(look))
    stages = out.get("stages")
    if not isinstance(stages, dict) or not isinstance(stages.get("halation"), dict) \
            or not isinstance(stages.get("grain"), dict):
        raise ValueError("malformed filmlab.look/1: stages.halation and stages.grain must be objects")
    neg = {"halation": stages.pop("halation"), "grain": stages.pop("grain")}
    prt = json.loads(json.dumps(neg))
    if isinstance(prt["grain"].get("seed"), int) and not isinstance(prt["grain"]["seed"], bool):
        prt["grain"]["seed"] = int(neg["grain"]["seed"]) + 1
    out["format"] = FORMAT
    out["textures"] = {"sync": True, "negative": neg, "print": prt}
    return out


def _check_lab(stage, where):
    """Stock Lab shape trims, all optional so a look written before them loads."""
    for key, lo, hi in (("toe_scale", 0.2, 3.0), ("shoulder_scale", 0.2, 3.0),
                        ("base_density", -0.1, 0.2)):
        if key in stage and not _num(stage[key], lo, hi):
            raise ValueError(f"{where}.{key} must be between {lo} and {hi}")


def _check_halation(hal, where):
    if not isinstance(hal, dict):
        raise ValueError(f"{where} must be an object")
    if not isinstance(hal.get("enabled"), bool):
        raise ValueError(f"{where}.enabled must be true or false")
    if not _num(hal.get("amount"), 0, 3):
        raise ValueError(f"{where}.amount must be between 0 and 3")
    if not _num(hal.get("radius"), 0, 200):
        raise ValueError(f"{where}.radius must be between 0 and 200 pixels")
    if not _num(hal.get("threshold"), 0, 4):
        raise ValueError(f"{where}.threshold must be between 0 and 4")


def _check_grain(gr, where):
    if not isinstance(gr, dict):
        raise ValueError(f"{where} must be an object")
    if not isinstance(gr.get("enabled"), bool):
        raise ValueError(f"{where}.enabled must be true or false")
    if not _num(gr.get("amount"), 0, 3):
        raise ValueError(f"{where}.amount must be between 0 and 3")
    if not _num(gr.get("size"), 0, 20):
        raise ValueError(f"{where}.size must be between 0 and 20")
    if not isinstance(gr.get("seed"), int):
        raise ValueError(f"{where}.seed must be an integer")


def validate(look):
    """Raise ValueError with a specific reason if the look cannot be applied.

    A filmlab.look/1 document is accepted and returned upgraded to /2.
    """
    look = _upgrade(look)
    if not isinstance(look, dict):
        raise ValueError("look must be an object")
    if look.get("format") != FORMAT:
        raise ValueError(f"unsupported look format {look.get('format')!r}; expected {FORMAT}")
    name = look.get("name")
    if (not isinstance(name, str) or not 1 <= len(name) <= 128
            or any(ord(ch) < 32 or ord(ch) > 126 for ch in name)):
        raise ValueError("look name must be 1-128 printable ASCII characters on one line")

    stock = look.get("stock")
    if not isinstance(stock, dict):
        raise ValueError("look.stock must be an object")
    if "still" in stock:
        stocks.get(stock["still"])
    elif "negative" in stock and "print" in stock:
        stocks.get(f"{stock['negative']}@{stock['print']}")
    else:
        raise ValueError("look.stock needs either 'still' or 'negative'+'print'")

    stages = look.get("stages")
    if not isinstance(stages, dict):
        raise ValueError("look.stages must be an object")
    for name in STAGES:
        if name not in stages:
            raise ValueError(f"look.stages.{name} is missing")
        if not isinstance(stages[name], dict):
            raise ValueError(f"look.stages.{name} must be an object")
        if not isinstance(stages[name].get("enabled"), bool):
            raise ValueError(f"look.stages.{name}.enabled must be true or false")

    neg = stages["negative"]
    if not _num(neg.get("exposure"), -8, 8):
        raise ValueError("stages.negative.exposure must be between -8 and 8 stops")
    if not _num(neg.get("push"), -4, 4):
        raise ValueError("stages.negative.push must be between -4 and 4 stops")
    _check_lab(neg, "stages.negative")

    prt = stages["print"]
    if not _num(prt.get("contrast"), 0.2, 3.0):
        raise ValueError("stages.print.contrast must be between 0.2 and 3.0")
    printer = prt.get("printer")
    if not (isinstance(printer, list) and len(printer) == 3 and all(_num(v, -4, 4) for v in printer)):
        raise ValueError("stages.print.printer must be three numbers between -4 and 4")
    # optional: looks written before these fields existed mean zero by them
    if "power" in prt and not _num(prt["power"], -2, 2):
        raise ValueError("stages.print.power must be between -2 and 2 stops")
    if "bleach" in prt and not _num(prt["bleach"], 0, 1):
        raise ValueError("stages.print.bleach must be between 0 and 1")
    _check_lab(prt, "stages.print")

    textures = look.get("textures")
    if not isinstance(textures, dict):
        raise ValueError("look.textures must be an object")
    if not isinstance(textures.get("sync"), bool):
        raise ValueError("textures.sync must be true or false")
    for side in STAGES:
        block = textures.get(side)
        if not isinstance(block, dict):
            raise ValueError(f"look.textures.{side} must be an object")
        _check_halation(block.get("halation"), f"textures.{side}.halation")
        _check_grain(block.get("grain"), f"textures.{side}.grain")

    if not _num(look.get("bleach"), 0, 1):
        raise ValueError("bleach must be between 0 and 1")
    # optional: looks written before the optical diffusion existed have none
    if "diffusion" in look:
        dif = look["diffusion"]
        if not isinstance(dif, dict):
            raise ValueError("diffusion must be an object")
        if not _num(dif.get("amount", 0.0), 0, 1):
            raise ValueError("diffusion.amount must be between 0 and 1")
        if not _num(dif.get("radius", 40.0), 0, 200):
            raise ValueError("diffusion.radius must be between 0 and 200 pixels")
    if not _num(look.get("saturation"), 0, 3):
        raise ValueError("saturation must be between 0 and 3")
    if not _num(look.get("amount"), 0, 1):
        raise ValueError("amount must be between 0 and 1")
    if look.get("input") not in pipeline.TRANSFERS:
        raise ValueError(f"input must be one of {', '.join(pipeline.TRANSFERS)}")
    return look


def chain_kwargs(look):
    """The look, as keyword arguments for pipeline.chain."""
    look = validate(look)
    s = look["stages"]
    neg, prt = s["negative"], s["print"]
    tex = look["textures"]
    nh, ng = tex["negative"]["halation"], tex["negative"]["grain"]
    ph, pg = tex["print"]["halation"], tex["print"]["grain"]
    return {
        "exposure": float(neg["exposure"]) if neg["enabled"] else 0.0,
        "contrast": float(prt["contrast"]) if prt["enabled"] else 1.0,
        "push": float(neg["push"]) if neg["enabled"] else 0.0,
        "neg_toe_scale": float(neg.get("toe_scale", 1.0)) if neg["enabled"] else 1.0,
        "neg_shoulder_scale": float(neg.get("shoulder_scale", 1.0)) if neg["enabled"] else 1.0,
        "neg_dmin_offset": float(neg.get("base_density", 0.0)) if neg["enabled"] else 0.0,
        "prt_toe_scale": float(prt.get("toe_scale", 1.0)) if prt["enabled"] else 1.0,
        "prt_shoulder_scale": float(prt.get("shoulder_scale", 1.0)) if prt["enabled"] else 1.0,
        "prt_dmin_offset": float(prt.get("base_density", 0.0)) if prt["enabled"] else 0.0,
        "printer": tuple(prt["printer"]) if prt["enabled"] else (0.0, 0.0, 0.0),
        "printer_power": (float(prt.get("power", 0.0)) if prt["enabled"] else 0.0),
        "prt_bleach": float(prt.get("bleach", 0.0)) if prt["enabled"] else 0.0,
        "halation_amount": float(nh["amount"]) if nh["enabled"] else 0.0,
        "halation_radius": float(nh["radius"]),
        "halation_threshold": float(nh["threshold"]),
        "grain_amount": float(ng["amount"]) if ng["enabled"] else 0.0,
        "grain_size": float(ng["size"]),
        "seed": int(ng["seed"]),
        "texture_sync": bool(tex["sync"]),
        "prt_halation_amount": float(ph["amount"]) if ph["enabled"] else 0.0,
        "prt_halation_radius": float(ph["radius"]),
        "prt_halation_threshold": float(ph["threshold"]),
        "prt_grain_amount": float(pg["amount"]) if pg["enabled"] else 0.0,
        "prt_grain_size": float(pg["size"]),
        "prt_grain_seed": int(pg["seed"]),
        "bleach": float(look["bleach"]),
        "diffusion_amount": float(look.get("diffusion", {}).get("amount", 0.0)),
        "diffusion_radius": float(look.get("diffusion", {}).get("radius", 40.0)),
        "saturation": float(look["saturation"]),
        "amount": float(look["amount"]),
        "input_transfer": look["input"],
    }


def apply(image, look):
    """Render an image through a look."""
    stock = stocks.get(stock_name(look))
    return pipeline.chain(image, stock, **chain_kwargs(look))


def save(look, path):
    """Write a validated look. A filmlab.look/1 document is written as /2."""
    look = validate(look)
    with open(path, "w") as f:
        json.dump(look, f, indent=2)
        f.write("\n")
    return path


def load(path):
    with open(path) as f:
        look = json.load(f)
    return validate(look)
