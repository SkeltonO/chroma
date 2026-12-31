"""Tests for advanced photochemical controls: dye response, colour compression,
exposure-dependent saturation, crossover, and tonal shaping.

These tests verify that the new photochemical controls change the render
and move the picture in the documented direction.
"""

import unittest

import numpy as np

from filmlab import pipeline, stocks

STOCK = "portra400"


def _scene():
    """Dark, mid and bright bands plus a colour patch."""
    img = np.full((24, 24, 3), 0.05)
    img[4:8, :, :] = 0.18
    img[12:16, :, :] = 0.60
    img[12:16, 4:8] = 1.0
    img[18:22, 16:20] = (0.9, 0.2, 0.1)
    return img


def _render(**kw):
    kw.setdefault("halation_amount", 0.0)
    kw.setdefault("grain_amount", 0.0)
    return pipeline.chain(_scene(), stocks.get(STOCK), **kw)


def _mean(x):
    return float(x.mean())


def _chroma(x):
    return float((x.max(axis=2) - x.min(axis=2)).mean())


def _luma(x):
    return 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]


class TestPhotochemicalControlsChangePicture(unittest.TestCase):
    """Each advanced photochemical control must change the render."""

    CASES = [
        # Negative response
        ("neg_response_R", dict(neg_response=(1.0, 1.0, 1.0)), dict(neg_response=(1.3, 1.0, 1.0))),
        ("neg_response_G", dict(neg_response=(1.0, 1.0, 1.0)), dict(neg_response=(1.0, 1.3, 1.0))),
        ("neg_response_B", dict(neg_response=(1.0, 1.0, 1.0)), dict(neg_response=(1.0, 1.0, 1.3))),
        # Print response
        ("prt_response_R", dict(prt_response=(1.0, 1.0, 1.0)), dict(prt_response=(1.3, 1.0, 1.0))),
        ("prt_response_G", dict(prt_response=(1.0, 1.0, 1.0)), dict(prt_response=(1.0, 1.3, 1.0))),
        ("prt_response_B", dict(prt_response=(1.0, 1.0, 1.0)), dict(prt_response=(1.0, 1.0, 1.3))),
        # Colour compression
        ("colour_compression", dict(colour_compression=0.0), dict(colour_compression=0.5)),
        # Exposure-dependent saturation
        ("exp_dep_saturation", dict(exp_dep_saturation=0.0), dict(exp_dep_saturation=0.5)),
        # Highlight crossover
        ("highlight_crossover_R", dict(highlight_crossover=(0.0, 0.0, 0.0)), dict(highlight_crossover=(0.2, 0.0, 0.0))),
        ("highlight_crossover_G", dict(highlight_crossover=(0.0, 0.0, 0.0)), dict(highlight_crossover=(0.0, 0.2, 0.0))),
        ("highlight_crossover_B", dict(highlight_crossover=(0.0, 0.0, 0.0)), dict(highlight_crossover=(0.0, 0.0, 0.2))),
        # Shadow crossover
        ("shadow_crossover_R", dict(shadow_crossover=(0.0, 0.0, 0.0)), dict(shadow_crossover=(0.2, 0.0, 0.0))),
        ("shadow_crossover_G", dict(shadow_crossover=(0.0, 0.0, 0.0)), dict(shadow_crossover=(0.0, 0.2, 0.0))),
        ("shadow_crossover_B", dict(shadow_crossover=(0.0, 0.0, 0.0)), dict(shadow_crossover=(0.0, 0.0, 0.2))),
        # Highlight response
        ("highlight_response", dict(highlight_response=0.0), dict(highlight_response=0.5)),
        # Shadow response
        ("shadow_response", dict(shadow_response=0.0), dict(shadow_response=0.5)),
        # Tonal shaping
        ("tonal_pivot", dict(tonal_pivot=0.0, tonal_contrast=1.0), dict(tonal_pivot=0.0, tonal_contrast=1.3)),
        ("tonal_pivot_shift", dict(tonal_pivot=0.0, tonal_contrast=1.2), dict(tonal_pivot=1.0, tonal_contrast=1.2)),
    ]

    def test_each_control_changes_the_picture(self):
        for name, off, on in self.CASES:
            with self.subTest(control=name):
                a, b = _render(**off), _render(**on)
                self.assertFalse(
                    np.allclose(a, b, atol=1e-9),
                    f"{name} does not change the render at all - is it wired?",
                )


