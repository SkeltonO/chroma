"""One look file that every host understands.

A look is the whole chain, not a single slider: which negative, which print,
how it was developed, how much halation, how much grain, and how much of the
result to blend over the source. Storing that as one JSON document is what lets
the same look move from the CLI to Resolve to Premiere without being
re-authored, and it is what a preset picker in a plugin actually stores.

The file is deliberately flat and boring: no pointers, no expressions, no
version-specific tricks. A host that cannot parse it should reject it rather
than half-apply it, so `validate` is strict.

    {
      "format": "filmlab.look/1",
      "name": "Vision3 500T on 3510",
      "stock": {"negative": "vision3_500t", "print": "fuji_3510"},
      "stages": {
        "negative": {"enabled": true, "exposure": 0.0, "push": 0.0},
        "print":    {"enabled": true, "contrast": 1.0, "printer": [0,0,0]},
        "halation": {"enabled": true, "amount": 0.26, "radius": 9.0, "threshold": 0.55},
        "grain":    {"enabled": true, "amount": 0.2, "size": 0.8, "seed": 0}
      },
      "bleach": 0.0,
      "saturation": 1.0,
      "amount": 1.0,
      "input": "srgb"
    }
"""

import json

from . import pipeline, stocks

FORMAT = "filmlab.look/1"
STAGES = ("negative", "print", "halation", "grain")


def _num(v, lo, hi):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= float(v) <= hi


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
            "negative": {"enabled": True, "exposure": 0.0, "push": 0.0},
            "print": {"enabled": True, "contrast": 1.0, "printer": [0.0, 0.0, 0.0]},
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
                "seed": 0,
            },
        },
        "bleach": 0.0,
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


def validate(look):
    """Raise ValueError with a specific reason if the look cannot be applied."""
    if not isinstance(look, dict):
        raise ValueError("look must be an object")
    if look.get("format") != FORMAT:
        raise ValueError(f"unsupported look format {look.get('format')!r}; expected {FORMAT}")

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

    prt = stages["print"]
    if not _num(prt.get("contrast"), 0.2, 3.0):
        raise ValueError("stages.print.contrast must be between 0.2 and 3.0")
    printer = prt.get("printer")
    if not (isinstance(printer, list) and len(printer) == 3 and all(_num(v, -4, 4) for v in printer)):
        raise ValueError("stages.print.printer must be three numbers between -4 and 4")

    hal = stages["halation"]
    if not _num(hal.get("amount"), 0, 3):
        raise ValueError("stages.halation.amount must be between 0 and 3")
    if not _num(hal.get("radius"), 0, 200):
        raise ValueError("stages.halation.radius must be between 0 and 200 pixels")
    if not _num(hal.get("threshold"), 0, 4):
        raise ValueError("stages.halation.threshold must be between 0 and 4")

    gr = stages["grain"]
    if not _num(gr.get("amount"), 0, 3):
        raise ValueError("stages.grain.amount must be between 0 and 3")
    if not _num(gr.get("size"), 0, 20):
        raise ValueError("stages.grain.size must be between 0 and 20")
    if not isinstance(gr.get("seed"), int):
        raise ValueError("stages.grain.seed must be an integer")

    if not _num(look.get("bleach"), 0, 1):
        raise ValueError("bleach must be between 0 and 1")
    if not _num(look.get("saturation"), 0, 3):
        raise ValueError("saturation must be between 0 and 3")
    if not _num(look.get("amount"), 0, 1):
        raise ValueError("amount must be between 0 and 1")
    if look.get("input") not in ("srgb", "linear"):
        raise ValueError("input must be 'srgb' or 'linear'")
    return look


def chain_kwargs(look):
    """The look, as keyword arguments for pipeline.chain."""
    validate(look)
    s = look["stages"]
    neg, prt, hal, gr = s["negative"], s["print"], s["halation"], s["grain"]
    return {
        "exposure": float(neg["exposure"]) if neg["enabled"] else 0.0,
        "contrast": float(prt["contrast"]) if prt["enabled"] else 1.0,
        "push": float(neg["push"]) if neg["enabled"] else 0.0,
        "printer": tuple(prt["printer"]) if prt["enabled"] else (0.0, 0.0, 0.0),
        "halation_amount": float(hal["amount"]) if hal["enabled"] else 0.0,
        "halation_radius": float(hal["radius"]),
        "grain_amount": float(gr["amount"]) if gr["enabled"] else 0.0,
        "grain_size": float(gr["size"]),
        "seed": int(gr["seed"]),
        "bleach": float(look["bleach"]),
        "saturation": float(look["saturation"]),
        "amount": float(look["amount"]),
        "input_is_linear": look["input"] == "linear",
    }


def apply(image, look):
    """Render an image through a look."""
    stock = stocks.get(stock_name(look))
    return pipeline.chain(image, stock, **chain_kwargs(look))


def save(look, path):
    validate(look)
    with open(path, "w") as f:
        json.dump(look, f, indent=2)
        f.write("\n")
    return path


def load(path):
    with open(path) as f:
        look = json.load(f)
    return validate(look)
