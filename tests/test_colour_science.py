"""Canonical colour-science contract checks.

These pin the transforms and invariants documented in
docs/COLOUR_MANAGEMENT_CONTRACT.md and docs/CANONICAL_COLOUR_SCIENCE.md:
primaries, white points, transfer/output round trips, signed handling,
Natural v1 display bounds and whole-chain monotonicity/finiteness.

They are numerical checks, not a substitute for a host render or a human
photographic review.
"""

import unittest

import numpy as np

from filmlab import curve, natural, pipeline, spaces, stocks


class TestPrimariesAndMatrices(unittest.TestCase):
    def test_every_space_maps_white_to_its_own_white(self):
        for name, (primaries, white) in spaces.PRIMARIES.items():
            m = spaces.MATRICES[name]
            expected = spaces._xyz_direction(*white) / white[1]
            np.testing.assert_allclose(
                m @ np.ones(3), expected, rtol=0.0, atol=2e-15,
                err_msg=f"{name} white point mismatch",
            )

    def test_round_trip_and_conditioning(self):
        rng = np.random.default_rng(2026)
        rgb = rng.uniform(0.0, 1.0, (256, 3))
        for name in spaces.PRIMARIES:
            back = spaces.to_rec709(spaces.from_rec709(rgb, name), name)
            np.testing.assert_allclose(back, rgb, rtol=0.0, atol=2e-14, err_msg=name)
            self.assertLess(float(np.linalg.cond(spaces.MATRICES[name])), 10.0, name)
            # D65 spaces keep a neutral axis. AP1 is D60; the published
            # five-decimal ACES matrix does not. Its green row sums to
            # 0.99999, so 0.18 moves by about 1.8e-6. That residual is the
            # matrix as shipped, not a failed round trip.
            neutral = np.full((4, 3), 0.18)
            converted = spaces.to_rec709(neutral, name)
            tol = 2e-6 if name == "aces_ap1" else 2e-15
            np.testing.assert_allclose(converted, neutral, rtol=0.0, atol=tol, err_msg=name)

    def test_unknown_space_rejected(self):
        with self.assertRaises(ValueError):
            spaces.to_rec709(np.zeros(3), "rec2020")
        with self.assertRaises(ValueError):
            spaces.from_rec709(np.zeros(3), "rec2020")


class TestOutputRoundTrips(unittest.TestCase):
    def test_nonnegative_round_trip_all_outputs(self):
        values = np.array([0.0, 1e-5, 0.001, 0.18, 0.5, 1.0, 4.0, 10.0])[:, None] * \
            np.array([1.0, 0.7, 0.3])
        for output in pipeline.OUTPUTS:
            for signed in (False, True):
                encoded = pipeline.encode_output(values, output, signed=signed)
                decoded = pipeline.decode_output(encoded, output, signed=signed)
                self.assertTrue(np.all(np.isfinite(encoded)), (output, signed))
                np.testing.assert_allclose(decoded, values, rtol=0.0, atol=1e-12,
                                           err_msg=f"{output} signed={signed}")

    def test_signed_extended_round_trip(self):
        values = np.array([
            [-0.2, -0.01, 0.001],
            [0.18, 0.18, 0.18],
            [4.0, 2.0, 0.5],
            [-1.0, -0.5, -0.2],
        ])
        for output in ("linear", "davinci_intermediate", "acescct"):
            encoded = pipeline.encode_output(values, output, signed=True)
            decoded = pipeline.decode_output(encoded, output, signed=True)
            np.testing.assert_allclose(decoded, values, rtol=0.0, atol=1e-12, err_msg=output)
        # Display encodings are defined non-negative and clamp at encode.
        for output in ("srgb", "rec709_gamma24"):
            encoded = pipeline.encode_output(values, output, signed=True)
            self.assertGreaterEqual(float(np.min(encoded)), 0.0, output)

    def test_unknown_output_rejected(self):
        for fn in (pipeline.encode_output, pipeline.decode_output):
            with self.assertRaises(ValueError):
                fn(np.zeros((2, 2, 3)), "pq")


class TestInputTransfers(unittest.TestCase):
    def test_all_transfers_finite_and_signed_capable(self):
        # Last axis is RGB. A flat code ramp is not a camera-space pixel.
        codes = np.array([-0.1, 0.0, 0.02, 0.18, 0.5, 0.8, 1.0])
        rgb = np.stack([codes, codes * 0.8, codes * 0.4], axis=-1)
        for transfer in pipeline.TRANSFERS:
            unsigned = pipeline.decode_transfer(rgb, transfer)
            signed = pipeline.decode_transfer(rgb, transfer, signed=True)
            self.assertTrue(np.all(np.isfinite(unsigned)), transfer)
            self.assertTrue(np.all(np.isfinite(signed)), transfer)
            self.assertEqual(unsigned.shape, rgb.shape, transfer)
        for transfer in ("srgb", "aces", "davinci_wide", "logc3", "slog3", "redlog3g10"):
            decoded = pipeline.decode_transfer([0.1, 0.1, 0.1], transfer, signed=True)
            self.assertTrue(np.all(np.isfinite(decoded)), transfer)
        self.assertLess(
            float(pipeline.decode_transfer([-0.1, 0.2, 0.8], "davinci_wide", signed=True)[0]),
            0.0,
        )

    def test_camera_space_rejects_a_flat_code_list(self):
        with self.assertRaises(ValueError):
            pipeline.decode_transfer(np.array([0.0, 0.18, 0.5, 1.0]), "logc3")

    def test_unknown_transfer_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.decode_transfer(0.5, "rec2020")


