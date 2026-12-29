"""Structural and numeric tests for filmlab.dctl_companions.

Each generated DCTL is compiled with a tiny C++ shim (same approach as
tests/test_natural.py) and compared against the module's Python reference at
the documented tolerance. No Resolve host is required for these shader-math
checks; host load and Resolve rendering are not verified here.
"""

import math
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from filmlab import __version__
from filmlab import dctl_companions as dc

SHIM_PREFIX = r"""
#include <cmath>
#include <cstdio>
#define TIMELINE_FRAME_INDEX 0
#define __DEVICE__
#define DCTLUI_SLIDER_FLOAT float
#define DCTLUI_SLIDER_INT int
#define DEFINE_UI_PARAMS(key,label,kind,val,lo,hi,step) kind key = val;
struct float3 { float x, y, z; };
static inline float3 make_float3(float x, float y, float z) { return {x, y, z}; }
#define _fminf fminf
#define _fmaxf fmaxf
#define _expf expf
#define _exp2f exp2f
#define _logf logf
#define _log2f log2f
#define _log10f log10f
#define _powf powf
#define _sqrtf sqrtf
#define _floorf floorf
#define _fmodf fmodf
#define _roundf roundf
#define _sinf sinf
#define _cosf cosf
#define _tanf tanf
#define _atan2f atan2f
#define _sinhf sinhf
#define _coshf coshf
#define _tanhf tanhf
#define _asinhf asinhf
"""


def _main_for(name):
    controls = dc.CONTROLS[name]
    fmt = "%f %f %f %d %d"
    args = "&r, &g, &b, &x, &y"
    for key, label, kind, default, lo, hi, step in controls:
        fmt += " %f" if kind == "F" else " %d"
        args += f", &{key}"
    count = 5 + len(controls)
    return f"""
int main() {{
    float r, g, b;
    int x, y;
    while (scanf("{fmt}", {args}) == {count}) {{
        auto q = transform(1, 1, x, y, r, g, b);
        printf("%.9g %.9g %.9g\\n", q.x, q.y, q.z);
    }}
    return 0;
}}
"""


def _ref_natural(row, c):
    return dc.natural_display(row, c.get("SHOULDER", 0.0),
                              c.get("SKIN_BALANCE", 0.0),
                              c.get("SHADOW_DETAIL", 0.0))


def _ref_grade(row, c):
    return dc.negative_space_grade(
        row, c.get("EXPOSURE", 0.0), c.get("BALANCE_R", 0.0),
        c.get("BALANCE_G", 0.0), c.get("BALANCE_B", 0.0),
        c.get("CONTRAST", 1.0), c.get("DENSITY", 0.0),
        c.get("SATURATION", 1.0), c.get("HUE", 0.0),
    )


def _ref_dns(row, c):
    return dc.dns_density(
        row, c.get("DENSITY", 0.0), c.get("LAYER_R", 0.0),
        c.get("LAYER_G", 0.0), c.get("LAYER_B", 0.0),
        c.get("CONTRAST", 1.0), c.get("PRINTER_EXPOSURE", 0.0),
    )


def _ref_negative(row, c):
    return dc.negative(row, c.get("EXPOSURE", 0.0), c.get("CONTRAST", 1.0),
                       c.get("TOE", 0.30), c.get("SHOULDER", 0.25),
                       c.get("DENSITY", 1.0))


def _ref_print(row, c):
    return dc.print_response(row, c.get("EXPOSURE", 0.0),
                             c.get("CONTRAST", 1.0), c.get("AIM", 0.0))


def _ref_film_look(row, c):
    return dc.film_look(row, c.get("EXPOSURE", 0.0), c.get("PUSH", 0.0),
                        c.get("CONTRAST", 1.0), c.get("SATURATION", 1.0),
                        c.get("WARMTH", 0.0), c.get("FADE", 0.0))


def _ref_printer(row, c):
    return dc.printer_lights(row, c.get("PRINTER_R", 25.0),
                             c.get("PRINTER_G", 25.0),
                             c.get("PRINTER_B", 25.0),
                             int(c.get("GANGED", 0)),
                             c.get("GANG_POINTS", 25.0),
                             c.get("EXPOSURE_COMP", 0.0))


