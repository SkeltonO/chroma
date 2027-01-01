"""The CHROMA panel: a look-dev surface that is ours, not the host's.

OpenFX plugins cannot draw their own window, so PhotoChemist ships an external
app beside the plugin. This is ours: a local page that mirrors the plugin's
pages, renders through the same engine, and writes the same look document the
presets are built from.

Every change goes through `look.validate` before it touches the render, and the
accepted and rejected ones are both recorded in a change log, so "what did I just
do" has an answer.

    python3 -m filmlab panel                 # http://127.0.0.1:8765
    python3 -m filmlab panel --port 9000 --image plate.png

Standard library only. No build step, no dependency, no network beyond loopback.
"""

import base64
import copy
import hmac
import html
import io
import json
import os
import re
import secrets
import tempfile
import sys
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from . import look as look_mod
from . import curve as C
from . import pipeline, png, stocks, provenance

# (page, path into the look document, label, kind, min, max, step, extra)
# The pages follow the plugin's own order, so a control sits where a colourist
# expects it. `extra` carries choice labels or the display type of a value.
def _f(page, path, label, lo, hi, step, **extra):
    return dict(page=page, path=path, label=label, kind="float",
                min=lo, max=hi, step=step, **extra)


def _b(page, path, label):
    return dict(page=page, path=path, label=label, kind="bool")


def _c(page, path, label, options, **extra):
    pairs = [{"value": v, "label": l} for v, l in options]
    return dict(page=page, path=path, label=label, kind="choice",
                options=pairs, **extra)


_INPUT_LABELS = ("sRGB (Rec.709)", "Scene-linear", "ACEScct", "DaVinci Intermediate",
                 "ACEScct / AP1", "DaVinci Intermediate / Wide Gamut",
                 "ARRI LogC3 EI 800 / AWG3", "Sony S-Log3 / S-Gamut3.Cine",
                 "RED Log3G10 / REDWideGamutRGB")
_OUTPUT_LABELS = ("sRGB", "Linear Rec.709", "Rec.709 Gamma 2.4",
                  "DaVinci Intermediate / Wide Gamut", "ACEScct / AP1")
_MODES = ("Neg to Print", "Scanned Negative", "Print Only", "Digital Look")
_FILTERS = ("None", "85", "85B", "80A", "81EF", "CTO 1/4", "CTB 1/4")

_P1, _P2, _P3 = "1 · Film and Development", "2 · Input Condition", "3 · Film Development"
_P4, _P5, _P6 = "4 · Print", "5 · Textures", "6 · Diffusion"
_P7, _P8, _P9 = "7 · Stock Lab", "8 · Digital Look", "9 · Input / Output"
_P10 = "10 · Advanced Photochemical"

CONTROLS = (
    [dict(page=_P1, path="stock", label="Negative / print", kind="stock")]
    + [_f(_P1, "amount", "Look amount", 0.0, 1.0, 0.01),
       _f(_P1, "stages.negative.exposure", "Exposure (stops)", -4.0, 4.0, 0.01),
       _f(_P1, "stages.print.contrast", "Print contrast (negative gamma)", 0.4, 2.0, 0.01),
       _f(_P1, "stages.negative.push", "Development push / pull", -3.0, 3.0, 0.1),
       _f(_P1, "bleach", "Bleach bypass", 0.0, 1.0, 0.01),
       _f(_P1, "saturation", "Interlayer coupling", 0.0, 2.0, 0.01),
       _f(_P1, "developer_competition", "Shared developer coupling", 0.0, 2.0, 0.01),
       _f(_P1, "stages.print.power", "Printer power", -2.0, 2.0, 0.01),
       _f(_P1, "stages.print.printer_points.0", "Printer points R", 0.0, 50.0, 1.0),
       _f(_P1, "stages.print.printer_points.1", "Printer points G", 0.0, 50.0, 1.0),
       _f(_P1, "stages.print.printer_points.2", "Printer points B", 0.0, 50.0, 1.0),
       _f(_P1, "stages.print.calibration.0", "Calibration R", 0.0, 50.0, 1.0),
       _f(_P1, "stages.print.calibration.1", "Calibration G", 0.0, 50.0, 1.0),
       _f(_P1, "stages.print.calibration.2", "Calibration B", 0.0, 50.0, 1.0),
       _f(_P1, "lamp.ceiling", "Lamp ceiling", 20.0, 80.0, 1.0),
       _f(_P1, "lamp.softness", "Ceiling softness", 0.0, 0.9, 0.01),
       _f(_P1, "stages.print.screen_base", "Screen base density", 0.0, 0.3, 0.005),
       _f(_P1, "highlight_softness", "Highlight softness", 0.0, 1.0, 0.01),
       _f(_P1, "mid_expansion", "Midtone expansion", 0.0, 1.0, 0.01),
       _f(_P1, "chroma_expansion", "Chroma expansion", 0.0, 1.0, 0.01),
       _f(_P1, "projector.power", "Projector power", 0.0, 2.0, 0.01),
       _f(_P1, "projector.light.0", "Projector R", 0.0, 2.0, 0.01),
       _f(_P1, "projector.light.1", "Projector G", 0.0, 2.0, 0.01),
       _f(_P1, "projector.light.2", "Projector B", 0.0, 2.0, 0.01),
       _f(_P1, "output_black", "Black point", -0.2, 0.2, 0.002),
       _f(_P1, "blue_yellow", "Blue vs yellow", -1.0, 1.0, 0.01)]
    # ---- 2. Input Condition: squeeze the scene into the stock's window
    + [_f(_P2, "condition.input_range", "Scene range (stops)", 0.0, 20.0, 0.5),
       _f(_P2, "condition.target_range", "Stock range (stops)", 0.0, 14.0, 0.5),
       _f(_P2, "condition.pivot", "Rescale pivot", 0.01, 1.0, 0.01),
       _f(_P2, "condition.saturation_aware", "Saturation awareness", 0.0, 1.0, 0.01)]
    # ---- 3. Film Development: developer fog and per-layer trims
    + [_f(_P3, "stages.negative.dev_fog", "Developer fog", -0.2, 0.5, 0.005),
       _f(_P3, "stages.negative.layer_speed.0", "Layer speed R", -1.0, 1.0, 0.01),
       _f(_P3, "stages.negative.layer_speed.1", "Layer speed G", -1.0, 1.0, 0.01),
       _f(_P3, "stages.negative.layer_speed.2", "Layer speed B", -1.0, 1.0, 0.01),
       _f(_P3, "stages.negative.layer_gamma.0", "Layer gamma R", 0.5, 1.6, 0.01),
       _f(_P3, "stages.negative.layer_gamma.1", "Layer gamma G", 0.5, 1.6, 0.01),
       _f(_P3, "stages.negative.layer_gamma.2", "Layer gamma B", 0.5, 1.6, 0.01),
       _f(_P3, "stages.negative.layer_dmax.0", "Layer maximum density R", 0.6, 1.2, 0.01),
       _f(_P3, "stages.negative.layer_dmax.1", "Layer maximum density G", 0.6, 1.2, 0.01),
       _f(_P3, "stages.negative.layer_dmax.2", "Layer maximum density B", 0.6, 1.2, 0.01)]
    + [_f(_P3, "stages.print.silver_tone", "Silver tone", -1.0, 1.0, 0.01),
       _f(_P3, "stages.print.bleach_bias.0", "Retained silver R", 0.0, 2.0, 0.01),
       _f(_P3, "stages.print.bleach_bias.1", "Retained silver G", 0.0, 2.0, 0.01),
       _f(_P3, "stages.print.bleach_bias.2", "Retained silver B", 0.0, 2.0, 0.01)]
    # ---- 4. Print: the printer trims, aim and retained-silver tint
    + [_f(_P4, "stages.print.printer.0", "Printer R", -2.0, 2.0, 0.01),
       _f(_P4, "stages.print.printer.1", "Printer G", -2.0, 2.0, 0.01),
       _f(_P4, "stages.print.printer.2", "Printer B", -2.0, 2.0, 0.01),
       _f(_P4, "stages.print.print_density_trim", "Print aim trim", -0.4, 0.4, 0.005)]
    # ---- 5. Textures: both blocks, in the negative-then-print order
    + [_b(_P5, "textures.sync", "Sync neg / print"),
       _f(_P5, "textures.mtf_pressure", "MTF pressure", 0.0, 3.0, 0.01),
       _b(_P5, "textures.negative.halation.enabled", "Neg halation on"),
       _f(_P5, "textures.negative.halation.amount", "Neg halation amount", 0.0, 1.5, 0.01),
       _f(_P5, "textures.negative.halation.radius", "Neg radius (px)", 0.0, 60.0, 0.5),
       _f(_P5, "textures.negative.halation.threshold", "Neg threshold", 0.0, 2.0, 0.01),
       _f(_P5, "textures.negative.halation.weights.0", "Neg bleed weight R", 0.0, 2.0, 0.01),
       _f(_P5, "textures.negative.halation.weights.1", "Neg bleed weight G", 0.0, 2.0, 0.01),
       _f(_P5, "textures.negative.halation.weights.2", "Neg bleed weight B", 0.0, 2.0, 0.01),
       _b(_P5, "textures.negative.light_wrap.enabled", "Light wrap on"),
       _f(_P5, "textures.negative.light_wrap.amount", "Light wrap amount", 0.0, 1.5, 0.01),
       _f(_P5, "textures.negative.light_wrap.radius", "Light wrap radius (px)", 0.0, 120.0, 1.0),
       _f(_P5, "textures.negative.light_wrap.tint.0", "Light wrap tint R", 0.0, 2.0, 0.01),
       _f(_P5, "textures.negative.light_wrap.tint.1", "Light wrap tint G", 0.0, 2.0, 0.01),
       _f(_P5, "textures.negative.light_wrap.tint.2", "Light wrap tint B", 0.0, 2.0, 0.01),
       _b(_P5, "textures.negative.grain.enabled", "Neg grain on"),
       _f(_P5, "textures.negative.grain.amount", "Neg grain amount", 0.0, 1.0, 0.01),
       _f(_P5, "textures.negative.grain.size", "Neg grain size", 0.0, 8.0, 0.1),
       _f(_P5, "textures.negative.grain.seed", "Neg seed", 0.0, 999.0, 1.0),
       _f(_P5, "textures.negative.grain.colour", "Neg grain colour", 0.0, 1.0, 0.01),
       _f(_P5, "textures.negative.grain.density", "Neg grain density response", 0.0, 2.0, 0.01),
       _f(_P5, "textures.negative.mtf.acutance", "Neg MTF acutance", 0.0, 1.0, 0.01),
       _f(_P5, "textures.negative.mtf.softness", "Neg MTF softness", 0.0, 1.0, 0.01),
       _f(_P5, "textures.negative.mtf.radius", "Neg MTF radius (px)", 0.0, 8.0, 0.1),
       _f(_P5, "anti_halation", "Neg anti-halation", 0.0, 1.0, 0.01),
       _b(_P5, "textures.print.halation.enabled", "Print halation on"),
       _f(_P5, "textures.print.halation.amount", "Print halation amount", 0.0, 1.5, 0.01),
       _f(_P5, "textures.print.halation.radius", "Print radius (px)", 0.0, 60.0, 0.5),
       _f(_P5, "textures.print.halation.threshold", "Print threshold", 0.0, 2.0, 0.01),
       _f(_P5, "textures.print.halation.weights.0", "Print bleed weight R", 0.0, 2.0, 0.01),
       _f(_P5, "textures.print.halation.weights.1", "Print bleed weight G", 0.0, 2.0, 0.01),
       _f(_P5, "textures.print.halation.weights.2", "Print bleed weight B", 0.0, 2.0, 0.01),
       _f(_P5, "stages.print.bleach", "Print bleach bypass", 0.0, 1.0, 0.01),
       _b(_P5, "textures.print.grain.enabled", "Print grain on"),
       _f(_P5, "textures.print.grain.amount", "Print grain amount", 0.0, 1.0, 0.01),
       _f(_P5, "textures.print.grain.size", "Print grain size", 0.0, 8.0, 0.1),
       _f(_P5, "textures.print.grain.seed", "Print seed", 0.0, 999.0, 1.0),
       _f(_P5, "textures.print.grain.colour", "Print grain colour", 0.0, 1.0, 0.01),
       _f(_P5, "textures.print.grain.density", "Print grain density response", 0.0, 2.0, 0.01),
       _f(_P5, "textures.print.mtf.acutance", "Print MTF acutance", 0.0, 1.0, 0.01),
       _f(_P5, "textures.print.mtf.softness", "Print MTF softness", 0.0, 1.0, 0.01),
       _f(_P5, "textures.print.mtf.radius", "Print MTF radius (px)", 0.0, 8.0, 0.1)]
    # ---- 6. Diffusion
    + [_f(_P6, "diffusion.amount", "Diffusion amount", 0.0, 1.0, 0.01),
       _f(_P6, "diffusion.radius", "Diffusion radius (px)", 1.0, 200.0, 1.0)]
    # ---- 7. Stock Lab: the fitted curve's shape trims, per stage
    + [_f(_P7, "stages.negative.toe_scale", "Neg toe softness", 0.2, 3.0, 0.01),
       _f(_P7, "stages.negative.shoulder_scale", "Neg shoulder softness", 0.2, 3.0, 0.01),
       _f(_P7, "stages.negative.base_density", "Neg base density", -0.1, 0.2, 0.005),
       _f(_P7, "stages.print.toe_scale", "Print toe softness", 0.2, 3.0, 0.01),
       _f(_P7, "stages.print.shoulder_scale", "Print shoulder softness", 0.2, 3.0, 0.01),
       _f(_P7, "stages.print.base_density", "Print base density", -0.1, 0.2, 0.005)]
    # ---- 8. Digital Look
    + [_f(_P8, "digital.contrast", "Digital contrast", 0.2, 3.0, 0.01),
       _f(_P8, "digital.pivot", "Digital pivot", 0.01, 1.0, 0.01)]
    # ---- 9. Input / Output
    + [_c(_P9, "mode", "Processing mode", list(enumerate(_MODES)), number=True),
       _c(_P9, "rendering", "Rendering", [("legacy", "Legacy"), ("natural-v1", "Natural v1")]),
       _c(_P9, "input", "Input colour space", list(zip(pipeline.TRANSFERS, _INPUT_LABELS))),
       _c(_P9, "output", "Output colour space", list(zip(pipeline.OUTPUTS, _OUTPUT_LABELS))),
       _c(_P9, "filter", "Camera filter", list(zip(pipeline.FILTERS, _FILTERS))),
       _b(_P9, "test_pattern", "Mid-grey test pattern")]
    # ---- 10. Advanced Photochemical
    + [_f(_P10, "photochemical.neg_response.0", "Neg response R", 0.0, 2.0, 0.01),
       _f(_P10, "photochemical.neg_response.1", "Neg response G", 0.0, 2.0, 0.01),
       _f(_P10, "photochemical.neg_response.2", "Neg response B", 0.0, 2.0, 0.01),
       _f(_P10, "photochemical.prt_response.0", "Print response R", 0.0, 2.0, 0.01),
       _f(_P10, "photochemical.prt_response.1", "Print response G", 0.0, 2.0, 0.01),
       _f(_P10, "photochemical.prt_response.2", "Print response B", 0.0, 2.0, 0.01),
       _f(_P10, "photochemical.colour_compression", "Colour compression", 0.0, 1.0, 0.01),
       _f(_P10, "photochemical.exp_dep_saturation", "Exposure-dependent saturation", 0.0, 1.0, 0.01),
       _f(_P10, "photochemical.highlight_crossover.0", "Highlight crossover R", -0.5, 0.5, 0.01),
       _f(_P10, "photochemical.highlight_crossover.1", "Highlight crossover G", -0.5, 0.5, 0.01),
       _f(_P10, "photochemical.highlight_crossover.2", "Highlight crossover B", -0.5, 0.5, 0.01),
       _f(_P10, "photochemical.shadow_crossover.0", "Shadow crossover R", -0.5, 0.5, 0.01),
       _f(_P10, "photochemical.shadow_crossover.1", "Shadow crossover G", -0.5, 0.5, 0.01),
       _f(_P10, "photochemical.shadow_crossover.2", "Shadow crossover B", -0.5, 0.5, 0.01),
       _f(_P10, "photochemical.highlight_response", "Highlight response", 0.0, 1.0, 0.01),
       _f(_P10, "photochemical.shadow_response", "Shadow response", 0.0, 1.0, 0.01),
       _f(_P10, "photochemical.tonal_pivot", "Tonal pivot", -6.0, 6.0, 0.01),
       _f(_P10, "photochemical.tonal_contrast", "Tonal contrast", 0.0, 3.0, 0.01)]
)

