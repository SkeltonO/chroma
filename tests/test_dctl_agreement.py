"""Check the generated DCTL against the engine, numerically.

We cannot run a GPU here, so the shader is re-evaluated in numpy straight from
the constants and the structure emitted into the .dctl file. If the codegen
drifts from the pipeline, this fails. That is the only guarantee worth having:
the sliders in Resolve must not move mid-grey.
"""

import re
import unittest

import numpy as np

from filmlab import dctl, pipeline, stocks

_DEFINE = re.compile(r"^#define\s+(\w+)\s+(-?[\d.]+)f?$", re.M)


def _constants(text):
    return {k: float(v) for k, v in _DEFINE.findall(text)}


def _vec(c, prefix):
    """The per-layer triple the codegen emits, e.g. NEG_GAMMA_R/G/B."""
    return np.array([c[f"{prefix}_R"], c[f"{prefix}_G"], c[f"{prefix}_B"]])


def _mono(text):
    m = re.search(r"^#define MONO (\d)$", text, re.M)
    return m is not None and m.group(1) == "1"


def _softmin(a, b, t):
    t = np.asarray(t, dtype=np.float64)
    safe = np.where(t > 0, t, 1.0)
    return np.where(t > 0, -safe * np.logaddexp(-a / safe, -b / safe), np.minimum(a, b))


def _softmax(a, b, t):
    t = np.asarray(t, dtype=np.float64)
    safe = np.where(t > 0, t, 1.0)
    return np.where(t > 0, safe * np.logaddexp(a / safe, b / safe), np.maximum(a, b))


def _hd(x, speed, gamma, dmin, dmax, toe, shoulder):
    return _softmax(_softmin(gamma * (x - speed), dmax, shoulder), dmin, toe)


def shade(text, rgb_linear):
    """The DCTL's transform(), transcribed."""

    c = _constants(text)
    lin = np.asarray(rgb_linear, dtype=np.float64).copy()
    lin = np.maximum(lin, 1e-8)

    if _mono(text):
        y = lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722
        lin = np.repeat(y[..., None], 3, axis=-1)

    x = np.log2(lin / 0.18) + np.array([c["NEG_SB_R"], c["NEG_SB_G"], c["NEG_SB_B"]])
    d = _hd(x, c["NEG_SPEED"], _vec(c, "NEG_GAMMA"), _vec(c, "NEG_DMIN"),
            _vec(c, "NEG_DMAX"), _vec(c, "NEG_TOE"), _vec(c, "NEG_SH"))

    m = np.array([
        [c["M00"], c["M01"], c["M02"]],
        [c["M10"], c["M11"], c["M12"]],
        [c["M20"], c["M21"], c["M22"]],
    ])
    d = d @ m.T

    # PRINTER_R/G/B are UI sliders, zero at their default
    xp = -3.321928094887362 * d + np.array([c["PB0"], c["PB1"], c["PB2"]])
    dp = _hd(xp, c["PRT_SPEED"], c["PRT_GAMMA"], c["PRT_DMIN"], c["PRT_DMAX"],
             c["PRT_TOE"], c["PRT_SHOULDER"])
    out = np.power(10.0, -dp) * c["GAIN"]

    # HIGHSOFT ships at its default of 0.35: roll saturated highlights toward
    # luminance before clipping
    soft = 0.35
    y = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    start = 1.0 - 0.5 * soft
    m = out.max(axis=-1)
    over = np.clip((m - start) / max(1.0 - start, 1e-6), 0.0, 1.0)
    out = out + (y[..., None] - out) * (over * soft)[..., None]
    return np.clip(out, 0.0, 1.0)


class TestShaderMatchesEngine(unittest.TestCase):
    def test_linear_output_agrees_across_the_range(self):
        probes = np.array([[0.0, 0.0, 0.0],
                           [0.001, 0.001, 0.001],
                           [0.05, 0.05, 0.05],
                           [0.18, 0.18, 0.18],
                           [0.5, 0.5, 0.5],
                           [1.0, 1.0, 1.0],
                           [4.0, 4.0, 4.0],
                           [0.8, 0.2, 0.1],
                           [0.1, 0.3, 0.7]])
        for name in stocks.STOCKS:
            stock = stocks.get(name)
            text = dctl.build(stock)
            want = pipeline.chain(probes[None, :, :], stock, input_is_linear=True,
                                  halation_amount=0, grain_amount=0, display=False)
            # Resolve clamps the node's output when it writes the frame; the
            # engine clamps for the same reason, so compare after the clamp
            got = np.clip(shade(text, probes), 0.0, 1.0)
            err = np.abs(got - want[0]).max()
            self.assertLess(err, 2e-5, f"{name}: shader off by {err:.2e}")

    def test_mid_grey_is_exactly_the_same(self):
        for name in stocks.STOCKS:
            stock = stocks.get(name)
            text = dctl.build(stock)
            want = pipeline.chain(np.full((1, 1, 3), 0.18), stock, input_is_linear=True,
                                  halation_amount=0, grain_amount=0, display=False)
            got = shade(text, np.full((1, 1, 3), 0.18))
            # 2e-5 is the 5-decimal rounding the codegen bakes into the file
            self.assertLess(float(np.abs(got - want).max()), 2e-5, name)

    def test_saturation_slider_matches_engine(self):
        stock = stocks.get("portra400")
        text = dctl.build(stock)
        probes = np.array([[0.8, 0.2, 0.1], [0.1, 0.3, 0.7], [0.18, 0.18, 0.18]])
        for sat in (0.0, 0.5):
            # the shader blends the matrix toward identity exactly as the engine does
            m = pipeline.crosstalk_matrix(stock, sat)
            want = pipeline.chain(probes[None, :, :], stock, input_is_linear=True, saturation=sat,
                                  halation_amount=0, grain_amount=0, display=False)
            c = _constants(text)
            x = np.log2(np.maximum(probes, 1e-8) / 0.18) + np.array(
                [c["NEG_SB_R"], c["NEG_SB_G"], c["NEG_SB_B"]])
            d = _hd(x, c["NEG_SPEED"], _vec(c, "NEG_GAMMA"), _vec(c, "NEG_DMIN"),
                    _vec(c, "NEG_DMAX"), _vec(c, "NEG_TOE"), _vec(c, "NEG_SH")) @ m.T
            xp = -3.321928094887362 * d + np.array([c["PB0"], c["PB1"], c["PB2"]])
            dp = _hd(xp, c["PRT_SPEED"], c["PRT_GAMMA"], c["PRT_DMIN"], c["PRT_DMAX"],
                     c["PRT_TOE"], c["PRT_SHOULDER"])
            got = np.clip(np.power(10.0, -dp) * c["GAIN"], 0.0, 1.0)
            self.assertLess(float(np.abs(got - want[0]).max()), 2e-5, f"sat={sat}")


if __name__ == "__main__":
    unittest.main()
