"""Write the starting preset library.

A preset is just a look file with a name. They are checked in, so you can edit
one by hand, drop your own into presets/, and rebuild the plugin to get it in
the menu.
"""

import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from filmlab import look as look_mod  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "presets")


def tweak(base, **deltas):
    for path, value in deltas.items():
        node = base
        keys = path.split(".")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value
    return base


PRESETS = [
    ("portra-400", "portra400", {}),
    ("ektar-punch", "ektar100", {"stages.print.contrast": 1.15, "saturation": 1.08}),
    ("portra-soft", "portra160", {"amount": 0.85, "textures.negative.grain.amount": 0.18}),
    ("gold-200-warm", "gold200", {"stages.print.printer": [0.05, 0.0, -0.05]}),
    ("vision3-500t-2383", "vision3_500t@kodak_2383", {}),
    ("vision3-500t-3510", "vision3_500t@fuji_3510", {}),
    ("vision3-250d-2393", "vision3_250d@kodak_2393", {}),
    ("vision3-500t-pushed-2", "vision3_500t@kodak_2383",
     {"stages.negative.push": 2.0, "textures.negative.grain.amount": 0.26}),
    ("vision3-500t-pulled-1", "vision3_500t@kodak_2383",
     {"stages.negative.push": -1.0, "stages.print.contrast": 0.95}),
    ("bleach-bypass-40", "portra400", {"bleach": 0.4}),
    ("bleach-bypass-80", "vision3_500t@kodak_2383", {"bleach": 0.8}),
    ("eterna-3513", "eterna_500t@fuji_3513di", {}),
    ("hp5-mono", "hp5", {"textures.negative.grain.amount": 0.5}),
    ("half-strength-portra", "portra400", {"amount": 0.5}),
    ('z-ref-genesis-250d-print', 'vision3_250d@kodak_2383', {'textures.negative.grain.amount': 0.16, 'name': 'Genesis - 250D Print'}),
    ('z-ref-genesis-500t-silver', 'vision3_500t@kodak_2383', {'bleach': 0.35, 'textures.negative.grain.amount': 0.24, 'name': 'Genesis - 500T Silver'}),
    ('z-ref-photochemist-dual-emulsion', 'vision3_250d@kodak_2383', {'textures.sync': False, 'textures.negative.grain.amount': 0.18, 'textures.print.grain.amount': 0.08, 'textures.print.halation.amount': 0.1, 'name': 'PhotoChemist - Dual Emulsion'}),
    ('z-ref-spektrafilm-eterna-print', 'eterna_500t@fuji_3513di', {'saturation': 0.88, 'name': 'SpektraFilm - Eterna Print'}),
    ('z-ref-arri-fine-grain', 'vision3_500t@kodak_2383', {'textures.negative.grain.amount': 0.09, 'textures.negative.grain.size': 0.45, 'name': 'ARRI Film Lab - Fine Grain'}),
    ('z-ref-dehancer-small-format', 'vision3_500t@kodak_2383', {'textures.negative.grain.amount': 0.42, 'textures.negative.grain.size': 1.6, 'textures.negative.halation.amount': 0.4, 'name': 'Dehancer - Small Format'}),
    ('z-ref-filmbox-warm-print', 'vision3_250d@kodak_2383', {'stages.print.printer': [0.07, 0, -0.07], 'saturation': 0.92, 'name': 'Filmbox - Warm Print'}),
    ('z-ref-compass-print-timing', 'vision3_250d@kodak_2383', {'stages.print.printer': [0, 0, 0], 'textures.negative.grain.enabled': False, 'textures.negative.halation.enabled': False, 'name': 'Compass - Print Timing'}),
    ('z-ref-nitrate-fine-colour', 'vision3_250d@kodak_2383', {'textures.negative.grain.amount': 0.12, 'saturation': 1.06, 'name': 'Nitrate - Fine Colour'}),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, stock, deltas in PRESETS:
        look = look_mod.from_stock(stock, name=name)
        tweak(look, **deltas)
        # a synced look carries one texture, so the print block follows the
        # negative's rather than going stale in the file
        if look["textures"]["sync"]:
            look["textures"]["print"] = copy.deepcopy(look["textures"]["negative"])
        look_mod.save(look, os.path.join(OUT, f"{name}.json"))
    # clear anything stale so the directory is exactly the library
    keep = {f"{n}.json" for n, _, _ in PRESETS}
    for f in os.listdir(OUT):
        if f.endswith(".json") and f not in keep:
            os.remove(os.path.join(OUT, f))
    print(f"{len(PRESETS)} presets -> {OUT}")


if __name__ == "__main__":
    main()
