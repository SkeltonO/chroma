import os
import tempfile
import unittest

import numpy as np

from filmlab import curve, dctl, png, pipeline, stocks

NEUTRAL = {
    "label": "neutral",
    "neg": dict(speed=-5.0, gamma=0.18, dmin=0.20, dmax=2.60, toe=0.15, shoulder=0.20),
    "prt": dict(gamma=0.40, dmin=0.06, dmax=3.00, toe=0.05, shoulder=0.08),
    "print_density": 0.76,
    "crosstalk": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
    "halation": 0.0,
    "grain": 0.0,
    "speed_balance": (0.0, 0.0, 0.0),
}


class TestCurve(unittest.TestCase):
    def test_monotone(self):
        x = np.linspace(-14, 14, 4001)
        rng = np.random.default_rng(7)
        for _ in range(50):
            params = dict(
                speed=rng.uniform(-3, 3),
                gamma=rng.uniform(0.05, 0.6),
                dmin=rng.uniform(0.0, 0.4),
                dmax=rng.uniform(1.5, 3.5),
                toe=rng.uniform(0.0, 0.4),
                shoulder=rng.uniform(0.0, 0.4),
            )
            if params["dmax"] <= params["dmin"]:
                continue
            d = curve.curve(x, **params)
            self.assertTrue(np.all(np.diff(d) >= -1e-12), params)

    def test_bounded(self):
        x = np.linspace(-20, 20, 2001)
        params = dict(speed=-5.0, gamma=0.18, dmin=0.2, dmax=2.6, toe=0.15, shoulder=0.2)
        d = curve.curve(x, **params)
        self.assertGreaterEqual(d.min(), 0.2 - 1e-9)
        self.assertLessEqual(d.max(), 2.6 + 1e-9)


class TestPipeline(unittest.TestCase):
    def test_neutral_stays_neutral(self):
        for v in (0.02, 0.18, 0.5):
            grey = np.full((4, 4, 3), v, dtype=np.float32)
            out = pipeline.chain(grey, NEUTRAL)
            channels = out.reshape(-1, 3).mean(axis=0)
            self.assertLess(np.ptp(channels), 2e-3, f"cast at {v}: {channels}")
            self.assertGreater(out.mean(), 0.0)

    def test_tone_is_monotone(self):
        # halation is a spatial effect, so it is off here: this checks the tone chain
        ramp = np.linspace(0, 1, 256, dtype=np.float32)
        img = np.repeat(ramp[:, None, None], 3, axis=2)
        out = pipeline.chain(img, stocks.get("portra400"), halation_amount=0, grain_amount=0).reshape(-1, 3)
        self.assertTrue(np.all(np.diff(out[:, 1]) >= -1e-6))

    def test_in_range_and_finite(self):
        img = np.random.default_rng(3).random((32, 32, 3)).astype(np.float32)
        out = pipeline.chain(img, stocks.get("ektar100"))
        self.assertTrue(np.all(np.isfinite(out)))
        self.assertGreaterEqual(out.min(), 0.0)
        self.assertLessEqual(out.max(), 1.0)

    def test_deterministic_without_grain(self):
        img = np.random.default_rng(5).random((16, 16, 3)).astype(np.float32)
        a = pipeline.chain(img, stocks.get("portra400"), grain_amount=0)
        b = pipeline.chain(img, stocks.get("portra400"), grain_amount=0)
        self.assertTrue(np.array_equal(a, b))

    def test_grain_changes_pixels(self):
        img = np.full((64, 64, 3), 0.4, dtype=np.float32)
        a = pipeline.chain(img, stocks.get("hp5"), grain_amount=0)
        b = pipeline.chain(img, stocks.get("hp5"), grain_amount=1.0)
        self.assertGreater(np.abs(a - b).mean(), 1e-4)

    def test_monochrome_is_grey(self):
        img = np.stack([
            np.linspace(0.1, 0.9, 64), np.linspace(0.2, 0.8, 64), np.linspace(0.3, 0.7, 64)
        ], axis=1)[None, ...].astype(np.float32)
        out = pipeline.chain(img, stocks.get("hp5"), grain_amount=0)
        self.assertLess(np.abs(out[..., 0] - out[..., 2]).max(), 2e-3)


class TestPng(unittest.TestCase):
    def test_roundtrip_8bit(self):
        img = (np.random.default_rng(2).random((7, 5, 3)) * 255).round().astype(np.uint8)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.png")
            png.write(path, img)
            back = png.read(path)
        self.assertEqual(back.shape, img.shape)
        self.assertLess(np.abs(back * 255 - img).max(), 1.0)

    def test_roundtrip_16bit(self):
        img = np.random.default_rng(4).random((6, 4, 3)).astype(np.float32)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "b.png")
            png.write(path, img)
            back = png.read(path)
        self.assertLess(np.abs(back - img).max(), 1.0 / 65535)


class TestDctl(unittest.TestCase):
    def test_builds_all_stocks(self):
        for name in stocks.STOCKS:
            text = dctl.build(name)
            self.assertIn("transform(int p_Width", text)
            self.assertNotIn("nan", text.lower())
            self.assertIn(stocks.get(name)["label"], text)


if __name__ == "__main__":
    unittest.main()
