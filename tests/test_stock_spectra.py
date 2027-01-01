"""Analytic fixtures only. No sampled data represents a real stock or light."""
from dataclasses import FrozenInstanceError, replace
import unittest

import numpy as np

from validation.stock_spectra import Samples, SpectralPair, Stock


WL = np.arange(400, 601, 50)
WHITE = np.ones(5)


def sample(kind, data, units, **kwargs):
    return Samples(kind, WL, data, units, source_id="test:synthetic",
                   conditions="synthetic blue/green/red triangular layers",
                   uncertainty="analytic fixture", rights="synthetic test only", **kwargs)


def light(data):
    return sample("illuminant", data, "relative/nm")


class StockSpectraTests(unittest.TestCase):
    def setUp(self):
        layers = np.array([[2, 1, 0, 0, 0], [0, 0, 2, 0, 0], [0, 0, 0, 1, 2]]).T
        negative = Stock("test-negative", sample("sensitivity", layers, "relative"),
                         sample("absorption", np.ones((5, 3)), "D/unit dye"))
        print_stock = Stock("test-print", sample("sensitivity", 2 * layers, "relative"),
                            sample("absorption", np.full((5, 3), 0.5), "D/unit dye"))
        self.pair = SpectralPair(negative, print_stock, light(WHITE), light(WHITE), light(WHITE))
        self.cool = light([2, 1.25, 1, 0.5, 0.5])  # same total power as reference

    def test_capture(self):
        capture = self.pair.capture
        native = capture(WL, WHITE, mode="Stock Native", scene_light=self.cool)
        np.testing.assert_allclose(native, [162.5, 100, 50])
        balanced = capture(WL, WHITE, mode="Balanced", scene_light=self.cool)
        np.testing.assert_allclose(balanced, [100, 100, 100])
        mixed = light((WHITE + self.cool.values) / 2)
        custom = capture(WL, WHITE, mode="Custom Spectral", custom_light=mixed)
        np.testing.assert_allclose(custom, (native + balanced) / 2)
        dim = light(np.asarray(self.cool.values) / 2)
        nd = sample("transmission", WHITE / 2, "fraction")
        filtered = capture(WL, WHITE, mode="Balanced", scene_light=dim, capture_filter=nd)
        np.testing.assert_allclose(filtered, balanced / 4)
        blue_cut = replace(nd, values=[0, 0, 1, 1, 1])
        tinted = capture(WL, WHITE, mode="Balanced", scene_light=self.cool, capture_filter=blue_cut)
        np.testing.assert_allclose(tinted, [0, 100, 100])

    def test_irregular_sample_grid(self):
        # Linear slopes have an analytic integral on every grid. More samples
        # improve quadrature resolution without supplying additional evidence.
        knots = np.array([400, 409, 446, 551, 600])
        values = ((knots - 400) / 200)[:, None] * [1, 2, 4]
        curve = replace(self.pair.negative.sensitivity, wavelengths_nm=knots, values=values)
        pair = replace(self.pair, negative=replace(self.pair.negative, sensitivity=curve))
        for step in (10, 5, 2, 1):
            grid = np.arange(400, 601, step)
            exposure = pair.capture(grid, np.ones_like(grid), mode="Stock Native",
                                    scene_light=pair.reference_light)
            np.testing.assert_allclose(exposure, [100, 200, 400], rtol=1e-13)

    def test_independent_lights_and_dyes(self):
        dyes = [1, 0, 0]
        pair = self.pair
        brighter = light(3 * WHITE)
        printer = replace(pair, printer_light=brighter)
        projector = replace(pair, projector_light=brighter)
        for variant, print_factor, projection_factor in (
                (pair, 1, 1), (printer, 3, 1), (projector, 1, 3)):
            np.testing.assert_allclose(variant.print_exposure(WL, dyes), [20 * print_factor]*3)
            np.testing.assert_allclose(variant.projected_spd(WL, dyes),
                                       WHITE * 10**-0.5 * projection_factor)
            np.testing.assert_allclose(
                variant.capture(WL, WHITE, mode="Stock Native", scene_light=self.cool),
                [162.5, 100, 50])

    def test_source_encoding_and_immutability(self):
        data = np.tile([-2., -1., 0.], (5, 1))
        curve = sample("sensitivity", data, "relative", encoding="log10")
        data[:] = 5
        np.testing.assert_allclose(curve.sample([426]), [[0.01, 0.1, 1]])
        with self.assertRaises(TypeError):
            curve.values[0][0] = 2
        with self.assertRaises(FrozenInstanceError):
            self.pair.negative.sensitivity = curve
        with self.assertRaises(ValueError):
            curve.sample([399])
        for change in (dict(units="D/unit dye"), dict(rights=""), dict(source_id=""),
                       dict(values=np.ones(5)), dict(encoding="linear"),
                       dict(values=np.full((5, 3), -400.))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(curve, **change)

    def test_reject_incompatible_inputs(self):
        with self.assertRaises(ValueError):
            replace(self.pair.negative, sensitivity=self.pair.negative.absorption)
        with self.assertRaises(ValueError):
            replace(self.pair, printer_light=self.pair.print_stock.sensitivity)
        for kwargs in (dict(mode="Stock Native", custom_light=self.cool),
                       dict(mode="Custom Spectral", scene_light=self.cool),
                       dict(mode="unknown", scene_light=self.cool),
                       dict(mode="Balanced", scene_light=light([0, 0, 1, 1, 1])),
                       dict(mode="Stock Native", scene_light=self.cool, capture_filter=self.cool)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.pair.capture(WL, WHITE, **kwargs)
