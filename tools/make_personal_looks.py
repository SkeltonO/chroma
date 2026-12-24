"""Write the personal starting configurations in personal-looks/.

These are documented starting points for the owner's photographic and
cinematographic workflows (master mandate section 15). They stay separate
from the neutral factory presets in presets/ and are never installed or
shipped as factory defaults.

Run: python3 tools/make_personal_looks.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from filmlab import look  # noqa: E402

OUT = Path("personal-looks")


def textures(doc, grain=None, halation=None, acutance=None, softness=None):
    for side in ("negative", "print"):
        block = doc["textures"][side]
        if grain is None:
            block["grain"]["enabled"] = False
        else:
            block["grain"].update(enabled=grain > 0, amount=max(0.0, float(grain)))
        if halation is None:
            block["halation"]["enabled"] = False
        else:
            block["halation"].update(enabled=halation > 0, amount=max(0.0, float(halation)))
        if acutance is not None:
            block["mtf"]["acutance"] = float(acutance)
        if softness is not None:
            block["mtf"]["softness"] = float(softness)
    return doc


def make(stock, title, *, neg=None, prt=None, top=None, tex=None, diffusion=None):
    doc = look.from_stock(stock, name=title)
    for key, value in (neg or {}).items():
        doc["stages"]["negative"][key] = value
    for key, value in (prt or {}).items():
        doc["stages"]["print"][key] = value
    for key, value in (top or {}).items():
        doc[key] = value
    if diffusion is not None:
        doc["diffusion"] = {"amount": float(diffusion[0]), "radius": float(diffusion[1])}
    textures(doc, **(tex or {}))
    return doc


LOOKS = (
    ("01-natural-editorial", make(
        "vision3_250d@kodak_2383", "Natural Editorial",
        prt={"contrast": 1.02, "shoulder_scale": 0.98},
        top={"saturation": 0.98, "highlight_softness": 0.30},
        tex={"grain": 0.04, "halation": 0.12, "acutance": 0.03})),
    ("02-direct-flash", make(
        "vision3_500t@kodak_2383", "Direct Flash",
        neg={"exposure": -0.10},
        prt={"contrast": 1.06, "toe_scale": 1.05, "shoulder_scale": 0.95},
        top={"highlight_softness": 0.22, "saturation": 0.99},
        tex={"grain": 0.06, "halation": 0.10})),
    ("03-flash-and-ambient-balance", make(
        "vision3_500t@fuji_3510", "Flash and Ambient Balance",
        prt={"contrast": 1.03, "power": 0.02, "printer": [0.02, -0.01, 0.0]},
        top={"highlight_softness": 0.30, "saturation": 0.97},
        tex={"grain": 0.05, "halation": 0.12},
        diffusion=(0.06, 24.0))),
    ("04-concert-led-control", make(
        "vision3_500t@kodak_2383", "Concert LED Control",
        prt={"contrast": 0.96, "bleach": 0.08, "printer": [0.02, 0.0, -0.02]},
        top={"highlight_softness": 0.55, "saturation": 0.94},
        tex={"grain": 0.08, "halation": 0.18})),
    ("05-low-light-documentary", make(
        "vision3_500t@kodak_2383", "Low-Light Documentary",
        neg={"exposure": 0.10, "push": 0.50, "shoulder_scale": 0.92},
        prt={"contrast": 1.04},
        top={"saturation": 0.96, "highlight_softness": 0.35},
        tex={"grain": 0.12, "halation": 0.18})),
    ("06-fashion-neutral", make(
        "portra400", "Fashion Neutral",
        prt={"contrast": 1.0},
        top={"saturation": 0.98, "highlight_softness": 0.25},
        tex={"grain": 0.04, "halation": 0.08})),
    ("07-fashion-density", make(
        "portra160", "Fashion Density",
        prt={"contrast": 1.05, "print_density_trim": 0.06},
        top={"saturation": 1.0, "chroma_expansion": 0.05},
        tex={"grain": 0.03, "halation": 0.08})),
    ("08-cinematic-natural", make(
        "vision3_500t@kodak_2383", "Cinematic Natural",
        prt={"contrast": 1.0, "shoulder_scale": 0.96},
        top={"saturation": 0.96, "highlight_softness": 0.40},
        tex={"grain": 0.07, "halation": 0.20})),
    ("09-controlled-colour-separation", make(
        "ektar100", "Controlled Colour Separation",
        prt={"contrast": 1.02},
        top={"saturation": 0.95, "chroma_expansion": 0.04},
        tex={"grain": 0.03, "halation": 0.07})),
    ("10-warm-print", make(
        "vision3_250d@kodak_2393", "Warm Print",
        prt={"contrast": 0.98, "print_density_trim": 0.02},
        top={"projector": {"power": 1.0, "light": [1.02, 1.0, 0.96]},
             "saturation": 0.98, "highlight_softness": 0.32},
        tex={"grain": 0.05, "halation": 0.12})),
    ("11-cool-urban", make(
        "superia400", "Cool Urban",
        prt={"contrast": 1.04},
        top={"projector": {"power": 1.0, "light": [0.95, 0.99, 1.04]},
             "saturation": 0.97, "highlight_softness": 0.25},
        tex={"grain": 0.06, "halation": 0.10})),
    ("12-monochrome-silver", make(
        "hp5", "Monochrome Silver",
        prt={"contrast": 1.04, "silver_tone": 0.25},
        tex={"grain": 0.12, "halation": 0.15})),
    ("13-monochrome-graphic", make(
        "trix400", "Monochrome Graphic",
        neg={"toe_scale": 1.10, "shoulder_scale": 0.90},
        prt={"contrast": 1.15, "silver_tone": 0.10},
        tex={"grain": 0.06, "halation": 0.10, "acutance": 0.05})),
    ("14-experimental-colour", make(
        "cinestill800t", "Experimental Colour",
        prt={"contrast": 1.0, "bleach": 0.25},
        top={"saturation": 1.08, "mid_expansion": 0.12,
             "chroma_expansion": 0.12, "blue_yellow": 0.08,
             "highlight_softness": 0.30},
        tex={"grain": 0.09, "halation": 0.20},
        diffusion=(0.08, 32.0))),
    ("15-clean-digital-master", make(
        "vision3_250d@kodak_2383", "Clean Digital Master",
        prt={"contrast": 1.0},
        top={"saturation": 1.0, "highlight_softness": 0.15},
        tex={"grain": None, "halation": None, "acutance": 0.06})),
)


def main():
    OUT.mkdir(exist_ok=True)
    for slug, doc in LOOKS:
        look.save(doc, OUT / f"{slug}.json")


if __name__ == "__main__":
    main()
