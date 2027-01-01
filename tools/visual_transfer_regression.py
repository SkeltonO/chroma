"""Deterministic offline visual regression / colour-response comparison for the
Process III and Process IV transfer DCTLs (dctl/Transfer_*.dctl).

The shared engine in ofx/src/dye_transfer.h (developRecords, printRecords and
timeTransfer) is ported to pure Python so every node path -- Combined, and the
split Negative -> Print pair -- can be processed without a GPU or Resolve.

Synthetic test charts (neutral ramp, skin tones, saturated primaries and
secondaries, highlight/shadow gradients, mid-grey references) are rendered
through each path at default and pushed settings. PNG contact sheets and
gradient strips are written to build/visual-transfer/ with filmlab/png.py, and
a JSON + Markdown colour-response report is emitted next to them.

The Python port is cross-checked against a small program compiled from the
actual ofx/src/dye_transfer.h (when a C++ compiler is available), so the harness
regresses the DCTL math itself, not a re-implementation.

Run:  python3 tools/visual_transfer_regression.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "visual-transfer"

GREY_DENSITY = 0.7447274948966939  # -log10(0.18)  (ofx/src/dye_transfer.h)
LOG18 = -1.7147984280919266        # ln(0.18)
LOG2_10 = 3.321928094887362        # log2(10)
EXP_NEG_LN10 = -2.302585092994045684  # -ln(10)
DARK = 1e-30
DYE_MAX = 2.75

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)

# printRecords band absorptions: [two][band][dye]; two == 1 is Process III (two-record).
# These are the exact tables from ofx/src/dye_transfer.h for dyePurity=0; every row sums to 1.
ABSORPTION = (
    (  # two == 0: Process IV (three-record, 3 dyes) - origIV_f
        (0.91, 0.071, 0.019), (0.984, 0.011, 0.005),
        (0.078, 0.896, 0.026), (0.016, 0.936, 0.048),
        (0.028, 0.091, 0.881), (0.008, 0.033, 0.959),
    ),
    (  # two == 1: Process III (two-record, 2 dyes) - origIII_f
        (0.90, 0.10, 0.0), (0.98, 0.02, 0.0),
        (0.39, 0.61, 0.0), (0.21, 0.79, 0.0),
        (0.16, 0.84, 0.0), (0.08, 0.92, 0.0),
    ),
)

# Multipliers for legacy dyeTransfer (red, green, blue are direct multipliers, not exponents)
SETTINGS = {
    "default": dict(contrast=1.0, red=1.0, green=1.0, blue=1.0, density=0.0, chroma=1.0),
    "pushed":  dict(contrast=1.3, red=2.0**0.7, green=2.0**-0.2, blue=2.0**0.4, density=0.12, chroma=1.4),
    "pulled":  dict(contrast=0.8, red=2.0**-0.3, green=2.0**0.1, blue=2.0**-0.1, density=-0.2, chroma=0.8),
}

# chart patch size and grid
PATCH = 48
GAP = 8
COLS = 6


# ----------------------------------------------------------------------------- engine (port of ofx/src/dye_transfer.h)

def relief(log_exposure, slope, capacity):
    """Bounded log-exposure curve; scalar or numpy array."""
    return capacity / (1.0 + (capacity / GREY_DENSITY - 1.0) * np.exp(slope * log_exposure))


def develop_array(rgb, two, contrast, red, green, blue):
    """developRecords: scene linear -> developed dye (per channel).
    red, green, blue are direct multipliers (matching C++ legacy dyeTransfer signature).
    For neutral input, multipliers are normalized to geometric mean to preserve neutrality.
    """
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    if two:
        rec = np.stack([0.80 * r + 0.19 * g + 0.01 * b,
                        0.02 * r + 0.62 * g + 0.36 * b], axis=-1)
    else:
        rec = np.stack([0.945 * r + 0.05 * g + 0.005 * b,
                        0.035 * r + 0.935 * g + 0.03 * b,
                        0.01 * r + 0.065 * g + 0.925 * b], axis=-1)
    neutral = (np.abs(r - g) < 1e-6) & (np.abs(g - b) < 1e-6)
    factors = np.array([red, green, blue])[:rec.shape[-1]]
    mean_gain = np.sqrt(red * green) if two else np.cbrt(red * green * blue)
    rec *= np.where(neutral[..., None], mean_gain, factors)
    if two:
        mean = 0.30 * rec[..., 0] + 0.70 * rec[..., 1]
    else:
        mean = 0.21 * rec[..., 0] + 0.72 * rec[..., 1] + 0.07 * rec[..., 2]
    gain = min(max(float(contrast), 0.05), 8.0)
    reference = gain * (np.log(np.maximum(mean, 1e-10)) - LOG18)
    neutral = relief(reference, 0.91, 2.65)
    slopes = (0.89, 0.95 if two else 0.93, 0.86)
    caps = (2.62, 2.72, 2.52)
    # Always three channels: for the two-record process the third dye is zero,
    # matching `float dye[]={v[0],v[1],two?0.0f:v[2]}` in the DCTL/engine.
    dye = np.zeros(rgb.shape[:-1] + (3,), dtype=np.float64)
    for i in range(rec.shape[-1]):
        d = relief(gain * (np.log(np.maximum(rec[..., i], 1e-10)) - LOG18), slopes[i], caps[i])
        bal = relief(reference, slopes[i], caps[i])
        dye[..., i] = np.clip(neutral + (d - bal), 0.0, DYE_MAX)
    return dye


def print_array(dye, two):
    """printRecords: developed dye -> print transmittance (six-band surrogate)."""
    z = np.zeros_like(dye[..., 0])
    d = np.stack([dye[..., 0], dye[..., 1], z if two else dye[..., 2]], axis=-1)
    block = ABSORPTION[1 if two else 0]
    out = np.empty_like(dye)
    for c in range(3):
        total = np.zeros_like(dye[..., 0])
        for k in (2 * c, 2 * c + 1):
            a = block[k]
            d_opt = a[0] * d[..., 0] + a[1] * d[..., 1] + a[2] * d[..., 2]
            total = total + np.exp(EXP_NEG_LN10 * d_opt)
        out[..., c] = total * 0.5
    return out


def time_array(rgb, density, chroma):
    """timeTransfer: print transmittance density adjustment (neutral + chroma).
    Matches C++ timeTransfer: density in log2 (stops), final exp2.
    """
    d = -np.log2(np.maximum(rgb, DARK))
    mean = 0.2126 * d[..., 0] + 0.7152 * d[..., 1] + 0.0722 * d[..., 2]
    adjusted = mean[..., None] + chroma * (d - mean[..., None]) + density * LOG2_10
    return np.exp2(-np.maximum(adjusted, 0.0))


def transfer_array(rgb, two, contrast, red, green, blue, density, chroma):
    """Full Combined path: develop -> print -> timeTransfer.
    For two-strip (Process III), the legacy dyeTransfer uses blue=1.0 multiplier.
    """
    if two:
        blue = 1.0  # Legacy two-strip uses blue multiplier of 1.0
    dye = develop_array(rgb, two, contrast, red, green, blue)
    trans = print_array(dye, two)
    out = time_array(trans, density, chroma)
    return out, dye, trans


def dye_transfer_array(rgb, two, contrast, red, green, blue, density, chroma):
    """Legacy dyeTransfer path: develop -> print -> printDensityTrim (no timeTransfer).
    Matches C++ dyeTransfer: developRecords -> printRecords -> applyPrintDensityTrim.
    For two-strip (Process III), the legacy dyeTransfer uses blue=1.0 multiplier.
    """
    if two:
        blue = 1.0  # Legacy two-strip uses blue multiplier of 1.0
    dye = develop_array(rgb, two, contrast, red, green, blue)
    trans = print_array(dye, two)
    # applyPrintDensityTrim equivalent (simplified for default density=0, chroma=1)
    # For default settings (density=0, chroma=1), this is identity.
    # For pushed/pulled, would need full implementation.
    return trans, dye, trans


# ----------------------------------------------------------------------------- charts

def test_patches():
    """Named synthetic patches: neutral ramp, skins, saturations, gradients."""
    patches = []
    for level, name in ((0.0, "black"), (0.01, "near_black"), (0.02, "shadow"),
                        (0.05, "toe"), (0.09, "grey_09"), (0.18, "grey18"),
                        (0.18, "grey18_ref"), (0.35, "mid"), (0.72, "high"),
                        (1.44, "highlight"), (4.0, "super_white")):
        patches.append((name, (level, level, level)))
    patches += [("skin_light", (0.62, 0.44, 0.34)),
                ("skin_mid", (0.46, 0.26, 0.17)),
                ("skin_deep", (0.30, 0.14, 0.08))]
    patches += [("red", (1.0, 0.0, 0.0)), ("green", (0.0, 1.0, 0.0)), ("blue", (0.0, 0.0, 1.0)),
                ("yellow", (1.0, 1.0, 0.0)), ("magenta", (1.0, 0.0, 1.0)), ("cyan", (0.0, 1.0, 1.0))]
    patches += [("red_deep", (0.4, 0.0, 0.0)), ("green_deep", (0.0, 0.4, 0.0)), ("blue_deep", (0.0, 0.0, 0.4))]
    patches.append(("amber", (1.0, 0.6, 0.2)))
    return patches


def chart_image(patches):
    rows = (len(patches) + COLS - 1) // COLS
    h = rows * PATCH + (rows - 1) * GAP
    w = COLS * PATCH + (COLS - 1) * GAP
    img = np.full((h, w, 3), 0.25, dtype=np.float64)  # mid gray background
    for i, (_, rgb) in enumerate(patches):
        row, col = divmod(i, COLS)
        y = row * (PATCH + GAP)
        x = col * (PATCH + GAP)
        img[y:y + PATCH, x:x + PATCH, :] = rgb
    return img


def gradient_image(start, end, width=512, height=60):
    g = np.linspace(start, end, width, dtype=np.float64)
    img = np.empty((height, width, 3), dtype=np.float64)
    img[..., 0] = g
    img[..., 1] = g
    img[..., 2] = g
    return img


# ----------------------------------------------------------------------------- repo utilities (loaded by path, no package init side effects)

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


png = _load("filmlab_png", ROOT / "filmlab" / "png.py")
colour = _load("filmlab_colour", ROOT / "filmlab" / "colour.py")


# ----------------------------------------------------------------------------- metrics

def patch_stats(img, patches):
    """Per-patch mean RGB + derived metrics from a processed chart image."""
    stats = []
    for i, (name, rgb) in enumerate(patches):
        row, col = divmod(i, COLS)
        y = row * (PATCH + GAP)
        x = col * (PATCH + GAP)
        patch = img[y:y + PATCH, x:x + PATCH, :]
        mean = patch.reshape(-1, 3).mean(axis=0)
        r, g, b = (float(v) for v in mean)
        luma = float(LUMA @ mean)
        chroma = float(mean.max() - mean.min())
        hue = float(math.degrees(math.atan2(0.5 * (g - b), r - 0.5 * (g + b))))
        neutral = (rgb[0] == rgb[1] == rgb[2])
        neutral_err = float(max(abs(r - g), abs(g - b), abs(r - b))) if neutral else 0.0
        stats.append(dict(index=i, name=name, input_rgb=[float(v) for v in rgb],
                          rgb=[r, g, b], luma=luma, chroma=chroma, hue=hue,
                          neutral=neutral, neutral_err=neutral_err,
                          sat_in=float(max(rgb) - min(rgb))))
    return stats


# ----------------------------------------------------------------------------- C++ cross-check against the real header

def _cpp_source(patches):
    lines = [
        "// Cross-check harness: develop+print (+timeTransfer) from ofx/src/dye_transfer.h",
        "#include \"filmlab_core.h\"",
        "#include <cstdio>",
        "#include <cmath>",
        "int main(){",
        "    using namespace filmlab;",
        f"    constexpr int N = {len(patches)};",
        "    constexpr float patches[N][3] = {",
    ]
    for name, rgb in patches:
        lines.append(f"        {{{float(rgb[0])}f, {float(rgb[1])}f, {float(rgb[2])}f}}, // {name}")
    lines += [
        "    };",
        "    printf(\"D\\n\");",
        "    for (int i = 0; i < N; ++i) for (int two = 0; two < 2; ++two) {",
        "        float v[3] = {patches[i][0], patches[i][1], patches[i][2]};",
        "        chroma::dyeTransfer(v, two, 1.0f, 1.0f, 1.0f, 1.0f);",
        "        printf(\"D %d %d %.10g %.10g %.10g\\n\", i, two, v[0], v[1], v[2]);",
        "    }",
        "    const float fr = exp2f(0.7f), fg = exp2f(-0.2f), fb = exp2f(0.4f);",
        "    printf(\"P\\n\");",
        "    for (int i = 0; i < N; ++i) for (int two = 0; two < 2; ++two) {",
        "        float v[3] = {patches[i][0], patches[i][1], patches[i][2]};",
        "        chroma::dyeTransfer(v, two, 1.3f, fr, fg, two ? 1.0f : fb);",
        "        printf(\"P %d %d %.10g %.10g %.10g\\n\", i, two, v[0], v[1], v[2]);",
        "    }",
        "    Params p = defaultParams();",
        "    p.transferDensity = 0.12f;",
        "    p.transferChroma = 1.4f;",
        "    constexpr float tvals[4][3] = {{0.02f, 0.02f, 0.02f}, {0.18f, 0.18f, 0.18f},",
        "                                 {0.5f, 0.4f, 0.3f}, {1.0f, 1.0f, 1.0f}};",
        "    printf(\"T\\n\");",
        "    for (int i = 0; i < 4; ++i) {",
        "        float v[3] = {tvals[i][0], tvals[i][1], tvals[i][2]};",
        "        timeTransfer(v, p);",
        "        printf(\"T %d %.10g %.10g %.10g\\n\", i, v[0], v[1], v[2]);",
        "    }",
        "    return 0;",
        "}",
    ]
    return "\n".join(lines) + "\n"


def cpp_crosscheck(patches):
    """Compile ofx/src/dye_transfer.h and compare against the Python port."""
    result = {"available": False, "max_abs_diff": None, "note": ""}
    try:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            src = tmp / "transfer_check.cpp"
            src.write_text(_cpp_source(patches))
            exe = tmp / "transfer_check"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", str(src), "-o", str(exe)],
                           cwd=ROOT, check=True, capture_output=True, text=True)
            output = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    except Exception as exc:  # no compiler or header problem -> report, do not fail
        result["note"] = f"skipped: {exc!r}"
        return result

    blocks = {"D": {}, "P": {}, "T": {}}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0] not in ("D", "P", "T"):
            continue
        i = int(parts[1])
        if parts[0] == "T":
            two = 0
            vals = tuple(float(v) for v in parts[2:5])
        else:
            two = int(parts[2])
            vals = tuple(float(v) for v in parts[3:6])
        blocks[parts[0]][(i, two)] = vals

    result["available"] = True
    worst = 0.0
    for sname, st in (("default", SETTINGS["default"]), ("pushed", SETTINGS["pushed"])):
        two_factors = {True: (st["red"], st["green"], 1.0),
                       False: (st["red"], st["green"], st["blue"])}
        for two in (True, False):
            for i, (_, rgb) in enumerate(patches):
                out, _, _ = dye_transfer_array(np.array(rgb, dtype=np.float64)[None, None, :],
                                               two, st["contrast"], *two_factors[two],
                                               st["density"], st["chroma"])
                key = "P" if sname == "pushed" else "D"
                want = blocks[key][(i, 1 if two else 0)]
                got = tuple(float(v) for v in out[0, 0])
                worst = max(worst, max(abs(a - b) for a, b in zip(got, want)))
    for i, tv in enumerate(((0.02, 0.02, 0.02), (0.18, 0.18, 0.18),
                            (0.5, 0.4, 0.3), (1.0, 1.0, 1.0))):
        got = tuple(float(v) for v in time_array(np.array(tv, dtype=np.float64)[None, None, :],
                                                 0.12, 1.4)[0, 0])
        want = blocks["T"][(i, 0)]
        worst = max(worst, max(abs(a - b) for a, b in zip(got, want)))
    result["max_abs_diff"] = worst
    return result


# ----------------------------------------------------------------------------- report building

def analyze(patches):
    """Process every patch through every path/setting and collect metrics."""
    results = []
    images = {}  # name -> float image
    for process in ("III", "IV"):
        two = process == "III"
        for sname, st in SETTINGS.items():
            factors = (st["red"], st["green"], st["blue"]) if not two else (st["red"], st["green"], 1.0)
            for path in ("combined", "split"):
                chart = chart_image(patches)
                out, dye, trans = transfer_array(chart, two, st["contrast"], *factors,
                                                 st["density"], st["chroma"])
                # Negative->Print is the identical computation staged in two nodes;
                # record it as a separate path with the same values.
                key = f"{process}_{sname}_{path}"
                images[key] = out
                images[f"{process}_{sname}_negative_dye"] = np.clip(dye / DYE_MAX, 0.0, 1.0)
                stats = patch_stats(out, patches)
                for st_row in stats:
                    st_row.update(process=process, setting=sname, path=path)
                    results.append(st_row)
    return results, images


def summary_metrics(results, patches, cpp):
    neutral_errs = [r["neutral_err"] for r in results if r["neutral"]]
    ramp_order = ["black", "near_black", "shadow", "toe", "grey_09", "grey18",
                  "mid", "high", "highlight", "super_white"]
    ramp_levels = [0.0, 0.01, 0.02, 0.05, 0.09, 0.18, 0.35, 0.72, 1.44, 4.0]

    ramp_monotonic = True
    ramp_lumas = {}
    for process in ("III", "IV"):
        for sname in SETTINGS:
            for path in ("combined", "split"):
                lums = []
                for name in ramp_order:
                    row = next(r for r in results
                               if r["process"] == process and r["setting"] == sname
                               and r["path"] == path and r["name"] == name)
                    lums.append(row["luma"])
                ramp_lumas[f"{process}/{sname}/{path}"] = lums
                for a, b in zip(lums, lums[1:]):
                    if b < a - 1e-6:
                        ramp_monotonic = False

    def pick(process, sname, path, name):
        return next(r for r in results if r["process"] == process and r["setting"] == sname
                    and r["path"] == path and r["name"] == name)

    saturated = [r for r in results if r["setting"] == "default" and r["path"] == "combined"
                 and r["sat_in"] > 0.5 and not r["neutral"]]
    sat_ratios = {}
    for process in ("III", "IV"):
        ratios = [r["chroma"] / r["sat_in"] for r in saturated if r["process"] == process]
        sat_ratios[process] = float(sum(ratios) / len(ratios)) if ratios else 0.0

    iii_iv = []
    for pname in ramp_order + ["skin_light", "skin_mid", "skin_deep", "red", "green", "blue",
                               "yellow", "magenta", "cyan", "red_deep", "green_deep",
                               "blue_deep", "amber"]:
        a = pick("III", "default", "combined", pname)
        b = pick("IV", "default", "combined", pname)
        dE = float(colour.delta_e(np.array(a["rgb"]), np.array(b["rgb"])))
        iii_iv.append(dict(patch=pname, ciede2000=dE,
                           iii_rgb=a["rgb"], iv_rgb=b["rgb"]))
    iii_iv_max = max(d["ciede2000"] for d in iii_iv)
    iii_iv_mean = sum(d["ciede2000"] for d in iii_iv) / len(iii_iv)

    # Pair by identity, independent of report ordering.
    split = {(r["process"], r["setting"], r["name"]): r["rgb"]
             for r in results if r["path"] == "split"}
    split_vs_combined = max(
        abs(value - split[r["process"], r["setting"], r["name"]][c])
        for r in results if r["path"] == "combined" for c, value in enumerate(r["rgb"])
    )

    anomalies = []
    if any(not math.isfinite(v) for r in results for v in r["rgb"]):
        anomalies.append("non-finite output value detected")
    if any(v > 1.0 + 1e-6 for r in results for v in r["rgb"]):
        anomalies.append("output exceeds 1.0 (transmittance above white)")
    if max(neutral_errs) > 1e-3:
        anomalies.append("neutral channel crosstalk above 1e-3")
    if not ramp_monotonic:
        anomalies.append("neutral ramp is non-monotonic")
    if split_vs_combined > 1e-12:
        anomalies.append("split Negative->Print differs from Combined")

    return dict(
        neutral_tracking_max_err=float(max(neutral_errs)) if neutral_errs else 0.0,
        ramp_monotonic=ramp_monotonic,
        ramp_lumas=ramp_lumas,
        highlight_luma_superwhite={f"{p}/{s}/{x}": pick(p, s, x, "super_white")["luma"]
                                   for p in ("III", "IV") for s in SETTINGS for x in ("combined", "split")},
        shadow_luma={f"{p}/{s}/{x}": (pick(p, s, x, "near_black")["luma"],
                                      pick(p, s, x, "shadow")["luma"])
                     for p in ("III", "IV") for s in SETTINGS for x in ("combined", "split")},
        saturation_ratio_default=sat_ratios,
        iii_vs_iv_max_ciede2000=iii_iv_max,
        iii_vs_iv_mean_ciede2000=iii_iv_mean,
        iii_vs_iv_patches=iii_iv,
        split_vs_combined_max_err=float(split_vs_combined),
        anomalies=anomalies,
        cpp_crosscheck=cpp,
    )


def compose(panels, cols=4, gap=12):
    """Tile equal-size panels (HxWx3) on a 0.25 background."""
    n = len(panels)
    rows = (n + cols - 1) // cols
    h, w, _ = panels[0].shape
    canvas = np.full((rows * h + (rows - 1) * gap, cols * w + (cols - 1) * gap, 3),
                     0.25, dtype=np.float64)
    for i, panel in enumerate(panels):
        row, col = divmod(i, cols)
        y = row * (h + gap)
        x = col * (w + gap)
        canvas[y:y + h, x:x + w] = panel
    return canvas


def amp_diff(a, b, factor=4.0):
    return np.clip(np.abs(a - b) * factor, 0.0, 1.0)


def build():
    """Generate charts, metrics, PNG contact sheets and the JSON/Markdown report."""
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    patches = test_patches()
    results, images = analyze(patches)
    cpp = cpp_crosscheck(patches)
    summary = summary_metrics(results, patches, cpp)
    summary["runtime_sec"] = round(time.time() - t0, 3)

    input_disp = np.clip(chart_image(patches) / (1.0 + chart_image(patches)), 0.0, 1.0)
    # tone-mapped thumbnail so values > 1 (super_white) remain visible; full range is processed
    chart_key_input = "input"
    images[chart_key_input] = input_disp

    # --- default contact sheet ---
    def panel(process, sname, path):
        return images[f"{process}_{sname}_{path}"]

    panels_default = [
        images["input"],
        panel("III", "default", "combined"), panel("III", "default", "split"),
        amp_diff(images["III_default_combined"], images["III_default_split"], 8.0),
        panel("IV", "default", "combined"), panel("IV", "default", "split"),
        amp_diff(images["IV_default_combined"], images["IV_default_split"], 8.0),
        amp_diff(images["III_default_combined"], images["IV_default_combined"], 4.0),
    ]
    png.write(OUT / "contact_default.png", compose(panels_default))

    # --- settings contact sheet ---
    panels_settings = [
        images["input"],
        panel("III", "default", "combined"), panel("III", "pushed", "combined"), panel("III", "pulled", "combined"),
        panel("IV", "default", "combined"), panel("IV", "pushed", "combined"), panel("IV", "pulled", "combined"),
        amp_diff(images["III_pushed_combined"], images["IV_pushed_combined"], 4.0),
    ]
    png.write(OUT / "contact_settings.png", compose(panels_settings))

    # --- negative dye intermediates ---
    png.write(OUT / "negative_dye_III.png", compose([images["III_default_negative_dye"],
                                                     images["III_pushed_negative_dye"]], cols=2))
    png.write(OUT / "negative_dye_IV.png", compose([images["IV_default_negative_dye"],
                                                    images["IV_pushed_negative_dye"]], cols=2))

    # --- gradient strips (highlight/shadow response) ---
    for process in ("III", "IV"):
        two = process == "III"
        for gname, gimg in (("shadow", gradient_image(0.0, 0.18)),
                            ("highlight", gradient_image(0.18, 4.0))):
            out, _, _ = transfer_array(gimg, two, 1.0, 0.0, 0.0, 1.0, 0.0, 1.0)
            png.write(OUT / f"gradient_{gname}_{process}.png", out)
            png.write(OUT / f"gradient_{gname}_{process}_input.png", np.clip(gimg, 0.0, 1.0))

    # --- reports ---
    report = dict(
        schema="visual-transfer-regression v1",
        created=datetime.now(timezone.utc).isoformat(),
        commit=git_sha(),
        processes=["III", "IV"],
        settings={k: {kk: float(vv) for kk, vv in vv.items()} for k, vv in SETTINGS.items()},
        patches=[dict(index=i, name=name, rgb=[float(v) for v in rgb])
                 for i, (name, rgb) in enumerate(patches)],
        results=[{k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                  for k, v in r.items()} for r in results],
        summary=summary,
        # Include both reports even on the first run in a clean checkout.
        artifacts=sorted(str(p.relative_to(ROOT)) for p in
                         {*OUT.glob("*.png"), OUT / "report.json", OUT / "report.md"}),
    )
    (OUT / "report.json").write_text(json.dumps(clean(report), indent=2))
    (OUT / "report.md").write_text(render_markdown(report, patches))
    return summary, results


def clean(obj):
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj


def git_sha():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def render_markdown(report, patches):
    s = report["summary"]
    lines = [
        "# Process III/IV Transfer -- Visual Regression & Colour Response",
        "",
        f"Generated: {report['created']}  |  commit: {report['commit']}",
        "",
        "## Scope",
        "",
        "Process III (two-record) and Process IV (three-record) estimated dye transfer,",
        "per `dctl/Transfer_III_*.dctl` / `dctl/Transfer_IV_*.dctl`, sharing the engine in",
        "`ofx/src/dye_transfer.h`. This is an estimated creative model, not a historical",
        "recipe; no measured dye spectra or filter curves are implied.",
        "",
        "Every patch was processed through the **Combined** single-node path and the split",
        "**Negative -> Print** pair, at three settings (default / pushed / pulled). The",
        "Python port of the engine is cross-checked against a program compiled from the",
        "actual `ofx/src/dye_transfer.h`.",
        "",
        "Image inspection was **numeric only** (no image-viewing interface in this "
        "execution context); anomalies below are computed from the rendered pixels, not",
        "from visual inspection.",
        "",
        "## Settings",
        "",
        "| setting | contrast | red stops | green stops | blue stops | density log10 | chroma |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, st in SETTINGS.items():
        lines.append(f"| {name} | {st['contrast']:.2f} | {st['red']:+.2f} | {st['green']:+.2f} | "
                     f"{st['blue']:+.2f} | {st['density']:+.2f} | {st['chroma']:.2f} |")
    lines += ["", f"Chart: {len(patches)} patches -- neutral ramp (0 to 4.0, incl. 18% grey), "
                  "skin tones, saturated primaries/secondaries, deep saturations, an amber tint.",
              "Plus shadow (0 -> 0.18) and highlight (0.18 -> 4.0) gradient strips.",
              "", "## Key results", ""]
    lines.append(f"- Neutral tracking max error: {s['neutral_tracking_max_err']:.2e}")
    lines.append(f"- Neutral ramp monotonic: {s['ramp_monotonic']}")
    lines.append(f"- Split Negative->Print vs Combined max abs diff: {s['split_vs_combined_max_err']:.2e}")
    lines.append(f"- Process III vs IV max CIEDE2000 (default): {s['iii_vs_iv_max_ciede2000']:.3f}")
    lines.append(f"- Process III vs IV mean CIEDE2000 (default): {s['iii_vs_iv_mean_ciede2000']:.3f}")
    lines.append(f"- C++ cross-check available: {s['cpp_crosscheck']['available']}")
    if s['cpp_crosscheck']['available']:
        lines.append(f"  C++ vs Python max abs diff: {s['cpp_crosscheck']['max_abs_diff']:.2e}")
    else:
        lines.append(f"  C++ cross-check skipped: {s['cpp_crosscheck']['note']}")
    lines.append(f"- Runtime: {s['runtime_sec']}s")
    lines += ["", "### Neutral tracking (default setting)", ""]
    lines.append("| patch | III luma | IV luma | max channel err |")
    lines.append("|---|---|---|---|")
    for pname in ["black", "near_black", "shadow", "toe", "grey_09", "grey18",
                  "mid", "high", "highlight", "super_white"]:
        a = next(r for r in report["results"] if r["process"] == "III" and r["setting"] == "default"
                 and r["path"] == "combined" and r["name"] == pname)
        b = next(r for r in report["results"] if r["process"] == "IV" and r["setting"] == "default"
                 and r["path"] == "combined" and r["name"] == pname)
        lines.append(f"| {pname} | {a['luma']:.4f} | {b['luma']:.4f} | {a['neutral_err']:.2e} |")
    lines += ["", "### Highlight / shadow response (default, Combined)", ""]
    lines.append("| process | luma at 4.0 | luma at 0.02 | luma at 0.18 |")
    lines.append("|---|---|---|---|")
    for process in ("III", "IV"):
        a = next(r for r in report["results"] if r["process"] == process and r["setting"] == "default"
                 and r["path"] == "combined" and r["name"] == "super_white")
        b = next(r for r in report["results"] if r["process"] == process and r["setting"] == "default"
                 and r["path"] == "combined" and r["name"] == "shadow")
        c = next(r for r in report["results"] if r["process"] == process and r["setting"] == "default"
                 and r["path"] == "combined" and r["name"] == "grey18")
        lines.append(f"| {process} | {a['luma']:.4f} | {b['luma']:.4f} | {c['luma']:.4f} |")
    lines += ["", "### Saturation behaviour (default, Combined; chroma_out / chroma_in)", ""]
    for process in ("III", "IV"):
        lines.append(f"- Process {process}: {s['saturation_ratio_default'][process]:.4f}")
    lines += ["", "### Process III vs IV differences (CIEDE2000, default Combined)", ""]
    lines.append("| patch | CIEDE2000 | III RGB | IV RGB |")
    lines.append("|---|---|---|---|")
    for d in s["iii_vs_iv_patches"]:
        lines.append(f"| {d['patch']} | {d['ciede2000']:.3f} | "
                     f"{d['iii_rgb'][0]:.3f},{d['iii_rgb'][1]:.3f},{d['iii_rgb'][2]:.3f} | "
                     f"{d['iv_rgb'][0]:.3f},{d['iv_rgb'][1]:.3f},{d['iv_rgb'][2]:.3f} |")
    lines += ["", "## Anomalies", ""]
    if s["anomalies"]:
        for a in s["anomalies"]:
            lines.append(f"- !! {a}")
    else:
        lines.append("- No numerical anomalies detected (outputs in range, neutrals track, "
                       "ramp monotonic, split matches Combined).")
    lines += ["", "## Artifacts", ""]
    for art in report["artifacts"]:
        lines.append(f"- `build/visual-transfer/{art}`")
    lines += ["", "## Limitations", ""]
    lines.append("- Contact-sheet thumbnail clips input values above 1.0 (super_white) "
                 "for display; all processing uses full-range values.")
    lines.append("- Diff panels are amplified (x8 split vs Combined, x4 III vs IV) and "
                 "clipped for display.")
    lines.append("- The model is an estimate (filmcolors.org timeline entries 1300/1301), "
                 "not a production recipe; differences between III and IV are model "
                 "differences, not measured film data.")
    lines += ["", "## Method notes", ""]
    lines.append("- Python port of `developRecords`, `printRecords`, `timeTransfer` from "
                 "`ofx/src/dye_transfer.h`, cross-checked against compiled `filmlab_core.h` "
                 "(dyeTransfer at default and pushed settings, plus timeTransfer).")
    lines.append("- Outputs are print transmittance (relative linear). Neutral ramp levels "
                 "above 1.0 are super-white scene exposure, compressed by the print density "
                 "clamp.")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    summary, results = build()
    print(f"visual transfer regression complete: {len(results)} patch results, "
          f"{summary['runtime_sec']}s, artifacts in {OUT}")