# Sliders that only matter when another control opens their gate.
_HALATION_FIELDS = ("amount", "radius", "threshold")
_MIRROR_SUFFIXES = (
    "halation.enabled", "halation.amount", "halation.radius", "halation.threshold",
    "halation.weights.0", "halation.weights.1", "halation.weights.2",
    "grain.enabled", "grain.amount", "grain.size", "grain.seed",
    "grain.colour", "grain.density",
    "mtf.acutance", "mtf.softness", "mtf.radius",
)


def _control_active(look, path):
    """Whether a control currently does anything (the plugin's dimming rules)."""
    if path.startswith(("stages.print.silver_tone", "stages.print.bleach_bias")):
        return bool(look.get("bleach"))
    if path.startswith("digital."):
        return look.get("mode") == 3
    tex = look.get("textures") or {}
    sync = bool(tex.get("sync", True))
    if path.startswith("textures.print."):
        if sync:
            return False
        rest = path[len("textures.print."):]
        block = (tex.get("print") or {})
    elif path.startswith("textures.negative."):
        rest = path[len("textures.negative."):]
        block = (tex.get("negative") or {})
    else:
        return True
    if rest.startswith("halation."):
        if rest == "halation.enabled":
            return True
        return bool((block.get("halation") or {}).get("enabled", True))
    if rest.startswith("grain."):
        if rest == "grain.enabled":
            return True
        return bool((block.get("grain") or {}).get("enabled", True))
    if rest.startswith("light_wrap."):
        if rest == "light_wrap.enabled":
            return True
        return bool((block.get("light_wrap") or {}).get("enabled", False))
    return True


def _mirror_path(look, path):
    """The partner texture control when Sync is on and this path has one."""
    if not bool((look.get("textures") or {}).get("sync", True)):
        return None
    for side, other in (("negative", "print"), ("print", "negative")):
        prefix = f"textures.{side}."
        if not path.startswith(prefix):
            continue
        suffix = path[len(prefix):]
        if suffix not in _MIRROR_SUFFIXES:
            return None
        target = f"textures.{other}.{suffix}"
        try:
            _get(look, target)
        except (KeyError, TypeError):
            return None
        return target
    return None


THUMB_WIDTH = 360
PRESET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "presets")


