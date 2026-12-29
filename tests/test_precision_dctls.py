"""Tests for filmlab/dctl_precision.py generated Precision DCTLs."""

import concurrent.futures
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from filmlab import __version__, dctl_precision as D

PARAM_RE = re.compile(
    r"DEFINE_UI_PARAMS\(([A-Z0-9_]+),\s*(.+?),\s*(DCTLUI_SLIDER_FLOAT|DCTLUI_SLIDER_INT),\s*"
    r"([^,]+),\s*([^,]+),\s*([^,]+),\s*([^)]+)\)")

SHIM_PREFIX = """#include <cmath>
#include <cstdio>
#include <cstdlib>
#define __DEVICE__
#define DCTLUI_SLIDER_FLOAT 0
#define DCTLUI_SLIDER_INT 1
struct float3 { float x, y, z; };
static float3 make_float3(float x, float y, float z) { return {x, y, z}; }
#define _fminf fminf
#define _fmaxf fmaxf
#define _expf expf
#define _logf logf
#define _exp2f exp2f
#define _log2f log2f
#define _powf powf
#define _sqrtf sqrtf
#define _sinf sinf
#define _cosf cosf
#define _atan2f atan2f
"""


def params_of(source):
    out = []
    for m in PARAM_RE.finditer(source):
        name, _label, kind, default, lo, hi, step = m.groups()
        out.append({
            "name": name,
            "kind": kind,
            "default": default.strip(),
            "lo": float(lo.strip().rstrip("f")),
            "hi": float(hi.strip().rstrip("f")),
            "step": float(step.strip().rstrip("f")),
        })
    return out


def make_shader(source, outdir, stamp):
    params = params_of(source)
    # Resolve injects UI controls into transform. File-scope variables would
    # let helper functions compile here and fail in Resolve's Metal compiler.
    patched = PARAM_RE.sub("", source)
    start = patched.index("{", patched.index("float3 transform(")) + 1
    locals_ = "".join(f"    const float {p['name']} = ui_{p['name']};\n" for p in params)
    storage = "".join(f"static float ui_{p['name']} = {p['default']};\n" for p in params)
    patched = storage + patched[:start] + "\n" + locals_ + patched[start:]
    assigns = "".join(f"    ui_{p['name']} = (float)atof(argv[{i + 1}]);\n" for i, p in enumerate(params))
    main = f"""
int main(int argc, char **argv)
{{
    if (argc > 1) {{
        if (argc - 1 != {len(params)}) {{
            fprintf(stderr, "expected {len(params)} params\\n");
            return 2;
        }}
{assigns}    }}
    int w, h, x, y;
    float r, g, b;
    while (scanf("%d %d %d %d %f %f %f", &w, &h, &x, &y, &r, &g, &b) == 7) {{
        float3 q = transform(w, h, x, y, r, g, b);
        printf("%.9g %.9g %.9g\\n", q.x, q.y, q.z);
    }}
    return 0;
}}
"""
    src = Path(outdir, f"shader_{stamp}.cpp")
    exe = Path(outdir, f"shader_{stamp}")
    src.write_text(SHIM_PREFIX + patched + main)
    proc = subprocess.run(["c++", "-O0", "-std=c++17", str(src), "-o", str(exe)],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"compile failed for {stamp}:\n{proc.stderr}\n{src.read_text()[:2000]}")
    return str(exe)


def run_shader(exe, params_list, rgb, coords=None):
    """Run compiled DCTL on Nx3 rgb. params_list is list of override dicts."""
    rgb = np.asarray(rgb, dtype=float)
    n = len(rgb)
    if coords is None:
        coords = (np.zeros(n, int), np.zeros(n, int), np.ones(n, int), np.ones(n, int))
    xs, ys, ws, hs = coords
    base_data = "".join(
        f"{int(ws[i])} {int(hs[i])} {int(xs[i])} {int(ys[i])} {rgb[i,0]:.9g} {rgb[i,1]:.9g} {rgb[i,2]:.9g}\n"
        for i in range(n))
    outs = []
    for overrides in params_list:
        args = []
        for name, default, kind in overrides["_order"]:
            v = overrides.get(name, default)
            args.append(str(int(v)) if kind == "DCTLUI_SLIDER_INT" else f"{float(v):.9g}")
        proc = subprocess.run([exe] + args, input=base_data, text=True, capture_output=True)
        if proc.returncode != 0:
            raise RuntimeError(f"shader failed: {proc.stderr}")
        vals = np.fromstring(proc.stdout, sep=" ")
        if vals.size != n * 3:
            raise RuntimeError(f"expected {n*3} values, got {vals.size}: {proc.stderr}")
        outs.append(vals.reshape(n, 3))
    return outs