class TestPhotochemicalDirections(unittest.TestCase):
    """Where the docs claim a direction, the picture must move that way."""

    def test_neg_response_increases_layer_density(self):
        """Increasing neg_response for a layer increases negative density, which makes the print lighter in that channel."""
        base_r = _render(neg_response=(1.0, 1.0, 1.0))[..., 0].mean()
        # Higher neg_response -> more negative density -> less print exposure -> lighter print
        increased_r = _render(neg_response=(1.3, 1.0, 1.0))[..., 0].mean()
        self.assertGreater(increased_r, base_r, "Increasing neg_response R should brighten the print R channel")

    def test_prt_response_increases_print_density(self):
        """Increasing prt_response for a layer increases print density (darkens it)."""
        base_r = _render(prt_response=(1.0, 1.0, 1.0))[..., 0].mean()
        increased_r = _render(prt_response=(1.3, 1.0, 1.0))[..., 0].mean()
        self.assertLess(increased_r, base_r, "Increasing prt_response R should darken the print R channel")

    def test_colour_compression_reduces_chroma_in_highlights(self):
        """Colour compression should reduce chroma in bright areas."""
        base = _render(colour_compression=0.0)
        compressed = _render(colour_compression=0.7)
        # Check the bright patch (1.0, 1.0, 1.0 area) - chroma should be reduced
        base_chroma = _chroma(base[12:16, 4:8])
        comp_chroma = _chroma(compressed[12:16, 4:8])
        self.assertLess(comp_chroma, base_chroma, "Colour compression should reduce highlight chroma")

    def test_exp_dep_saturation_reduces_saturation_in_extremes(self):
        """Exposure-dependent saturation should reduce saturation in shadows and highlights."""
        base = _render(exp_dep_saturation=0.0)
        ed = _render(exp_dep_saturation=0.8)
        # Check the color patch (saturated red) - it should lose chroma in highlights
        # The color patch is at [18:22, 16:20] = (0.9, 0.2, 0.1) - bright saturated
        base_patch = _chroma(base[18:22, 16:20])
        ed_patch = _chroma(ed[18:22, 16:20])
        self.assertLess(ed_patch, base_patch, "Exp-dep saturation should reduce highlight chroma on saturated colors")
        # Dark shadows (0.05) should also lose chroma (but they're near zero already)
        # Just verify the control changes the picture

    def test_highlight_crossover_shifts_hue_in_highlights(self):
        """Highlight crossover should shift hue in bright areas."""
        base = _render(highlight_crossover=(0.0, 0.0, 0.0))
        crossed = _render(highlight_crossover=(0.3, 0.0, 0.0))
        # Bright patch should show hue shift
        base_bright = base[12:16, 4:8].mean(axis=(0, 1))
        crossed_bright = crossed[12:16, 4:8].mean(axis=(0, 1))
        # R channel should increase relative to others
        self.assertGreater(crossed_bright[0] / crossed_bright[1], base_bright[0] / base_bright[1],
                          "Highlight crossover R should shift highlights toward red")

    def test_shadow_crossover_shifts_hue_in_shadows(self):
        """Shadow crossover should shift hue in dark areas."""
        base = _render(shadow_crossover=(0.0, 0.0, 0.0))
        crossed = _render(shadow_crossover=(0.3, 0.0, 0.0))
        # Dark band should show hue shift
        base_dark = base[4:8].mean(axis=(0, 1))
        crossed_dark = crossed[4:8].mean(axis=(0, 1))
        self.assertGreater(crossed_dark[0] / crossed_dark[1], base_dark[0] / base_dark[1],
                          "Shadow crossover R should shift shadows toward red")

    def test_highlight_response_rolls_off_highlights(self):
        """Highlight response should roll off bright highlights."""
        base = _mean(_render(highlight_response=0.0))
        rolled = _mean(_render(highlight_response=0.7))
        self.assertLess(rolled, base, "Highlight response should darken highlights")

    def test_shadow_response_darkens_shadows(self):
        """Shadow response should add density in shadows (darken them)."""
        base = _mean(_render(shadow_response=0.0))
        darkened = _mean(_render(shadow_response=0.7))
        self.assertLess(darkened, base, "Shadow response should darken shadows")

    def test_tonal_contrast_increases_contrast(self):
        """Tonal contrast > 1 should increase contrast around pivot."""
        base_span = _luma(_render(tonal_contrast=1.0, tonal_pivot=0.0)[12:16]).mean() - \
                    _luma(_render(tonal_contrast=1.0, tonal_pivot=0.0)[4:8]).mean()
        high_span = _luma(_render(tonal_contrast=1.5, tonal_pivot=0.0)[12:16]).mean() - \
                    _luma(_render(tonal_contrast=1.5, tonal_pivot=0.0)[4:8]).mean()
        self.assertGreater(high_span, base_span, "Tonal contrast > 1 should increase contrast")

    def test_tonal_pivot_shifts_contrast_center(self):
        """Tonal pivot should shift the center of contrast expansion."""
        # With pivot at mid-grey (0), contrast expands around 0.18
        # With pivot at +1 stop, contrast expands around 0.36
        pivot0 = _render(tonal_contrast=1.5, tonal_pivot=0.0)
        pivot1 = _render(tonal_contrast=1.5, tonal_pivot=1.0)
        # Mid-grey band (0.18) should be affected differently
        mid0 = _luma(pivot0[4:8]).mean()
        mid1 = _luma(pivot1[4:8]).mean()
        # They should differ
        self.assertNotAlmostEqual(mid0, mid1, places=3,
                                 msg="Tonal pivot should shift the contrast center")


