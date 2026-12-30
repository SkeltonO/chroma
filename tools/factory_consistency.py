"""Validate the CHROMA factory preset catalogue and its native menu rows.

Run python3 -m tools.factory_consistency for a summary. Read-only: never
rewrites factory art, presets or OFX descriptor rows.
"""
import json
import math
from pathlib import Path

from tools.powergrade_workflows import element_recipes

ROOT = Path(__file__).resolve().parents[1]
FIELDS = "contrast saturation grain halation diffusion bleach warmth shoulder shadows density".split()
FAMILIES = {
    "Photochemical cinema", "Contemporary cinema", "Historical processes",
    "Editorial and fashion", "Photographic rendering", "Monochrome",
    "Experimental", "Neutral foundations",
}
# Creative range guards; approved values remain untouched, only drift fails.
RANGES = {
    "contrast": (0.7, 1.4), "saturation": (0.0, 1.3),
    "grain": (0.0, 0.6), "halation": (0.0, 0.6), "diffusion": (0.0, 0.2),
    "bleach": (0.0, 0.8), "warmth": (-0.2, 0.2),
    "shoulder": (0.0, 0.7), "shadows": (0.0, 0.4), "density": (-0.1, 0.1),
}


def load(root=ROOT):
    return json.loads((root / "factory/looks.json").read_text(encoding="utf-8"))


def check(root=ROOT):
    data = load(root)
    looks = data["looks"]
    if data.get("schema") != "chroma.factory/1" or not looks:
        raise ValueError("unsupported factory catalogue")
    if len(looks) != 34:
        raise ValueError(f"expected 34 factory looks, found {len(looks)}")
    presets = sorted((root / "presets").glob("*.json"))
    rows = (root / "ofx/src/factory_rows.inc").read_text(encoding="utf-8").splitlines()
    if len(rows) != len(looks):
        raise ValueError("factory_rows.inc does not match factory looks")
    ids, names, signatures = set(), set(), set()
    families = {}
    for look, row in zip(looks, rows):
        name = look["name"]
        if look["id"] in ids or name in names or not look["id"].startswith("studio."):
            raise ValueError(f"duplicate or malformed factory look {name}")
        ids.add(look["id"])
        names.add(name)
        if look["category"] not in FAMILIES or not look["workflow"].strip():
            raise ValueError(f"invalid category or workflow note for {name}")
        families[look["category"]] = families.get(look["category"], 0) + 1
        params = look["parameters"]
        if set(params) != set(FIELDS):
            raise ValueError(f"unexpected parameter keys for {name}")
        for key, value in params.items():
            lo, hi = RANGES[key]
            if not math.isfinite(value) or not lo <= value <= hi:
                raise ValueError(f"out-of-range {key} for {name}: {value}")
            if key in ("grain", "halation", "diffusion", "bleach") and value < 0:
                raise ValueError(f"negative {key} for {name}")
        if look["mono"] and params["saturation"] != 0:
            raise ValueError(f"monochrome look {name} must have zero saturation")
        if not look["mono"] and params["saturation"] == 0:
            raise ValueError(f"colour look {name} has zero saturation")
        signature = tuple(params[key] for key in FIELDS)
        if signature in signatures:
            raise ValueError(f"duplicate parameter recipe for {name}")
        signatures.add(signature)
        deps = look["dependencies"]
        if deps.get("profile") != "Natural v1":
            raise ValueError(f"factory look {name} must keep Natural v1")
        preset_path = root / "presets" / (deps["preset"] + ".json")
        if not preset_path.is_file():
            raise ValueError(f"missing preset dependency {deps['preset']} for {name}")
        preset = json.loads(preset_path.read_text(encoding="utf-8"))
        if preset.get("stock") != deps["stock"]:
            raise ValueError(f"stock mismatch for {name}")
        title, index, *values = json.loads("[" + row.strip()[1:-2] + "]")
        if title != f"{look['category']} / {name}":
            raise ValueError(f"native row title mismatch for {name}")
        if not isinstance(index, int) or not 1 <= index <= len(presets):
            raise ValueError(f"native row index invalid for {name}")
        if presets[index - 1].stem != deps["preset"]:
            raise ValueError(f"native row preset mismatch for {name}")
        mode = {"Technicolor Process III": 8, "Technicolor Process IV": 9}.get(name)
        if deps.get("processingMode") != mode or (mode and values.pop() != mode):
            raise ValueError(f"native process mismatch for {name}")
        if values != [params[key] for key in FIELDS]:
            raise ValueError(f"native row values mismatch for {name}")
    if set(families) != FAMILIES:
        raise ValueError("factory families drifted from the documented eight")
    recipes = element_recipes()
    if len(recipes) != 10 or len(set(recipes)) != 10:
        raise ValueError("expected ten unique Film Elements starting recipes")
    return {
        "schema": data["schema"], "engine": data["engine"], "looks": len(looks),
        "families": dict(sorted(families.items())), "presets": len(presets),
        "natural_profile": "Natural v1", "film_elements_recipes": recipes,
        "duplicate_ids": [], "duplicate_names": [], "duplicate_recipes": [],
        "status": "offline-consistent; host review pending",
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
