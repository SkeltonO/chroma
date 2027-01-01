"""One look file that every host understands.

A look is the whole chain, not a single slider: which negative, which print,
how it was developed, how much texture on each side of the film, and how much
of the result to blend over the source. Storing that as one JSON document is
what lets the same look move from the CLI to Resolve and external interchange
without being re-authored, and it is what a preset picker in a plugin actually
stores.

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
MODES = (0, 1, 2, 3)   # neg->print, scanned negative, print only, digital look


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= float(v) <= hi


def _vec(v, n, lo, hi, where):
    if not (isinstance(v, (list, tuple)) and len(v) == n
            and all(_num(x, lo, hi) for x in v)):
        raise ValueError(f"{where} must be {n} numbers between {lo} and {hi}")


def _check_optional(block, where, fields):
    """Validate the fields present in an optional block; absent means default."""
    for key, lo, hi in fields:
        if key in block and not _num(block[key], lo, hi):
            raise ValueError(f"{where}.{key} must be between {lo} and {hi}")


def _check_mtf(block, where):
    if not isinstance(block, dict):
        raise ValueError(f"{where} must be an object")
    _check_optional(block, where, (("acutance", 0, 1), ("softness", 0, 1),
                                   ("radius", 0, 8)))


def _check_wrap(block, where):
    if not isinstance(block, dict):
        raise ValueError(f"{where} must be an object")
    if "enabled" in block and not isinstance(block["enabled"], bool):
        raise ValueError(f"{where}.enabled must be true or false")
    _check_optional(block, where, (("amount", 0, 1.5), ("radius", 0, 120),
                                   ("threshold", 0, 4)))
    if "tint" in block:
        _vec(block["tint"], 3, 0, 2, f"{where}.tint")


def _lab_defaults():
    return {
        "toe_scale": 1.0, "shoulder_scale": 1.0, "base_density": 0.0,
    }


def _texture_block(stock, seed, weight_defaults=(1.0, 0.55, 0.25)):
    """The stock's own texture as one stage's block."""
    return {
        "halation": {
            "enabled": True,
            "amount": float(stock["halation"]),
            "radius": 9.0,
            "threshold": 0.55,
            "weights": list(weight_defaults),
        },
        "grain": {
            "enabled": True,
            "amount": float(stock["grain"]),
            "size": 0.8,
            "seed": int(seed),
            "density": 1.0,
            "colour": 0.35,
        },
        "light_wrap": {"enabled": False, "amount": 0.25, "radius": 28.0,
                       "tint": [1.0, 0.85, 0.65]},
        "mtf": {"acutance": 0.0, "softness": 0.0, "radius": 1.2},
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
                         "toe_scale": 1.0, "shoulder_scale": 1.0, "base_density": 0.0,
                         "dev_fog": 0.0, "layer_speed": [0.0, 0.0, 0.0],
                         "layer_gamma": [1.0, 1.0, 1.0], "layer_dmax": [1.0, 1.0, 1.0]},
            "print": {"enabled": True, "contrast": 1.08,
                      "printer": [0.0, 0.0, 0.0], "power": 0.0, "bleach": 0.0,
                      "toe_scale": 1.0, "shoulder_scale": 1.0, "base_density": 0.0,
                      "printer_points": [25.0, 25.0, 25.0],
                      "calibration": [25.0, 25.0, 25.0],
                      "print_density_trim": 0.0, "silver_tone": 0.0,
                      "bleach_bias": [1.0, 1.0, 1.0], "screen_base": 0.0},
        },
        "textures": {
            "sync": True,
            "mtf_pressure": 1.0,
            "negative": _texture_block(
                stock, 0, (1.0, 1.0, 1.0) if stock.get("monochrome") else (1.0, 0.55, 0.25)),
            # the print's starts as a copy with its own seed, so un-ticking Sync
            # gives a second texture rather than the same one twice
            "print": _texture_block(
                stock, 1, (1.0, 1.0, 1.0) if stock.get("monochrome") else (1.0, 0.55, 0.25)),
        },
        "bleach": 0.0,
        "diffusion": {"amount": 0.0, "radius": 40.0},
        "condition": {"input_range": 0.0, "target_range": 0.0,
                      "pivot": 0.18, "saturation_aware": 1.0},
        "digital": {"contrast": 1.0, "pivot": 0.18},
        "projector": {"power": 1.0, "light": [1.0, 1.0, 1.0]},
        "lamp": {"ceiling": 50.0, "softness": 0.5},
        "anti_halation": 0.0, "highlight_softness": 0.35,
        "mid_expansion": 0.18, "chroma_expansion": 0.08,
        "blue_yellow": 0.0, "output_black": 0.0, "developer_competition": 0.0,
        "mode": 0, "filter": "none", "test_pattern": False, "output": "srgb",
        "saturation": 1.0,
        "amount": 1.0,
        "input": "srgb",
        "preserve_negatives": False,
        "photochemical": {
            "neg_response": [1.0, 1.0, 1.0],
            "prt_response": [1.0, 1.0, 1.0],
            "colour_compression": 0.0,
            "exp_dep_saturation": 0.0,
            "highlight_crossover": [0.0, 0.0, 0.0],
            "shadow_crossover": [0.0, 0.0, 0.0],
            "highlight_response": 0.0,
            "shadow_response": 0.0,
            "tonal_pivot": 0.0,
            "tonal_contrast": 1.0,
        },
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
    if look.get("rendering", "legacy") not in ("legacy", "natural-v1"):
        raise ValueError("unsupported rendering contract")
    name = look.get("name")
    if (not isinstance(name, str) or not 1 <= len(name) <= 128
            or any(ord(ch) < 32 or ord(ch) > 126 for ch in name)):
        raise ValueError("look name must be 1-128 printable ASCII characters on one line")

    curves = look.get("curves", {})
    allowed = {stage + suffix for stage in ("negative", "print")
               for suffix in ("", "_sensitivity", "_dye")}
    if not isinstance(curves, dict) or curves.keys() - allowed:
        raise ValueError("curves must contain only negative and print stages")
    for stage, channels in curves.items():
        if not isinstance(channels, list) or len(channels) != 3:
            raise ValueError(f"curves.{stage} must contain RGB layers")
        for c, knots in enumerate(channels):
            _vec(knots, 9, -1, 1, f"curves.{stage}.{c}")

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
    _check_optional(neg, "stages.negative", (("dev_fog", -0.2, 0.5),))
    for key, default in (("layer_speed", 0.0), ("layer_gamma", 1.0),
                         ("layer_dmax", 1.0)):
        if key in neg:
            lo, hi = {"layer_speed": (-1, 1), "layer_gamma": (0.5, 1.6),
                      "layer_dmax": (0.6, 1.2)}[key]
            _vec(neg[key], 3, lo, hi, f"stages.negative.{key}")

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
    _check_optional(prt, "stages.print", (("print_density_trim", -0.4, 0.4),
                                          ("silver_tone", -1, 1),
                                          ("screen_base", 0, 0.3)))
    for key in ("printer_points", "calibration"):
        if key in prt:
            _vec(prt[key], 3, 0, 50, f"stages.print.{key}")
    if "bleach_bias" in prt:
        _vec(prt["bleach_bias"], 3, 0, 2, "stages.print.bleach_bias")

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
        if "weights" in block["halation"]:
            _vec(block["halation"]["weights"], 3, 0, 2,
                 f"textures.{side}.halation.weights")
        _check_optional(block["grain"], f"textures.{side}.grain",
                        (("density", 0, 2), ("colour", 0, 1)))
        if "light_wrap" in block:
            _check_wrap(block["light_wrap"], f"textures.{side}.light_wrap")
        if "mtf" in block:
            _check_mtf(block["mtf"], f"textures.{side}.mtf")
    if "mtf_pressure" in textures and not _num(textures["mtf_pressure"], 0, 3):
        raise ValueError("textures.mtf_pressure must be between 0 and 3")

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
    if "preserve_negatives" in look and not isinstance(look["preserve_negatives"], bool):
        raise ValueError("preserve_negatives must be true or false")

    # optional: looks written before the output space and finishing controls
    if look.get("output", "srgb") not in pipeline.OUTPUTS:
        raise ValueError(f"look.output must be one of {', '.join(pipeline.OUTPUTS)}")
    mode = look.get("mode", 0)
    if isinstance(mode, bool) or not isinstance(mode, int) or mode not in MODES:
        raise ValueError(f"look.mode must be one of {', '.join(map(str, MODES))}")
    if look.get("filter", "none") not in pipeline.FILTERS:
        raise ValueError(f"look.filter must be one of {', '.join(pipeline.FILTERS)}")
    if "test_pattern" in look and not isinstance(look["test_pattern"], bool):
        raise ValueError("look.test_pattern must be true or false")
    for key, lo, hi in (("anti_halation", 0, 1), ("highlight_softness", 0, 1),
                        ("mid_expansion", 0, 1), ("chroma_expansion", 0, 1),
                        ("blue_yellow", -1, 1), ("output_black", -0.2, 0.2),
                        ("developer_competition", 0, 2)):
        if key in look and not _num(look[key], lo, hi):
            raise ValueError(f"look.{key} must be between {lo} and {hi}")
    # Advanced photochemical controls
    if "photochemical" in look:
        phot = look["photochemical"]
        if not isinstance(phot, dict):
            raise ValueError("look.photochemical must be an object")
        for key, lo, hi in (("neg_response", 0, 2), ("prt_response", 0, 2),
                            ("colour_compression", 0, 1), ("exp_dep_saturation", 0, 1),
                            ("highlight_crossover", -0.5, 0.5), ("shadow_crossover", -0.5, 0.5),
                            ("highlight_response", 0, 1), ("shadow_response", 0, 1),
                            ("tonal_pivot", -6, 6), ("tonal_contrast", 0, 3)):
            if key in phot:
                val = phot[key]
                if isinstance(val, (list, tuple)):
                    if len(val) != 3 or not all(_num(x, lo, hi) for x in val):
                        raise ValueError(f"look.photochemical.{key} must be 3 numbers between {lo} and {hi}")
                elif not _num(val, lo, hi):
                    raise ValueError(f"look.photochemical.{key} must be between {lo} and {hi}")
    for key in ("condition", "digital", "projector", "lamp"):
        if key in look and not isinstance(look[key], dict):
            raise ValueError(f"look.{key} must be an object")
    if "condition" in look:
        _check_optional(look["condition"], "condition",
                        (("input_range", 0, 20), ("target_range", 0, 14),
                         ("pivot", 0.01, 1), ("saturation_aware", 0, 1)))
    if "digital" in look:
        _check_optional(look["digital"], "digital",
                        (("contrast", 0.2, 3), ("pivot", 0.01, 1)))
    if "projector" in look:
        _check_optional(look["projector"], "projector", (("power", 0, 2),))
        if "light" in look["projector"]:
            _vec(look["projector"]["light"], 3, 0, 2, "projector.light")
    if "lamp" in look:
        _check_optional(look["lamp"], "lamp",
                        (("ceiling", 20, 80), ("softness", 0, 0.9)))
    return look


def chain_kwargs(look):
    """The look, as keyword arguments for pipeline.chain."""
    look = validate(look)
    s = look["stages"]
    neg, prt = s["negative"], s["print"]
    tex = look["textures"]
    nh, ng = tex["negative"]["halation"], tex["negative"]["grain"]
    ph, pg = tex["print"]["halation"], tex["print"]["grain"]
    neg_on, prt_on = bool(neg["enabled"]), bool(prt["enabled"])
    wrap = tex["negative"].get("light_wrap") or {}
    nmtf = tex["negative"].get("mtf") or {}
    pmtf = tex["print"].get("mtf")
    cond = look.get("condition") or {}
    dig = look.get("digital") or {}
    proj = look.get("projector") or {}
    lamp = look.get("lamp") or {}
    return {
        "natural_v1": look.get("rendering") == "natural-v1",
        "curves": {stage: layers for stage, layers in look.get("curves", {}).items()
                   if s[stage.split("_")[0]]["enabled"]},
        "exposure": float(neg["exposure"]) if neg_on else 0.0,
        "contrast": float(prt["contrast"]) if prt_on else 1.0,
        "push": float(neg["push"]) if neg_on else 0.0,
        "dev_fog": float(neg.get("dev_fog", 0.0)) if neg_on else 0.0,
        "layer_speed": tuple(neg.get("layer_speed", (0.0, 0.0, 0.0))) if neg_on else (0.0, 0.0, 0.0),
        "layer_gamma": tuple(neg.get("layer_gamma", (1.0, 1.0, 1.0))) if neg_on else (1.0, 1.0, 1.0),
        "layer_dmax": tuple(neg.get("layer_dmax", (1.0, 1.0, 1.0))) if neg_on else (1.0, 1.0, 1.0),
        "neg_toe_scale": float(neg.get("toe_scale", 1.0)) if neg_on else 1.0,
        "neg_shoulder_scale": float(neg.get("shoulder_scale", 1.0)) if neg_on else 1.0,
        "neg_dmin_offset": float(neg.get("base_density", 0.0)) if neg_on else 0.0,
        "prt_toe_scale": float(prt.get("toe_scale", 1.0)) if prt_on else 1.0,
        "prt_shoulder_scale": float(prt.get("shoulder_scale", 1.0)) if prt_on else 1.0,
        "prt_dmin_offset": float(prt.get("base_density", 0.0)) if prt_on else 0.0,
        "printer": tuple(prt["printer"]) if prt_on else (0.0, 0.0, 0.0),
        "printer_power": float(prt.get("power", 0.0)) if prt_on else 0.0,
        "printer_points": (tuple(prt["printer_points"])
                           if prt_on and "printer_points" in prt else None),
        "printer_cal": (tuple(prt["calibration"])
                        if prt_on and "calibration" in prt else None),
        "print_density_trim": (float(prt.get("print_density_trim", 0.0))
                               if prt_on else 0.0),
        "silver_tone": float(prt.get("silver_tone", 0.0)) if prt_on else 0.0,
        "bleach_bias": (tuple(prt.get("bleach_bias", (1.0, 1.0, 1.0)))
                        if prt_on else (1.0, 1.0, 1.0)),
        "screen_base": float(prt.get("screen_base", 0.0)) if prt_on else 0.0,
        "prt_bleach": float(prt.get("bleach", 0.0)) if prt_on else 0.0,
        "lamp_ceiling": float(lamp.get("ceiling", 50.0)),
        "ceiling_softness": float(lamp.get("softness", 0.5)),
        "halation_amount": float(nh["amount"]) if nh["enabled"] else 0.0,
        "halation_radius": float(nh["radius"]),
        "halation_threshold": float(nh["threshold"]),
        "neg_halation_weights": (tuple(nh["weights"]) if "weights" in nh else None),
        "anti_halation": float(look.get("anti_halation", 0.0)),
        "grain_amount": float(ng["amount"]) if ng["enabled"] else 0.0,
        "grain_size": float(ng["size"]),
        "seed": int(ng["seed"]),
        "neg_grain_density": float(ng.get("density", 1.0)),
        "neg_grain_colour": float(ng.get("colour", 0.35)),
        "texture_sync": bool(tex["sync"]),
        "prt_halation_amount": float(ph["amount"]) if ph["enabled"] else 0.0,
        "prt_halation_radius": float(ph["radius"]),
        "prt_halation_threshold": float(ph["threshold"]),
        "prt_halation_weights": (tuple(ph["weights"]) if "weights" in ph else None),
        "prt_grain_amount": float(pg["amount"]) if pg["enabled"] else 0.0,
        "prt_grain_size": float(pg["size"]),
        "prt_grain_seed": int(pg["seed"]),
        "prt_grain_density": float(pg.get("density", 1.0)),
        "prt_grain_colour": float(pg.get("colour", 0.35)),
        "light_wrap_amount": (float(wrap.get("amount", 0.25))
                              if wrap.get("enabled") else 0.0),
        "light_wrap_radius": float(wrap.get("radius", 28.0)),
        "light_wrap_threshold": wrap.get("threshold"),
        "light_wrap_colour": tuple(wrap.get("tint", (1.0, 0.85, 0.65))),
        "mtf_acutance": float(nmtf.get("acutance", 0.0)),
        "mtf_softness": float(nmtf.get("softness", 0.0)),
        "mtf_radius": float(nmtf.get("radius", 1.2)),
        "mtf_pressure": float(tex.get("mtf_pressure", 1.0)),
        "prt_mtf_acutance": (float(pmtf["acutance"]) if pmtf and "acutance" in pmtf else None),
        "prt_mtf_softness": (float(pmtf["softness"]) if pmtf and "softness" in pmtf else None),
        "prt_mtf_radius": (float(pmtf["radius"]) if pmtf and "radius" in pmtf else None),
        "bleach": float(look["bleach"]),
        "diffusion_amount": float(look.get("diffusion", {}).get("amount", 0.0)),
        "diffusion_radius": float(look.get("diffusion", {}).get("radius", 40.0)),
        "highlight_softness": float(look.get("highlight_softness", 0.35)),
        "midtone_expansion": float(look.get("mid_expansion", 0.0)),
        "chroma_expansion": float(look.get("chroma_expansion", 0.0)),
        "blue_yellow_amount": float(look.get("blue_yellow", 0.0)),
        "output_black": float(look.get("output_black", 0.0)),
        "developer_competition": float(look.get("developer_competition", 0.0)),
        "digital_contrast": float(dig.get("contrast", 1.0)),
        "digital_pivot": float(dig.get("pivot", 0.18)),
        "input_range": float(cond.get("input_range", 0.0)) or None,
        "target_range": float(cond.get("target_range", 0.0)) or None,
        "condition_pivot": float(cond.get("pivot", 0.18)),
        "saturation_aware": float(cond.get("saturation_aware", 1.0)),
        "projector_power": float(proj.get("power", 1.0)),
        "projector_light": tuple(proj.get("light", (1.0, 1.0, 1.0))),
        "processing_mode": int(look.get("mode", 0)),
        "film_filter": look.get("filter", "none"),
        "test_pattern": bool(look.get("test_pattern", False)),
        "saturation": float(look["saturation"]),
        "amount": float(look["amount"]),
        "input_transfer": look["input"],
        "output": look.get("output", "srgb"),
        "preserve_negatives": bool(look.get("preserve_negatives", False)),
        # Advanced photochemical controls
        "neg_response": tuple(look.get("photochemical", {}).get("neg_response", (1.0, 1.0, 1.0))),
        "prt_response": tuple(look.get("photochemical", {}).get("prt_response", (1.0, 1.0, 1.0))),
        "colour_compression": float(look.get("photochemical", {}).get("colour_compression", 0.0)),
        "exp_dep_saturation": float(look.get("photochemical", {}).get("exp_dep_saturation", 0.0)),
        "highlight_crossover": tuple(look.get("photochemical", {}).get("highlight_crossover", (0.0, 0.0, 0.0))),
        "shadow_crossover": tuple(look.get("photochemical", {}).get("shadow_crossover", (0.0, 0.0, 0.0))),
        "highlight_response": float(look.get("photochemical", {}).get("highlight_response", 0.0)),
        "shadow_response": float(look.get("photochemical", {}).get("shadow_response", 0.0)),
        "tonal_pivot": float(look.get("photochemical", {}).get("tonal_pivot", 0.0)),
        "tonal_contrast": float(look.get("photochemical", {}).get("tonal_contrast", 1.0)),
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
