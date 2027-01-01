"""Parity and contract tests for the standalone Natural v1 extraction."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from filmlab import natural, pipeline

ROOT = Path(__file__).resolve().parents[1]
LUMA = np.array([0.2126, 0.7152, 0.0722])


class NaturalExtractionTests(unittest.TestCase):
    def test_defaults_equal_pipeline_natural_display(self):
        rng = np.random.default_rng(0xC02)
        for shape in ((2500, 3), (17, 23, 3)):
            rgb = rng.uniform(-1.0, 4.0, shape)
            got = natural.natural_display(rgb)
            want = pipeline.natural_display(rgb)
            np.testing.assert_allclose(got, want, rtol=0.0, atol=1e-12)

        grey = np.repeat((0.18 * np.exp2(np.arange(-12, 13)))[None, :, None],
                         3, axis=2)
        np.testing.assert_allclose(natural.natural_display(grey),
                                   pipeline.natural_display(grey),
                                   rtol=0.0, atol=1e-12)

    def test_nonpositive_luminance_maps_to_black(self):
        rgb = np.array([
            [-0.2, -0.3, -0.4],
            [0.0, 0.0, 0.0],
            [-1.0, 0.1, -0.5],
        ])
        y = rgb @ LUMA
        self.assertTrue(np.all(y[:1] <= 0.0))
        got = natural.natural_display(rgb)
        self.assertTrue(np.all(np.max(y, axis=-1) <= 0.0))
        np.testing.assert_array_equal(got, np.zeros((3, 3)))
        np.testing.assert_array_equal(natural.natural_display(rgb[[0]],
                                                             1.0, 1.0, 1.0),
                                      np.zeros((1, 3)))

    def test_pinned_shoulder_skin_shadow_cases(self):
        pts = np.array([
            [0.45, 0.24, 0.14],
            [0.50, 0.50, 0.50],
            [0.10, 0.10, 0.10],
            [0.40, 0.20, 0.10],
        ])
        cases = [
            ((0.0, 0.0, 0.0), np.array([
                [0.43321799, 0.23104958, 0.13477893],
                [0.41017544, 0.41017544, 0.41017544],
                [0.10000000, 0.10000000, 0.10000000],
                [0.39406075, 0.19703038, 0.09851519],
            ])),
            ((0.5, 0.0, 0.0), np.array([
                [0.42967293, 0.22915889, 0.13367602],
                [0.39551020, 0.39551020, 0.39551020],
                [0.10000000, 0.10000000, 0.10000000],
                [0.39273225, 0.19636612, 0.09818306],
            ])),
            ((0.0, 0.5, 0.0), np.array([
                [0.43524488, 0.23024246, 0.13680582],
                [0.41017544, 0.41017544, 0.41017544],
                [0.10000000, 0.10000000, 0.10000000],
                [0.39611351, 0.19621295, 0.10056794],
            ])),
            ((0.0, 0.0, 0.5), np.array([
                [0.43321799, 0.23104959, 0.13477893],
                [0.41017544, 0.41017544, 0.41017544],
                [0.10167715, 0.10167715, 0.10167715],
                [0.39406075, 0.19703038, 0.09851519],
            ])),
            ((0.35, 0.72, 0.65), np.array([
                [0.43378733, 0.22864897, 0.13695590],
                [0.40038911, 0.40038911, 0.40038911],
                [0.10218029, 0.10218029, 0.10218029],
                [0.39613871, 0.19542015, 0.10124675],
            ])),
        ]
        for params, expected in cases:
            got = natural.natural_display(pts, *params)
            np.testing.assert_allclose(got, expected, rtol=0.0, atol=5e-8)

        # Analytic neutral shoulder and shadow shapes.
        grey = np.array([0.30, 0.30, 0.30])
        span = 0.82 - 0.32 * 0.75
        mapped = 0.18 + span * 0.12 / (span + 0.12)
        np.testing.assert_allclose(natural.natural_display(grey, 0.75),
                                   np.full(3, mapped), rtol=0.0, atol=1e-15)
        dim = np.array([0.10, 0.10, 0.10])
        target = 0.10 + 0.5 * 0.018 * 0.10 / 0.106 * (1.0 - 0.10 / 0.18) ** 2
        np.testing.assert_allclose(natural.natural_display(dim, 0.0, 0.0, 0.5),
                                   np.full(3, target), rtol=0.0, atol=1e-15)

        # Skin balance moves warm colours along a luminance-preserving chroma
        # direction and leaves non-warm colours untouched.
        warm = np.array([0.45, 0.24, 0.14])
        base = natural.natural_display(warm)
        skin = natural.natural_display(warm, 0.0, 0.5, 0.0)
        self.assertLess(np.max(np.abs(skin - base)), 0.02)
        self.assertGreater(np.max(np.abs(skin - base)), 1e-4)
        np.testing.assert_allclose(skin @ LUMA, base @ LUMA,
                                   rtol=0.0, atol=1e-12)
        cool = np.array([0.1, 0.2, 0.4])
        np.testing.assert_array_equal(natural.natural_display(cool, 0.0, 1.0),
                                      natural.natural_display(cool))

    def test_bounded_output_for_random_and_extreme_inputs(self):
        rng = np.random.default_rng(0xB0D)
        probes = np.vstack([
            rng.uniform(-2.0, 6.0, (3000, 3)),
            np.array([
                [8.0, 0.0, 0.0], [0.0, 8.0, 0.0], [0.0, 0.0, 8.0],
                [1.0, -0.5, -0.5], [-0.5, 1.0, -0.5], [-0.5, -0.5, 1.0],
                [100.0, 100.0, 100.0], [0.0, 0.0, 0.0],
            ]),
        ])
        for params in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                       (0.0, 0.0, 1.0), (0.35, 0.72, 0.65), (1.0, 1.0, 1.0)):
            out = natural.natural_display(probes, *params)
            self.assertTrue(np.all(np.isfinite(out)), params)
            self.assertGreaterEqual(float(out.min()), 0.0, params)
            self.assertLessEqual(float(out.max()), 1.0, params)

    def test_neutral_identity_and_luminance_monotonic(self):
        low = np.array([0.0, 0.001, 0.01, 0.05, 0.10, 0.18])
        grey = np.repeat(low[:, None], 3, axis=1)
        out = natural.natural_display(grey)
        np.testing.assert_allclose(out, grey, rtol=0.0, atol=1e-15)
        self.assertTrue(np.all(np.diff(out[:, 0]) >= 0.0))

        ramp = np.geomspace(1e-5, 100.0, 600)
        neutral = np.repeat(ramp[:, None], 3, axis=1)
        for params in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.75, 0.0, 0.0),
                       (0.0, 0.0, 1.0), (0.35, 0.0, 0.65)):
            out = natural.natural_display(neutral, *params)
            self.assertTrue(np.all(np.diff(out[:, 0]) > 0.0), params)
            np.testing.assert_array_equal(out[:, 0], out[:, 1])
            np.testing.assert_array_equal(out[:, 1], out[:, 2])

    def test_float32_rounding_within_1e6(self):
        rng = np.random.default_rng(32)
        rgb = rng.uniform(-1.0, 4.0, (1000, 3))
        for params in ((0.0, 0.0, 0.0), (0.5, 0.0, 0.0),
                       (0.35, 0.72, 0.65)):
            out64 = natural.natural_display(rgb, *params)
            rounded = out64.astype(np.float32).astype(np.float64)
            self.assertLessEqual(float(np.max(np.abs(rounded - out64))), 1e-6)
            as32 = rgb.astype(np.float32)
            np.testing.assert_allclose(natural.natural_display(as32, *params),
                                       natural.natural_display(as32.astype(np.float64), *params),
                                       rtol=0.0, atol=1e-15)

    def test_decode_signed_and_encode_output_helpers(self):
        for transfer in ("srgb", "linear", "acescct", "davinci_intermediate",
                         "aces", "davinci_wide", "logc3", "slog3",
                         "redlog3g10"):
            encoded = np.array([-0.1, 0.2, 0.8])
            got = natural.natural_decode_signed(encoded, transfer)
            want = pipeline.decode_transfer(encoded, transfer, signed=True)
            np.testing.assert_allclose(got, want, rtol=0.0, atol=1e-15)
        self.assertLess(natural.natural_decode_signed([-0.1, 0.2, 1.2], "srgb")[0],
                        0.0)

        linear = np.array([[-0.1, 0.2, 1.2]])
        for output in pipeline.OUTPUTS:
            for extended in (False, True):
                got = natural.natural_encode_output(linear, output,
                                                    extended=extended)
                want = pipeline.encode_output(linear, output, signed=extended)
                np.testing.assert_allclose(got, want, rtol=0.0, atol=1e-15)
        self.assertLess(
            natural.natural_encode_output(linear, "linear", extended=True)[0, 0],
            0.0)
        self.assertEqual(
            natural.natural_encode_output(linear, "linear")[0, 0], 0.0)
        with self.assertRaises(ValueError):
            natural.natural_encode_output(linear, "nope")

    @unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
    def test_core_cpp_parity(self):
        source = r'''
#include "filmlab_core.h"
#include <cstdio>
int main() {
    float r, g, b, shoulder, skin, shadows;
    while (std::scanf("%f %f %f %f %f %f",
                      &r, &g, &b, &shoulder, &skin, &shadows) == 6) {
        float q[3] = {r, g, b};
        filmlab::naturalDisplay(q, shoulder, skin, shadows);
        std::printf("%.9g %.9g %.9g\n", q[0], q[1], q[2]);
    }
    return 0;
}
'''
        rng = np.random.default_rng(586)
        rgbs = np.vstack([
            rng.uniform(-1.0, 4.0, (300, 3)),
            np.array([
                [0.45, 0.24, 0.14], [0.5, 0.5, 0.5], [0.1, 0.1, 0.1],
                [0.4, 0.2, 0.1], [0.0, 0.0, 0.0], [-0.2, -0.3, -0.4],
            ]),
        ])
        params = np.array([
            [0.0, 0.0, 0.0], [0.35, 0.0, 0.0], [0.75, 0.0, 0.0],
            [0.0, 0.5, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 0.5],
            [0.0, 0.0, 1.0], [0.35, 0.72, 0.65], [1.0, 1.0, 1.0],
        ])
        rows = []
        for p in params:
            for rgb in rgbs:
                rows.append([rgb[0], rgb[1], rgb[2], p[0], p[1], p[2]])
        rows = np.array(rows)
        data = "".join("%.9g %.9g %.9g %.9g %.9g %.9g\n" % tuple(row)
                       for row in rows)

        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "parity.cpp")
            exe = Path(tmp, "parity")
            src.write_text(source)
            subprocess.run(
                ["c++", "-std=c++17", "-O2", "-Iofx/src", "-Iofx/include",
                 str(src), "-o", str(exe)],
                cwd=ROOT, check=True,
            )
            result = subprocess.check_output([str(exe)], input=data, text=True)
        actual = np.fromstring(result, sep=" ").reshape(-1, 3)
        want = np.vstack([natural.natural_display(rgbs, *p) for p in params])
        self.assertLessEqual(float(np.max(np.abs(actual - want))), 1e-5)

    @unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
    def test_dctl_template_matches_python(self):
        shim = r'''
#include <cmath>
#include <cstdio>
struct float3 { float x, y, z; };
static inline float3 make_float3(float x, float y, float z) {
    return float3{x, y, z};
}
#define TIMELINE_FRAME_INDEX 0
#define __DEVICE__
'''
        main = r'''
int main() {
    float r, g, b, shoulder, skin, shadows;
    while (std::scanf("%f %f %f %f %f %f",
                      &r, &g, &b, &shoulder, &skin, &shadows) == 6) {
        float3 q = naturalDisplay(make_float3(r, g, b),
                                  shoulder, skin, shadows);
        std::printf("%.9g %.9g %.9g\n", q.x, q.y, q.z);
    }
    return 0;
}
'''
        rng = np.random.default_rng(102)
        rgbs = np.vstack([
            rng.uniform(-1.0, 4.0, (200, 3)),
            np.array([[0.45, 0.24, 0.14], [0.5, 0.5, 0.5],
                      [0.1, 0.1, 0.1], [-0.2, -0.3, -0.4]]),
        ])
        params = np.array([[0.0, 0.0, 0.0], [0.5, 0.0, 0.0],
                           [0.0, 0.5, 0.0], [0.0, 0.0, 0.5],
                           [0.35, 0.72, 0.65]])
        rows = np.array([[rgb[0], rgb[1], rgb[2], p[0], p[1], p[2]]
                         for p in params for rgb in rgbs])
        data = "".join("%.9g %.9g %.9g %.9g %.9g %.9g\n" % tuple(row)
                       for row in rows)
        source = shim + natural.natural_dctlsource() + main
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "dctl_check.cpp")
            exe = Path(tmp, "dctl_check")
            src.write_text(source)
            subprocess.run(["c++", "-std=c++17", "-O2", str(src), "-o",
                            str(exe)], check=True)
            result = subprocess.check_output([str(exe)], input=data, text=True)
        actual = np.fromstring(result, sep=" ").reshape(-1, 3)
        want = np.vstack([natural.natural_display(rgbs, *p) for p in params])
        self.assertLessEqual(float(np.max(np.abs(actual - want))), 1e-5)


if __name__ == "__main__":
    unittest.main()
