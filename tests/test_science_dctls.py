"""Structural and compiled C++ shim tests for filmlab Science DCTLs."""

import math
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from filmlab import __version__, dctl_science as DS

PARAM_RE = re.compile(
    r"DEFINE_UI_PARAMS\((\w+),\s*[^,]+,\s*(DCTLUI_SLIDER_(?:FLOAT|INT)),\s*([^,]+),"
)


def _parse_params(source):
    out = []
    for name, kind, value in PARAM_RE.findall(source):
        token = value.strip().rstrip("f")
        if kind.endswith("INT"):
            out.append((name, int(float(token))))
        else:
            out.append((name, float(token)))
    return out


def _shim(source, params):
    prefix = r"""#include <cmath>
#include <cstdio>
#define __DEVICE__
#define DEFINE_UI_PARAMS(key,label,kind,val,lo,hi,step) float key = (val);
struct float3 { float x, y, z; };
float3 make_float3(float x, float y, float z) { return {x, y, z}; }
#define _fminf fminf
#define _fmaxf fmaxf
#define _fabsf fabsf
#define _floorf floorf
#define _exp2f exp2f
#define _expf expf
#define _log2f log2f
#define _logf logf
#define _powf powf
#define _sqrtf sqrtf
"""
    names = [name for name, _ in params]
    n = len(names)
    decls = " ".join(f"float p{i};" for i in range(n))
    fmt = " ".join(["%f"] * (n + 7))
    args = ", ".join([f"&p{i}" for i in range(n)] + ["&wf", "&hf", "&pxf", "&pyf", "&r", "&g", "&b"])
    assigns = "\n        ".join(f"{name} = p{i};" for i, name in enumerate(names))
    main = f"""
int main() {{
    float wf, hf, pxf, pyf, r, g, b;
    {decls}
    while (scanf("{fmt}", {args}) == {n + 7}) {{
        {assigns}
        float3 q = transform((int)wf, (int)hf, (int)pxf, (int)pyf, r, g, b);
        printf("%.9g %.9g %.9g\\n", q.x, q.y, q.z);
    }}
}}
"""
    return prefix + source + main


class ScienceStructureTests(unittest.TestCase):
    def test_catalogue_and_headers(self):
        sources = DS.build_all()
        self.assertEqual(tuple(sources), DS.TOOL_NAMES)
        self.assertEqual(len(sources), 12)
        for name, source in sources.items():
            with self.subTest(tool=name):
                self.assertTrue(source.startswith(f"// FL — {name.removeprefix('FL — ')}\n"))
                self.assertIn(f"CHROMA {__version__}", source)
                self.assertIn("__DEVICE__", source)
                self.assertIn("transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B)", source)
                self.assertIn("Input:", source)
                self.assertIn("Output:", source)
                self.assertIn("Behaviour:", source)
                self.assertNotIn("TODO", source)
                self.assertNotIn("FIXME", source)
                self.assertNotRegex(source, r"(?i)\bplaceholder\b")
                self.assertNotIn("DCTLUI_COMBO", source)
                params = PARAM_RE.findall(source)
                self.assertGreaterEqual(len(params), 3, name)
                self.assertLessEqual(len(params), 10, name)
                if name in DS.DIAGNOSTIC_TOOLS:
                    self.assertIn("Disable before final export.", source)
                    self.assertIn("Replaces the image", source)
                else:
                    self.assertIn("Replaces the image", source)

    def test_cst_reference_roundtrip(self):
        for tf in range(5):
            for prim in range(3):
                for value in (-1.5, -0.2, 0.0, 0.05, 0.18, 0.7, 2.5):
                    rgb = (value, value * 0.6 + 0.01, -value * 0.3)
                    enc = DS.ref_cst(rgb, {"SRC_PRIM": prim, "SRC_TF": tf, "DST_PRIM": prim, "DST_TF": tf})
                    for got, want in zip(enc, rgb):
                        self.assertTrue(math.isfinite(got))
                        self.assertAlmostEqual(got, want, delta=2e-5,
                                               msg=f"tf={tf} prim={prim} value={value}")

    def test_cst_matrix_roundtrip(self):
        for a in range(3):
            for b in range(3):
                if a == b:
                    continue
                m1 = DS._matrix(a, b)
                m2 = DS._matrix(b, a)
                self.assertTrue(np.allclose(m2 @ m1, np.eye(3), atol=1e-9))


@unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
class ScienceCompiledTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name)
        cls.sources = DS.build_all()
        cls.params = {name: _parse_params(src) for name, src in cls.sources.items()}
        cls.exe = {}
        for name, src in cls.sources.items():
            safe = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
            cpp = cls.path / f"{safe}.cpp"
            exe = cls.path / safe
            cpp.write_text(_shim(src, cls.params[name]))
            subprocess.run(["c++", "-std=c++17", "-O0", str(cpp), "-o", str(exe)], check=True)
            cls.exe[name] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _run(self, name, cases):
        params = self.params[name]
        names = [key for key, _ in params]
        defaults = {key: value for key, value in params}
        lines = []
        for case in cases:
            p = dict(defaults)
            p.update(case.get("params", {}))
            w, h = case.get("w", 1), case.get("h", 1)
            px, py = case.get("px", 0), case.get("py", 0)
            r, g, b = case["rgb"]
            row = [p[k] for k in names] + [w, h, px, py, r, g, b]
            lines.append(" ".join("%.9g" % v for v in row))
        data = "\n".join(lines) + "\n"
        out = subprocess.check_output([str(self.exe[name])], input=data, text=True)
        actual = np.fromstring(out, sep=" ").reshape(-1, 3)
        self.assertEqual(actual.shape[0], len(cases))
        self.assertTrue(np.all(np.isfinite(actual)), f"{name} produced non-finite output")
        for i, case in enumerate(cases):
            p = dict(defaults)
            p.update(case.get("params", {}))
            want = np.array(DS.reference(
                name, case["rgb"], p,
                px=case.get("px", 0), py=case.get("py", 0),
                width=case.get("w", 1), height=case.get("h", 1),
            ))
            np.testing.assert_allclose(
                actual[i], want, atol=5e-4, rtol=1e-5,
                err_msg=f"{name} case {i} params={p} rgb={case['rgb']} px={case.get('px', 0)},{case.get('py', 0)}",
            )

    def test_cst(self):
        cases = []
        for tf in range(5):
            for rgb in [(-1.5, 0.3, 2.5), (-0.2, 1.8, 0.05), (0.0, 0.0, 0.0),
                        (0.18, 0.18, 0.18), (1.0, 0.2, 0.7)]:
                cases.append({"rgb": rgb, "params": {"SRC_PRIM": 0, "DST_PRIM": 0, "SRC_TF": tf, "DST_TF": tf}})
        for sp, dp in [(0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)]:
            for st, dt in [(1, 1), (0, 2), (3, 4), (4, 3)]:
                for rgb in [(0.18, 0.5, 0.8), (1.5, -0.2, 2.7)]:
                    cases.append({"rgb": rgb, "params": {
                        "SRC_PRIM": sp, "DST_PRIM": dp, "SRC_TF": st, "DST_TF": dt}})
        self._run("FL — CST", cases)

    def test_charts(self):
        cases = []
        for mode in range(3):
            for grid in (2, 5, 16):
                for grey in (0.05, 0.18, 0.5):
                    for px, py in [(0, 0), (4, 1), (11, 7), (19, 15)]:
                        cases.append({"rgb": (0.4, 0.4, 0.4), "w": 20, "h": 16, "px": px, "py": py,
                                      "params": {"CHART_MODE": mode, "GRID": grid, "GREY": grey}})
        self._run("FL — Charts", cases)

    def test_test_generator(self):
        cases = []
        for mode in range(6):
            for segs in (2, 7, 32):
                for level, hue, stops in [(0.05, 0.0, 2.0), (1.0, 360.0, 14.0), (0.5, 123.0, 10.0)]:
                    for px in (0, 1, 5, 18):
                        cases.append({"rgb": (-1.0, 2.0, 0.3), "w": 20, "h": 4, "px": px,
                                      "params": {"MODE": mode, "SEGMENTS": segs, "LEVEL": level,
                                                 "HUE_OFFSET": hue, "STOPS": stops}})
        self._run("FL — Test Generator", cases)

    def test_false_colour(self):
        cases = []
        pixels = [(0.0, 0.0, 0.0), (0.01, 0.01, 0.01), (0.18, 0.18, 0.18),
                  (0.5, 0.5, 0.5), (1.0, 1.0, 1.0), (2.0, 0.2, 0.1),
                  (-0.1, 0.2, 0.3)]
        for show in (0, 1):
            for shadow, highlight, clip in [(4.0, 2.5, 1.0), (1.0, 6.0, 2.0), (8.0, 0.5, 0.5)]:
                for grey in (0.05, 0.18, 1.0):
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "REF_GREY": grey, "SHADOW_STOPS": shadow,
                            "HIGHLIGHT_STOPS": highlight, "CLIP_LEVEL": clip, "SHOW_CLIP": show}})
        self._run("FL — False Colour", cases)

    def test_rgb_inspector(self):
        cases = []
        for mode in range(6):
            for gain, offset in [(0.25, -1.0), (1.0, 0.0), (4.0, 1.0)]:
                for clip in (0, 1):
                    for rgb in [(-0.5, 0.2, 1.5), (0.1, 0.4, 0.8), (2.0, 2.0, 2.0)]:
                        cases.append({"rgb": rgb, "params": {
                            "MODE": mode, "GAIN": gain, "OFFSET": offset, "CLIP": clip}})
        self._run("FL — RGB Inspector", cases)

    def test_gamut_inspector(self):
        cases = []
        pixels = [(0.18, 0.18, 0.18), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                  (0.45, 0.45, 0.45), (-0.1, 0.2, 0.3), (1.5, 0.2, 0.3), (0.995, 0.5, 0.5), (0.005, 0.5, 0.5)]
        for src in (0, 1):
            for ref in (0, 1):
                for rmax, margin in [(1.0, 0.02), (0.5, 0.2), (4.0, 0.001)]:
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "SOURCE": src, "REFERENCE": ref, "RANGE_MAX": rmax, "EDGE_MARGIN": margin}})
        self._run("FL — Gamut Inspector", cases)

    def test_neutral_inspector(self):
        cases = []
        for mode in range(3):
            for gain, dead in [(0.1, 0.0), (1.0, 0.01), (8.0, 0.5)]:
                for rgb in [(0.2, 0.2, 0.2), (0.5, 0.3, 0.1), (0.1, 0.3, 0.6),
                            (0.0, 0.0, 0.0), (-0.2, 0.1, 0.5), (3.0, 1.0, 0.5)]:
                    cases.append({"rgb": rgb, "params": {"MODE": mode, "GAIN": gain, "DEADBAND": dead}})
        self._run("FL — Neutral Inspector", cases)

    def test_skin_inspector(self):
        cases = []
        pixels = [(0.8, 0.55, 0.45), (0.2, 0.1, 0.08), (0.9, 0.9, 0.9),
                  (0.0, 0.0, 0.0), (1.0, 0.2, 0.1), (1.5, -0.2, 0.5), (0.3, 0.6, 0.2)]
        for mode in (0, 1):
            for hue_min, hue_max in [(15.0, 45.0), (45.0, 15.0), (0.0, 360.0)]:
                for sat, val, feather in [((0.15, 0.65), (0.15, 0.95), 0.0),
                                          ((0.05, 1.0), (0.0, 1.0), 0.2)]:
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "HUE_MIN": hue_min, "HUE_MAX": hue_max,
                            "SAT_MIN": sat[0], "SAT_MAX": sat[1],
                            "VAL_MIN": val[0], "VAL_MAX": val[1],
                            "MODE": mode, "FEATHER": feather}})
        self._run("FL — Skin Inspector", cases)

    def test_hue_inspector(self):
        cases = []
        pixels = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0),
                  (1.0, 1.0, 0.0), (0.4, 0.4, 0.4), (0.0, 0.0, 0.0),
                  (-0.5, 1.5, 0.2), (0.7, 0.2, 0.6)]
        for mode in range(3):
            for shift in (0.0, 120.0, 360.0):
                for bands, edge, floor in [(2, 0.01, 0.0), (12, 0.06, 0.02), (24, 0.25, 0.2)]:
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "MODE": mode, "HUE_SHIFT": shift, "BANDS": bands,
                            "EDGE": edge, "SAT_FLOOR": floor}})
        self._run("FL — Hue Inspector", cases)

    def test_tone_inspector(self):
        cases = []
        pixels = [(-0.1, -0.1, -0.1), (0.0, 0.0, 0.0), (0.02, 0.02, 0.02),
                  (0.18, 0.18, 0.18), (0.5, 0.5, 0.5), (1.0, 1.0, 1.0),
                  (2.0, 2.0, 2.0), (4.0, 4.0, 4.0), (0.3, 0.1, 0.6)]
        for mode in range(3):
            for grey, pivot in [(0.05, 0.05), (0.18, 0.18), (1.0, 0.5)]:
                for steps in (2, 8, 32):
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "MODE": mode, "REF_GREY": grey, "PIVOT": pivot, "STEPS": steps}})
        self._run("FL — Tone Inspector", cases)

    def test_hdr_inspector(self):
        cases = []
        pixels = [(-0.2, 0.0, 0.1), (0.0, 0.0, 0.0), (0.05, 0.05, 0.05),
                  (0.18, 0.18, 0.18), (0.55, 0.55, 0.55), (1.0, 1.0, 1.0),
                  (2.03, 2.03, 2.03), (12.0, 12.0, 12.0), (0.2, 0.5, 0.9)]
        for mode in range(3):
            for nits in (100.0, 203.0, 1000.0, 50.0, 2000.0):
                for contour, limit, edge in [(0.25, 1.0, 0.02), (1.0, 2.0, 0.05), (4.0, 8.0, 0.3)]:
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "MODE": mode, "REF_WHITE_NITS": nits,
                            "CONTOUR_STOPS": contour, "LIMIT_STOPS": limit, "EDGE": edge}})
        self._run("FL — HDR Inspector", cases)

    def test_difference(self):
        cases = []
        pixels = [(-0.2, 0.1, 0.5), (0.2, 0.2, 0.2), (0.7, 0.2, 0.1),
                  (0.1, 0.5, 0.3), (2.0, -1.0, 0.5), (0.0, 0.0, 0.0)]
        for mode in range(3):
            for gain, offset in [(0.1, -0.5), (1.0, 0.0), (8.0, 0.5)]:
                for clip in (0, 1):
                    for rgb in pixels:
                        cases.append({"rgb": rgb, "params": {
                            "MODE": mode, "GAIN": gain, "OFFSET": offset, "CLIP": clip}})
        self._run("FL — Difference", cases)


if __name__ == "__main__":
    unittest.main()
