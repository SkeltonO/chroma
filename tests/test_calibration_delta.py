import unittest

import numpy as np

from filmlab import fit, stocks
from validation.calibration import compare_negative
from validation.characteristic import hd_curve


class CalibrationDeltaTests(unittest.TestCase):
    def test_packed_layers_and_absolute_bias(self):
        x = np.linspace(-9, 10, 31)
        params = {ch: dict(speed=-3 + i * .23, gamma=.23, dmin=.15, dmax=2.2,
                           toe=.08, shoulder=.15) for i, ch in enumerate(fit.CHANNELS)}
        wedge = {"tone": {ch: (x, hd_curve(x, **p) + .01) for ch, p in params.items()}}
        packed = fit._pack_neg(params)
        baseline = stocks.get("vision3_500t")
        report = compare_negative(wedge, baseline, packed, params, .005)
        self.assertTrue(report["improved_all_channels"])
        self.assertLess(report["oracle_max_abs"], 1e-9)
        for ch in fit.CHANNELS:
            self.assertAlmostEqual(report["bias"][ch], -.01)
            self.assertAlmostEqual(report["rms_in_sigma"][ch], 2)
        packed["_speed_balance"] = (0., 0., 0.)
        with self.assertRaisesRegex(ValueError, "packed negative"):
            compare_negative(wedge, baseline, packed, params, .005)
