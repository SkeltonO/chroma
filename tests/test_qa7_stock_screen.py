"""Check all current models with synthetic inputs. This does not measure real film."""
import unittest

import numpy as np

from filmlab import pipeline, stocks


class StockScreen(unittest.TestCase):
    def test_default_ramp_warm_swatches_and_primaries(self):
        ramp = np.repeat(np.linspace(0, 1, 256)[:, None], 3, axis=1)
        warm = np.array([
            [.23, .13, .09], [.35, .21, .14], [.48, .31, .22],
            [.66, .45, .34], [.80, .60, .49], [.94, .78, .68],
        ])
        chart = np.concatenate((ramp, warm, np.eye(3), 1 - np.eye(3)))[None]
        for name in stocks.STOCKS:
            with self.subTest(stock=name):
                stock = stocks.get(name)
                rgb = pipeline.chain(chart.copy(), stock, seed=1701)
                self.assertEqual(rgb.shape, chart.shape)
                self.assertTrue(np.isfinite(rgb).all())
                np.testing.assert_array_equal(
                    rgb, pipeline.chain(chart.copy(), stock, seed=1701))
                luma = rgb[0, :len(ramp)] @ np.array([.2126, .7152, .0722])
                self.assertGreater(np.ptp(luma), 0)
