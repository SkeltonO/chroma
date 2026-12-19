"""Read a Lightroom Classic XMP preset into numbers.

Presets are reference material, like LUTs: they tell us what a look is supposed
to do, and the engine reproduces it with formulas. Adobe's Basic-panel maths is
not published, so the tone curve is used exactly and the sliders only as a
starting point — see `basic_curve` for what is modelled and what is not.
"""

import re
import xml.etree.ElementTree as ET

import numpy as np

NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "crs": "http://ns.adobe.com/camera-raw-settings/1.0/",
}


class _PresetTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("XMP document types are unsupported")


def read(path):
    """Return a dict of crs:* settings. Values are floats, bools, strings or point lists."""
    with open(path, "rb") as stream:
        data = stream.read(4 * 1024 * 1024 + 1)
    if len(data) > 4 * 1024 * 1024:
        raise ValueError("XMP exceeds 4 MiB")
    parser = ET.XMLParser(target=_PresetTree())
    parser.feed(data)
    tree = parser.close()
    out = {}
    crs = "{http://ns.adobe.com/camera-raw-settings/1.0/}"
    for el in tree.iter():
        for key, val in el.attrib.items():
            if key.startswith(crs):
                out[key.split("}")[-1]] = _coerce(val.strip())
        tag = el.tag.split("}")[-1]
        if tag in ("ToneCurvePV2012", "ToneCurvePV2012Red", "ToneCurvePV2012Green", "ToneCurvePV2012Blue"):
            pts = []
            for li in el.iter("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}li"):
                if li.text:
                    vals = [float(v) for v in re.split(r"[,\s]+", li.text.strip()) if v]
                    if len(vals) == 2:
                        pts.append(tuple(vals))
            out[tag] = pts
        elif el.tag.startswith(crs) and (el.text or "").strip():
            out[tag] = _coerce(el.text.strip())
    title = out.get("PresetName") or str(path).rsplit("/", 1)[-1].rsplit(".", 1)[0]
    out["PresetName"] = title
    return out


def _coerce(text):
    if not text:
        return None
    low = text.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return float(text)
    except ValueError:
        return text


def tone_curve(params, n=256):
    """The preset's tonal response as an n-point curve, input 0..255 -> output 0..255.

    The RGB tone curve (ToneCurvePV2012) is applied exactly. The Basic sliders
    (Exposure/Contrast/Highlights/Shadows/Whites/Blacks) cannot be applied
    exactly because Adobe does not publish their maths, so they are NOT baked
    in here; `basic_curve` approximates them separately for reference only.
    """
    pts = params.get("ToneCurvePV2012") or []
    if not pts:
        return None
    pts = sorted(pts)
    x = np.array([p[0] for p in pts])
    y = np.array([p[1] for p in pts])
    grid = np.linspace(0, 255, n)
    return np.interp(grid, x, y)


def basic_curve(params, n=256):
    """Coarse approximation of the Basic panel, for comparison only.

    Modelled: exposure (stops on linear light), contrast (pivot 0.18, S-curve),
    whites/blacks (endpoint scaling), highlights/shadows (smooth region lifts).
    Not modelled: Adobe's actual local-tone algorithm, camera profile, and the
    order of operations. Treat this as a rough reference, never as ground truth.
    """
    v = np.linspace(0, 1, n)
    lin = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    lin = lin * 2.0 ** float(params.get("Exposure2012") or 0.0)

    c = float(params.get("Contrast2012") or 0.0) / 100.0
    if c:
        lin = np.clip(0.18 + (lin - 0.18) * (1.0 + 0.5 * c), 0, None)

    w = float(params.get("Whites2012") or 0.0) / 100.0
    b = float(params.get("Blacks2012") or 0.0) / 100.0
    lin = lin * (1.0 + 0.25 * w) + 0.02 * b

    hi = float(params.get("Highlights2012") or 0.0) / 100.0
    sh = float(params.get("Shadows2012") or 0.0) / 100.0
    lin = lin + hi * 0.06 * lin ** 3 - sh * 0.06 * (1 - lin) ** 3 * lin

    lin = np.clip(lin, 0, None)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055) * 255.0


def summary(path):
    p = read(path)
    return {
        "name": p.get("PresetName"),
        "group": p.get("Group") or p.get("Cluster"),
        "exposure": p.get("Exposure2012"),
        "contrast": p.get("Contrast2012"),
        "temperature": p.get("Temperature"),
        "tint": p.get("Tint"),
        "curve_points": len(p.get("ToneCurvePV2012") or []),
        "hsl": any(k.startswith("HueAdjustment") for k in p),
        "split_toning": bool(p.get("SplitToningShadowHue")),
        "mono": p.get("ConvertToGrayscale"),
    }