def _ref_development(row, c):
    return dc.development(row, c.get("PUSH", 0.0), c.get("CONTRAST", 1.0),
                          c.get("GAMMA_R", 1.0), c.get("GAMMA_G", 1.0),
                          c.get("GAMMA_B", 1.0), c.get("FOG", 0.0),
                          c.get("SHAPE", 0.0))


def _ref_silver(row, c):
    return dc.silver(row, c.get("RETAIN_R", 0.0), c.get("RETAIN_G", 0.0),
                     c.get("RETAIN_B", 0.0), c.get("MONO", 0.0),
                     c.get("CONTRAST", 1.0), c.get("DENSITY", 1.0))


def _ref_film_density(row, c):
    return dc.film_density(row, c.get("AMOUNT", 0.0), c.get("PIVOT", 0.0),
                           c.get("TRIM_R", 0.0), c.get("TRIM_G", 0.0),
                           c.get("TRIM_B", 0.0))


def _ref_film_contrast(row, c):
    return dc.film_contrast(row, c.get("CONTRAST", 1.0), c.get("PIVOT", 0.0),
                            c.get("TOE", 0.0), c.get("SHOULDER", 0.0))


REF_CALLS = {
    "Negative Space Encode": lambda row, c: dc.neg_space_encode(row),
    "Negative Space Decode": lambda row, c: dc.neg_space_decode(row),
    "Negative Space Grade": _ref_grade,
    "DNS Density": _ref_dns,
    "Natural": _ref_natural,
    "Negative": _ref_negative,
    "Print": _ref_print,
    "Film Look": _ref_film_look,
    "Printer Lights": _ref_printer,
    "Development": _ref_development,
    "Silver": _ref_silver,
    "Film Density": _ref_film_density,
    "Film Contrast": _ref_film_contrast,
}

# Bounded control ranges keep float32-vs-float64 absolute error inside 5e-4.
PARITY_RANGES = {
    "Film Look": {
        "EXPOSURE": (-1, 1), "PUSH": (-1, 1), "CONTRAST": (0.6, 1.4),
        "SATURATION": (0, 1.8), "WARMTH": (-1, 1), "FADE": (0, 1),
    },
    "Printer Lights": {
        "PRINTER_R": (0, 50), "PRINTER_G": (0, 50), "PRINTER_B": (0, 50),
        "GANGED": "int", "GANG_POINTS": (0, 50), "EXPOSURE_COMP": (-1, 1),
    },
    "Development": {
        "PUSH": (-1, 1), "CONTRAST": (0.7, 1.4), "GAMMA_R": (0.8, 1.2),
        "GAMMA_G": (0.8, 1.2), "GAMMA_B": (0.8, 1.2), "FOG": (0, 0.2),
        "SHAPE": (0, 1),
    },
    "Silver": {
        "RETAIN_R": (0, 1), "RETAIN_G": (0, 1), "RETAIN_B": (0, 1),
        "MONO": (0, 1), "CONTRAST": (0.7, 1.4), "DENSITY": (0.5, 1.5),
    },
    "Film Density": {
        "AMOUNT": (-0.5, 0.8), "PIVOT": (-1, 1), "TRIM_R": (-1, 1),
        "TRIM_G": (-1, 1), "TRIM_B": (-1, 1),
    },
    "Film Contrast": {
        "CONTRAST": (0.7, 1.4), "PIVOT": (-1, 1), "TOE": (0, 0.7),
        "SHOULDER": (0, 0.7),
    },
}


class CompanionDctlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if shutil.which("c++") is None:
            raise unittest.SkipTest("C++ compiler required")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.tmpdir = Path(cls.tmp.name)
        cls.sources = dc.sources()
        cls.exes = {}
        for name, text in cls.sources.items():
            slug = name.replace(" ", "_")
            src = cls.tmpdir / f"{slug}.cpp"
            exe = cls.tmpdir / slug
            src.write_text(SHIM_PREFIX + text + _main_for(name), encoding="utf-8")
            proc = subprocess.run(
                ["c++", "-std=c++17", "-O1", str(src), "-o", str(exe)],
                capture_output=True, text=True,
            )
            if proc.returncode != 0:
                raise AssertionError(f"compile failed for {name}:\n{proc.stderr}")
            cls.exes[name] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # ------------------------------------------------------------- helpers
    def run_tool(self, name, rgb, xy=None, controls=None):
        controls = controls or {}
        rows = np.asarray(rgb, dtype=np.float64).reshape(-1, 3)
        if xy is None:
            coords = np.zeros((len(rows), 2), dtype=np.int64)
        else:
            coords = np.asarray(xy, dtype=np.int64).reshape(-1, 2)
        self.assertEqual(len(coords), len(rows))
        ctl_vals = []
        for key, label, kind, default, lo, hi, step in dc.CONTROLS[name]:
            val = controls.get(key, default)
            ctl_vals.append(f"{float(val):.17g}" if kind == "F" else f"{int(val)}")
        suffix = (" " + " ".join(ctl_vals)) if ctl_vals else ""
        data = "".join(
            f"{r:.17g} {g:.17g} {b:.17g} {int(x)} {int(y)}{suffix}\n"
            for (r, g, b), (x, y) in zip(rows, coords)
        )
        out = subprocess.check_output([str(self.exes[name])], input=data, text=True)
        arr = np.fromstring(out, sep=" ", dtype=np.float64).reshape(-1, 3)
        self.assertEqual(arr.shape, rows.shape)
        self.assertTrue(np.all(np.isfinite(arr)), f"{name}: non-finite output")
        return arr

    def assert_ref(self, name, rgb, controls=None, xy=None, atol=5e-4):
        controls = controls or {}
        rows = np.asarray(rgb, dtype=np.float64).reshape(-1, 3)
        got = self.run_tool(name, rows, xy, controls)
        exp = np.asarray([REF_CALLS[name](row, controls) for row in rows])
        np.testing.assert_allclose(got, exp, atol=atol, rtol=0)

    def random_controls(self, rng, name):
        ranges = PARITY_RANGES.get(name)
        out = {}
        for key, label, kind, default, lo, hi, step in dc.CONTROLS[name]:
            if ranges is not None and key in ranges:
                spec = ranges[key]
                if spec == "int":
                    out[key] = int(rng.integers(0, 2))
                else:
                    a, b = spec
                    out[key] = float(rng.uniform(a, b))
            elif kind == "I":
                out[key] = int(rng.integers(int(lo), int(hi) + 1))
            else:
                out[key] = float(rng.uniform(lo, hi))
        return out

    # ----------------------------------------------------------- structure
    def test_structure_and_control_metadata(self):
        self.assertEqual(len(self.sources), 14)
        self.assertNotIn("Halation", self.sources)
        self.assertIn("FL — Halation", dc.__doc__)
        self.assertIn("deliberately absent", dc.__doc__.lower())
        for name, src in self.sources.items():
            with self.subTest(tool=name):
                lines = src.splitlines()
                self.assertEqual(lines[0], f"// FL — {name}")
                self.assertIn(f"CHROMA {__version__}", lines[1])
                for needle in ("Input:", "Output:", "Signal contract:", "Clamps:"):
                    self.assertIn(needle, src)
                self.assertNotIn("#include", src)
                self.assertNotRegex(src, r"(?i)\b(TODO|FIXME|placeholder)\b")
                sig = ("__DEVICE__ float3 transform(int p_Width, int p_Height, "
                       "int p_X, int p_Y, float p_R, float p_G, float p_B)")
                self.assertIn(sig, src)
                controls = dc.CONTROLS[name]
                defs = [l for l in lines if l.startswith("DEFINE_UI_PARAMS(")]
                self.assertEqual(len(defs), len(controls))
                if name in ("Negative Space Encode", "Negative Space Decode"):
                    self.assertEqual(len(controls), 0)
                    self.assertIn("Pure domain conversion", src)
                else:
                    self.assertTrue(3 <= len(controls) <= 12, name)
                body = src.split("__DEVICE__ float3 transform", 1)[1]
                for key, label, kind, default, lo, hi, step in controls:
                    prefix = f"DEFINE_UI_PARAMS({key}, {label}, "
                    self.assertTrue(any(l.startswith(prefix) for l in defs), (name, key))
                    self.assertIn(key, body)

    def test_generate_writes_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = dc.generate(folder)
            self.assertEqual(len(paths), len(self.sources))
            by_name = {dc.filename(n): n for n in self.sources}
            for path in paths:
                self.assertIsInstance(path, Path)
                self.assertTrue(path.exists())
                self.assertEqual(path.read_text(encoding="utf-8"),
                                 self.sources[by_name[path.name]])

    # ----------------------------------------------------- Negative Space
    def test_negative_space_encode_decode(self):
        rng = np.random.default_rng(101)
        rgb = rng.uniform(-1.5, 6.0, (250, 3))
        rgb = np.vstack([rgb, [[0.0, 0.0, 0.0], [0.02, 0.02, 0.02],
                               [0.18, 0.18, 0.18], [1.0, 1.0, 1.0]]])
        self.assert_ref("Negative Space Encode", rgb)
        ys = rng.uniform(-5.5, 6.5, (250, 3))
        ys = np.vstack([ys, [[0.0, 0.0, 0.0], [-3.169925, 4.0, -0.2]]])
        self.assert_ref("Negative Space Decode", ys)

        grey = self.run_tool("Negative Space Encode",
                             [[0.18] * 3, [0.36] * 3, [0.09] * 3])
        np.testing.assert_allclose(grey[:, 0], [0.0, 1.0, -1.0], atol=2e-5)

        edge = np.array([[0.019999] * 3, [0.020001] * 3])
        enc_edge = self.run_tool("Negative Space Encode", edge)
        self.assertLess(abs(enc_edge[0, 0] - enc_edge[1, 0]), 2e-4)

        pos = rng.uniform(0.005, 4.0, (160, 3))
        enc = self.run_tool("Negative Space Encode", pos)
        dec = self.run_tool("Negative Space Decode", enc)
        np.testing.assert_allclose(dec, pos, atol=5e-4, rtol=0)
        neg = self.run_tool("Negative Space Decode", [[-6.0] * 3])
        self.assertTrue(np.all(neg < 0.0))

    def test_negative_space_grade(self):
        rng = np.random.default_rng(202)
        rgb = rng.uniform(-4.0, 4.0, (220, 3))
        got = self.run_tool("Negative Space Grade", rgb)
        np.testing.assert_allclose(got, rgb, atol=5e-4, rtol=0)
        for _ in range(5):
            controls = self.random_controls(rng, "Negative Space Grade")
            self.assert_ref("Negative Space Grade", rgb, controls)

        ramp = np.repeat(np.linspace(-4.0, 4.0, 81)[:, None], 3, axis=1)
        controls = dict(EXPOSURE=0.3, BALANCE_R=0.1, BALANCE_G=0.1,
                        BALANCE_B=0.1, CONTRAST=1.2, DENSITY=0.6,
                        SATURATION=0.8, HUE=137.0)
        out = self.run_tool("Negative Space Grade", ramp, controls=controls)
        for row in out:
            np.testing.assert_allclose(row, np.full(3, row[0]), atol=5e-4)
        self.assertTrue(np.all(np.diff(out[:, 0]) > 0))

        neutral_ctl = dict(SATURATION=0.5, HUE=137.0)
        neutral = self.run_tool("Negative Space Grade", [[0.4] * 3],
                                controls=neutral_ctl)
        np.testing.assert_allclose(neutral[0], [0.4] * 3, atol=5e-4)
        color = np.array([[0.8, 0.1, -0.3]])
        rot = self.run_tool("Negative Space Grade", color,
                            controls=dict(HUE=180.0))
        self.assertFalse(np.allclose(rot, color, atol=1e-2))

    # --------------------------------------------------------- DNS Density
    def test_dns_density(self):
        rng = np.random.default_rng(303)
        rgb = rng.uniform(-4.0, 5.0, (180, 3))
        got = self.run_tool("DNS Density", rgb)
        np.testing.assert_allclose(got, rgb, atol=5e-4, rtol=0)
        for _ in range(5):
            controls = self.random_controls(rng, "DNS Density")
            self.assert_ref("DNS Density", rgb, controls)

        extreme = np.array([[-20.0, 0.0, 25.0], [100.0, -100.0, 0.5]])
        out = self.run_tool("DNS Density", extreme)
        np.testing.assert_allclose(out, extreme, atol=5e-4, rtol=0)

        ramp = np.repeat(np.linspace(-3.0, 3.0, 31)[:, None], 3, axis=1)
        out = self.run_tool("DNS Density", ramp,
                            controls=dict(LAYER_R=0.2, LAYER_G=0.2, LAYER_B=0.2,
                                          CONTRAST=1.2, DENSITY=-0.1))
        np.testing.assert_allclose(out[:, 0], out[:, 1], atol=5e-6)
        np.testing.assert_allclose(out[:, 1], out[:, 2], atol=5e-6)
        self.assertTrue(np.all(np.diff(out[:, 0]) > 0))

        shifted = self.run_tool("DNS Density", [[0.0] * 3],
                                controls=dict(PRINTER_EXPOSURE=2.0))
        np.testing.assert_allclose(
            shifted[0], np.full(3, -2.0 * math.log10(2.0)), atol=5e-4)

    # ----------------------------------------------------------- Natural
    def test_natural_parity_and_bound(self):
        rng = np.random.default_rng(404)
        rgb = rng.uniform(-0.8, 4.0, (260, 3))
        rgb = np.vstack([rgb, [[-0.5, 0.1, 0.2], [0.0, 0.0, 0.0],
                               [0.18, 0.18, 0.18], [4.0, 0.2, 0.1]]])
        self.assert_ref("Natural", rgb)
        for _ in range(5):
            controls = self.random_controls(rng, "Natural")
            self.assert_ref("Natural", rgb, controls)
            out = self.run_tool("Natural", rgb, controls=controls)
            self.assertTrue(np.all(out >= 0.0) and np.all(out <= 1.0))

        grey = self.run_tool("Natural", [[0.0] * 3, [0.18] * 3,
                                         [0.5] * 3, [4.0] * 3])
        np.testing.assert_allclose(grey[0], [0.0] * 3, atol=1e-7)
        np.testing.assert_allclose(grey[1], [0.18] * 3, atol=5e-5)
        self.assertTrue(np.all((grey >= 0.0) & (grey <= 1.0)))
        neg = self.run_tool("Natural", [[-1.0] * 3, [0.1, -0.2, 0.1]])
        np.testing.assert_allclose(neg[0], [0.0] * 3, atol=1e-7)

        ramp = np.repeat(np.linspace(0.0, 2.5, 101)[:, None], 3, axis=1)
        out = self.run_tool("Natural", ramp)
        for row in out:
            np.testing.assert_allclose(row, np.full(3, row[0]), atol=1e-5)
        self.assertTrue(np.all(np.diff(out[:, 0]) > 0))

        ref_no = dc.natural_display([1.5] * 3, shoulder=0.0)
        ref_sh = dc.natural_display([1.5] * 3, shoulder=1.0)
        self.assertLess(ref_sh[1], ref_no[1])
        low_no = dc.natural_display([0.05] * 3, shadow_detail=0.0)
        low_sh = dc.natural_display([0.05] * 3, shadow_detail=1.0)
        self.assertGreater(low_sh[1], low_no[1])
        warm = np.array([0.45, 0.28, 0.18])
        no_skin = dc.natural_display(warm, skin_balance=0.0)
        with_skin = dc.natural_display(warm, skin_balance=1.0)
        self.assertFalse(np.allclose(with_skin, no_skin, atol=1e-4))
        # Skin balance keeps Rec.709 luma nearly fixed and moves green/chroma axis.
        lw = np.array([0.2126, 0.7152, 0.0722])
        self.assertAlmostEqual(float(with_skin @ lw), float(no_skin @ lw), places=6)
        axis_before = (no_skin[1] - no_skin[2]) / (no_skin[0] - no_skin[2])
        axis_after = (with_skin[1] - with_skin[2]) / (with_skin[0] - with_skin[2])
        self.assertGreater(axis_before, 0.27)
        self.assertGreater(axis_after, 0.27)
        self.assertLess(axis_after, axis_before)
        self.assertLess(abs(axis_after - 0.27), abs(axis_before - 0.27))
        # Shader carries the same shoulder/shadow/skin response.
        got_sh = self.run_tool("Natural", [[1.5] * 3],
                               controls=dict(SHOULDER=1.0))
        np.testing.assert_allclose(got_sh[0], ref_sh, atol=5e-4)
        got_skin = self.run_tool("Natural", [warm],
                                 controls=dict(SKIN_BALANCE=1.0))
        np.testing.assert_allclose(got_skin[0], with_skin, atol=5e-4)

    def test_natural_matches_core_header(self):
        root = Path(__file__).resolve().parent.parent
        source = r"""
#include "filmlab_core.h"
#include <cstdio>
int main() {
    float r, g, b, sh, sk, sd;
    while (std::scanf("%f %f %f %f %f %f",
                      &r, &g, &b, &sh, &sk, &sd) == 6) {
        float q[3] = {r, g, b};
        filmlab::naturalDisplay(q, sh, sk, sd);
        std::printf("%.9g %.9g %.9g\n", q[0], q[1], q[2]);
    }
    return 0;
}
"""
        rng = np.random.default_rng(414)
        rgb = np.vstack([rng.uniform(-1.0, 4.0, (300, 3)),
                         [[0.45, 0.24, 0.14], [0.0, 0.0, 0.0], [0.18] * 3]])
        params = np.vstack([rng.uniform(0.0, 1.0, (300, 3)),
                            [[0, 0, 0], [1, 1, 1], [0.35, 0.72, 0.65]]])
        rows = np.hstack([rgb, params])
        data = "".join("%.9g %.9g %.9g %.9g %.9g %.9g\n" % tuple(r)
                       for r in rows)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "natural_core.cpp")
            exe = Path(tmp, "natural_core")
            src.write_text(source, encoding="utf-8")
            subprocess.run(
                ["c++", "-std=c++17", "-O2",
                 "-I", str(root / "ofx/src"), "-I", str(root / "ofx/include"),
                 str(src), "-o", str(exe)],
                check=True,
            )
            out = subprocess.check_output([str(exe)], input=data, text=True)
        core = np.fromstring(out, sep=" ").reshape(-1, 3)
        ref = np.array([dc.natural_display(list(rgb[i]), *params[i])
                        for i in range(len(rgb))])
        np.testing.assert_allclose(ref, core, atol=1e-5, rtol=0)

    # ---------------------------------------------------- Negative / Print
    def test_negative_and_print(self):
        rng = np.random.default_rng(505)
        rgb = rng.uniform(-0.2, 8.0, (200, 3))
        rgb = np.vstack([rgb, [[0.0] * 3, [0.18] * 3, [1.0] * 3, [50.0] * 3]])
        got = self.run_tool("Negative", rgb)
        self.assertTrue(np.all((got >= 0.0) & (got <= 1.0)))
        for _ in range(5):
            self.assert_ref("Negative", rgb,
                            self.random_controls(rng, "Negative"))

        p = rng.uniform(0.0, 1.0, (200, 3))
        p = np.vstack([p, [[0.0] * 3, [1.0] * 3]])
        gotp = self.run_tool("Print", p)
        self.assertTrue(np.all((gotp >= 0.0) & (gotp <= 1.0)))
        for _ in range(5):
            self.assert_ref("Print", p, self.random_controls(rng, "Print"))

        mid = self.run_tool("Negative", [[0.18] * 3])
        landed = self.run_tool("Print", mid)
        np.testing.assert_allclose(landed, [[0.18] * 3], atol=1e-3)

        ramp = np.repeat(np.linspace(0.0, 2.0, 61)[:, None], 3, axis=1)
        nr = self.run_tool("Negative", ramp)
        np.testing.assert_allclose(nr[:, 0], nr[:, 1], atol=5e-6)
        np.testing.assert_allclose(nr[:, 1], nr[:, 2], atol=5e-6)
        self.assertTrue(np.all(np.diff(nr[:, 0]) > 0))
        dr = np.repeat(np.linspace(0.0, 1.0, 81)[:, None], 3, axis=1)
        pr = self.run_tool("Print", dr)
        self.assertTrue(np.all(np.diff(pr[:, 0]) >= -1e-6))
        self.assertGreater(pr[-1, 0], pr[0, 0])

    # ---------------------------------------------------------- look tools
    LOOK_TOOLS = ("Film Look", "Printer Lights", "Development",
                  "Silver", "Film Density", "Film Contrast")

    def test_look_tools_identity_and_parity(self):
        rng = np.random.default_rng(606)
        base = rng.uniform(0.01, 1.0, (120, 3))
        base = np.vstack([base, [[0.0, 0.0, 0.0], [0.18, 0.18, 0.18],
                                 [1.0, 1.0, 1.0]]])
        for name in self.LOOK_TOOLS:
            with self.subTest(tool=name):
                got = self.run_tool(name, base)
                np.testing.assert_allclose(got, base, atol=5e-4, rtol=0)
                for _ in range(4):
                    controls = self.random_controls(rng, name)
                    self.assert_ref(name, base, controls)

    def test_look_tool_semantics(self):
        out = self.run_tool("Printer Lights", [[1.0] * 3])
        np.testing.assert_allclose(out, [[1.0] * 3], atol=5e-4)
        ref = dc.printer_lights([1.0] * 3, printer_r=37.0)
        np.testing.assert_allclose(ref, [0.5, 1.0, 1.0], atol=1e-12)
        ref = dc.printer_lights([1.0] * 3, ganged=1, gang_points=37.0,
                                printer_r=0.0, printer_g=0.0, printer_b=0.0)
        np.testing.assert_allclose(ref, [0.5] * 3, atol=1e-12)
        ref = dc.printer_lights([1.0] * 3, exposure_comp=1.0)
        np.testing.assert_allclose(ref, [0.5] * 3, atol=1e-12)
        got = self.run_tool("Printer Lights", [[1.0] * 3],
                            controls=dict(PRINTER_R=37.0))
        np.testing.assert_allclose(got[0], [0.5, 1.0, 1.0], atol=5e-4)

        warm = dc.film_look([0.2] * 3, warmth=1.0)
        self.assertGreater(warm[0], warm[2])
        faded = dc.film_look([0.0] * 3, fade=1.0)
        np.testing.assert_allclose(faded, [0.06] * 3, atol=1e-12)
        sat0 = dc.film_look([0.2, 0.1, 0.05], saturation=0.0)
        np.testing.assert_allclose(sat0, np.full(3, sat0[0]), atol=1e-12)

        base = [0.18] * 3
        self.assertGreater(dc.development(base, push=1.0)[0], base[0])
        self.assertLess(dc.development(base, fog=0.2)[0], base[0])
        trim_base = [0.36] * 3
        trim = dc.development(trim_base, gamma_r=1.2, gamma_g=1.0, gamma_b=0.8)
        self.assertGreater(trim[0], trim_base[0])
        self.assertAlmostEqual(trim[1], trim_base[1], places=12)
        self.assertLess(trim[2], trim_base[0])
        ramp = np.repeat(np.linspace(0.005, 2.0, 101)[:, None], 3, axis=1)
        dev = self.run_tool("Development", ramp,
                            controls=dict(CONTRAST=1.3, SHAPE=1.0))
        self.assertTrue(np.all(np.diff(dev[:, 0]) > 0))

        rgb = [0.4, 0.2, 0.1]
        mono = dc.silver(rgb, mono=1.0)
        np.testing.assert_allclose(mono, np.full(3, mono[0]), atol=1e-12)
        retained = dc.silver(rgb, retain_r=1.0)
        self.assertLess(abs(retained[0] - retained[1]), abs(rgb[0] - rgb[1]))
        np.testing.assert_allclose(dc.silver([0.3] * 3, mono=1.0, retain_r=1.0),
                                   [0.3] * 3, atol=1e-12)

        dense = dc.film_density([0.4] * 3, amount=1.0, pivot=0.0)
        np.testing.assert_allclose(dense, np.full(3, dense[0]), atol=1e-12)
        self.assertLess(dense[0], 0.4)
        trimmed = dc.film_density([0.18] * 3, trim_r=1.0, trim_b=-1.0)
        np.testing.assert_allclose(trimmed, [0.36, 0.18, 0.09], atol=1e-12)
        dens = self.run_tool("Film Density", ramp,
                             controls=dict(AMOUNT=0.8, PIVOT=0.5))
        self.assertTrue(np.all(np.diff(dens[:, 0]) > 0))

        fc = self.run_tool("Film Contrast", ramp,
                           controls=dict(CONTRAST=1.3, TOE=0.6, SHOULDER=0.6))
        self.assertTrue(np.all(np.diff(fc[:, 0]) > 0))
        hi = [2.0] * 3
        self.assertLess(dc.film_contrast(hi, shoulder=0.9)[0],
                        dc.film_contrast(hi, shoulder=0.0)[0])
        self.assertTrue(math.isfinite(dc.film_contrast(hi, shoulder=1.0)[0]))

    # ------------------------------------------------------------- Grain
    def test_grain(self):
        rng = np.random.default_rng(707)
        rgb = rng.uniform(-0.2, 1.6, (140, 3))
        xy = rng.integers(0, 512, (140, 2))
        got = self.run_tool("Grain", rgb, xy)
        np.testing.assert_allclose(got, rgb, atol=5e-4, rtol=0)

        def grain_ref(row, x, y, controls):
            return dc.grain(
                row, int(x), int(y),
                amount=controls.get("AMOUNT", 0.0),
                size=int(controls.get("SIZE", 1)),
                correlation=controls.get("CORRELATION", 0.65),
                seed=int(controls.get("SEED", 0)),
                density_response=controls.get("DENSITY_RESPONSE", 1.0),
            )

        for _ in range(5):
            controls = self.random_controls(rng, "Grain")
            controls["AMOUNT"] = float(rng.uniform(0.05, 1.0))
            got = self.run_tool("Grain", rgb, xy, controls)
            exp = np.asarray([grain_ref(row, x, y, controls)
                              for row, (x, y) in zip(rgb, xy)])
            np.testing.assert_allclose(got, exp, atol=5e-4, rtol=0)

        coord = [[10, 20]]
        pt = [[0.5] * 3]
        a = self.run_tool("Grain", pt, coord,
                          dict(AMOUNT=0.8, SEED=3, SIZE=1))
        b = self.run_tool("Grain", pt, coord,
                          dict(AMOUNT=0.8, SEED=3, SIZE=1))
        np.testing.assert_allclose(a, b, atol=1e-9, rtol=0)
        c = self.run_tool("Grain", pt, coord,
                          dict(AMOUNT=0.8, SEED=4, SIZE=1))
        self.assertFalse(np.allclose(a, c, atol=1e-4))
        d = self.run_tool("Grain", pt, [[11, 21]],
                          dict(AMOUNT=0.8, SEED=3, SIZE=2))
        e = self.run_tool("Grain", pt, [[10, 20]],
                          dict(AMOUNT=0.8, SEED=3, SIZE=2))
        np.testing.assert_allclose(d, e, atol=1e-9, rtol=0)
        mono = self.run_tool("Grain", [[0.4] * 3], [[7, 9]],
                             dict(AMOUNT=0.9, SEED=1, CORRELATION=1.0))
        np.testing.assert_allclose(mono, np.full((1, 3), mono[0, 0]), atol=1e-5)
        edges = self.run_tool("Grain", [[0.0, 1.0, 2.0]], [[3, 4]],
                              dict(AMOUNT=1.0, SEED=1, CORRELATION=0.0))
        np.testing.assert_allclose(edges, [[0.0, 1.0, 2.0]], atol=5e-4)


if __name__ == "__main__":
    unittest.main()
