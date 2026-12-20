"""Stock editor density offsets are shared by the chart and renderer."""
import tempfile
import unittest
from pathlib import Path

import numpy as np

from filmlab import curve, look


class StockCurves(unittest.TestCase):
    def setUp(self):
        self.doc = look.from_stock("vision3_500t@kodak_2383")

    def test_interpolation_and_endpoints(self):
        for stage, extent in (("negative", 6), ("print", 3)):
            layers = np.zeros((3, 9))
            layers[0] = np.linspace(-.4, .4, 9)
            layers[1, 4] = .8
            x = np.linspace(-extent, extent, 81)
            density = np.ones((81, 3))
            curves = {stage: layers.tolist()}
            chart = curve.adjust_density(x, density, curves, stage)
            image = curve.adjust_density(x[:, None]*density, density, curves, stage)
            np.testing.assert_array_equal(chart, image)
            np.testing.assert_allclose(chart[::10], 1 + layers.T)
            self.assertTrue((np.diff(chart[:, 0]) >= 0).all())
            self.assertTrue((chart[:, 1] >= 1).all())
            self.assertLessEqual(chart[:, 1].max(), 1.8)
            ends = curve.adjust_density(x[[0,-1]] * 5, density[[0,-1]], curves, stage)
            np.testing.assert_allclose(ends, chart[[0,-1]])

    def test_preview_save_reload(self):
        image = np.linspace(.1, .9, 12*15*3).reshape(12,15,3)
        base = look.apply(image, self.doc)
        with tempfile.TemporaryDirectory() as folder:
            for stage in ("negative", "print"):
                layers = [[0.] * 9 for _ in range(3)]
                self.doc["curves"] = {stage: layers}
                np.testing.assert_array_equal(base, look.apply(image, self.doc))
                layers[1] = [.15] * 9
                edited = look.apply(image, self.doc)
                self.assertGreater(np.max(abs(edited - base)), .001)
                path = Path(folder) / "stock.json"
                look.save(self.doc, path)
                np.testing.assert_array_equal(edited, look.apply(image, look.load(path)))

    def test_invalid_curves(self):
        for bad in (None, {"other": []}, {"negative": [[0]*9]*2},
                    {"print": [[0]*8]*3}, {"negative": [[1.2]*9]*3},
                    {"print": [[float("nan")]*9]*3}):
            with self.assertRaises(ValueError):
                look.validate(dict(self.doc, curves=bad))

    def test_response_edits_round_trip(self):
        image = np.linspace(.12, .78, 96).reshape(4, 8, 3)
        reference = look.apply(image, self.doc)
        for stage in ("negative", "print"):
            for kind in ("sensitivity", "dye"):
                layers = np.zeros((3, 9))
                layers[1, 4] = .2
                self.doc["curves"] = {stage + "_" + kind: layers.tolist()}
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "stock.json"
                    look.save(self.doc, path)
                    edited = look.apply(image, look.load(path))
                    self.assertGreater(np.max(abs(edited - reference)), .001)