def chart(width=THUMB_WIDTH, height=None):
    """The test image: a ramp, a mid-grey field, and saturated patches.

    Enough for a colour control to show itself and for a texture control to have
    an edge to work on, without needing a plate on disk.
    """
    height = height or max(1, int(round(width * 9 / 16)))
    x = np.linspace(0.0, 1.0, width)[None, :, None]
    img = np.repeat(np.repeat(x, height, axis=0), 3, axis=2)
    band = max(1, height // 5)
    img[0:band, :, :] = 0.18
    img[-band:, :, :] = 0.0
    for i, colour in enumerate([(0.85, 0.15, 0.1), (0.15, 0.6, 0.2), (0.1, 0.25, 0.8)]):
        x0 = int(width * (0.1 + 0.28 * i))
        img[band:2 * band, x0:x0 + width // 12] = colour
    return np.clip(img, 0.0, 1.0)


def _get(doc, path):
    if path == "rendering":
        return doc.get(path, "legacy")
    node = doc
    for key in path.split("."):
        if isinstance(node, list):
            node = node[int(key)]
        else:
            node = node[key]
    return node


def _set(doc, path, value):
    keys = path.split(".")
    node = doc
    for key in keys[:-1]:
        if isinstance(node, list):
            node = node[int(key)]
        else:
            node = node[key]
    last = int(keys[-1]) if isinstance(node, list) else keys[-1]
    node[last] = value


def curve_points(look, n=64):
    """The negative and print HD curves, sampled from the engine's own maths.

    This is what the Film Stock Editor draws: density against log exposure, per
    layer. It is computed with the same `_calibrate` the render uses, so what the
    panel plots is what the panel renders.
    """
    kw = look_mod.chain_kwargs(look)
    stock = stocks.get(look_mod.stock_name(look))
    neg, prt, speed, _, _ = pipeline._calibrate(
        stock, kw["contrast"], kw["push"], kw["dev_fog"], kw["print_density_trim"],
        kw["layer_gamma"], kw["layer_dmax"], kw["layer_speed"],
        kw["neg_toe_scale"], kw["neg_shoulder_scale"], kw["neg_dmin_offset"],
        kw["prt_toe_scale"], kw["prt_shoulder_scale"], kw["prt_dmin_offset"])
    def sample(params, xs):
        """Per-layer curves: the stock parameters are three-element vectors."""
        out = np.zeros((xs.size, 3))
        for c in range(3):
            one = {k: (float(np.asarray(v).ravel()[c]) if np.ndim(v) else float(v))
                   for k, v in params.items()}
            out[:, c] = C.curve(xs, **one)
        return out

    xs = np.linspace(-6.0, 6.0, n)
    neg_d = C.adjust_density(xs, sample(neg, xs), kw["curves"], "negative")
    xp = np.linspace(-3.0, 3.0, n)
    prt_d = C.adjust_density(xp, sample({**prt, "speed": speed}, xp), kw["curves"], "print")
    return {
        "neg": [[float(xs[i])] + [float(neg_d[i][c]) for c in range(3)] for i in range(n)],
        "print": [[float(xp[i])] + [float(prt_d[i][c]) for c in range(3)] for i in range(n)],
    }


class PanelModel:
    """The look being edited, and the rules about changing it.

    A change is applied, validated, and then either kept or rolled back. The log
    records both, with the validator's own message, so a rejected edit is as
    visible as an accepted one.
    """

    def __init__(self, stock_name="vision3_500t@kodak_2383", image=None, presets_dir=None):
        self.look = look_mod.from_stock(stock_name)
        self.image = chart() if image is None else self._load_image(image)
        self.presets_dir = presets_dir or os.path.expanduser("~/.filmlab/presets")
        self.factory_dir = None if presets_dir else PRESET_DIR
        self.log = []
        self._render = None

    @staticmethod
    def _load_image(path):
        img = png.read(path)
        if img.ndim != 3 or img.shape[2] != 3:
            raise ValueError("panel image must be RGB")
        scale = max(1, int(round(img.shape[1] / THUMB_WIDTH)))
        return np.ascontiguousarray(img[::scale, ::scale])

    # ---- state -----------------------------------------------------------

    def controls(self):
        out = []
        for c in CONTROLS:
            path = c["path"]
            if c["kind"] == "stock":
                options = list(stocks.all_stocks())
                out.append({"page": c["page"], "path": path, "label": c["label"],
                            "kind": "stock", "value": look_mod.stock_name(self.look),
                            "options": options,
                            "labels": {k: stocks.get(k)["label"] for k in options},
                            "categories": {k: stocks.stock_category(k) for k in options},
                            "active": True})
                continue
            item = {"page": c["page"], "path": path, "label": c["label"],
                    "kind": c["kind"], "value": _get(self.look, path),
                    "active": _control_active(self.look, path)}
            if c["kind"] == "choice":
                item["options"] = c["options"]
                if c.get("number"):
                    item["number"] = True
            elif c["kind"] == "float":
                item.update(min=c["min"], max=c["max"], step=c["step"])
            out.append(item)
        return out

    def render(self):
        """The current look, rendered. Cached until something changes."""
        if self._render is None:
            result = look_mod.apply(self.image, self.look)
            self._render = result if self.look.get("rendering") == "natural-v1" else np.clip(result, 0., 1.)
        return self._render

    def display_image(self):
        """The current render decoded for an sRGB preview surface."""
        encoded = self.render()
        output = self.look.get("output", "srgb")
        if output == "srgb":
            return encoded
        natural = self.look.get("rendering") == "natural-v1"
        linear = pipeline.decode_output(encoded, output, signed=natural)
        if natural and output in ("linear", "acescct", "davinci_intermediate"):
            linear = pipeline.natural_display(linear)
        return np.clip(pipeline.linear_to_srgb(np.clip(linear, 0.0, 1.0)), 0.0, 1.0)

    def stock_lists(self, action=None, code=None):
        """One marker per stable key, shared by local editors but never embedded in grades."""
        folder = Path(self.presets_dir) / ".stock-browser"
        if action is not None:
            if (action not in ("star", "unstar", "recent") or not isinstance(code, str)
                    or (code not in stocks.STOCKS and code not in stocks.PRINT)):
                raise ValueError("Unknown stock preference")
            folder.mkdir(parents=True, exist_ok=True)
            marker = folder / (code + (".recent" if action == "recent" else ".star"))
            if action == "unstar":
                marker.unlink(missing_ok=True)
            else:
                marker.touch()
        favourites, recent = [], []
        for entry in folder.glob("*"):
            if entry.stem not in stocks.STOCKS and entry.stem not in stocks.PRINT:
                continue
            if entry.suffix == ".star":
                favourites.append(entry.stem)
            elif entry.suffix == ".recent":
                recent.append((entry.stat().st_mtime_ns, entry.stem))
        return {"favourites": sorted(favourites),
                "recent": [k for _, k in sorted(recent, reverse=True)]}

    def editor_data(self):
        sources = {**provenance.STILL_SOURCE, **provenance.NEGATIVE_SOURCE, **provenance.PRINT_SOURCE}
        return {"evidence": {k: ("Reported H&D fit" if status == "measured" else "Modelled")
                             + (f" · {pub}" if pub else " · no publication ID") for k, (status, pub) in sources.items()},
                "aliases": {k: (provenance.PUBLICATIONS.get(pub, "") + " " + provenance.STOCK_ALIASES.get(k, "")).strip()
                            for k, (_, pub) in sources.items()},
                "lists": self.stock_lists(),
                "defaultPrint": stocks.DEFAULT_PRINT,
                "basis": {stage + "_" + kind: C.response_basis(stage, kind).tolist()
                          for stage in ("negative", "print") for kind in ("sensitivity", "dye")},
                "negative": {k: v["label"] for k, v in {**stocks.NEGATIVE, **stocks.STILLS}.items()},
                "stills": list(stocks.STILLS),
                "categories": {k: stocks.stock_category(k)
                               for k in (*stocks.NEGATIVE, *stocks.STILLS, *stocks.PRINT)},
                "categoryOrder": list(stocks.CATEGORY_ORDER),
                "print": {k: v["label"] for k, v in stocks.PRINT.items()}}

    def curves(self):
        return {**curve_points(self.look, 65), "offsets": self.look.get("curves", {})}

    def presets(self):
        out = {}
        for folder in (self.factory_dir, self.presets_dir):
            if not folder or not os.path.isdir(folder):
                continue
            for name in sorted(os.listdir(folder)):
                if not name.endswith(".json"):
                    continue
                try:
                    doc = look_mod.load(os.path.join(folder, name))
                except (OSError, ValueError, KeyError, TypeError):
                    continue
                out[name] = {"name": name[:-5], "label": doc["name"],
                             "stock": look_mod.stock_name(doc), "custom": folder == self.presets_dir,
                             "category": stocks.stock_category(look_mod.stock_name(doc))}
        return sorted(out.values(), key=lambda p: (not p["custom"], p["label"].casefold()))

    def preset(self, action, name, document=None, *, size=33, new_name=None):
        result = self._preset(action, name, document, size=size, new_name=new_name)
        if action in ("save", "rename", "duplicate", "delete", "import"):
            from .personal import sync
            sync(self.presets_dir)
        return result

    def _preset(self, action, name, document=None, *, size=33, new_name=None):
        """Keep personal looks separate from installed presets across upgrades."""
        safe = str(name).strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}", safe) or safe.endswith("."):
            raise ValueError("preset name must start with a letter or digit and use letters, digits, spaces, dots, dashes or underscores (max 64)")
        path = os.path.join(self.presets_dir, safe + ".json")
        if action in ("save", "import") and self.factory_dir and not os.path.exists(path):
            if os.path.exists(os.path.join(self.factory_dir, safe + ".json")):
                raise ValueError("Choose a new name to make a copy of a factory preset.")
        if action in ("rename", "delete") and not os.path.isfile(path):
            raise ValueError("Select a personal preset first.")
        from .personal import backup
        if action == "duplicate" and not os.path.isfile(path) and self.factory_dir:
            path = os.path.join(self.factory_dir, safe + ".json")
        if action in ("rename", "duplicate"):
            if os.path.islink(path) or not os.path.isfile(path):
                raise ValueError("Select a saved preset first.")
            if not isinstance(new_name, str) or not new_name.strip():
                raise ValueError("Enter the new name first.")
            # Use import's validated, no-clobber writer on an isolated model.
            # Renaming a saved preset should never discard live, unsaved edits.
            doc = look_mod.load(path)
            if action == "rename":
                backup(path)
            copy.copy(self)._preset("import", new_name, doc)
            if action == "duplicate":
                return f"Duplicated {safe} as {new_name.strip()}"
            os.remove(path)
            return f"Renamed {safe} to {new_name.strip()}"
        if action == "load" and not os.path.exists(path) and self.factory_dir:
            path = os.path.join(self.factory_dir, safe + ".json")
        if action in ("save", "export", "import"):
            doc = copy.deepcopy(look_mod.validate(document) if action == "import" else self.look)
            doc["name"] = safe
            if action == "export":
                path = os.path.expanduser("~/Downloads/CHROMA-" + safe + ".json")
            folder = os.path.dirname(path)
            os.makedirs(folder, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=folder) as staging:
                temp = os.path.join(staging, "look.json")
                look_mod.save(doc, temp)
                if action == "save":
                    if os.path.lexists(path):
                        backup(path)
                    os.replace(temp, path)
                else:
                    try:
                        os.link(temp, path)
                    except FileExistsError:
                        raise ValueError("File already exists. Choose another preset name.") from None
            if action == "import":
                self.preset("load", safe)
                return f"Imported {safe}"
            return f"Exported {path}" if action == "export" else f"Saved {safe}"
        if action in ("cube", "download"):
            from .export_lut import to_cube
            if type(size) is not int or size not in (17, 33, 65):
                raise ValueError("Choose a 17, 33 or 65 point LUT.")
            if action == "download":
                root = os.path.expanduser("~/Downloads")
                os.makedirs(root, exist_ok=True)
            elif sys.platform == "darwin":
                root = "~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"
            elif os.name == "nt":
                root = os.path.join(os.environ["APPDATA"], "Blackmagic Design/DaVinci Resolve/Support/LUT")
            else:
                root = os.path.join(os.getenv("XDG_DATA_HOME", "~/.local/share"), "DaVinciResolve/LUT")
            if action == "cube":
                root = os.path.expanduser(os.getenv("FILMLAB_LUT_DIR", root))
            if not os.path.isdir(root):
                raise ValueError("Open Resolve once to create its LUT folder")
            target = os.path.join(root, "CHROMA-" + safe + ".cube")
            with tempfile.TemporaryDirectory(dir=root) as folder:
                temp = os.path.join(folder, "export.cube")
                to_cube(look_mod.stock_name(self.look), temp, size=size, look=self.look, resolve=True)
                try:
                    os.link(temp, target)
                except FileExistsError:
                    raise ValueError("LUT already exists. Choose another name.") from None
            return f"Exported {target}" + (". Refresh LUTs in Resolve." if action == "cube" else "")
        if action == "load":
            saved = look_mod.load(path)
            def overlay(defaults, values):
                for key, value in values.items():
                    if isinstance(value, dict) and isinstance(defaults.get(key), dict):
                        overlay(defaults[key], value)
                    else:
                        defaults[key] = value
                return defaults
            self.look = overlay(look_mod.from_stock(look_mod.stock_name(saved)), saved)
            self._render = None
            return f"loaded {safe}"
        if action == "delete":
            backup(path)
            os.remove(path)
            return f"deleted {safe}"
        raise ValueError(f"unknown preset action {action!r}")

    def draft_preview(self, curves, edits):
        """Render a reduced plate without changing the active look or cache."""
        draft = copy.copy(self)
        draft.log = []
        step = max(1, (max(self.image.shape[:2]) + 199) // 200)
        draft.image = self.image[::step, ::step]
        draft.set("curves", curves)
        sliders = {c["path"] for c in CONTROLS if c["kind"] == "float"}
        if not isinstance(edits, dict) or not edits.keys() <= sliders:
            raise ValueError("unknown draft slider")
        for path, value in edits.items():
            if type(value) not in (float, int) or not np.isfinite(float(value)):
                raise ValueError("invalid draft number")
            ok, message, _ = draft.set(path, value)
            if not ok:
                raise ValueError(message)
        return {"thumbnail": draft.thumbnail(), "curves": draft.curves()}

    def thumbnail(self, source=False):
        image = self.image if source else self.display_image()
        pixels = np.rint(np.clip(image, 0, 1)*255).astype(np.uint8)
        return base64.b64encode(png.encode(pixels, compression=1)).decode("ascii")

    # ---- changes ---------------------------------------------------------

    def set(self, path, value):
        """Apply one edit, keeping it only if the look still validates."""
        if path in ("stock.negative", "stock.print"):
            stage = path.split(".")[1]
            options = stocks.NEGATIVE if stage == "negative" else stocks.PRINT
            if not isinstance(value, str) or value not in options:
                raise ValueError("Unknown stage stock")
            pair = self.look["stock"].copy()
            fixed = "still" in pair
            if fixed:
                if stage == "print":
                    raise ValueError("Fixed finish. Choose a cinema negative before changing print.")
                pair = {"print": stocks.DEFAULT_PRINT[value]}
            pair[stage] = value
            selected = look_mod.from_stock(pair["negative"] + "@" + pair["print"])
            retained = {k: v for k, v in self.look.get("curves", {}).items()
                        if not fixed and k.split("_")[0] != stage}
            candidate = {**self.look, "stock": selected["stock"], "name": selected["name"],
                         "curves": retained}
            look_mod.validate(candidate)
            self.look = candidate
            self._render = None
            return self._record(path, value, True, "stock loaded")
        if path == "stock":
            candidate = look_mod.from_stock(str(value))
            self.look = candidate
            self._render = None
            return self._record(path, value, True, "stock loaded")
        if path == "curves":
            candidate = {**self.look, "curves": value}
            look_mod.validate(candidate)
            self.look = candidate
            self._render = None
            return self._record(path, value, True, "curves updated")
        before = _get(self.look, path)
        if path.endswith(".seed") or path == "mode":
            if isinstance(value, bool):
                return False, f"{path} must be a number", before
            try:
                value = int(round(float(value)))
            except (TypeError, ValueError):
                return False, f"{path} must be an integer", before
        candidate = json.loads(json.dumps(self.look))
        try:
            _set(candidate, path, value)
            mirror = _mirror_path(self.look, path)
            if mirror:
                _set(candidate, mirror, value)
            look_mod.validate(candidate)
        except (KeyError, IndexError, OverflowError, TypeError, ValueError) as exc:
            self.log.append({"path": path, "value": value, "ok": False, "message": str(exc)})
            return False, str(exc), before
        self.look = candidate
        self._render = None
        return self._record(path, value, True, "ok")

    def _record(self, path, value, ok, message):
        self.log.append({"path": path, "value": value, "ok": ok, "message": message})
        return True, message, _get(self.look, path) if path != "stock" else look_mod.stock_name(self.look)

    def save(self, path):
        look_mod.save(self.look, path)
        self.log.append({"path": path, "value": None, "ok": True, "message": "saved"})
        return path


PAGE = """<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CHROMA panel</title>
<style>
 :root{color-scheme:dark}
 body{font:13px/1.4 -apple-system,BlinkMacSystemFont,sans-serif;margin:0;display:flex;height:100vh}
 #side{width:340px;overflow-y:auto;padding:12px;border-right:1px solid #333}
 #main{flex:1;display:flex;align-items:center;justify-content:center;background:#111}
 img{max-width:100%;max-height:100%;image-rendering:auto}
 h2{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#8a8a8a;margin:14px 0 6px}
 .row{display:grid;grid-template-columns:1fr 46px;gap:6px;align-items:center;margin:3px 0}
 .row label{grid-column:1/3;font-size:12px;color:#ccc}
 input[type=range]{width:100%}
 input[type=number]{width:46px;background:#222;color:#eee;border:1px solid #444}
 select{width:100%;background:#222;color:#eee;border:1px solid #444}
 #msg{position:fixed;bottom:0;left:0;right:0;padding:4px 8px;background:#1b1b1b;color:#9ad;font-size:12px}
 .cap{font-size:11px;color:#8a8a8a;margin:2px 0 4px}
 canvas{background:#0b0b0b;border:1px solid #2a2a2a}
 .prow{display:flex;gap:4px;margin:3px 0}
 .prow select{flex:1}
 button{background:#2a2a2a;color:#ddd;border:1px solid #444;padding:3px 7px;font-size:12px}
 .bad{color:#e88}
 .row.dim{opacity:.35}
 .row.dim input,.row.dim select{pointer-events:none}
 h3{font-size:10px;text-transform:uppercase;letter-spacing:.09em;color:#777;margin:10px 0 3px}
 body{background:#161616;color:#dedede;overflow:hidden;font-size:12px}
 #side{box-sizing:border-box;width:clamp(320px,36vw,460px);flex:none;background:#242424;border-left:1px solid #393939;padding:14px 16px 42px;overflow:auto;order:2}
 #main{min-width:0;flex-direction:column;background:#101010;padding-bottom:24px}
 #bar{display:flex;align-items:center;gap:6px;align-self:stretch;background:#242424;border-bottom:1px solid #363636;padding:7px 10px;flex-wrap:wrap}
 #bar span{margin-right:auto;color:#aaa;font-variant-numeric:tabular-nums}
 #viewer{flex:1;min-height:0;width:100%;display:grid;place-items:center;overflow:hidden}
 #frame{position:relative;touch-action:none}
 #frame img{display:block;width:100%;height:100%;user-select:none;-webkit-user-drag:none}
 #source,#line{position:absolute;inset:0;pointer-events:none}
 #line{width:1px;background:white;box-shadow:0 0 3px black}
 #frame [hidden]{display:none}
 #plots:not([hidden]){display:flex;gap:8px;padding:8px;background:#1c1c1c}
 #plots>div{min-width:0}
 #plots canvas{width:100%;height:auto}
 #editor{background:#242424;box-sizing:border-box;padding:10px 18px 30px;overflow:auto;flex:1;min-width:0}
 #editor:not([hidden]){display:flex;flex-direction:column;gap:8px}
 #editor.withPreview{flex:1.45}
 #main[hidden],#editor [hidden]{display:none}
 .tools,.strip{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
 .strip{gap:0;background:#353535;border-radius:5px;overflow:hidden}
 button,select,input{font:inherit;box-sizing:border-box;accent-color:#ff575e}
 button,select,#stockName{border:0;border-radius:4px;background:#353535;color:#eee;padding:5px 10px}
 button:hover{background:#484848}
 button[aria-pressed=true],#stockSave{background:#ff575e;color:white}
 #editor .strip button{font-weight:600;padding:5px 18px}
 #editor select{width:auto;flex:1;min-width:110px}
 #editor label{display:flex;align-items:center;gap:4px}
 #editor h4{font-size:14px;margin:4px 0 0}
 #chart{display:block;box-sizing:border-box;flex:1;min-height:245px;width:100%;border:0;touch-action:none;cursor:ns-resize}
 #editor .meters{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px 14px}
 #editor .meters label{display:block;color:#bbb;font-size:11px;font-variant-numeric:tabular-nums}
 #editor input[type=range]{appearance:none;-webkit-appearance:none;height:5px;border:0;background:linear-gradient(to right,#ff575e var(--value,50%),#393939 var(--value,50%));border-radius:3px;margin:9px 0 6px;display:block}
 #editor input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;background:#ddd;width:16px;height:16px;border-radius:50%}
 #editor input[type=range]::-moz-range-thumb{background:#ddd;width:16px;height:16px;border:0;border-radius:50%}
 #editor footer{display:flex;gap:8px;flex-wrap:wrap;align-items:center;padding-top:6px;border-top:1px solid #393939}
 #stockName{flex:1;background:#181818;min-width:90px}
 #readout{display:flex;justify-content:space-between;font:11px Menlo,monospace;gap:8px;flex-wrap:wrap}
 #msg{background:#202020;color:#bbb;font-size:11px;border-top:1px solid #333}
 #msg.bad{color:#faa}
 #fse-open{width:100%}
 .cap,h2,h3{color:#aaa}
 @media(max-width:800px){body{flex-direction:column}#main{flex:none;height:36vh;padding:0}#side,#editor{width:100%;flex:1}#plots{display:none!important}#editor .strip button{padding:5px 10px}}
 #editor>*:not(#chart){flex-shrink:0}
 #editor .strip button{padding-inline:clamp(7px,1.1vw,16px)}
 #editor select,#stockName{max-width:100%;flex-basis:140px}
 #editor .meters label{min-width:0}
 #editor .meters output{float:right;color:#eee}
 #editor .meters input{touch-action:pan-y}
 #editor,#main,#side{min-height:0}
 #masterState{color:#bedcc8;font-size:11px;letter-spacing:.02em}
 #masterState[data-draft]{color:#efc489}
 @media(max-width:1000px),(max-height:680px){
   #editor{padding:8px 10px 32px}
   #editor:not([hidden]),.tools{gap:5px}
   #chart{min-height:195px}
   #bar{padding:5px;gap:4px}
   #bar button{padding:5px 7px}
 }
 @media(max-width:520px){
   #editor .meters{grid-template-columns:repeat(2,minmax(0,1fr))}
   #size,.tools>b{display:none}
   #chart{min-height:180px}
 }
</style>
%SIDEBAR%
<div id="main">
 <div id="bar"><strong id="masterState" title="Local master output on the current still">Master</strong><button id="resolveFrame" title="Capture the graded Resolve viewer once. Bypass existing looks first to avoid applying them twice.">Use Resolve frame</button><button id="openPlate">Open still…</button><input hidden type="file" id="file" accept="image/png,image/jpeg,image/webp">
 <span id="size"></span><button id="original" aria-pressed="false">Original</button><button id="split" aria-pressed="false">Split</button></div>
 <div id="viewer"><div id="frame">
 <img id="preview" alt="Film preview" src="data:image/png;base64,%THUMB%">
 <img id="source" hidden alt="Original" src="data:image/png;base64,%SOURCE%">
 <div id="line" hidden></div></div></div>
 <section id="editor" hidden>
  <div class="tools"><b>View</b><div class="strip" id="stages"></div>
   <select hidden id="stage"><option value="negative">Negative</option><option value="print">Print</option></select>
   <b>Chart</b><div class="strip" id="charts"></div>
   <select hidden id="kind"><option value="sensitivity">Sensitivity</option><option value="dye">Dye</option><option selected value="hd">HD</option></select>
   <label><input type="checkbox" id="showPreview" checked>Preview</label>
   <label id="liveLabel" hidden title="Send stocks, curves, exposure and printer power to the launching Resolve node."><input id="liveNode" type="checkbox" checked><span id="liveStatus" role="status">Live stock</span></label>
   <span id="previewOnly" class="cap" title="Open Film Stock Editor from a CHROMA node on the active clip to update Resolve.">Preview only · open from a CHROMA node to grade Resolve</span>
   <button id="closeEditor" style="margin-left:auto">Overview</button></div>
  <div class="tools"><b>Presets</b><select id="catalog" aria-label="Load preset"></select>
   <button id="newLook" title="Save the current settings as a new preset">+ New</button>
   <button id="duplicateLook" hidden>Duplicate</button><button id="renameLook" hidden>Rename</button><button id="deleteLook" hidden>Delete</button>
   <span class="cap" id="responseNote">Local preview</span><button id="resetLayer">Reset layer</button></div>
  <h4 id="chartTitle"></h4>
  <canvas id="chart" width="780" height="368" aria-label="Editable layer response"></canvas>
  <div class="tools"><div class="strip" id="channels"></div>
   <select hidden id="layer"><option value="2">B</option><option value="1">G</option><option value="0">R</option></select>
   <select id="stockScope" aria-label="Stock category"><option value="">All stocks</option><option value="favourites">Favourites</option><option value="recent">Recent</option></select>
   <input type="search" id="stockFilter" placeholder="Name or code…" aria-label="Filter stocks" style="max-width:125px">
   <select id="stockChoice" aria-label="Stage stock"></select>
   <button id="stockStar" aria-label="Favourite stock" aria-pressed="false">★</button>
   <button id="stockApply">Apply stock</button>
   <label><input type="checkbox" checked id="handles">Handles</label></div>
  <div class="cap" id="stockEvidence" role="status"></div>
  <div id="meters" class="meters"></div><div id="readout"></div>
  <footer><input id="stockName" placeholder="Stock preset name"><button id="stockSave">Save preset</button><button id="stockExport">Export JSON</button>
  <button id="stockImport">Import JSON</button><input hidden type="file" id="stockFile" accept=".json,application/json">
  <button id="copyMaster" title="Copy negative and print HD, sensitivity and dye edits for the CHROMA Master curves field in Resolve">Copy master curves</button>
  <div class="tools" style="width:100%">
   <select id="lutSize" aria-label="LUT grid size" style="flex:0 0 76px;min-width:76px">
    <option value="17">17³</option><option value="33" selected>33³</option><option value="65">65³</option>
   </select>
   <button id="downloadCube" title="Save to Downloads">Download .cube</button>
   <button id="cube">Export to Resolve</button><span class="cap">Colour only · no spatial effects</span>
  </div>
  <input id="masterText" hidden readonly aria-label="Copy these stock curves to Master curves in Resolve" style="width:100%"></footer>
 </section>
 <div id="plots">
   <div><div class="cap">Negative HD curve</div><canvas id="neg" width="300" height="150"></canvas></div>
   <div><div class="cap">Print HD curve</div><canvas id="prt" width="300" height="150"></canvas></div>
 </div>
</div>
<div id="msg">&nbsp;</div>
<script>
const TOKEN = '%TOKEN%';
const preview = document.getElementById('preview');
const msg = document.getElementById('msg');
function say(text, bad){ msg.textContent = text; msg.className = bad ? 'bad' : ''; }
async function post(url, body){
  const r = await fetch(url, {method:'POST',
                              headers:{'content-type':'application/json', 'x-chroma-token': TOKEN},
                              body: JSON.stringify(body || {})});
  return [r.status, await r.json()];
}
function selectors(path){ return {
  path: '[data-path="' + path + '"]',
  num: '[data-num="' + path + '"]',
  row: '[data-row="' + path + '"]' }; }
function syncControls(controls){
  if (!controls) return;
  for (const c of controls){
    const s = selectors(c.path);
    const el = document.querySelector(s.path);
    if (!el) continue;
    if (el.type === 'checkbox') el.checked = !!c.value;
    else if (c.kind === 'choice' || c.kind === 'stock') el.value = String(c.value);
    else {
      el.value = c.value;
      const num = document.querySelector(s.num);
      if (num) num.value = Number(c.value).toFixed(3);
    }
    el.disabled = !c.active;
    const row = document.querySelector(s.row);
    if (s.num && document.querySelector(s.num)) document.querySelector(s.num).disabled=!c.active;
    if (row) row.classList.toggle('dim', !c.active);
    const num = document.querySelector(s.num);
    if (num) num.disabled = !c.active;
  }
}
function masterState(draft){
  const state=byId('masterState');
  state.toggleAttribute('data-draft',draft);
  state.textContent=draft?'Master · draft':'Master';
}
function refresh(body){
  if(body.message==='stock loaded')byId('masterText').hidden=true;
  masterState(false);
  if (body.thumbnail) preview.src = 'data:image/png;base64,' + body.thumbnail;
  if (body.curves) {
    points=body.curves;
    if(body.message==='stock loaded')offsets=points.offsets;
    drawCurves(points);plotEditor();
  }
  if (body.controls) syncControls(body.controls);
  if(body.message==='stock loaded')sendStock();
}
document.querySelectorAll('[data-path]').forEach(el => {
  const path = el.dataset.path;
  const kind = el.dataset.kind;
  const num = document.querySelector(`[data-num="${path}"]`);
  let timer = null;
  const flush = () => {
    if (!timer) return;
    clearTimeout(timer);timer=null;
    const value=previewEdits[path];delete previewEdits[path];send(value);
  };
  const send = value => commit(path,value);
  if (kind === 'bool') el.onchange = () => send(el.checked);
  else if (kind === 'stock') el.onchange = () => send(el.value);
  else if (kind === 'choice') el.onchange = () => send(el.dataset.numeric ? Number(el.value) : el.value);
  else {
    el.oninput = () => { clearTimeout(timer); const v = parseFloat(el.value);
                         if (num) num.value = v.toFixed(3);
                         previewEdits[path]=v;schedulePlot();draftPreview();
                         if(isNodeTrim(path))sendStock();
                         timer = setTimeout(flush, 180); };
    el.onchange = flush;
    if (num) num.onchange = () => { clearTimeout(timer);timer=null;delete previewEdits[path];el.value = num.value; send(parseFloat(num.value)).then(ok=>{if(ok&&isNodeTrim(path))sendStock()}); };
  }
});
function drawPlot(cv, pts, xr, yr){
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height, pad = 6;
  ctx.clearRect(0, 0, W, H);
  ctx.strokeStyle = '#2a2a2a'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, H/2); ctx.lineTo(W-pad, H/2); ctx.stroke();
  const X = v => pad + (v - xr[0]) / (xr[1] - xr[0]) * (W - 2*pad);
  const Y = v => H - pad - (v - yr[0]) / (yr[1] - yr[0]) * (H - 2*pad);
  const colours = ['#ff6b6b', '#6bff8f', '#6b9bff'];
  for (let c = 0; c < 3; c++) {
    ctx.beginPath();
    pts.forEach((p, i) => { const x = X(p[0]), y = Y(p[c+1]);
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.strokeStyle = colours[c]; ctx.lineWidth = 1.5; ctx.stroke();
  }
}
function drawCurves(curves){
  if (!curves) return;
  drawPlot(document.getElementById('neg'), curves.neg, [-6, 6], [0, 3]);
  drawPlot(document.getElementById('prt'), curves.print, [-3, 3], [0, 3]);
}
const byId = id => document.getElementById(id);
const frame=byId('frame'), viewer=byId('viewer'), source=byId('source');
document.body.append(byId('editor'));
function fit(){
  const w=source.naturalWidth||preview.naturalWidth,h=source.naturalHeight||preview.naturalHeight;
  if(!w || !h)return;
  if(!viewer.clientWidth)return;
  const scale=Math.min((viewer.clientWidth-24)/w,(viewer.clientHeight-24)/h);
  frame.style.width=w*scale+'px';frame.style.height=h*scale+'px';
  byId('size').textContent=(source.naturalWidth||w)+' × '+(source.naturalHeight||h);
}
new ResizeObserver(fit).observe(viewer);source.onload=preview.onload=fit;fit();
let mode='',wipe=50;
function compare(next){
  mode=next;
  for(const id of ['split','original'])byId(id).setAttribute('aria-pressed',String(mode===id));
  source.hidden=!mode;
  source.style.clipPath=mode==='split'?'inset(0 '+(100-wipe)+'% 0 0)':'none';
  byId('line').hidden=mode!=='split';byId('line').style.left=wipe+'%';
  frame.style.cursor=mode==='split'?'ew-resize':'default';
}
for(const id of ['split','original'])byId(id).onclick=()=>compare(mode===id?'':id);
function moveWipe(e){
  const r=frame.getBoundingClientRect();
  wipe=Math.max(0,Math.min(100,100*(e.clientX-r.left)/r.width));compare('split');
}
frame.onpointerdown=e=>{if(mode==='split'){frame.setPointerCapture(e.pointerId);moveWipe(e)}};
frame.onpointermove=e=>{if(frame.hasPointerCapture(e.pointerId))moveWipe(e)};
byId('resolveFrame').onclick=()=>{
  const button=byId('resolveFrame');
  button.disabled=true;
  finishCurve();
  queue=queue.then(async()=>{
    say('Capturing the current Resolve viewer…');
    const [status,body]=await post('/api/resolve-frame',{});
    if(status!==200)throw Error(body.message);
    source.src='data:image/png;base64,'+body.source;
    preview.src='data:image/png;base64,'+body.thumbnail;
    masterState(false);compare('');say('Resolve still loaded. Capture again to change frames.');
  }).catch(error=>say(error.message,true)).finally(()=>{button.disabled=false});
};
byId('openPlate').onclick=()=>byId('file').click();
byId('file').onchange=e=>{
  const file=e.target.files[0];if(!file)return;
  e.target.value='';
  queue=queue.then(async()=>{
    const img=new Image(),url=URL.createObjectURL(file);
    try{
      img.src=url;await img.decode();
      const scale=Math.min(1,720/Math.max(img.width,img.height),Math.sqrt(248000/(img.width*img.height)));
      const canvas=document.createElement('canvas');
      const width=canvas.width=Math.max(1,Math.floor(img.width*scale));
      const height=canvas.height=Math.max(1,Math.floor(img.height*scale));
      const c=canvas.getContext('2d');c.drawImage(img,0,0,width,height);
      const rgba=c.getImageData(0,0,width,height).data;
      let rgb='';
      for(let i=0;i<rgba.length;i+=4)rgb+=String.fromCharCode(rgba[i],rgba[i+1],rgba[i+2]);
      const [status,body]=await post('/api/plate',{width,height,rgb:btoa(rgb)});
      if(status!==200)throw Error(body.message);
      source.src='data:image/png;base64,'+body.source;
      preview.src='data:image/png;base64,'+body.thumbnail;
      masterState(false);compare('');say(file.name);
    }finally{URL.revokeObjectURL(url)}
  }).catch(()=>say('Could not open still. Try a JPEG or PNG.',true));
};
const chart = byId('chart'), ctx = chart.getContext('2d');
const data=%DATA%;
const colours=['#ff474c','#3dd956','#428cff'],dyes=['#1ac9d6','#e24fc7','#f3dc00'];
let stage='negative',kind='hd',channel=2,points,offsets={},drag=null,pending=0;
const key=()=>kind==='hd'?stage:stage+'_'+kind;
const layers=()=>offsets[key()] ||= Array.from({length:3},()=>Array(9).fill(0));
const samples=()=>points[stage==='negative'?'neg':'print'];
const clamp=v=>Math.max(-1,Math.min(1,v));
const spectral=()=>kind!=='hd';
const ink=()=>kind==='dye'?dyes:colours;
const names=()=>kind==='dye'?['Cyan','Mag','Yel']:['R','G','B'];
const heightScale=()=>drag?.top ?? (spectral()?Math.max(1.1,...data.basis[key()].flatMap((v,c)=>v.map((y,i)=>y+layers()[c][i]+.05))):4);
const stockField=document.querySelector('[data-path="stock"]');
function grouped(menu,items){
  const order=['My presets',...(data.categoryOrder||[])]
    .filter((c,i,all)=>all.indexOf(c)===i);
  const extra=[...new Set(items.map(([category])=>category||'Other'))]
    .filter(c=>!order.includes(c)).sort();
  for(const name of [...order,...extra]){
    const group=document.createElement('optgroup');group.label=name;
    const entries=items.filter(([category])=>(category||'Other')===name)
      .sort((a,b)=>a[1].text.localeCompare(b[1].text));
    for(const [category,option] of entries)group.append(option);
    if(group.children.length)menu.append(group);
  }
}
function stockMatch(code,label,query){
  const words=[label,...code.split('@').flatMap(k=>[k,data.aliases[k],data.categories[k],data.evidence[k]])]
    .join(' ').toLowerCase().replace(/fujifilm/g,'fuji');
  return query.toLowerCase().replace(/fujifilm/g,'fuji').split(/[^a-z0-9]+/).every(t=>words.includes(t));
}
function stockInfo(){
  const [neg,print]=stockField.value.split('@');
  const active=stage==='negative'?neg:print;
  const code=byId('stockChoice').value;
  const star=byId('stockStar');
  star.disabled=!code;
  star.setAttribute('aria-pressed',String(data.lists.favourites.includes(code)));
  byId('stockApply').disabled=!code||code===active;
  const pair=data.negative[neg]+(print?' / '+data.print[print]:'');
  byId('catalog').options[0].text=pair;
  let note=code?data.evidence[code]:'No matches';
  if(stage==='print'&&!print)note='Fixed finish. Choose a cinema negative to change print.';
  else if(code&&code!==active){
    note='Browsing '+data[stage][code]+' · '+note;
    if(data.stills.includes(code))note+=' · Applying resets the complete look';
    else if(!print)note+=' · Pairs with '+data.print[data.defaultPrint[code]]+' and clears both curve edits';
    else note+=' · Replaces '+stage+' curve edits';
  }
  if(code==='fuji_8552')note+=' · Legacy 250D label. Source identifies 250T.';
  if(code==='kodak_5293_1992')note+=' · Legacy 250T label. Source identifies 200T.';
  byId('stockEvidence').textContent='Active · '+pair+' — '+note;
}
function stockMenu(preferred){
  const [neg,print]=stockField.value.split('@');
  const menu=byId('stockChoice'),scope=byId('stockScope').value;
  menu.replaceChildren();
  const fixed=stage==='print'&&!print;
  const keys=scope==='recent'?data.lists.recent.filter(k=>Object.hasOwn(data[stage],k)).slice(0,12)
    :Object.keys(data[stage]).filter(k=>!scope||(scope==='favourites'?data.lists.favourites.includes(k):data.categories[k]===scope));
  const items=fixed?[]:keys.filter(k=>stockMatch(k,data[stage][k],byId('stockFilter').value))
    .map(k=>[data.categories[k],new Option(data[stage][k],k)]);
  if(scope==='recent')for(const [,option] of items)menu.add(option);
  else grouped(menu,items);
  menu.disabled=!items.length;
  if(!items.length)menu.add(new Option(fixed?'Fixed finish':'No matches',''));
  const wanted=preferred||(stage==='negative'?neg:print);
  if(items.some(([,item])=>item.value===wanted))menu.value=wanted;
  stockInfo();
}
for(const category of data.categoryOrder)byId('stockScope').add(new Option(category,category));
byId('stockFilter').oninput=()=>stockMenu();
byId('stockScope').onchange=()=>stockMenu();
byId('stockChoice').onchange=stockInfo;
async function markStock(action,code){
  try{
    const [status,body]=await post('/api/stock-list',{action,code});
    if(status===200){data.lists=body;return}
  }catch{}
  say('Could not save stock list.',true);
}
byId('stockStar').onclick=async()=>{
  const code=byId('stockChoice').value;
  byId('stockStar').disabled=true;
  await markStock(data.lists.favourites.includes(code)?'unstar':'star',code);
  stockMenu(byId('stockChoice').value);
};
const sidebarStock=document.querySelector('#side select[data-kind="stock"]');
const sidebarFilter=document.querySelector('.stock-filter');
if(sidebarStock&&sidebarFilter){
  sidebarFilter.oninput=()=>{
    const query=sidebarFilter.value.trim().toLowerCase();
    for(const group of sidebarStock.querySelectorAll('optgroup')){
      let visible=0;
      for(const option of group.querySelectorAll('option')){
        const match=stockMatch(option.value,option.text,query);
        option.hidden=!match;if(match)visible++;
      }
      group.hidden=!visible;
    }
  };
}
byId('stockApply').onclick=async()=>{
  const value=byId('stockChoice').value;
  if(!value)return;
  const stockPath=data.stills.includes(value)?'stock':'stock.'+stage;
  // Commit the previous layer before changing stocks, including its last drag.
  const editor=byId('editor');
  editor.inert=true;
  try{
    await finishCurve();
    if(await commit(stockPath,value)){
      byId('catalog').value='';manageLooks();
      await markStock('recent',value);
    }
    chooseLayer();
  }finally{editor.inert=false}
};
// Three two-axis controls for the dark end, midpoint and bright end.
const zones=[['Toe','Dmin'],['Speed','Gamma'],['Shoulder','Dmax']];
let pucks=[],paint=0;
function schedulePlot(){
  if(!paint)paint=requestAnimationFrame(()=>{paint=0;plotEditor()});
}
function puckPosition(z,values){
  const i=1+3*z;
  const slope=(values[i+1]-values[i-1])/2;
  return z===1?[-values[i],slope]:[slope,values[i]];
}
function drawPucks(W,H){
  pucks=[];
  if(spectral()||!byId('handles').checked)return;
  const w=Math.min(138,W*.22),h=Math.min(118,H*.30);
  for(let z=0;z<3;z++){
    const x=W*(.15+.35*z),y=H*(.67-.21*z);
    pucks.push({x,y,w,h,z});
    ctx.setLineDash([3,3]);ctx.strokeStyle='#777';ctx.lineWidth=1;
    ctx.strokeRect(x-w/2,y-h/2,w,h);ctx.setLineDash([]);
    ctx.fillStyle='#ccc';ctx.font='10px Menlo,monospace';
    ctx.fillText(zones[z][0]+' →',x-w/2,y+h/2+12);
    ctx.fillText(zones[z][1]+' ↑',x-w/2,y-h/2-5);
    for(const c of [0,1,2].filter(c=>c!==channel).concat(channel)){
      const [dx,dy]=puckPosition(z,layers()[c]);
      ctx.beginPath();ctx.arc(x+dx*w/2,y-dy*h/2,c===channel?6:4,0,Math.PI*2);
      ctx.fillStyle=c===channel?'white':colours[c];ctx.fill();
      ctx.strokeStyle=colours[c];ctx.lineWidth=2;ctx.stroke();
    }
  }
}
function spline(v,x){
  const i=Math.min(7,Math.floor(x)),t=x-i;
  const slope=j=>{
    if(!j||j===8)return 0;
    const l=v[j]-v[j-1],r=v[j+1]-v[j];
    return l*r>0?2*l*r/(l+r):0;
  };
  return v[i]+(v[i+1]-v[i])*t*t*(3-2*t)
    +t*(1-t)*((1-t)*slope(i)-t*slope(i+1));
}
function plotEditor(){
  if(!points||!chart.clientWidth)return;
  const W=chart.clientWidth,H=chart.clientHeight,dpr=window.devicePixelRatio||1;
  if(chart.width!==Math.round(W*dpr))chart.width=Math.round(W*dpr);
  if(chart.height!==Math.round(H*dpr))chart.height=Math.round(H*dpr);
  ctx.setTransform(dpr,0,0,dpr,0,0);
  const span=stage==='negative'?6:3,top=heightScale();
  const X=i=>12+(W-24)*i/64,Y=v=>H-26-(H-44)*v/top;
  ctx.fillStyle='#121212';ctx.fillRect(0,0,W,H);
  ctx.font='10px Menlo,monospace';ctx.lineWidth=1;
  for(let i=0;i<=4;i++){
    const x=X(i*16),y=Y(i*top/4);
    ctx.strokeStyle=i===2?'#393939':'#262626';ctx.beginPath();
    ctx.moveTo(x,0);ctx.lineTo(x,H-24);ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke();
    ctx.fillStyle='#919191';
    if(!spectral()||i<4)ctx.fillText((i*top/4).toFixed(2),4,y-3);
    ctx.fillText(spectral()?String(400+i*80):String((i-2)*span/2),x-9,spectral()?13:H-10);
  }
  if(spectral()){
    const grad=ctx.createLinearGradient(0,0,W,0);
    ['#310060','#153bda','#00acc2','#13cf32','#dde000','#ef5600','#ca0000','#500000'].forEach((c,i)=>grad.addColorStop(i/7,c));
    ctx.fillStyle=grad;ctx.fillRect(0,H-19,W,19);
    ctx.fillStyle='#fff';ctx.fillText('nm',W-26,H-6);
  }else{
    ctx.fillStyle='#888';ctx.fillText('EXPOSURE (STOPS)',W-126,H-32);
    // Shift the exposure reference, keeping the stock's own HD curve fixed.
    const path=stage==='negative'?'stages.negative.exposure':'stages.print.power';
    const stops=Number(document.querySelector(selectors(path).path)?.value||0);
    const x=X(32+32*stops/span);
    ctx.save();ctx.setLineDash([4,4]);ctx.strokeStyle='#ccc';
    ctx.beginPath();ctx.moveTo(x,16);ctx.lineTo(x,H-25);ctx.stroke();ctx.restore();
    ctx.fillStyle='#ccc';ctx.fillText(stops.toFixed(2)+' st',x+4,12);
  }
  byId('readout').replaceChildren();
  for(const c of [0,1,2].filter(i=>i!==channel).concat(channel)){
    const v=spectral()?data.basis[key()][c].map((y,i)=>Math.max(0,y+layers()[c][i])):samples().filter((_,i)=>i%8===0).map(r=>r[c+1]);
    const colour=ink()[c];
    ctx.strokeStyle=colour;ctx.globalAlpha=c===channel?1:.34;ctx.lineWidth=c===channel?2:1;
    ctx.beginPath();
    for(let i=0;i<=64;i++){
      const value=spectral()?spline(v,i/8):samples()[i][c+1];
      ctx.lineTo(X(i),Y(value));
    }
    ctx.stroke();
    if(c===channel&&byId('handles').checked)v.forEach((y,i)=>{
      ctx.beginPath();ctx.arc(X(i*8),Y(y),4,0,Math.PI*2);ctx.fillStyle='#eee';ctx.fill();ctx.stroke();
    });
    const info=document.createElement('span');info.style.color=colour;info.style.order=2-c;
    const peak=Math.max(...v);
    info.textContent=names()[c]+'  '+(spectral()?'peak '+(400+40*v.indexOf(peak))+' nm  '+peak.toFixed(2):'D '+Math.min(...v).toFixed(2)+' – '+peak.toFixed(2));
    byId('readout').append(info);
  }
  ctx.globalAlpha=1;drawPucks(W,H);
}
new ResizeObserver(plotEditor).observe(chart);
byId('handles').onchange=plotEditor;
function strip(id,field){
  const select=byId(field);byId(id).replaceChildren();
  [...select.options].forEach((option,i)=>{
    const b=document.createElement('button');b.textContent=field==='layer'?names()[2-i]:option.text;
    b.setAttribute('aria-pressed',String(i===select.selectedIndex));
    b.onclick=()=>{select.selectedIndex=i;chooseLayer()};byId(id).append(b);
  });
}
function meters(){
  const box=byId('meters');box.replaceChildren();
  for(const control of ['amp','shift']){
    for(const c of [2,1,0]){
      const label=document.createElement('label'),input=document.createElement('input'),out=document.createElement('output');
      const amp=control==='amp',nm=!amp&&spectral();
      label.append(names()[c]+' '+(amp?(spectral()?'Height':'Slope'):'Shift')+'  ',out,input);
      input.type='range';input.min=amp?0:nm?-80:-1;input.max=amp?2:nm?80:1;input.step=nm?1:.01;
      input.id=c===channel?control:control+c;input.value=amp?1:0;
      function display(){out.value=Number(input.value).toFixed(nm?0:2)+(nm?' nm':'');input.style.setProperty('--value',100*(input.value-input.min)/(input.max-input.min)+'%')}
      display();
      let initial,start=Number(input.value);
      input.oninput=()=>{
        display();const value=Number(input.value);
        const base=spectral()?data.basis[key()][c]:null;
        if(!initial)initial=layers()[c].slice();
        const values=initial.map((v,i)=>{
          if(!base)return v+(value-start)*(amp?(i-4)/4:1);
          if(amp)return (base[i]+v)*(1+value-start)-base[i];
          const x=Math.max(0,Math.min(8,i-(value-start)/40)),a=Math.min(7,Math.floor(x)),t=x-a;
          return (base[a]+initial[a])*(1-t)+(base[a+1]+initial[a+1])*t-base[i];
        });
        updateLayer(values,c);
      };
      input.onchange=()=>{initial=null;start=Number(input.value);finishCurve()};
      box.append(label);
    }
    const amp=control==='amp';
    const path=amp?'stages.negative.exposure':'stages.print.power';
    const real=document.querySelector('[data-path="'+path+'"]');
    if(real){
      const label=document.createElement('label'),slider=real.cloneNode(),out=document.createElement('output');
      slider.removeAttribute('data-path');slider.value=real.value;out.value=Number(real.value).toFixed(2);
      label.append(amp?'Exposure  ':'Printer power  ',out,slider);
      function fill(){slider.style.setProperty('--value',100*(slider.value-slider.min)/(slider.max-slider.min)+'%')}
      fill();
      slider.oninput=()=>{fill();real.value=slider.value;out.value=Number(real.value).toFixed(2);real.dispatchEvent(new Event('input'))};
      slider.onchange=()=>real.dispatchEvent(new Event('change'));
      box.append(label);
    }else box.append(document.createElement('div'));
  }
}
function chooseLayer(){
  if(stage!==byId('stage').value)byId('stockScope').value=byId('stockFilter').value='';
  stage=byId('stage').value;channel=Number(byId('layer').value);kind=byId('kind').value;
  strip('stages','stage');strip('charts','kind');strip('channels','layer');
  byId('chartTitle').textContent=byId('stage').selectedOptions[0].text+' '+(spectral()?byId('kind').selectedOptions[0].text:'HD Curve');
  byId('responseNote').textContent=spectral()?'RGB approximation · 400–720 nm':'Density · exposure in stops';
  stockMenu();meters();plotEditor();
}
function previewMode(){
  const show=byId('showPreview').checked;
  byId('main').hidden=!show;byId('editor').classList.toggle('withPreview',show);
}
byId('showPreview').onchange=previewMode;
function editStock(){
  byId('side').hidden=true;byId('editor').hidden=false;byId('plots').hidden=true;
  previewMode();chooseLayer();
}
byId('fse-open').onclick=editStock;
byId('closeEditor').onclick=()=>{byId('main').hidden=false;byId('side').hidden=false;byId('editor').hidden=true;byId('plots').hidden=false};
const previewEdits=Object.create(null);
let queue=Promise.resolve(),revision=0,draftBusy=false,draftWanted=false;
async function draftPreview(){
  if(byId('main').hidden)return;
  if(mode==='original')compare('');
  draftWanted=true;
  if(draftBusy)return;
  draftBusy=true;
  const generation=revision;
  try{
    while(draftWanted&&generation===revision){
      draftWanted=false;
      const [status,body]=await post('/api/draft',{curves:offsets,edits:previewEdits});
      if(status===200&&generation===revision){
        preview.src='data:image/png;base64,'+body.thumbnail;
        masterState(true);
        // Never rewind a local puck while an older image is in flight.
        if(!draftWanted&&!pending){points=body.curves;drawCurves(points);schedulePlot()}
      }
    }
  }catch{ /* The final render still runs if a transient draft fails. */ }
  finally{draftBusy=false;if(draftWanted)draftPreview()}
}
function finishCurve(){
  if(!pending)return queue;
  clearTimeout(pending);pending=0;
  return commit('curves',offsets);
}

function commit(path,value){
  const generation=++revision;
  draftWanted=false;
  const snapshot=JSON.stringify({path,value});
  queue=queue.then(async()=>{
    const [status,body]=await post('/api/set',JSON.parse(snapshot));
    if(status!==200){say(body.message,true);return}
    if(body.message!=='stock loaded'&&(generation!==revision||pending||Object.keys(previewEdits).length))return;
    refresh(body);say(path==='curves'?(linked && byId('liveNode').checked?'Curves updated':'Preview updated'):path==='stock'?'Stock loaded':body.message);return true;
  }).catch(()=>say('Preview failed. Check the panel connection.',true));
  return queue;
}
function updateLayer(values,c=channel){
  byId('masterText').hidden=true;
  const previous=layers()[c],next=values.map((v,i)=>spectral()?Math.max(-data.basis[key()][c][i],clamp(v)):clamp(v));
  // Match curve.adjust_density while the full preview is rendering.
  if(!spectral())samples().forEach((row,i)=>{
    row[c+1]+=spline(next,i/8)-spline(previous,i/8);
  });
  layers()[c]=next;sendStock();
  schedulePlot();
  clearTimeout(pending);
  pending=setTimeout(finishCurve,220);
  draftPreview();
}
function hitPuck(x,y){
  return pucks.find(p=>Math.abs(x-p.x)<=p.w/2+4&&Math.abs(y-p.y)<=p.h/2+4);
}
chart.onpointerdown=e=>{
  if(drag||e.button!==0)return;
  const box=chart.getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top;
  const puck=hitPuck(x,y),i=Math.round((x-12)*8/(box.width-24));
  if(i<0||i>8)return;
  chart.setPointerCapture(e.pointerId);
  drag={id:e.pointerId,i,x:e.clientX,y:e.clientY,initial:layers()[channel].slice(),
        top:heightScale(),height:box.height-44,puck};
};
chart.onpointermove=e=>{
  if(!drag){chart.style.cursor=hitPuck(e.offsetX,e.offsetY)?'move':'ns-resize';return}
  if(e.pointerId!==drag.id)return;
  const copy=drag.initial.slice(),factor=e.shiftKey ? .2 : 1;
  const dx=(e.clientX-drag.x)*factor,dy=(drag.y-e.clientY)*factor;
  if(drag.puck){
    const {w,h,z}=drag.puck,i=1+3*z;
    // Midpoint shifts horizontally, slope vertically. End zones invert
    // those roles so vertical motion raises the minimum or maximum.
    const lift=z===1?-2*dx/w:2*dy/h,tilt=z===1?2*dy/h:2*dx/w;
    copy[i-1]+=lift-tilt;copy[i]+=lift;copy[i+1]+=lift+tilt;
  }else copy[drag.i]+=dy*drag.top/drag.height;
  updateLayer(copy);
};
chart.onlostpointercapture=()=>{drag=null;finishCurve();schedulePlot()};
byId('resetLayer').onclick=()=>{updateLayer(Array(9).fill(0));chooseLayer()};
async function stockAction(action,document){
  const name=byId('stockName').value.trim();
  if(!name){say('Enter a stock preset name first.',true);byId('stockName').focus();return}
  clearTimeout(pending);pending=0;
  if(action==='import'){revision++;draftWanted=false;await queue}
  else if(!await commit('curves',offsets))return;
  say('Working…');
  const [status,body]=await post('/api/preset',{action,name,document,size:Number(byId('lutSize').value)});
  if(status!==200){say(body.message,true);return}
  if(action==='save'||action==='import'){
    refreshPresets(body.presets);
    if(action==='import'){byId('masterText').hidden=true;offsets=body.curves.offsets;refresh(body);chooseLayer();sendStock()}
    byId('preset').value=byId('catalog').value=byId('pname').value=name;manageLooks();
  }
  say(action==='save'?body.message+' · Reopen Resolve if the node menu is cached.':body.message);
}
const linked=%LIVE%;
const isNodeTrim=path=>path==='stages.negative.exposure'||path==='stages.print.power';
let sendTimer=0,sending=false,dirty=false,waitingSince=0;
function sendStock(){
  if(!linked||!byId('liveNode').checked)return;
  dirty=true;
  if(!sendTimer&&!sending)sendTimer=setTimeout(exchangeNode,65);
}
async function exchangeNode(){
  clearTimeout(sendTimer);sendTimer=0;
  const toggle=byId('liveNode'),label=byId('liveStatus');
  if(!toggle.checked||sending)return;
  sending=true;
  const trim=path=>Number(document.querySelector(selectors(path).path).value);
  const payload=dirty?{stock:stockField.value,curves:offsets,master:masterCurves(),
                       exposure:trim('stages.negative.exposure'),power:trim('stages.print.power')}:{};
  dirty=false;
  try{
    const [code,state]=await post('/api/live',payload);
    if(!toggle.checked)return;
    if(code!==200)throw Error();
    if(state.detached){
      label.textContent='Node detached';toggle.checked=false;toggle.disabled=true;return;
    }
    if(state.sequence>state.ack){
      waitingSince ||= Date.now();
      label.textContent=Date.now()-waitingSince>2500?'Node not responding':'Sending stock…';
    }else if(state.rendered!==undefined && state.sequence>state.rendered){
      waitingSince ||= Date.now();
      label.textContent=Date.now()-waitingSince>1800
        ?'Edit received · check node bypass and cache':'Waiting for Resolve render…';
    }else{
      waitingSince=0;
      label.textContent=!state.sequence?'Live stock':state.rendered===undefined?'Edit received':'Frame rendered';
    }
  }catch{
    if(toggle.checked){
      toggle.checked=false;dirty=false;
      label.textContent='Link paused · check to retry';
    }
  }
  finally{sending=false;if(dirty)sendStock()}
}
if(linked){
  byId('liveLabel').hidden=false;
  byId('previewOnly').hidden=true;
  byId('liveNode').onchange=e=>{
    byId('liveStatus').textContent=e.target.checked?'Sending stock…':'Stock paused';
    if(e.target.checked)sendStock();
    else{clearTimeout(sendTimer);sendTimer=0;dirty=false}
  };
  setInterval(()=>{if(!sendTimer)exchangeNode()},500);
}
function masterCurves(){
  // OFX expects the six HD layers in negative then print RGB order.
  const values=['negative','print'].flatMap(name=>offsets[name]?.flat()??Array(27).fill(0));
  // Match curve.apply_response. Keep the editable points in JSON and
  // transfer compact matrices so OFX does no spectral fitting per pixel.
  const matrices=[],basis=data.basis.negative_sensitivity;
  const dot=(a,b)=>a.reduce((sum,v,i)=>sum+v*b[i],0);
  for(const name of ['negative_sensitivity','negative_dye','print_sensitivity','print_dye']){
    data.basis[name].forEach((base,c)=>{
      const delta=base.map((v,i)=>Math.max(0,Math.min(2,v+(offsets[name]?.[c]?.[i]??0)))-v);
      for(const layer of basis)matrices.push(dot(delta,layer)/dot(base,basis[c]));
    });
  }
  const response=matrices.some(v=>Math.abs(v)>1e-8);
  if(response)values.push(...matrices);
  return (response?'FL2 ':'FL1 ')+values.map(n=>Number(n.toFixed(7))).join(' ');
}
byId('copyMaster').onclick=async()=>{
  const text=masterCurves(),field=byId('masterText');
  field.hidden=true;
  try{
    await navigator.clipboard.writeText(text);
    say('Stock curves copied. Paste into Master curves on the CHROMA node in Resolve.');
  }catch{
    field.value=text;field.hidden=false;field.focus();field.select();
    say('Copy the selected stock curves and paste into Master curves in Resolve.');
  }
};
byId('downloadCube').onclick=()=>stockAction('download');
byId('cube').onclick=()=>stockAction('cube');
byId('stockSave').onclick=()=>stockAction('save');
byId('stockExport').onclick=()=>stockAction('export');
byId('stockImport').onclick=()=>byId('stockFile').click();
byId('stockFile').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';
  if(!file)return;
  try{
    if(file.size>900000){say('Choose a CHROMA look under 900 KB.',true);return}
    const doc=JSON.parse(await file.text());
    const base=String(doc.name||'Imported look').replace(/[^a-zA-Z0-9 ._-]/g,'-')
      .replace(/^[^a-zA-Z0-9]+/,'').slice(0,64).replace(/[ .]+$/,'')||'Imported look';
    const used=new Set(Array.from(byId('preset').options,o=>o.value.toLowerCase()));
    let name=base,n=2;
    while(used.has(name.toLowerCase()))name=base.slice(0,56)+' '+n++;
    byId('stockName').value=name;
    await stockAction('import',doc);
  }catch(err){say('Could not import this CHROMA look. '+err.message,true)}
};
function manageLooks(){
  const personal=byId('catalog').selectedOptions[0]?.dataset.custom==='1';
  byId('duplicateLook').hidden=!byId('catalog').value;
  byId('renameLook').hidden=byId('deleteLook').hidden=!personal;
  byId('deleteLook').textContent='Delete';
  byId('stockSave').textContent=personal&&byId('catalog').value===byId('stockName').value.trim()?'Update preset':'Save preset';
  byId('pdel').textContent='Delete';
  byId('pdel').disabled=byId('preset').selectedOptions[0]?.dataset.custom!=='1';
}
byId('newLook').onclick=()=>{
  byId('catalog').value=byId('preset').value=byId('stockName').value=byId('pname').value='';
  manageLooks();byId('stockName').focus();say('Name the current settings and choose Save preset.');
};
byId('stockName').oninput=manageLooks;
byId('preset').onchange=()=>{
  byId('pname').value=byId('preset').selectedOptions[0]?.dataset.custom==='1'?byId('preset').value:'';
  manageLooks();
};
async function changeSaved(action){
  const name=byId('catalog').value,newName=byId('stockName').value.trim();
  if(action!=='delete'&&(!newName||newName===name)){
    byId('stockName').select();say('Type a new preset name first.');return;
  }
  if(action==='delete'&&byId('deleteLook').textContent==='Delete'){
    byId('deleteLook').textContent='Confirm delete';
    say('Click again to delete '+name+'. The current edits will stay open.');
    setTimeout(()=>byId('deleteLook').textContent='Delete',5000);return;
  }
  const [status,body]=await post('/api/preset',{action,name,newName});
  if(status!==200){say(body.message,true);return}
  refreshPresets(body.presets);
  byId('preset').value=byId('catalog').value=action==='delete'?'':newName;
  byId('stockName').value=byId('pname').value=byId('catalog').value;manageLooks();say(body.message);
}
byId('duplicateLook').onclick=()=>changeSaved('duplicate');
byId('renameLook').onclick=()=>changeSaved('rename');
byId('deleteLook').onclick=()=>changeSaved('delete');
function listLooks(){
  const menu=byId('catalog');
  menu.replaceChildren(new Option('Load look…',''));
  grouped(menu,Array.from(byId('preset').options,opt=>[opt.dataset.custom==='1'?'My presets':opt.dataset.category,opt.cloneNode(true)]));
  manageLooks();
}
function groupPresets(){
  const menu=byId('preset'), keep=menu.value, items=Array.from(menu.options);
  menu.replaceChildren();
  for(const [flag,label] of [['1','My presets'],['0','Factory presets']]){
    const group=document.createElement('optgroup');group.label=label;
    for(const option of items)if(option.dataset.custom===flag)group.append(option);
    if(group.children.length)menu.append(group);
  }
  menu.value=keep;
}
groupPresets();listLooks();
byId('catalog').onchange=async e=>{
  manageLooks();const name=e.target.value;if(!name)return;
  clearTimeout(pending);pending=0;revision++;draftWanted=false;await queue;
  byId('preset').value=name;await preset('load');
};
points=%CURVES%;offsets=points.offsets;drawCurves(points);
if(location.hash==='#print')byId('stage').value='print';
if(location.hash==='#stock'||location.hash==='#print')editStock();
if(location.hash==='#textures')document.querySelector('[data-path="textures.sync"]').scrollIntoView();

async function preset(action){
  const name = action === 'save' ? document.getElementById('pname').value
                                 : document.getElementById('preset').value;
  if (!name) { say('pick or type a name first', true); return; }
  const [status, body] = await post('/api/preset', {action, name});
  if (status !== 200) { say(body.message, true); return; }
  say(action==='load'?'Loaded '+byId('preset').selectedOptions[0].text:body.message);
  if (action === 'load') {
    byId('masterText').hidden=true;offsets=body.curves.offsets;refresh(body);chooseLayer();sendStock();
    byId('stockName').value=byId('catalog').value=name;manageLooks();return;
  }
  refreshPresets(body.presets);
  byId('preset').value=byId('catalog').value=byId('pname').value=byId('stockName').value=action==='save'?name.trim():'';
  manageLooks();
}
function refreshPresets(list){
  const sel = document.getElementById('preset');
  const keep = sel.value;
  sel.innerHTML = '';
  list.forEach(p => { const o = document.createElement('option');
                      o.value = p.name; o.dataset.category=p.category; o.dataset.custom=Number(p.custom); o.textContent = p.label; sel.appendChild(o); });
  if (keep) sel.value = keep;
  groupPresets();listLooks();
}
document.getElementById('pload').onclick = () => preset('load');
document.getElementById('psave').onclick = () => preset('save');
byId('pdel').onclick=()=>{
  if(byId('pdel').textContent==='Confirm delete'){byId('pdel').textContent='Delete';preset('delete');return}
  byId('pdel').textContent='Confirm delete';
  setTimeout(()=>byId('pdel').textContent='Delete',4000);
};
document.getElementById('save').onclick = async () => {
  const [status, body] = await post('/api/save', {path: document.getElementById('path').value});
  say(status === 200 ? 'saved ' + body.path : body.message, status !== 200);
};
</script>
"""


def _esc(value):
    return html.escape(str(value), quote=True)


def _sidebar(model):
    rows, page_now, sub_now = [], None, None
    for c in model.controls():
        path = c["path"]
        if c["page"] != page_now:
            page_now = c["page"]
            sub_now = None
            rows.append(f"<h2>{_esc(page_now)}</h2>")
        if page_now == _P5:
            if path.startswith("textures.negative.halation") or path.startswith("textures.print.halation") or path == "anti_halation":
                sub = "Halation"
            elif path.startswith("textures.negative.light_wrap"):
                sub = "Light Wrap"
            elif path.startswith("textures.negative.grain") or path.startswith("textures.print.grain"):
                sub = "Grain"
            elif "mtf" in path:
                sub = "MTF"
            else:
                sub = None
            if sub and sub != sub_now:
                sub_now = sub
                rows.append(f"<h3>{_esc(sub)}</h3>")
        active = c.get("active", True)
        cls = "row" if active else "row dim"
        dis = "" if active else " disabled"
        row_attr = f'data-row="{_esc(path)}"'
        if c["kind"] == "stock":
            labels = c.get("labels", {})
            categories = c.get("categories", {})
            by_group = {}
            for key in c["options"]:
                by_group.setdefault(categories.get(key, "Other"), []).append(key)
            opts = []
            groups = [g for g in stocks.CATEGORY_ORDER if g in by_group]
            groups += sorted(g for g in by_group if g not in stocks.CATEGORY_ORDER)
            for group in groups:
                items = sorted(by_group[group],
                               key=lambda key: (labels.get(key, key).lower(), key))
                inner = "".join(
                    f'<option value="{_esc(key)}"'
                    f'{" selected" if key == c["value"] else ""}>'
                    f'{_esc(labels.get(key, key))}</option>' for key in items)
                opts.append(f'<optgroup label="{_esc(group)}">{inner}</optgroup>')
            rows.append(f'<div class="{cls}" {row_attr}><label>{_esc(c["label"])}</label>'
                        f'<input type="search" class="stock-filter" data-filter="stock" '
                        f'placeholder="Filter stocks…" aria-label="Filter stocks">'
                        f'<select data-path="stock" data-kind="stock"{dis}>{"".join(opts)}</select></div>')
        elif c["kind"] == "bool":
            checked = " checked" if c["value"] else ""
            rows.append(f'<div class="{cls}" {row_attr}><label><input type="checkbox" '
                        f'data-path="{_esc(path)}" data-kind="bool"{checked}{dis}> '
                        f'{_esc(c["label"])}</label></div>')
        elif c["kind"] == "choice":
            opts = "".join(
                f'<option value="{_esc(o["value"])}"'
                f'{" selected" if o["value"] == c["value"] else ""}>'
                f'{_esc(o["label"])}</option>' for o in c["options"])
            numeric = ' data-numeric="1"' if c.get("number") else ""
            rows.append(f'<div class="{cls}" {row_attr}><label>{_esc(c["label"])}</label>'
                        f'<select data-path="{_esc(path)}" data-kind="choice"{numeric}{dis}>'
                        f'{opts}</select></div>')
        else:
            rows.append(
                f'<div class="{cls}" {row_attr}><label>{_esc(c["label"])}</label>'
                f'<input type="range" min="{_esc(c["min"])}" max="{_esc(c["max"])}" '
                f'step="{_esc(c["step"])}" value="{_esc(c["value"])}" '
                f'data-path="{_esc(path)}" data-kind="float"{dis}>'
                f'<input type="number" step="{_esc(c["step"])}" '
                f'value="{float(c["value"]):.3f}" '
                f'data-num="{_esc(path)}"{dis}></div>')
    opts = "".join(f'<option data-category="{_esc(p["category"])}" data-custom="{int(p["custom"])}" value="{_esc(p["name"])}">{_esc(p["label"])}</option>'
                   for p in model.presets())
    rows.insert(0, '<button id="fse-open">Film Stock Editor…</button>')
    rows.append(''
                '<h2>Presets</h2>'
                f'<div class="prow"><select id="preset">{opts}</select></div>'
                '<div class="prow"><button id="pload">Load</button>'
                '<button id="pdel">Delete</button></div>'
                '<div class="prow"><input id="pname" placeholder="new preset name" '
                'style="flex:1;background:#222;color:#eee;border:1px solid #444">'
                '<button id="psave">Save</button></div>')
    rows.append('<h2>Save</h2><div class="row">'
                '<input id="path" value="panel-look.json" style="grid-column:1/3;background:#222;'
                'color:#eee;border:1px solid #444"><button id="save">Save look</button></div>')
    return '<div id="side">' + "".join(rows) + "</div>"


MAX_BODY = 1 << 20


class LiveNode:
    """One private mailbox per launching node. Only the native host applies edits."""

    def __init__(self, directory, model):
        self.root = Path(directory)
        self.sequence = 0
        self.lock = threading.Lock()
        with (self.root / "initial.json").open(encoding="utf8") as file:
            initial = json.load(file)
        self.render_feedback = initial.get("renderFeedback") is True
        look = look_mod.from_stock(initial["stock"])
        look["curves"] = initial.get("curves", {})
        look["stages"]["negative"]["exposure"] = initial.get("exposure", 0.)
        look["stages"]["print"]["power"] = initial.get("power", 0.)
        model.look = look_mod.validate(look)
        model._render = None

    def exchange(self, body):
        with self.lock:
            if not self.root.is_dir():
                return {"detached": True}
            if body:
                stock, curves, master = body["stock"], body["curves"], body["master"]
                if not isinstance(stock, str) or not re.fullmatch("[a-zA-Z0-9_@]+", stock):
                    raise ValueError("Invalid stock")
                look_mod.validate({**look_mod.from_stock(stock), "curves": curves})
                if (not isinstance(master, str) or len(master) > 4096
                        or not re.fullmatch(r"FL[12] [0-9.eE+ -]+", master)):
                    raise ValueError("Invalid master")
                values = [float(v) for v in master[4:].split()]
                if (len(values) != (54 if master.startswith("FL1 ") else 90)
                        or any(not abs(v) <= (1 if i < 54 else 16) for i, v in enumerate(values))):
                    raise ValueError("Invalid curve data")
                exposure, power = body["exposure"], body["power"]
                if any(type(v) not in (float, int) or not abs(v) <= limit
                       for v, limit in ((exposure, 4), (power, 2))):
                    raise ValueError("Invalid exposure or printer power")
                raw = json.dumps(curves, separators=(",", ":"), allow_nan=False)
                seq = self.sequence + 1
                pending = self.root / "update.tmp"
                pending.write_text(f"{seq}\n{stock}\n{master}\n{raw}\n{exposure} {power}\n", encoding="ascii")
                os.replace(pending, self.root / "update")
                self.sequence = seq
            try:
                ack = int((self.root / "ack").read_text(encoding="ascii"))
            except (FileNotFoundError, ValueError):
                ack = 0
            state = {"sequence": self.sequence, "ack": ack}
            if self.render_feedback:
                try:
                    state["rendered"] = int((self.root / "rendered").read_text(encoding="ascii"))
                except (FileNotFoundError, ValueError):
                    state["rendered"] = 0
            return state


class _Handler(BaseHTTPRequestHandler):
    model = None  # set by serve()
    token = ""

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(raw)))
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("x-frame-options", "DENY")
        self.send_header("referrer-policy", "no-referrer")
        self.send_header("cache-control", "no-store")
        self.send_header(
            "content-security-policy",
            "default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def _hosts(self):
        port = self.server.server_address[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    def _trusted(self, method):
        """Same-host only, and writes need the page's token and JSON type.

        The Host check defeats DNS rebinding. Origin rejects a cross-site page
        even when it can reach loopback. The per-run token (readable only from
        the page served here) plus a JSON content type forces a CORS preflight
        for browsers, which this server never answers.
        """
        host = (self.headers.get("host") or "").strip().lower()
        if host not in self._hosts():
            return False
        origin = self.headers.get("origin")
        if origin is not None and origin.strip().lower() not in {
                f"http://{h}" for h in self._hosts()}:
            return False
        if method == "POST":
            supplied = self.headers.get("x-chroma-token") or self.headers.get("x-filmlab-token") or ""
            if not self.token or not hmac.compare_digest(supplied, self.token):
                return False
            ctype = (self.headers.get("content-type") or "").split(";")[0]
            if ctype.strip().lower() != "application/json":
                return False
        return True

    def do_GET(self):
        if not self._trusted("GET"):
            return self._send(403, json.dumps({"message": "forbidden"}))
        if self.path in ("/", "/index.html"):
            page = (PAGE.replace("%SIDEBAR%", _sidebar(self.model))
                        .replace("%THUMB%", self.model.thumbnail())
                        .replace("%SOURCE%", self.model.thumbnail(source=True))
                        .replace("%CURVES%", json.dumps(self.model.curves()))
                        .replace("%DATA%", json.dumps(self.model.editor_data()))
                        .replace("%LIVE%", json.dumps(self.live is not None))
                        .replace("%TOKEN%", self.token))
            self._send(200, page, "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self._send(200, json.dumps({"controls": self.model.controls(),
                                        "curves": self.model.curves(),
                                        "presets": self.model.presets(),
                                        "log": self.model.log}))
        else:
            self._send(404, json.dumps({"message": "no such route"}))

    def do_POST(self):
        if not self._trusted("POST"):
            return self._send(403, json.dumps({"message": "forbidden"}))
        try:
            length = int(self.headers.get("content-length", 0) or 0)
        except (TypeError, ValueError):
            return self._send(400, json.dumps({"message": "invalid content-length"}))
        if length < 0:
            return self._send(400, json.dumps({"message": "invalid content-length"}))
        if length > MAX_BODY:
            return self._send(413, json.dumps({"message": "request body too large"}))
        self.connection.settimeout(10)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, TimeoutError, OSError):
            return self._send(400, json.dumps({"message": "body must be JSON"}))
        if not isinstance(body, dict):
            return self._send(400, json.dumps({"message": "body must be a JSON object"}))
        if self.path == "/api/live" and self.live is not None:
            try:
                result = self.live.exchange(body)
            except (OSError, ValueError, KeyError, TypeError, OverflowError):
                return self._send(400, json.dumps({"message": "Node update failed"}))
            return self._send(200, json.dumps(result))
        if self.path == "/api/stock-list":
            try:
                result = self.model.stock_lists(body.get("action"), body.get("code"))
            except (OSError, ValueError):
                return self._send(400, json.dumps({"message": "Could not update stock list"}))
            return self._send(200, json.dumps(result))
        if self.path == "/api/draft":
            try:
                data = self.model.draft_preview(body.get("curves"), body.get("edits", {}))
                return self._send(200, json.dumps(data))
            except (TypeError, ValueError, KeyError, IndexError, OverflowError):
                return self._send(400, json.dumps({"message": "Invalid preview edit"}))
        if self.path == "/api/resolve-frame":
            from .resolve_frame import capture
            try:
                image = capture()
            except ValueError as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            self.model.image = image
            self.model._render = None
            return self._send(200, json.dumps({"thumbnail": self.model.thumbnail(),
                                               "source": self.model.thumbnail(source=True)}))
        if self.path == "/api/plate":
            w, h = body.get("width"), body.get("height")
            try:
                if not all(type(n) is int and 1 <= n <= 720 for n in (w, h)) or w*h > 250000:
                    raise ValueError
                data = base64.b64decode(body.get("rgb"), validate=True)
                image = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3) / 255.
            except (TypeError, ValueError):
                return self._send(400, json.dumps({"message": "Invalid preview image"}))
            self.model.image = image
            self.model._render = None
            return self._send(200, json.dumps({"thumbnail": self.model.thumbnail(),
                                               "source": self.model.thumbnail(source=True)}))
        if self.path == "/api/set":
            if "path" not in body or not isinstance(body.get("path"), str):
                return self._send(400, json.dumps({"message": "path is required"}))
            try:
                ok, message, value = self.model.set(body["path"], body.get("value"))
            except (KeyError, IndexError, OverflowError, TypeError, ValueError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            if not ok:
                return self._send(400, json.dumps({"message": message}))
            return self._send(200, json.dumps({"value": value, "message": message,
                                               "thumbnail": self.model.thumbnail(),
                                               "curves": self.model.curves(),
                                               "controls": self.model.controls()}))
        if self.path == "/api/preset":
            try:
                message = self.model.preset(body.get("action"), body.get("name") or "", body.get("document"),
                                            size=body.get("size", 33), new_name=body.get("newName"))
                if self.live and body.get("action") in ("save", "rename", "duplicate", "delete", "import"):
                    try:
                        (self.live.root / "menu-changed").touch()
                    except FileNotFoundError:
                        pass
            except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            return self._send(200, json.dumps({"message": message,
                                               "presets": self.model.presets(),
                                               "controls": self.model.controls(),
                                               "thumbnail": self.model.thumbnail(),
                                               "curves": self.model.curves()}))
        if self.path == "/api/save":
            path = body.get("path")
            if (not isinstance(path, str) or not path.strip() or len(path) > 1024
                    or "\x00" in path or not path.lower().endswith(".json")):
                return self._send(400, json.dumps(
                    {"message": "save path must be a .json file"}))
            try:
                saved = self.model.save(path)
            except (OSError, ValueError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            return self._send(200, json.dumps({"path": saved}))
        self._send(404, json.dumps({"message": "no such route"}))


def serve(port=8765, host="127.0.0.1", stock="vision3_500t@kodak_2383", image=None,
          model=None):
    """Run the panel. Returns (server, thread) so a test can drive it."""
    if model is None:
        model = PanelModel(stock_name=stock, image=image)
        plate = os.path.join(os.path.dirname(os.path.dirname(__file__)), "preview.png")
        if image is None and os.path.isfile(plate):
            model.image = png.read(plate)
    directory = os.environ.get("FILMLAB_LIVE_DIR")
    live = LiveNode(directory, model) if directory else None
    handler = type("Handler", (_Handler,),
                   {"model": model, "live": live, "token": secrets.token_urlsafe(24)})
    class PanelServer(ThreadingHTTPServer):
        def shutdown(self):
            super().shutdown()
            if live:
                with live.lock:
                    try:
                        (live.root / "closed").touch()
                    except FileNotFoundError:
                        pass  # The launching node already detached.
                if watcher is not None and watcher.poll() is None:
                    watcher.terminate()
                    watcher.wait(timeout=2)

    httpd = PanelServer((host, port), handler)
    watcher = None
    if live and live.render_feedback and sys.platform == "darwin":
        from .resolve_frame import watch_live
        try:
            watcher = watch_live(live.root)
        except OSError:
            pass  # The native link still works without the optional refresh helper.
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, thread
