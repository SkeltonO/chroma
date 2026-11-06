"""Compile the OFX core maths and check it against the Python engine.

The plugin cannot be loaded into Resolve from a test, but the maths can be
compared exactly, and that is where a wrong pixel would come from. Any
divergence between ofx/src/filmlab_core.h and filmlab/pipeline.py shows up here.
"""

import os
import shutil
import subprocess
import tempfile
import unittest

import numpy as np

from filmlab import pipeline, stocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "ofx", "src")

PROBES = np.array([
    [0.00, 0.00, 0.00], [0.05, 0.05, 0.05], [0.18, 0.18, 0.18],
    [0.50, 0.50, 0.50], [1.00, 1.00, 1.00], [0.80, 0.20, 0.10],
    [0.10, 0.30, 0.70], [0.35, 0.62, 0.24], [0.92, 0.86, 0.71],
    [0.4623, 0.4623, 0.4623],   # sRGB for scene-linear 0.18, i.e. mid grey
])


def _build_and_run():
    cc = shutil.which("clang++") or shutil.which("c++") or shutil.which("g++")
    if cc is None:
        raise unittest.SkipTest("no C++ compiler available")
    with tempfile.TemporaryDirectory() as d:
        exe = os.path.join(d, "test_core")
        build = subprocess.run(
            [cc, "-std=c++17", "-O2", "-I", SRC, os.path.join(SRC, "test_core.cpp"), "-o", exe],
            capture_output=True, text=True,
        )
        if build.returncode != 0:
            raise AssertionError(f"C++ build failed:\n{build.stderr[:2000]}")
        run = subprocess.run([exe], capture_output=True, text=True, check=True)
    return run.stdout


def _parse(text):
    rows = []
    for line in text.strip().splitlines()[1:]:
        parts = line.split(",")
        rows.append((
            int(parts[0]), float(parts[2]), int(parts[3]),
            np.array([float(parts[4]), float(parts[5]), float(parts[6])]),
        ))
    return rows


class TestOfxCoreMatchesEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = _parse(_build_and_run())
        cls.names = list(stocks.STOCKS)

    def test_every_stock_and_contrast_matches(self):
        worst, worst_at = 0.0, None
        for idx, contrast, probe_i, got in self.rows:
            stock = stocks.get(self.names[idx])
            want = pipeline.chain(
                PROBES[probe_i][None, None, :], stock,
                input_is_linear=False, display=False, contrast=contrast,
                halation_amount=0, grain_amount=0,
            )[0, 0]
            err = float(np.abs(got - want).max())
            if err > worst:
                worst, worst_at = err, (self.names[idx], contrast, probe_i)
        # float32 in the plugin versus float64 in the engine; 1e-4 of linear
        # light is a tenth of one code value in 10-bit
        self.assertLess(worst, 1e-4, f"worst {worst:.2e} at {worst_at}")

    def test_mid_grey_is_neutral_in_both(self):
        for idx, contrast, probe_i, got in self.rows:
            if probe_i != 9:
                continue
            spread = float(got.max() - got.min())
            self.assertLess(spread, 2e-5, f"{self.names[idx]} contrast {contrast}: {spread:.2e}")

    def test_contrast_actually_holds_mid_grey(self):
        """The reason the OFX plugin can expose Contrast and the DCTL cannot."""
        by_key = {}
        for idx, contrast, probe_i, got in self.rows:
            if probe_i == 9:
                by_key[(idx, contrast)] = float(got.mean())
        for idx in range(len(self.names)):
            a = by_key.get((idx, 1.0))
            b = by_key.get((idx, 1.3))
            if a is None or b is None:
                continue
            # mid-grey may move a little with contrast, but not by a stop
            self.assertLess(abs(b - a) / max(a, 1e-6), 0.35,
                            f"{self.names[idx]}: mid-grey moved {a:.4f}->{b:.4f}")


if __name__ == "__main__":
    unittest.main()


class TestOfxBundle(unittest.TestCase):
    def test_builds_and_loads(self):
        """Compiles the plugin and dlopens it the way a host would."""
        script = os.path.join(ROOT, "ofx", "build.sh")
        result = subprocess.run(["sh", script], capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0,
                         f"build failed:\n{(result.stderr or result.stdout)[-2000:]}")
        self.assertIn("com.filmlab.ofx", result.stdout)
        self.assertIn("OK", result.stdout)

    def test_generated_stock_table_is_current(self):
        """The C++ table must match stocks.py, or the two plugins disagree."""
        before = open(os.path.join(SRC, "stocks_generated.h")).read()
        subprocess.run(["python3", os.path.join(ROOT, "tools", "gen_stocks.py")],
                       check=True, capture_output=True)
        after = open(os.path.join(SRC, "stocks_generated.h")).read()
        self.assertEqual(before, after, "stocks_generated.h was stale; rerun tools/gen_stocks.py")
