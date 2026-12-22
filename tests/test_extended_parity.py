"""Extended backend parity: HDR values, negative RGB, wide-gamut samples.

Compares the Python engine against the C++ core (compiled from filmlab_core.h)
using probes that exercise the full numerical range:
  * HDR values (>1.0, up to 16.0)
  * Negative RGB values (require preserve_negatives=True)
  * Wide-gamut samples (negative after Rec.709 rotation)

The C++ core and Python engine must agree within float32-appropriate tolerances.
These probes are in addition to the standard PROBES in test_ofx_parity.py.
"""

import os
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

from filmlab import dctl, look, pipeline, stocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "ofx", "src")

# Extended probes: HDR, negative RGB, wide-gamut
EXTENDED_PROBES = np.array([
    # HDR highlights
    [4.0, 4.0, 4.0],
    [16.0, 8.0, 2.0],
    [10.0, 0.5, 0.1],
    # Negative RGB (wide-gamut rotation produces these)
    [-0.5, 0.2, 0.8],
    [-0.2, -0.1, 0.5],
    [0.2, -0.3, 0.7],
    [0.0, -0.5, -0.2],
    # Wide-gamut saturated colours
    [0.1, 1.8, 0.2],
    [1.8, 0.1, 0.2],
    [0.2, 0.1, 1.8],
    # Near-black with negative
    [-0.01, 0.0, 0.0],
    [0.0, -0.01, 0.0],
    [0.0, 0.0, -0.01],
])


def _build_and_run():
    cc = shutil.which("clang++") or shutil.which("c++") or shutil.which("g++")
    if cc is None:
        raise unittest.SkipTest("no C++ compiler available")
    with tempfile.TemporaryDirectory() as d:
        exe = os.path.join(d, "test_extended_parity")
        # Compile a small runner that prints extended probe results
        runner = os.path.join(d, "runner.cpp")
        with open(runner, "w") as f:
            f.write(RUNNER_SRC)
        build = subprocess.run(
            [cc, "-std=c++17", "-O2", "-I", SRC, runner, "-o", exe],
            capture_output=True, text=True,
        )
        if build.returncode != 0:
            raise AssertionError(f"C++ build failed:\n{build.stderr[:2000]}")
        run = subprocess.run([exe], capture_output=True, text=True, check=True)
    return run.stdout


# Minimal C++ runner: prints extended probe results for stock 0 (vision3_50d@kodak_2383)
# Calls finishFrame (not just renderPixel) so soft_highlight is applied,
# matching Python's chain() -> finish_display() path.
RUNNER_SRC = r'''
#include "filmlab_core.h"
#include <cstdio>
#include <vector>

int main() {
    // stock index 0 = vision3_50d@kodak_2383
    const FilmStock &stock = kStocks[0];
    filmlab::Params p = filmlab::defaultParams();
    p.preserveNegatives = 1;
    p.naturalV1 = 0;
    p.extendedOutput = 0;
    p.inputRange = 12;
    p.targetRange = 8;
    p.conditionPivot = 0.18f;
    p.saturationAware = 0.5f;
    filmlab::Calibration c = filmlab::calibrate(stock, 1.0f, 0.0f);

    // Extended probes
    float probes[][3] = {
        {4.0f, 4.0f, 4.0f}, {16.0f, 8.0f, 2.0f}, {10.0f, 0.5f, 0.1f},
        {-0.5f, 0.2f, 0.8f}, {-0.2f, -0.1f, 0.5f}, {0.2f, -0.3f, 0.7f},
        {0.0f, -0.5f, -0.2f}, {0.1f, 1.8f, 0.2f}, {1.8f, 0.1f, 0.2f},
        {0.2f, 0.1f, 1.8f}, {-0.01f, 0.0f, 0.0f}, {0.0f, -0.01f, 0.0f},
        {0.0f, 0.0f, -0.01f},
    };
    int nprobes = sizeof(probes) / sizeof(probes[0]);

    for (int i = 0; i < nprobes; ++i) {
        // renderPixel -> print transmittance in linear light
        float out[3] = {0.f, 0.f, 0.f};
        filmlab::renderPixel(stock, c, p,
                             probes[i][0], probes[i][1], probes[i][2],
                             0, 0, out);
        // finishFrame applies projector, soft_highlight, etc.
        std::vector<float> buf(out, out + 3);
        filmlab::finishFrame(buf, 1, 1, p, stock, nullptr, false);
        printf("%.9g %.9g %.9g  %.9g %.9g %.9g\n",
               probes[i][0], probes[i][1], probes[i][2],
               buf[0], buf[1], buf[2]);
    }
    return 0;
}
'''


def _parse(text):
    rows = []
    for line in text.strip().splitlines():
        parts = line.split()
        if len(parts) != 6:
            continue
        inp = np.array([float(parts[0]), float(parts[1]), float(parts[2])])
        out = np.array([float(parts[3]), float(parts[4]), float(parts[5])])
        rows.append((inp, out))
    return rows


class TestExtendedParityMatchesEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = _parse(_build_and_run())

    def test_signed_preset_export(self):
        doc = look.from_stock("vision3_500t@kodak_2383")
        for enabled in (False, True):
            doc["preserve_negatives"] = enabled
            self.assertIn(f"Preserve negative RGB, DCTLUI_SLIDER_INT, {int(enabled)},",
                          dctl.build_preset(doc))

    def test_extended_probes_match_engine(self):
        """C++ core vs Python engine on HDR/negative/wide-gamut probes.

        Tolerance 5e-4 (float32 vs float64, same as test_ofx_parity).
        Negative probes require preserve_negatives=True in both engines.
        """
        stock = stocks.get("vision3_50d@kodak_2383")
        np.testing.assert_allclose([row[0] for row in self.rows], EXTENDED_PROBES)
        worst = 0.0
        worst_at = None
        for inp, cpp_out in self.rows:
            want = pipeline.chain(
                inp[None, None, :], stock,
                input_is_linear=True, display=False,
                halation_amount=0, grain_amount=0,
                preserve_negatives=True, input_range=12, target_range=8,
                condition_pivot=0.18, saturation_aware=0.5,
            )[0, 0]
            conditioned = pipeline.condition_exposure(inp[None, None, :], 12, 8, 0.18, 0.5, signed=True)
            expected = pipeline.chain(conditioned, stock, input_is_linear=True,
                                      display=False, halation_amount=0, grain_amount=0,
                                      preserve_negatives=True)[0, 0]
            np.testing.assert_allclose(want, expected)
            self.assertTrue(np.isfinite(cpp_out).all() and np.isfinite(want).all(),
                            (inp, cpp_out, want))
            err = float(np.abs(cpp_out - want).max())
            if err > worst:
                worst, worst_at = err, inp
        self.assertLess(worst, 5e-4, f"worst {worst:.2e} at {worst_at}")


if __name__ == "__main__":
    unittest.main()
