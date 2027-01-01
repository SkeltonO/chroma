"""Saturation audit for CHROMA.

Validates every saturation-related operator for:
- Neutral-axis stability (grey stays grey)
- Luminance preservation (no brightness inflation)
- Hue continuity (hue doesn't flip at extreme settings)
- Gamut-boundary behavior (no neon clipping artifacts)

FL_Saturation MODE 0 (additive: p + amp*(p - y)) is legacy additive-style
saturation. It preserves linear luminance but can change perceived hue.
MODE 2 (perceptual: y + (p - y)*k) is luminance-preserving and is the
recommended mode for new work. MODE 0 is preserved unchanged for backward
compatibility with existing grades.
"""

import tempfile
import unittest

import numpy as np


def _oklab_from_rgb(r, g, b):
    """Float64 OkLab approximation matching the DCTL."""
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    l_, m_, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    return L, a, bb


def _rgb_from_oklab(L, a, bb):
    l_ = L + 0.3963377774 * a + 0.2158037573 * bb
    m_ = L - 0.1055613458 * a - 0.0638541728 * bb
    s_ = L - 0.0894841775 * a - 1.2914855480 * bb
    l = l_ ** 3
    m = m_ ** 3
    s = s_ ** 3
    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return r, g, b


def saturation_mode0(rgb, amount):
    """Replicate FL_Saturation.dctl MODE 0 (additive)."""
    y = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    return rgb + amount * (rgb - y[..., None])


def saturation_mode2(rgb, amount):
    """Replicate FL_Saturation.dctl MODE 2 (perceptual/luminance-preserving)."""
    y = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    k = 1.0 + amount * (0.5 + y / (np.maximum(y, 0.0) + 0.18))
    k = np.maximum(k, 0.0)
    return y[..., None] + (rgb - y[..., None]) * k[..., None]


def hue(rgb):
    L, a, bb = _oklab_from_rgb(rgb[..., 0], rgb[..., 1], rgb[..., 2])
    h = np.degrees(np.arctan2(bb, a))
    return np.where(h < 0, h + 360.0, h)


class TestSaturationNeutral(unittest.TestCase):
    """Neutral pixels must stay neutral under all saturation modes."""

    def test_mode0_neutral_stays_neutral(self):
        grey = np.array([[[0.18, 0.18, 0.18]]])
        for amt in (-1.0, -0.5, 0.0, 0.5, 1.0):
            out = saturation_mode0(grey, amt)
            np.testing.assert_allclose(out, grey, atol=1e-12,
                                       err_msg=f"MODE0 amount={amt} breaks neutral")

    def test_mode2_neutral_stays_neutral(self):
        grey = np.array([[[0.18, 0.18, 0.18]]])
        for amt in (-1.0, -0.5, 0.0, 0.5, 1.0):
            out = saturation_mode2(grey, amt)
            np.testing.assert_allclose(out, grey, atol=1e-12,
                                       err_msg=f"MODE2 amount={amt} breaks neutral")


