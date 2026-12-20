"""The FilmLab panel: a look-dev surface that is ours, not the host's.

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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from . import look as look_mod
from . import curve as C
from . import pipeline, png, stocks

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

CONTROLS = (
    [dict(page=_P1, path="stock", label="Negative / print", kind="stock")]
    + [_f(_P1, "amount", "Look amount", 0.0, 1.0, 0.01),
       _f(_P1, "stages.negative.exposure", "Exposure (stops)", -4.0, 4.0, 0.01),
       _f(_P1, "stages.print.contrast", "Print contrast", 0.4, 2.0, 0.01),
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
       _c(_P9, "input", "Input colour space", list(zip(pipeline.TRANSFERS, _INPUT_LABELS))),
       _c(_P9, "output", "Output colour space", list(zip(pipeline.OUTPUTS, _OUTPUT_LABELS))),
       _c(_P9, "filter", "Camera filter", list(zip(pipeline.FILTERS, _FILTERS))),
       _b(_P9, "test_pattern", "Mid-grey test pattern")]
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
        self.presets_dir = presets_dir or PRESET_DIR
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
                out.append({"page": c["page"], "path": path, "label": c["label"],
                            "kind": "stock", "value": look_mod.stock_name(self.look),
                            "options": list(stocks.all_stocks()), "active": True})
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
            self._render = np.clip(pipeline.chain(
                self.image, stocks.get(look_mod.stock_name(self.look)),
                **look_mod.chain_kwargs(self.look)), 0.0, 1.0)
        return self._render

    def display_image(self):
        """The current render decoded for an sRGB preview surface."""
        encoded = self.render()
        output = self.look.get("output", "srgb")
        if output == "srgb":
            return encoded
        linear = pipeline.decode_output(encoded, output)
        return np.clip(pipeline.linear_to_srgb(np.clip(linear, 0.0, 1.0)), 0.0, 1.0)

    def curves(self):
        return {**curve_points(self.look, 65), "offsets": self.look.get("curves", {})}

    def presets(self):
        if not os.path.isdir(self.presets_dir):
            return []
        out = []
        for name in sorted(os.listdir(self.presets_dir)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(self.presets_dir, name)
            try:
                doc = look_mod.load(path)
            except (OSError, ValueError, KeyError):
                continue
            out.append({"name": name[:-5], "label": doc["name"],
                        "stock": look_mod.stock_name(doc)})
        return out

    def preset(self, action, name):
        """Load, save or delete a look in the preset library the plugin builds from."""
        safe = str(name)
        # a preset is one file inside the library: reject anything that is not a
        # plain name rather than silently rewriting it
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", safe):
            raise ValueError("preset name must start with a letter or digit and use only letters, digits, dots, dashes and underscores (max 64)")
        path = os.path.join(self.presets_dir, safe + ".json")
        if action == "cube":
            from .export_lut import to_cube
            if sys.platform == "darwin":
                root = "~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"
            elif os.name == "nt":
                root = os.path.join(os.environ["APPDATA"], "Blackmagic Design/DaVinci Resolve/Support/LUT")
            else:
                root = os.path.join(os.getenv("XDG_DATA_HOME", "~/.local/share"), "DaVinciResolve/LUT")
            root = os.path.expanduser(os.getenv("FILMLAB_LUT_DIR", root))
            if not os.path.isdir(root):
                raise ValueError("Open Resolve once to create its LUT folder")
            target = os.path.join(root, "FilmLab-" + safe + ".cube")
            with tempfile.TemporaryDirectory(dir=root) as folder:
                temp = os.path.join(folder, "export.cube")
                to_cube(look_mod.stock_name(self.look), temp, look=self.look, resolve=True)
                os.link(temp, target)
            return f"Exported {target}. Refresh LUTs in Resolve."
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
        if action == "save":
            os.makedirs(self.presets_dir, exist_ok=True)
            doc = json.loads(json.dumps(self.look))
            doc["name"] = safe
            look_mod.save(doc, path)
            return f"saved {safe}"
        if action == "delete":
            os.remove(path)
            return f"deleted {safe}"
        raise ValueError(f"unknown preset action {action!r}")

    def thumbnail(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.png")
            png.write(path, self.display_image())
            with open(path, "rb") as fh:
                return base64.b64encode(fh.read()).decode("ascii")

    # ---- changes ---------------------------------------------------------

    def set(self, path, value):
        """Apply one edit, keeping it only if the look still validates."""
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
<title>FilmLab panel</title>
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
 #fse-open{width:100%;margin:10px 0 4px;padding:6px;background:#3a2f1e;border-color:#6a5330;color:#ffd58a}
 #side{flex:none;padding-bottom:48px;background:#202327}
 #main{min-width:0;overflow:auto;padding:18px 18px 36px}
 #preview{max-height:36vh;object-fit:contain}
 #editor{width:min(100%,780px);background:#1c2024;border:1px solid #373e43;border-radius:9px;padding:12px;box-sizing:border-box}
 #chart{display:block;width:100%;max-height:37vh;touch-action:none;cursor:ns-resize}
 #editor select,#editor input{width:auto;min-width:0}
 .tools{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:8px 0}
 .tools label{display:flex;align-items:center;gap:6px}
 button,select,input{accent-color:#efb764;border-radius:4px}
 button,select{padding:5px 8px}
 #stockSave,#fse-open{background:#efb764;color:#181818;border:0;font-weight:600}
 #plots{flex-wrap:wrap;justify-content:center;gap:14px}
 #plots:not([hidden]){display:flex}
</style>
%SIDEBAR%
<div id="main" style="flex-direction:column;gap:10px">
 <img id="preview" src="data:image/png;base64,%THUMB%">
 <section id="editor" hidden>
  <div class="tools"><strong>Film Stock Editor</strong>
   <select id="stage" aria-label="Film stage"><option value="negative">Negative</option><option value="print">Print</option></select>
   <select id="layer" aria-label="Layer"><option value="0">Red</option><option value="1">Green</option><option value="2">Blue</option></select>
   <button id="resetLayer">Reset layer</button><button id="closeEditor">Overview</button></div>
  <canvas id="chart" width="780" height="368"></canvas>
  <div class="cap">Density / exposure in stops · Drag a point vertically. Each layer allows ±1 density.</div>
  <div class="tools"><label>Amp <input id="amp" type="range" min="0" max="2" step=".01" value="1"></label>
  <label>Shift <input id="shift" type="range" min="-1" max="1" step=".005" value="0"></label></div>
  <div class="tools"><input id="stockName" placeholder="Stock preset name"><button id="stockSave">Save preset</button><button id="cube">Export to Resolve</button></div><div class="cap">33-point colour LUT only. Refresh LUTs in Resolve and apply on a separate node.</div>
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
                              headers:{'content-type':'application/json', 'x-filmlab-token': TOKEN},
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
function refresh(body){
  if (body.thumbnail) preview.src = 'data:image/png;base64,' + body.thumbnail;
  if (body.curves) {
    points=body.curves;
    if(body.message==='stock loaded')offsets=points.offsets;
    drawCurves(points);plotEditor();
  }
  if (body.controls) syncControls(body.controls);
}
document.querySelectorAll('[data-path]').forEach(el => {
  const path = el.dataset.path;
  const kind = el.dataset.kind;
  const num = document.querySelector(`[data-num="${path}"]`);
  let timer = null;
  const send = value => commit(path,value);
  if (kind === 'bool') el.onchange = () => send(el.checked);
  else if (kind === 'stock') el.onchange = () => send(el.value);
  else if (kind === 'choice') el.onchange = () => send(el.dataset.numeric ? Number(el.value) : el.value);
  else {
    el.oninput = () => { clearTimeout(timer); const v = parseFloat(el.value);
                         if (num) num.value = v.toFixed(3);
                         timer = setTimeout(() => send(v), 60); };
    if (num) num.onchange = () => { el.value = num.value; send(parseFloat(num.value)); };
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
const chart = byId('chart'), ctx = chart.getContext('2d');
const colours = ['#ff8174','#81deb0','#82baff'];
let stage='negative', channel=0, points, offsets={}, drag=null, pending=0;
const layers=()=> offsets[stage] ||= Array.from({length:3},()=>Array(9).fill(0));
const samples=()=>points[stage==='negative'?'neg':'print'];
const clamp=v=>Math.max(-1,Math.min(1,v));
function plotEditor(){
  const W=chart.width,H=chart.height, span=stage==='negative'?6:3;
  ctx.fillStyle='#121518';ctx.fillRect(0,0,W,H);
  ctx.font='15px monospace';ctx.fillStyle='#adb7bc';
  for(let i=0;i<=8;i++){
    const x=46+i*88, y=332-i*39;
    ctx.strokeStyle='#30363a';ctx.beginPath();ctx.moveTo(x,20);ctx.lineTo(x,332);
    ctx.moveTo(46,y);ctx.lineTo(750,y);ctx.stroke();
    if(i%2===0){ctx.fillText(String((i-4)*span/4),x-7,355);ctx.fillText(String(i/2),18,y+5)}
  }
  for(let c=0;c<3;c++){
    ctx.strokeStyle=colours[c];ctx.lineWidth=c===channel?3:1;
    ctx.beginPath(); samples().forEach((row,i)=>ctx.lineTo(46+704*i/64,332-78*row[c+1]));ctx.stroke();
  }
  ctx.lineWidth=1;
  for(let i=0;i<9;i++){
    ctx.beginPath();ctx.arc(46+i*88,332-78*samples()[i*8][channel+1],7,0,Math.PI*2);
    ctx.fillStyle=colours[channel];ctx.fill();ctx.strokeStyle='#111';ctx.stroke();
  }
}
function chooseLayer(){
  stage=byId('stage').value;channel=Number(byId('layer').value);
  byId('amp').value=1;byId('shift').value=0;
  delete byId('amp').dataset.prev;delete byId('shift').dataset.prev;
  plotEditor();
}
byId('stage').onchange=byId('layer').onchange=chooseLayer;
function editStock(){
  byId('editor').hidden=false; byId('plots').hidden=true;
  chooseLayer();
}
byId('fse-open').onclick=editStock;
byId('closeEditor').onclick=()=>{ byId('editor').hidden=true;byId('plots').hidden=false; };
let queue=Promise.resolve();
function commit(path,value){
  const snapshot=JSON.stringify({path,value});
  queue=queue.then(async()=>{
    const [status,body]=await post('/api/set',JSON.parse(snapshot));
    if(status!==200){say(body.message,true);return}
    refresh(body);say(path==='curves'?'Stock preview updated':path+' = '+body.value);
  }).catch(()=>say('Preview failed. Check the panel connection.',true));
  return queue;
}
function updateLayer(values){
  layers()[channel]=values.map(clamp);
  clearTimeout(pending);
  pending=setTimeout(()=>commit('curves',offsets),65);
}
chart.onpointerdown=e=>{
  const box=chart.getBoundingClientRect(),i=Math.round(((e.clientX-box.left)*780/box.width-46)/88);
  if(i<0||i>8)return;
  chart.setPointerCapture(e.pointerId);
  drag={i,y:e.clientY,v:layers()[channel][i],scale:chart.height/box.height/78};
};
chart.onpointermove=e=>{
  if(!drag)return;
  const copy=layers()[channel].slice();
  copy[drag.i]=clamp(drag.v+(drag.y-e.clientY)*drag.scale);
  updateLayer(copy);
};
chart.onlostpointercapture=()=>drag=null;
for(const id of ['amp','shift']){
  const el=byId(id);
  el.oninput=()=>{
    const prev=Number(el.dataset.prev ?? (id==='amp'?1:0)),v=Number(el.value);
    updateLayer(layers()[channel].map((offset,i)=>offset+(v-prev)*(id==='amp'?(i-4)/4:1)));
    el.dataset.prev=v;
  };
}
byId('resetLayer').onclick=()=>{updateLayer(Array(9).fill(0));chooseLayer()};
byId('cube').onclick=async()=>{
  clearTimeout(pending);await commit('curves',offsets);
  const [status,body]=await post('/api/preset',{action:'cube',name:byId('stockName').value});
  say(body.message,status!==200);
};
byId('stockSave').onclick=async()=>{
  clearTimeout(pending);await commit('curves',offsets);
  byId('pname').value=byId('stockName').value;
  await preset('save');
};
points=%CURVES%;offsets=points.offsets;drawCurves(points);
if(location.hash==='#stock')editStock();
if(location.hash==='#textures')document.querySelector('[data-path="textures.sync"]').scrollIntoView();

async function preset(action){
  const name = action === 'save' ? document.getElementById('pname').value
                                 : document.getElementById('preset').value;
  if (!name) { say('pick or type a name first', true); return; }
  const [status, body] = await post('/api/preset', {action, name});
  if (status !== 200) { say(body.message, true); return; }
  say(body.message);
  if (action === 'load') { location.reload(); return; }
  refreshPresets(body.presets);
}
function refreshPresets(list){
  const sel = document.getElementById('preset');
  const keep = sel.value;
  sel.innerHTML = '';
  list.forEach(p => { const o = document.createElement('option');
                      o.value = p.name; o.textContent = p.label; sel.appendChild(o); });
  if (keep) sel.value = keep;
}
document.getElementById('pload').onclick = () => preset('load');
document.getElementById('psave').onclick = () => preset('save');
document.getElementById('pdel').onclick = () => preset('delete');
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
            opts = "".join(f'<option value="{_esc(o)}"{" selected" if o == c["value"] else ""}>'
                           f'{_esc(o)}</option>'
                           for o in c["options"])
            rows.append(f'<div class="{cls}" {row_attr}><label>{_esc(c["label"])}</label>'
                        f'<select data-path="stock" data-kind="stock"{dis}>{opts}</select></div>')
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
    opts = "".join(f'<option value="{_esc(p["name"])}">{_esc(p["label"])}</option>'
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
            "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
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
            supplied = self.headers.get("x-filmlab-token") or ""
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
                        .replace("%CURVES%", json.dumps(self.model.curves()))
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
                message = self.model.preset(body.get("action"), body.get("name") or "")
            except (OSError, ValueError, KeyError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            return self._send(200, json.dumps({"message": message,
                                               "presets": self.model.presets(),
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
    model = model or PanelModel(stock_name=stock, image=image)
    handler = type("Handler", (_Handler,),
                   {"model": model, "token": secrets.token_urlsafe(24)})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, thread
