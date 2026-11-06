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


SCENARIOS = [
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0),
    dict(contrast=1.3, push=0.0, bleach=0.0, amount=1.0),
    dict(contrast=1.0, push=1.0, bleach=0.0, amount=1.0),
    dict(contrast=1.0, push=0.0, bleach=0.5, amount=1.0),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=0.5),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0, dev_fog=0.08),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,
         layer_gamma=(1.25, 1.0, 1.0), layer_dmax=(1.0, 1.0, 0.9), print_density_trim=0.1),
]


def _parse(text):
    rows = []
    for line in text.strip().splitlines()[1:]:
        parts = line.split(",")
        rows.append((
            int(parts[0]), int(parts[1]), int(parts[2]),
            np.array([float(parts[3]), float(parts[4]), float(parts[5])]),
        ))
    return rows


class TestOfxCoreMatchesEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = _parse(_build_and_run())
        cls.names = list(stocks.all_stocks())

    def test_every_stock_and_control_matches(self):
        worst, worst_at = 0.0, None
        for idx, scenario, probe_i, got in self.rows:
            stock = stocks.get(self.names[idx])
            kw = SCENARIOS[scenario]
            want = pipeline.chain(
                PROBES[probe_i][None, None, :], stock,
                input_is_linear=False, display=False,
                halation_amount=0, grain_amount=0, **kw,
            )[0, 0]
            err = float(np.abs(got - want).max())
            if err > worst:
                worst, worst_at = err, (self.names[idx], scenario, probe_i)
        # float32 in the plugin versus float64 in the engine. The steepest case
        # (layer gamma trim plus print aim trim) diverges by 3e-4, which is a
        # third of one code value in 10-bit; the default scenarios sit at 1e-5.
        self.assertLess(worst, 5e-4, f"worst {worst:.2e} at {worst_at}")

    def test_mid_grey_is_neutral_in_both(self):
        for idx, scenario, probe_i, got in self.rows:
            if probe_i != 9 or SCENARIOS[scenario]["bleach"]:
                continue
            # same float32 budget as the parity gate above
            spread = float(got.max() - got.min())
            self.assertLess(spread, 5e-4, f"{self.names[idx]} scenario {scenario}: {spread:.2e}")

    def test_contrast_actually_holds_mid_grey(self):
        """The reason the OFX plugin can expose Contrast and the DCTL cannot."""
        by_key = {}
        for idx, scenario, probe_i, got in self.rows:
            if probe_i == 9:
                by_key[(idx, scenario)] = float(got.mean())
        for idx in range(len(self.names)):
            a = by_key.get((idx, 0))
            b = by_key.get((idx, 1))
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


class TestBitDepth(unittest.TestCase):
    """8/16/32-bit: the conversion must be correct, not merely present.

    Compares each depth against the float pipeline fed the same quantised input,
    so the only difference measured is our packing, not the precision the format
    already threw away.
    """

    def test_byte_short_and_float_agree(self):
        cc = shutil.which("clang++") or shutil.which("c++") or shutil.which("g++")
        if cc is None:
            raise unittest.SkipTest("no C++ compiler available")
        with tempfile.TemporaryDirectory() as d:
            exe = os.path.join(d, "test_depth")
            build = subprocess.run(
                [cc, "-std=c++17", "-O2", "-I", SRC, os.path.join(SRC, "test_depth.cpp"),
                 "-o", exe],
                capture_output=True, text=True,
            )
            self.assertEqual(build.returncode, 0, build.stderr[-2000:])
            run = subprocess.run([exe], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("byte", run.stdout)
        self.assertIn("ok", run.stdout)
        self.assertNotIn("FAIL", run.stdout)
