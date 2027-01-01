"""Numerical contract tests for CHROMA Negative Working Space (FNWS).

Run: python3 -m unittest tests.test_fnws -v
"""

import unittest

import numpy as np

from filmlab import fnws as F
from filmlab import spaces as SP


class FNWSContractTests(unittest.TestCase):
    def test_constants_and_primaries(self):
        self.assertEqual(F.FNWS_PRIMARIES, SP.PRIMARIES["davinci_wide"][0])
        self.assertEqual(F.FNWS_WHITE, SP.PRIMARIES["davinci_wide"][1])
        self.assertEqual(F.FNWS_WHITE, (0.3127, 0.3290))  # D65
        self.assertEqual(F.MIDDLE_GREY, 0.18)
        self.assertEqual(F.TOE, 0.02)

    def test_middle_grey_maps_to_zero_exactly(self):
        self.assertEqual(float(F.fnws_encode(0.18)), 0.0)
        self.assertEqual(float(F.fnws_decode(0.0)), 0.18)
        # One stop either side of middle grey in the log region.
        self.assertEqual(float(F.fnws_encode(0.36)), 1.0)
        self.assertEqual(float(F.fnws_encode(0.09)), -1.0)
        np.testing.assert_allclose(
            F.fnws_decode(np.array([-2.0, -1.0, 0.0, 1.0, 2.0])),
            [0.045, 0.09, 0.18, 0.36, 0.72],
            rtol=1e-14, atol=0.0,
        )

    def test_float32_round_trip_well_conditioned(self):
        # From the linear toe through unity: absolute error <= 1e-6.
        x = np.concatenate([
            np.linspace(-1.0, 0.0, 500),
            np.geomspace(1e-4, 1.0, 2000),
        ])
        encoded32 = F.fnws_encode(x).astype(np.float32)
        decoded = F.fnws_decode(encoded32.astype(np.float64))
        self.assertTrue(np.all(np.isfinite(decoded)))
        err = float(np.max(np.abs(decoded - x)))
        self.assertLessEqual(err, 1e-6, msg=f"max abs error {err}")

        # Scalar float32 input path stays finite.
        self.assertTrue(np.isfinite(F.fnws_encode(np.float32(0.18))))

    def test_float32_round_trip_large_values_relative(self):
        x = np.geomspace(1.0, 1e8, 2000)
        encoded32 = F.fnws_encode(x).astype(np.float32)
        decoded = F.fnws_decode(encoded32.astype(np.float64))
        self.assertTrue(np.all(np.isfinite(decoded)))
        rel = np.abs(decoded - x) / x
        self.assertLessEqual(float(np.max(rel)), 1e-6)

    def test_round_trip_error_helper(self):
        sample = [0.001, 0.02, 0.18, 1.0, 4.0]
        err32 = F.round_trip_error(sample)
        self.assertIsInstance(err32, float)
        self.assertLessEqual(err32, 1e-6)
        self.assertLessEqual(
            F.round_trip_error(np.geomspace(1e-4, 1.0, 500), dtype=np.float64),
            1e-12,
        )

    def test_toe_continuity_value_and_slope(self):
        # Value at the join: both branches agree.
        self.assertEqual(float(F.fnws_encode(F.TOE)), F._TOE_FNWS)
        self.assertAlmostEqual(
            float(F.fnws_encode(F.TOE)), np.log2(F.TOE / F.MIDDLE_GREY), places=14
        )
        self.assertAlmostEqual(
            F._TOE_OFFSET, float(F.fnws_encode(0.0)), places=12
        )
        # Slope at the join: linear toe slope equals log-branch derivative.
        log_slope = 1.0 / (F.TOE * np.log(2.0))
        self.assertAlmostEqual(F._TOE_SLOPE, log_slope, places=10)
        eps = 1e-7 * F.TOE
        left = (F.fnws_encode(F.TOE) - F.fnws_encode(F.TOE - eps)) / eps
        right = (F.fnws_encode(F.TOE + eps) - F.fnws_encode(F.TOE)) / eps
        np.testing.assert_allclose([left, right], F._TOE_SLOPE, rtol=1e-4, atol=0.0)
        # No jump across the boundary on a fine scan.
        scan = F.TOE + np.linspace(-1e-5, 1e-5, 201)
        ys = F.fnws_encode(scan)
        self.assertTrue(np.all(np.diff(ys) > 0.0))
        # No jump: local increments stay close to slope * step on both sides
        # (the 5e-4 log-branch curvature over the ±1e-5 scan is expected).
        np.testing.assert_allclose(
            np.diff(ys), F._TOE_SLOPE * np.diff(scan), rtol=1e-3, atol=0.0
        )

        # Decode: value and reciprocal slope match at the same join.
        self.assertEqual(float(F.fnws_decode(F._TOE_FNWS)), F.TOE)
        dec_slope = F.TOE * np.log(2.0)
        eps_y = 1e-6
        dleft = (F.fnws_decode(F._TOE_FNWS) - F.fnws_decode(F._TOE_FNWS - eps_y)) / eps_y
        dright = (F.fnws_decode(F._TOE_FNWS + eps_y) - F.fnws_decode(F._TOE_FNWS)) / eps_y
        np.testing.assert_allclose([dleft, dright], dec_slope, rtol=1e-4, atol=0.0)

    def test_monotonic_encode_and_decode(self):
        for x in (
            np.linspace(-2.0, 2.0, 4001),
            np.geomspace(1e-12, 1e6, 3000),
        ):
            ys = F.fnws_encode(x)
            self.assertTrue(np.all(np.diff(ys) > 0.0))
        y = np.linspace(-50.0, 50.0, 2001)
        xs = F.fnws_decode(y)
        self.assertTrue(np.all(np.diff(xs) > 0.0))

    def test_finite_at_zero_negative_large_and_small(self):
        xs = np.array([
            0.0, -0.0, -1e12, -1.0, -1e-12, 1e-300, 1e-12,
            F.TOE, 0.1, 1.0, 1e6, 1e12, 1e30,
        ])
        encoded = F.fnws_encode(xs)
        self.assertTrue(np.all(np.isfinite(encoded)))
        self.assertTrue(np.all(np.isfinite(F.fnws_decode(encoded))))

        y = np.array([-1000.0, -100.0, -10.0, -4.0, 0.0, 10.0, 100.0, 1000.0])
        decoded = F.fnws_decode(y)
        self.assertTrue(np.all(np.isfinite(decoded)))
        self.assertFalse(np.any(np.isnan(decoded)))

        # Black is finite (no -infinity); value matches the toe offset.
        self.assertTrue(np.isfinite(float(F.fnws_encode(0.0))))
        self.assertLess(float(F.fnws_encode(0.0)), F._TOE_FNWS)

        # Huge values invert within relative tolerance; tiny toe values only
        # need absolute tolerance (the linear toe has a finite resolution
        # floor, so values far below it collide with zero).
        probe = np.array([1e-12, F.TOE, 0.18, 1e6, 1e12, 1e30])
        np.testing.assert_allclose(
            F.fnws_decode(F.fnws_encode(probe)), probe, rtol=1e-12, atol=1e-15
        )

    def test_signed_and_negative_coordinates_preserved(self):
        xs = np.array([-100.0, -1.0, -0.1, -0.001])
        ys = F.fnws_encode(xs)
        self.assertTrue(np.all(np.isfinite(ys)))
        self.assertTrue(np.all(ys < float(F.fnws_encode(0.0))))
        self.assertTrue(np.all(ys < 0.0))
        self.assertTrue(np.all(np.diff(ys) > 0.0))
        np.testing.assert_allclose(
            F.fnws_decode(ys), xs, rtol=1e-12, atol=1e-12
        )

    def test_neutral_preservation(self):
        greys = np.array([-0.1, 0.0, 0.005, 0.02, 0.18, 1.0, 4.0])
        rgb = np.repeat(greys[:, None], 3, axis=1)
        encoded = F.fnws_encode(rgb)
        self.assertEqual(float(np.ptp(encoded, axis=1).max()), 0.0)
        decoded = F.fnws_decode(encoded)
        self.assertEqual(float(np.ptp(decoded, axis=1).max()), 0.0)
        np.testing.assert_allclose(decoded, rgb, rtol=1e-12, atol=1e-15)

        # Neutral in Rec.709 stays neutral through the primaries conversion.
        grey = np.array([0.18, 0.18, 0.18])
        dwg = SP.from_rec709(grey, "davinci_wide")
        np.testing.assert_allclose(dwg, grey, rtol=0.0, atol=1e-15)
        np.testing.assert_allclose(
            F.fnws_from_rec709_linear(grey), 0.0, rtol=0.0, atol=1e-14
        )

    def test_rec709_round_trip(self):
        rng = np.random.default_rng(5219)
        rgb = rng.uniform(-0.2, 4.0, (512, 3))
        encoded = F.fnws_from_rec709_linear(rgb)
        self.assertEqual(encoded.shape, rgb.shape)
        self.assertTrue(np.all(np.isfinite(encoded)))
        back = F.fnws_to_rec709_linear(encoded)
        np.testing.assert_allclose(back, rgb, rtol=0.0, atol=1e-12)

    def test_shapes_and_reversibility(self):
        for shape in ((), (3,), (2, 4, 3)):
            x = np.full(shape, 0.18)
            y = F.fnws_encode(x)
            self.assertEqual(y.shape, shape)
            np.testing.assert_allclose(F.fnws_decode(y), x, rtol=0.0, atol=1e-15)

    def test_add_stops_semantics(self):
        # Decoded result must remain in the log region for exact stop scaling.
        x = np.array([0.09, 0.18, 0.5, 1.0, 4.0])
        y = F.fnws_encode(x)
        y1 = F.fnws_add_stops(y, 1.0)
        np.testing.assert_array_equal(y1, y + 1.0)
        np.testing.assert_allclose(
            F.fnws_decode(y1), 2.0 * x, rtol=1e-14, atol=0.0
        )
        np.testing.assert_allclose(
            F.fnws_decode(F.fnws_add_stops(y, -2.0)), x / 4.0, rtol=1e-14, atol=0.0
        )
        # Toe region stays finite under additive stops.
        toe_y = F.fnws_encode(np.array([0.0, 0.01]))
        self.assertTrue(np.all(np.isfinite(F.fnws_decode(F.fnws_add_stops(toe_y, 1.0)))))

    def test_contrast_semantics(self):
        y = np.array([-4.0, -1.0, 0.0, 1.0, 3.0])
        np.testing.assert_array_equal(F.fnws_contrast(y, 1.0), y)
        np.testing.assert_allclose(F.fnws_contrast(y, 2.0), 2.0 * y)
        out = F.fnws_contrast(y, 1.5, pivot=1.0)
        np.testing.assert_allclose(out, 1.0 + (y - 1.0) * 1.5)
        self.assertEqual(float(F.fnws_contrast(1.0, 1.5, pivot=1.0)), 1.0)
        # Slope around the pivot scales by gamma.
        self.assertAlmostEqual(
            float(np.diff(F.fnws_contrast(np.array([0.0, 1.0]), 1.7, pivot=0.0))[0]),
            1.7,
        )

    def test_density_identity_zero_and_odd(self):
        y = np.array([-6.0, -3.0, -1.0, -0.1, 0.0, 0.1, 1.0, 3.0, 6.0])
        np.testing.assert_array_equal(F.fnws_density(y, 0.0), y)
        for amount in (-0.9, -0.5, -0.1, 0.0, 0.1, 0.5, 1.0, 4.0):
            out = F.fnws_density(y, amount)
            self.assertEqual(float(F.fnws_density(0.0, amount)), 0.0)
            np.testing.assert_allclose(
                F.fnws_density(-y, amount), -out, rtol=0.0, atol=1e-14
            )
            self.assertTrue(np.all(np.isfinite(out)))

    def test_density_monotonic_and_smooth_at_identity(self):
        y = np.linspace(-6.0, 6.0, 1201)
        for amount in (-0.9, -0.5, -0.1, 0.0, 0.1, 0.5, 1.0, 4.0):
            out = F.fnws_density(y, amount)
            self.assertTrue(np.all(np.diff(out) > 0.0), msg=f"non-monotonic amount={amount}")
        # Continuous through identity as amount -> 0 from either side.
        probe = np.array([-2.0, -0.5, 0.0, 0.5, 2.0])
        for amount in (1e-6, -1e-6):
            np.testing.assert_allclose(
                F.fnws_density(probe, amount), probe, rtol=0.0, atol=1e-11
            )

    def test_density_rejects_invalid_amount(self):
        y = np.array([-1.0, 0.0, 1.0])
        for amount in (-1.0, -1.0001, -2.0, np.nan, np.inf, -np.inf):
            with self.assertRaises(ValueError, msg=f"amount={amount!r}"):
                F.fnws_density(y, amount)

    def test_density_no_nan_realistic(self):
        y = np.linspace(-12.0, 12.0, 1001)
        for amount in (-0.99, -0.75, -0.5, 0.0, 0.25, 1.0, 2.0, 8.0):
            out = F.fnws_density(y, amount)
            self.assertTrue(np.all(np.isfinite(out)), msg=f"non-finite amount={amount}")
            self.assertFalse(np.any(np.isnan(out)))


if __name__ == "__main__":
    unittest.main()
