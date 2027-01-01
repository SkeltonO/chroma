import tempfile
import unittest
import numpy as np

from filmlab import dctl_two_strip as two
from tests.test_precision_dctls import make_shader, params_of, run_shader


class TwoStripTests(unittest.TestCase):
    def test_ui_and_resolve_hygiene(self):
        src = two.build()
        self.assertIn("__DEVICE__ float3 transform(", src)
        self.assertNotRegex(src, r"\b_(?:fabsf|cbrtf)\b")
        for line in src.splitlines():
            if line.startswith("DEFINE_UI_PARAMS("):
                self.assertEqual(line.count(","), 6, line)
                self.assertNotRegex(line.split(",")[1], r"[()]", line)
        # Ensure UI names are never referenced inside helper functions.
        helper_part = src.split("__DEVICE__ float3 transform(")[0]
        helper_code = helper_part.split("__DEVICE__ float fl_2strip_relief")[1]
        for p in params_of(src):
            self.assertNotIn(p["name"], helper_code)

    def test_shader_matches_reference_and_physics(self):
        src = two.build()
        order = [(p["name"], float(p["default"].rstrip("f")), p["kind"]) for p in params_of(src)]
        rng = np.random.default_rng(1928)
        grid = np.vstack([
            np.array([[0.18, 0.18, 0.18], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0],
                      [0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [4.0, 0.18, 0.02], [-0.2, 0.5, 1.2]]),
            rng.uniform(-0.1, 3.0, (120, 3)),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            exe = make_shader(src, tmp, "two_strip")

            def render(pts, **kw):
                return run_shader(exe, [dict(kw, _order=order)], pts)[0]

            # Exact identity at AMOUNT=0.
            np.testing.assert_allclose(render(grid, AMOUNT=0.0), grid, rtol=1e-6, atol=1e-6)

            # Match Python reference across defaults and edited controls.
            for kw in (
                {},
                dict(EXPOSURE=0.7, CONTRAST=1.25, BALANCE=-0.4, DYE_STRENGTH=1.2, AMOUNT=0.85),
                dict(EXPOSURE=-0.6, CONTRAST=0.75, BALANCE=0.5, DYE_STRENGTH=0.0, PRESERVE_NEGATIVES=1),
            ):
                got = render(grid, **kw)
                exp = two.reference(
                    grid,
                    exposure=kw.get("EXPOSURE", 0.0),
                    contrast=kw.get("CONTRAST", 1.0),
                    balance=kw.get("BALANCE", 0.0),
                    dye_strength=kw.get("DYE_STRENGTH", 1.0),
                    amount=kw.get("AMOUNT", 1.0),
                    preserve_negatives=kw.get("PRESERVE_NEGATIVES", 0),
                )
                np.testing.assert_allclose(got, exp, atol=1e-5, rtol=1e-5)

            # Achromatic preservation at middle grey and across neutral ramp.
            ramp = np.repeat(np.array([0.02, 0.05, 0.18, 0.5, 1.0])[:, None], 3, axis=1)
            out_ramp = render(ramp)
            np.testing.assert_allclose(out_ramp[:, 0], out_ramp[:, 1], atol=1e-6)
            np.testing.assert_allclose(out_ramp[:, 1], out_ramp[:, 2], atol=1e-6)
            np.testing.assert_allclose(out_ramp[2], [0.18, 0.18, 0.18], atol=1e-5)

            # Two-colour signature: pure blue shifts strongly toward cyan/green (B < ~G*1.3, R suppressed).
            blue_out = render(np.array([[0.0, 0.0, 0.8]]))[0]
            self.assertLess(blue_out[0], blue_out[1])
            self.assertGreater(blue_out[1], 0.05)

            # Pure red yields vermilion (R >> G >= B).
            red_out = render(np.array([[0.8, 0.0, 0.0]]))[0]
            self.assertGreater(red_out[0], red_out[1] * 2.0)

            # Zero dye separation collapses to neutral monochrome density.
            mono = render(np.array([[0.8, 0.1, 0.05], [0.05, 0.7, 0.2]]), DYE_STRENGTH=0.0)
            np.testing.assert_allclose(mono[:, 0], mono[:, 1], atol=1e-6)
            np.testing.assert_allclose(mono[:, 1], mono[:, 2], atol=1e-6)
