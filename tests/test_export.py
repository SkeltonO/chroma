import os
import tempfile
import unittest

import numpy as np

from filmlab import export_lut, lut


class TestLutExport(unittest.TestCase):
    """A .cube carries the colour-only transform for external LUT interpolation."""

    def test_writes_a_readable_cube_of_the_right_size(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "portra400.cube")
            export_lut.to_cube("portra400", p, 17)
            t = lut.read_cube(p)
        self.assertEqual(t["size"], 17)
        self.assertEqual(t["data"].shape, (17, 17, 17, 3))

    def test_transform_is_monotone_and_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.cube")
            export_lut.to_cube("portra400", p, 17)
            t = lut.read_cube(p)
        ramp = np.linspace(0, 1, 17)[:, None].repeat(3, axis=1)
        out = lut.apply(t, ramp)
        self.assertTrue(np.all(np.isfinite(out)))
        self.assertGreaterEqual(float(out.min()), 0.0)
        self.assertLessEqual(float(out.max()), 1.0)
        mid = out[:, 1]
        self.assertTrue(np.all(np.diff(mid) >= -1e-6), "LUT must not fold back")

    def test_neutral_stays_neutral(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.cube")
            export_lut.to_cube("portra400", p, 17)
            t = lut.read_cube(p)
        ramp = np.linspace(0, 1, 17)[:, None].repeat(3, axis=1)
        out = lut.apply(t, ramp)
        self.assertLess(float(np.max(np.ptp(out, axis=1))), 0.02)  # engine drift budget


if __name__ == "__main__":
    unittest.main()