class TestCurvesAndNatural(unittest.TestCase):
    def test_curve_monotone_and_bounded_over_parameters(self):
        x = np.linspace(-16.0, 16.0, 2001)
        rng = np.random.default_rng(709)
        for _ in range(32):
            params = dict(
                speed=float(rng.uniform(-4, 4)),
                gamma=float(rng.uniform(0.05, 0.7)),
                dmin=float(rng.uniform(0.0, 0.3)),
                dmax=float(rng.uniform(1.5, 3.5)),
                toe=float(rng.uniform(0.0, 0.4)),
                shoulder=float(rng.uniform(0.0, 0.4)),
            )
            if params["dmax"] <= params["dmin"]:
                continue
            d = curve.curve(x, **params)
            self.assertTrue(np.all(np.isfinite(d)))
            self.assertTrue(np.all(np.diff(d) >= -1e-12))
            # Softmax sits at most toe*ln(2) above the shoulder. The curve
            # is not strictly capped at dmax once the toe is soft.
            self.assertGreaterEqual(float(d.min()), params["dmin"] - 1e-12)
            ceiling = params["dmax"] + params["toe"] * np.log(2.0) + 1e-9
            self.assertLessEqual(float(d.max()), ceiling)

    def test_natural_display_bounds_neutral_and_signed(self):
        rng = np.random.default_rng(101)
        rgb = rng.uniform(-2.0, 8.0, (4096, 3))
        out = natural.natural_display(rgb)
        self.assertTrue(np.all(np.isfinite(out)))
        self.assertGreaterEqual(float(out.min()), 0.0)
        self.assertLessEqual(float(out.max()), 1.0)
        # Non-positive Rec.709 luminance maps to black.
        self.assertTrue(np.all(natural.natural_display([[-0.2, -0.3, -0.4]]) == 0.0))
        # Neutral tones stay neutral and monotone above the knee.
        ramp = np.geomspace(1e-4, 100.0, 512)
        grey = np.repeat(ramp[:, None], 3, axis=1)
        mapped = natural.natural_display(grey)
        self.assertTrue(np.all(np.diff(mapped[:, 1]) >= 0.0))
        np.testing.assert_array_equal(mapped[:, 0], mapped[:, 1])
        np.testing.assert_array_equal(mapped[:, 1], mapped[:, 2])

    def test_chain_finite_on_extremes_and_monotone_neutral(self):
        stock = stocks.get("vision3_500t@kodak_2383")
        extremes = np.array([[
            [-1.0, 0.0, 16.0],
            [0.0, 0.0, 0.0],
            [64.0, 32.0, 16.0],
            [-0.01, 0.18, 100.0],
        ]])
        for mode in ({}, {"preserve_negatives": True}, {"natural_v1": True}):
            out = pipeline.chain(
                extremes, stock, input_is_linear=True, display=False,
                grain_amount=0, halation_amount=0, **mode,
            )
            self.assertTrue(np.all(np.isfinite(out)), mode)
        ramp = np.linspace(0.0, 1.0, 128)
        grey = np.repeat(ramp[None, :, None], 3, axis=2)
        for mode in ({}, {"preserve_negatives": True}, {"natural_v1": True}):
            out = pipeline.chain(
                grey, stock, input_is_linear=True, display=False,
                grain_amount=0, halation_amount=0, **mode,
            )
            self.assertTrue(np.all(np.isfinite(out)), mode)
            self.assertGreaterEqual(float(np.diff(out[0, :, 1]).min()), -2e-4, mode)

    def test_new_camera_and_output_transfers(self):
        cases = [
            (spaces.linear_to_logc4, spaces.logc4_to_linear, 0.18, 0.2783958365482653, 1e-12),
            (spaces.linear_to_vlog, spaces.vlog_to_linear, 0.18, 0.42331144876013616, 1e-12),
            (spaces.linear_to_flog, spaces.flog_to_linear, 0.18, 0.45931845866162124, 1e-6),
            (spaces.linear_to_flog2, spaces.flog2_to_linear, 0.18, 0.39100724189123004, 1e-6),
            (spaces.linear_to_dlog, spaces.dlog_to_linear, 0.18, 0.3987645561893306, 1e-5),
            (spaces.linear_to_apple_log, spaces.apple_log_to_linear, 0.18, 0.48827245852686763, 1e-12),
            (spaces.linear_to_pq, spaces.pq_to_linear, 100.0, 0.508078421517399, 1e-9),
        ]
        for enc, dec, x_in, expected_enc, tol in cases:
            y = float(enc(x_in))
            self.assertAlmostEqual(y, expected_enc, places=6, msg=enc.__name__)
            x_back = float(dec(y))
            self.assertAlmostEqual(x_back, x_in, delta=tol, msg=dec.__name__)


if __name__ == "__main__":
    unittest.main()