PARAM_CACHE = {}


def with_order(tool, config):
    """Attach parameter order/defaults for argv construction."""
    params = PARAM_CACHE.get(tool)
    if params is None:
        params = params_of(D.build(tool))
        PARAM_CACHE[tool] = params
    cfg = dict(config)
    cfg["_order"] = [(p["name"], float(p["default"].rstrip("f")), p["kind"]) for p in params]
    return cfg


def rgb_grid():
    g = [0.0, 0.02, 0.18, 0.5, 1.0, 2.0, 4.0]
    pts = [[v, v, v] for v in g]
    pts += [[-0.1, 0.2, 0.4], [0.01, -0.05, 1.2], [2.5, 0.1, 0.02], [1.5, 1.5, 0.1]]
    for r in (0.0, 0.18, 1.0, 2.0):
        for gg in (0.0, 0.18, 1.0, 2.0):
            for b in (0.0, 0.18, 1.0, 2.0):
                pts.append([r, gg, b])
    rng = np.random.default_rng(709)
    pts.extend(rng.uniform(-0.15, 3.0, (96, 3)).tolist())
    return np.asarray(pts, dtype=float)


def ramp01(n=41, hi=1.5):
    return np.repeat(np.linspace(0.0, hi, n)[:, None], 3, axis=1)