class TestSaturationLuminance(unittest.TestCase):
    """Luminance preservation: weighted average of output channels == input luma."""

    def test_mode2_luminance_preserved(self):
        rng = np.random.default_rng(7)
        rgb = rng.uniform(0.0, 1.0, (64, 3))
        y_in = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
        for amt in (-1.0, -0.5, 0.5, 1.0):
            out = saturation_mode2(rgb, amt)
            y_out = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
            np.testing.assert_allclose(y_out, y_in, atol=1e-10,
                                       err_msg=f"MODE2 amount={amt} changes luminance")

    def test_compiled_saturation_modes(self):
        from filmlab import dctl_precision
        from tests.test_precision_dctls import make_shader, params_of, run_shader

        source = dctl_precision.build("Saturation")
        order = [(p["name"], float(p["default"].rstrip("f")), p["kind"])
                 for p in params_of(source)]
        rgb = np.array([[0.9, 0.1, 0.9], [-1, 0, 2], [16, -4, 32], [0.18]*3])
        cases = [dict(AMOUNT=amount, HUE_RANGE=180, **mode)
                 for amount in (-1, 0.5, 1)
                 for mode in ({}, {"MODE": 0}, {"MODE": 1}, {"MODE": 2})]
        with tempfile.TemporaryDirectory() as tmp:
            exe = make_shader(source, tmp, "saturation")
            outputs = run_shader(exe, [dict(p, _order=order) for p in cases], rgb)
        for params, output in zip(cases, outputs):
            expected = dctl_precision.reference("Saturation", rgb, params)
            np.testing.assert_allclose(output, expected, rtol=2e-6, atol=5e-6,
                                       err_msg=str(params))

    def test_mode0_luminance_preserved(self):
        # Chroma offsets sum to zero under the Rec.709 luma weights.
        rgb = np.array([[0.9, 0.1, 0.9], [-1, 0, 2], [16, -4, 32]])
        weights = np.array([0.2126, 0.7152, 0.0722])
        for amount in (-1, -0.5, 0.5, 1):
            out = saturation_mode0(rgb, amount)
            np.testing.assert_allclose(out @ weights, rgb @ weights, atol=1e-12, rtol=0)

    def test_signed_oklab_roundtrip(self):
        rgb = np.array([[-1, -0.2, -0.01], [0, 0, 0], [16, -4, 32]])
        lab = _oklab_from_rgb(*rgb.T)
        np.testing.assert_allclose(np.array(_rgb_from_oklab(*lab)).T, rgb, atol=5e-6)

    def test_mode0_hue_shift_on_saturated(self):
        """MODE 0 additive saturation can shift hue on saturated colors."""
        rgb = np.array([[[0.9, 0.2, 0.2]]])  # saturated red
        h_in = hue(rgb)
        out = saturation_mode0(rgb, 1.0)
        h_out = hue(out)
        delta = abs(((h_out - h_in + 180) % 360) - 180)
        self.assertGreater(delta, 1.0,
                           "MODE 0 should shift hue on saturated red")


class TestSaturationHue(unittest.TestCase):
    """Hue continuity: hue angle must not flip or jump at extreme settings."""

    def test_mode2_hue_continuous(self):
        """MODE 2 preserves hue on well-behaved in-gamut colors with meaningful chroma."""
        # Use moderate, well-behaved in-gamut colors across the hue wheel
        hues = np.linspace(0, 360, 25, endpoint=False)
        rgb = np.zeros((len(hues), 3))
        for i, h in enumerate(hues):
            L, a, bb = 0.4, 0.25 * np.cos(np.radians(h)), 0.25 * np.sin(np.radians(h))
            r, g, b = _rgb_from_oklab(L, a, bb)
            rgb[i] = np.clip([r, g, b], 0, 1)
        h_in = hue(rgb)
        # Only check hue continuity where chroma is meaningful (avoid grey axis,
        # where hue is inherently unstable under any desaturation).
        chroma_in = np.sqrt(((rgb - (0.2126*rgb[...,0]+0.7152*rgb[...,1]+0.0722*rgb[...,2])[...,None])**2).sum(axis=-1))
        meaningful = chroma_in > 0.15
        for amt in (-0.5, 0.5):
            out = saturation_mode2(rgb, amt)
            h_out = hue(out)
            delta = np.abs(((h_out - h_in + 180) % 360) - 180)
            self.assertTrue(np.all(delta[meaningful] < 15.0),
                            f"MODE2 amount={amt} hue shift too large: max {delta[meaningful].max():.1f} deg")


class TestEngineSaturation(unittest.TestCase):
    """The Python engine's saturation parameter (dye crosstalk mixing)."""

    def test_engine_saturation_preserves_neutral(self):
        from filmlab import pipeline, stocks
        stock = stocks.get("vision3_500t")
        grey = np.full((4, 4, 3), 0.18)
        for sat in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0):
            out = pipeline.chain(grey, stock, saturation=sat, amount=1.0, display=True)
            # Neutral should remain approximately neutral
            r, g, b = out[0, 0]
            self.assertLess(abs(r - g), 0.02, f"sat={sat} R-G={r-g:.4f}")
            self.assertLess(abs(g - b), 0.02, f"sat={sat} G-B={g-b:.4f}")
            self.assertTrue(np.all(np.isfinite(out)), f"sat={sat} non-finite")

    def test_engine_saturation_range(self):
        from filmlab import pipeline, stocks
        stock = stocks.get("portra400")
        rgb = np.full((4, 4, 3), 0.5)
        outs = []
        for sat in (0.0, 1.0, 3.0):
            out = pipeline.chain(rgb, stock, saturation=sat, amount=1.0, display=True)
            outs.append(out[0, 0])
        # Different saturation values should produce different results
        self.assertFalse(np.allclose(outs[0], outs[2], atol=1e-4),
                         "saturation 0 and 3 should differ")


if __name__ == "__main__":
    unittest.main()