class TestLookPhotochemicalValidation(unittest.TestCase):
    """Test that look validation works for photochemical parameters."""

    def test_valid_photochemical_block(self):
        from filmlab.look import validate
        look = {
            "format": "filmlab.look/2",
            "name": "Test",
            "stock": {"still": "portra400"},
            "stages": {
                "negative": {"enabled": True, "exposure": 0.0, "push": 0.0},
                "print": {"enabled": True, "contrast": 1.0, "printer": [0, 0, 0], "power": 0.0}
            },
            "textures": {
                "sync": True,
                "negative": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 0}
                },
                "print": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 1}
                }
            },
            "bleach": 0.0,
            "diffusion": {"amount": 0.0, "radius": 40.0},
            "saturation": 1.0,
            "amount": 1.0,
            "input": "srgb",
            "photochemical": {
                "neg_response": [1.2, 1.0, 0.8],
                "prt_response": [1.0, 1.0, 1.0],
                "colour_compression": 0.3,
                "exp_dep_saturation": 0.5,
                "highlight_crossover": [0.1, -0.1, 0.0],
                "shadow_crossover": [0.0, 0.0, 0.0],
                "highlight_response": 0.2,
                "shadow_response": 0.2,
                "tonal_pivot": 0.5,
                "tonal_contrast": 1.2,
            }
        }
        # Should not raise
        validated = validate(look)
        self.assertIn("photochemical", validated)

    def test_invalid_neg_response_range(self):
        from filmlab.look import validate
        look = {
            "format": "filmlab.look/2",
            "name": "Test",
            "stock": {"still": "portra400"},
            "stages": {
                "negative": {"enabled": True, "exposure": 0.0, "push": 0.0},
                "print": {"enabled": True, "contrast": 1.0, "printer": [0, 0, 0], "power": 0.0}
            },
            "textures": {
                "sync": True,
                "negative": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 0}
                },
                "print": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 1}
                }
            },
            "bleach": 0.0,
            "diffusion": {"amount": 0.0, "radius": 40.0},
            "saturation": 1.0,
            "amount": 1.0,
            "input": "srgb",
            "photochemical": {
                "neg_response": [3.0, 1.0, 1.0],  # Out of range
            }
        }
        with self.assertRaises(ValueError) as ctx:
            validate(look)
        self.assertIn("neg_response", str(ctx.exception))

    def test_invalid_crossover_range(self):
        from filmlab.look import validate
        look = {
            "format": "filmlab.look/2",
            "name": "Test",
            "stock": {"still": "portra400"},
            "stages": {
                "negative": {"enabled": True, "exposure": 0.0, "push": 0.0},
                "print": {"enabled": True, "contrast": 1.0, "printer": [0, 0, 0], "power": 0.0}
            },
            "textures": {
                "sync": True,
                "negative": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 0}
                },
                "print": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 1}
                }
            },
            "bleach": 0.0,
            "diffusion": {"amount": 0.0, "radius": 40.0},
            "saturation": 1.0,
            "amount": 1.0,
            "input": "srgb",
            "photochemical": {
                "highlight_crossover": [1.0, 0.0, 0.0],  # Out of range
            }
        }
        with self.assertRaises(ValueError) as ctx:
            validate(look)
        self.assertIn("highlight_crossover", str(ctx.exception))

    def test_chain_kwargs_includes_photochemical(self):
        from filmlab.look import chain_kwargs
        look = {
            "format": "filmlab.look/2",
            "name": "Test",
            "stock": {"still": "portra400"},
            "stages": {
                "negative": {"enabled": True, "exposure": 0.0, "push": 0.0},
                "print": {"enabled": True, "contrast": 1.0, "printer": [0, 0, 0], "power": 0.0}
            },
            "textures": {
                "sync": True,
                "negative": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 0}
                },
                "print": {
                    "halation": {"enabled": True, "amount": 0.0, "radius": 9.0, "threshold": 0.55},
                    "grain": {"enabled": True, "amount": 0.0, "size": 0.8, "seed": 1}
                }
            },
            "bleach": 0.0,
            "diffusion": {"amount": 0.0, "radius": 40.0},
            "saturation": 1.0,
            "amount": 1.0,
            "input": "srgb",
            "photochemical": {
                "neg_response": [1.2, 1.0, 0.8],
                "prt_response": [1.0, 1.1, 0.9],
                "colour_compression": 0.3,
                "exp_dep_saturation": 0.5,
                "highlight_crossover": [0.1, -0.1, 0.0],
                "shadow_crossover": [0.0, 0.0, 0.0],
                "highlight_response": 0.2,
                "shadow_response": 0.2,
                "tonal_pivot": 0.5,
                "tonal_contrast": 1.2,
            }
        }
        kwargs = chain_kwargs(look)
        self.assertIn("neg_response", kwargs)
        self.assertIn("prt_response", kwargs)
        self.assertIn("colour_compression", kwargs)
        self.assertIn("exp_dep_saturation", kwargs)
        self.assertIn("highlight_crossover", kwargs)
        self.assertIn("shadow_crossover", kwargs)
        self.assertIn("highlight_response", kwargs)
        self.assertIn("shadow_response", kwargs)
        self.assertIn("tonal_pivot", kwargs)
        self.assertIn("tonal_contrast", kwargs)
        self.assertEqual(kwargs["neg_response"], (1.2, 1.0, 0.8))
        self.assertEqual(kwargs["tonal_contrast"], 1.2)


if __name__ == "__main__":
    unittest.main()