# Per-tool non-default configs. Keep small but meaningful; every value inside slider range.
CONFIGS = {
    "Exposure": [
        {"EXPOSURE": 1.0},
        {"EXPOSURE": -1.5, "ROLLOFF": 0.5, "ROLL_START": 0.4},
    ],
    "Balance": [
        {"GAIN_R": 1.1, "GAIN_G": 0.95, "GAIN_B": 0.85, "MASTER": 1.05},
        {"GAIN_R": 1.2, "GAIN_G": 1.0, "GAIN_B": 0.8, "ADAPT": 1},
    ],
    "Contrast": [
        {"AMOUNT": 0.5, "PIVOT": 0.18, "CHROMA": 1.0},
        {"AMOUNT": -0.4, "CHROMA": 0.5},
    ],
    "Curve": [
        {"BLACK": 0.1, "WHITE": 1.2, "TOE": 0.4, "SHOULDER": 0.5, "MODE": 0},
        {"BLACK": 0.05, "TOE": 0.3, "SHOULDER": 0.7, "MODE": 1},
    ],
    "Zones": [
        {"SHADOWS": 0.5, "MIDTONES": -0.2, "HIGHLIGHTS": -0.4, "TRANSITION": 0.5},
        {"SHADOWS": -0.3, "HIGHLIGHTS": 0.6, "TRANSITION": 1.0},
    ],
    "Highlight": [
        {"COMPRESS": 0.5, "KNEE": 0.7, "PROTECT": 0.5, "CHROMA": 0.5},
        {"COMPRESS": 1.0, "KNEE": 0.9, "PROTECT": 1.0, "CHROMA": 0.0},
    ],
    "Saturation": [
        {"AMOUNT": 0.5, "MODE": 0},
        {"AMOUNT": -0.5, "MODE": 1, "NEUTRAL_GUARD": 0.5},
        {"AMOUNT": 0.4, "MODE": 2, "TONE": 0.5, "HUE_RANGE": 90, "HUE_CENTER": 30},
    ],
    "Density": [
        {"AMOUNT": 0.5, "SKIN_PROTECT": 0.5},
        {"AMOUNT": -0.5, "HUE_RANGE": 120, "HUE_CENTER": 200, "PROTECT_NEUTRAL": 0.5},
    ],
    "Separation": [
        {"WARM_COOL": 0.5, "GREEN_MAGENTA": -0.3, "SEPARATION": 0.4},
        {"WARM_COOL": -0.7, "SEPARATION": -0.5, "NEUTRAL_GUARD": 0.0},
    ],
    "Hue": [
        {"HUE_SHIFT": 25.0, "HUE_CENTER": 30.0, "HUE_RANGE": 90.0},
        {"SAT_SHIFT": 0.4, "LUM_SHIFT": -0.2, "HUE_RANGE": 180.0},
    ],
    "Chroma": [
        {"AMOUNT": 0.6, "LIMIT": 0.25},
        {"AMOUNT": -0.5, "EXPOSURE_AWARE": 1.0, "HIGHLIGHT_ROLL": 1.0},
    ],
    "Desaturation": [
        {"AMOUNT": 0.6},
        {"AMOUNT": 0.8, "HUE_CENTER": 60.0, "HUE_RANGE": 100.0,
         "TONE_CENTER": 0.4, "TONE_RANGE": 0.5},
    ],
    "Lab": [
        {"L_SHIFT": 0.05, "A_SHIFT": 0.02, "B_SHIFT": -0.02, "CHROMA_SCALE": 1.2},
        {"L_SHIFT": -0.04, "CHROMA_SCALE": 0.7},
    ],
    "RGB Mixer": [
        {"R_G": 0.2, "G_B": 0.1, "B_R": 0.05, "R_R": 0.9},
        {"R_G": 0.5, "MONO": 1, "G_G": 0.8},
        {"R_R": 0.8, "INVERT": 1, "PRESERVE_LUMA": 1, "G_R": 0.1},
    ],
    "RGB Split": [
        {"LOW_R": 0.3, "HIGH_R": 0.2, "LOW_B": -0.2},
        {"HIGH_G": -0.3, "LOW_G": 0.2, "PIVOT": 0.3, "HIGH_B": 0.4},
    ],
    "Split Tone": [
        {"SH_HUE": 220.0, "SH_STRENGTH": 0.4, "HI_HUE": 40.0, "HI_STRENGTH": 0.3},
        {"MID_HUE": 120.0, "MID_STRENGTH": 0.5},
    ],
    "Complexion": [
        {"HUE_SHIFT": 8.0, "CHROMA": 0.4, "DENSITY": 0.2},
        {"HUE_SHIFT": -6.0, "CHROMA": -0.3, "EXPOSURE_GUARD": 1.0, "QUALIFICATION": 1.0},
        {"MATTE_PREVIEW": 1, "QUALIFICATION": 0.5},
    ],
    "Skin Density": [
        {"DENSITY": 0.4, "CHROMA": 0.3},
        {"DENSITY": -0.4, "CHROMA": -0.4, "HIGHLIGHT_PROTECT": 1.0, "UNDERTONE_PROTECT": 1.0},
    ],
    "Skin Equaliser": [
        {"HUE_BALANCE": 0.5, "CHROMA_BALANCE": 0.3},
        {"HUE_BALANCE": -0.4, "CHROMA_BALANCE": -0.3, "TRANSITION": 0.8, "VARIATION_PROTECT": 1.0},
    ],
    "Isolate": [
        {"MIX": 0.5, "HUE_RANGE": 90.0, "CHROMA_MIN": 0.01, "CHROMA_MAX": 0.3},
        {"MIX": 1.0, "INVERT": 1, "HUE_RANGE": 120.0, "LUMA_MIN": 0.05, "LUMA_MAX": 2.0},
        {"PREVIEW": 1, "HUE_RANGE": 90.0, "HUE_CENTER": 30.0},
    ],
    "Gamut": [
        {"AMOUNT": 0.7, "THRESHOLD": 0.8, "SOFTNESS": 0.3, "HUE_PRESERVE": 1},
        {"AMOUNT": 1.0, "THRESHOLD": 0.6, "SOFTNESS": 0.1, "HUE_PRESERVE": 0, "EXPOSURE_AWARE": 1.0},
    ],
    "Display": [
        {},
        {"EXPOSURE": 0.5, "REFERENCE_WHITE": 1.2, "ROLLOFF": 0.5},
        {"EXPOSURE": -1.0, "ROLLOFF": 1.0},
    ],
    "Vignette": [
        {"AMOUNT": 0.6, "CENTER_X": 0.4, "CENTER_Y": 0.6, "RADIUS": 0.5, "FEATHER": 0.4},
        {"AMOUNT": 0.9, "ASPECT": 2.0, "FEATHER": 0.8},
    ],
}


@unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
class PrecisionDCTLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.sources = D.build_all()
        cls.exes = {}
        def compile_one(item):
            idx, (name, src) = item
            return name, make_shader(src, cls.tmp.name, f"{idx:02d}_{name.replace(' ', '_')}")
        items = list(enumerate(cls.sources.items()))
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as ex:
            for name, path in ex.map(compile_one, items):
                cls.exes[name] = path
        cls.grid = rgb_grid()
        cls.n = len(cls.grid)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_tool(self, name, configs=None):
        cfg = configs if configs is not None else [{}]
        ordered = [with_order(name, c) for c in cfg]
        return run_shader(self.exes[name], ordered, self.grid)

    def test_structure_and_count(self):
        self.assertEqual(len(D.TITLES), 23)
        self.assertIn("Edge", D.BLOCKED)
        self.assertNotIn("Edge", D.TITLES)
        banned = ("TODO", "FIXME", "placeholder", "__TEXTURE__", "texelFetch", "texture2D", "sampler2D")
        for name, src in self.sources.items():
            with self.subTest(tool=name):
                self.assertTrue(src.startswith(f"// FL — {name}\n"), src.splitlines()[0])
                self.assertIn(f"CHROMA {__version__}", src)
                self.assertIn("Input:", src)
                self.assertIn("Output:", src)
                self.assertIn("// Clamps:", src)
                self.assertIn("DEFINE_UI_PARAMS(", src)
                self.assertIn("__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)", src)
                for word in banned:
                    self.assertNotIn(word, src)
                for line in src.splitlines():
                    if line.startswith("DEFINE_UI_PARAMS("):
                        self.assertEqual(line.count(","), 6, line)
                        self.assertNotRegex(line.split(",")[1], r"[()]", line)
                ps = params_of(src)
                self.assertGreaterEqual(len(ps), 3, name)
                self.assertLessEqual(len(ps), 12, name)
                for p in ps:
                    self.assertLess(p["lo"], p["hi"], f"{name}.{p['name']}")
                if "MATTE_PREVIEW" in src or "PREVIEW" in src:
                    self.assertIn("Disable", src, name)
        self.assertIn("return make_float3(o.x, o.y, o.z);", self.sources["RGB Mixer"])
        # Export files are valid standalone names.
        with tempfile.TemporaryDirectory() as td:
            paths = D.write_all(td)
            self.assertEqual(len(paths), 23)
            self.assertTrue(all(Path(p).exists() for p in paths))

    def test_default_identity_except_display(self):
        for name in D.TITLES:
            if name == "Display":
                continue
            with self.subTest(tool=name):
                out = self.run_tool(name)[0]
                self.assertTrue(np.all(np.isfinite(out)), name)
                np.testing.assert_allclose(out, self.grid, atol=5e-4, rtol=0, err_msg=name)

    def test_compile_and_reference_agreement(self):
        for name in D.TITLES:
            with self.subTest(tool=name):
                outs = self.run_tool(name, CONFIGS[name])
                for i, (cfg, actual) in enumerate(zip(CONFIGS[name], outs)):
                    self.assertTrue(np.all(np.isfinite(actual)), f"{name} config {i}")
                    ref_cfg = dict(cfg)
                    if name == "Vignette":
                        z = np.zeros(self.n, int)
                        o = np.ones(self.n, int)
                        ref_cfg["coords"] = (z, z, o, o)
                    ref = D.reference(name, self.grid, ref_cfg)
                    np.testing.assert_allclose(actual, ref, atol=5e-4, rtol=0,
                                               err_msg=f"{name} config {i} {cfg}")

    def test_neutral_preservation(self):
        greys = np.repeat(np.array([0.02, 0.18, 0.5, 1.0, 2.0])[:, None], 3, axis=1)
        tools = {
            "Saturation": {"AMOUNT": 0.7, "MODE": 0},
            "Density": {"AMOUNT": 0.7},
            "Desaturation": {"AMOUNT": 0.7},
            "Chroma": {"AMOUNT": 0.7},
            "Complexion": {"CHROMA": 0.5, "DENSITY": 0.5, "HUE_SHIFT": 5.0},
            "Skin Density": {"DENSITY": 0.5, "CHROMA": 0.5},
            "Skin Equaliser": {"HUE_BALANCE": 0.5, "CHROMA_BALANCE": 0.5},
        }
        for name, cfg in tools.items():
            with self.subTest(tool=name):
                c = with_order(name, cfg)
                out = run_shader(self.exes[name], [c], greys)[0]
                np.testing.assert_allclose(out, greys, atol=5e-4, rtol=0)
                np.testing.assert_allclose(out[:, 0], out[:, 1], atol=5e-4, rtol=0)
                np.testing.assert_allclose(out[:, 1], out[:, 2], atol=5e-4, rtol=0)

    def test_monotonic_tone_and_display(self):
        r = ramp01(41, 1.5)
        checks = [
            ("Exposure", {"EXPOSURE": 1.0}),
            ("Exposure", {"ROLLOFF": 0.5, "ROLL_START": 0.4}),
            ("Contrast", {"AMOUNT": 0.5}),
            ("Curve", {"TOE": 0.4, "SHOULDER": 0.5, "WHITE": 1.2, "MODE": 0}),
            ("Highlight", {"COMPRESS": 0.7, "KNEE": 0.7}),
            ("Display", {}),
            ("Display", {"ROLLOFF": 0.5}),
        ]
        for name, cfg in checks:
            with self.subTest(tool=name, cfg=cfg):
                c = with_order(name, cfg)
                out = run_shader(self.exes[name], [c], r)[0]
                # Monotonic in green channel; allow tiny float noise.
                self.assertTrue(np.all(np.diff(out[:, 1]) >= -1e-5), f"{name} {cfg}")

    def test_display_bounded_and_gamut_bounded(self):
        out = self.run_tool("Display", CONFIGS["Display"])
        for arr in out:
            self.assertTrue(np.all(arr >= 0.0) and np.all(arr <= 1.0))
        gamut = self.run_tool("Gamut", CONFIGS["Gamut"])
        for arr in gamut:
            self.assertTrue(np.all(arr >= 0.0) and np.all(arr <= 1.0))
        # In-gamut pixels are exact identity for Gamut even when active.
        ing = np.random.default_rng(5).uniform(0.0, 1.0, (64, 3))
        c = with_order("Gamut", {"AMOUNT": 1.0, "THRESHOLD": 0.9})
        got = run_shader(self.exes["Gamut"], [c], ing)[0]
        np.testing.assert_allclose(got, ing, atol=5e-4, rtol=0)

    def test_vignette_geometry(self):
        n = 121
        xs = np.tile(np.arange(11), 11)
        ys = np.repeat(np.arange(11), 11)
        w = np.full(n, 11)
        h = np.full(n, 11)
        rgb = np.ones((n, 3))
        for cfg in CONFIGS["Vignette"]:
            c = with_order("Vignette", cfg)
            got = run_shader(self.exes["Vignette"], [c], rgb, (xs, ys, w, h))[0]
            ref = D.reference("Vignette", rgb, {**cfg, "coords": (xs, ys, 11, 11)})
            np.testing.assert_allclose(got, ref, atol=5e-4, rtol=0)
            self.assertTrue(np.all(got >= 0.0))
            self.assertTrue(np.all(got <= 1.0 + 1e-6))
        # Default identity and resolution independence: same normalized center
        # pixel gives same result at 11x11 and 21x21.
        center = np.array([[1.0, 1.0, 1.0]])
        a = run_shader(self.exes["Vignette"], [with_order("Vignette", {"AMOUNT": 0.5})],
                       center, (np.array([5]), np.array([5]), np.array([11]), np.array([11])))[0]
        b = run_shader(self.exes["Vignette"], [with_order("Vignette", {"AMOUNT": 0.5})],
                       center, (np.array([10]), np.array([10]), np.array([21]), np.array([21])))[0]
        np.testing.assert_allclose(a, b, atol=5e-4, rtol=0)

    def test_matte_preview_bounded(self):
        for name, cfg in (("Complexion", {"MATTE_PREVIEW": 1}),
                          ("Isolate", {"PREVIEW": 1, "HUE_RANGE": 90.0})):
            c = with_order(name, cfg)
            out = run_shader(self.exes[name], [c], self.grid)[0]
            self.assertTrue(np.all(out >= 0.0) and np.all(out <= 1.0), name)
            np.testing.assert_allclose(out[:, 0], out[:, 1], atol=5e-4, rtol=0)
            np.testing.assert_allclose(out[:, 1], out[:, 2], atol=5e-4, rtol=0)


if __name__ == "__main__":
    unittest.main()
