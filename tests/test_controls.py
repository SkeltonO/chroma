"""Behavioural contracts for every control.

A knob can be wrong in three ways: not wired at all (the C++ midtone expansion
that did nothing until 3.1.0), wired backwards (the printer points until
3.3.1), or wired to the wrong quantity. Unit tests over the maths do not catch
any of the three, because the maths is internally consistent - what is wrong is
the mapping from a control to a picture.

So each control is checked twice:

  * it must change the render at all (nothing is decoration), and
  * where the docs make a directional claim, it must move that way.

The reference for the shared controls is Contour v2.1.6, whose control
behaviours are recorded in reference/TOOLS.md: black point lifts or crushes the
floor, blue-vs-yellow trades one against the other, the diagnostics switch views.
Controls Contour has and we do not (curve start/end, pivot, toe/shoulder,
per-hue density) are listed there as candidates, not tested here.
"""

import unittest

import numpy as np

from filmlab import pipeline, stocks

STOCK = "portra400"


def _scene():
    """Dark, mid and bright bands plus a colour patch, so every kind of control
    has something to act on: tonal ones need range, spatial ones need an edge."""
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


def _span(x):
    """Bright band minus dark band: a contrast measure, so wider is steeper."""
    return float(_luma(x[12:16]).mean() - _luma(x[4:8]).mean())


class TestEveryControlMovesThePicture(unittest.TestCase):
    """Nothing is decoration: each control changes the render."""

    CASES = [
        ("exposure", dict(exposure=0.0), dict(exposure=1.0)),
        ("white balance", dict(wb=(1, 1, 1)), dict(wb=(1.15, 1.0, 0.85))),
        ("printer stops", dict(printer=(0, 0, 0)), dict(printer=(0.4, 0.0, 0.4))),
        ("printer power", dict(printer_power=0.0), dict(printer_power=0.4)),
        ("printer points", dict(printer_points=(25, 25, 25)), dict(printer_points=(28, 25, 22))),
        ("calibration", dict(printer_cal=(25, 25, 25)), dict(printer_cal=(27, 25, 23))),
        ("lamp ceiling", dict(printer_points=(33, 25, 17), lamp_ceiling=50.0),
         dict(printer_points=(33, 25, 17), lamp_ceiling=30.0)),
        ("ceiling softness", dict(printer_points=(33, 25, 17), lamp_ceiling=32.0,
                                  ceiling_softness=0.0),
         dict(printer_points=(33, 25, 17), lamp_ceiling=32.0, ceiling_softness=0.8)),
        ("contrast", dict(contrast=1.0), dict(contrast=1.3)),
        ("push", dict(push=0.0), dict(push=1.0)),
        ("dev fog", dict(dev_fog=0.0), dict(dev_fog=0.2)),
        ("bleach", dict(bleach=0.0), dict(bleach=0.6)),
        ("silver tone", dict(bleach=0.6, silver_tone=0.0), dict(bleach=0.6, silver_tone=0.6)),
        ("bleach bias", dict(bleach=0.6, bleach_bias=(1, 1, 1)),
         dict(bleach=0.6, bleach_bias=(0.4, 1.0, 1.0))),
        ("layer speed", dict(layer_speed=(0, 0, 0)), dict(layer_speed=(0.25, 0, 0))),
        ("layer gamma", dict(layer_gamma=(1, 1, 1)), dict(layer_gamma=(1.2, 1, 1))),
        ("layer dmax", dict(layer_dmax=(1, 1, 1)), dict(layer_dmax=(1, 1, 0.9))),
        ("print aim trim", dict(print_density_trim=0.0), dict(print_density_trim=0.15)),
        ("saturation", dict(saturation=1.0), dict(saturation=0.5)),
        ("developer competition", dict(developer_competition=0.0),
         dict(developer_competition=0.8)),
        ("halation amount", dict(halation_amount=0.0), dict(halation_amount=0.6)),
        ("halation radius", dict(halation_amount=0.6, halation_radius=2.0),
         dict(halation_amount=0.6, halation_radius=20.0)),
        ("halation threshold", dict(halation_amount=0.6, halation_radius=9.0),
         dict(halation_amount=0.6, halation_radius=9.0, halation_threshold=0.9)),
        ("halation weights", dict(halation_amount=0.6, halation_weights=(1, 1, 1)),
         dict(halation_amount=0.6, halation_weights=(1.0, 0.2, 0.1))),
        ("anti-halation", dict(halation_amount=1.0, anti_halation=0.0),
         dict(halation_amount=1.0, anti_halation=0.9)),
        ("light wrap", dict(light_wrap_amount=0.0), dict(light_wrap_amount=0.6)),
        ("diffusion amount", dict(diffusion_amount=0.0), dict(diffusion_amount=0.5)),
        ("diffusion radius", dict(diffusion_amount=0.5, diffusion_radius=8.0),
         dict(diffusion_amount=0.5, diffusion_radius=60.0)),
        ("grain amount", dict(grain_amount=0.0), dict(grain_amount=0.4)),
        ("grain size", dict(grain_amount=0.4, grain_size=0.0),
         dict(grain_amount=0.4, grain_size=4.0)),
        ("grain density", dict(grain_amount=0.4, grain_density=0.0),
         dict(grain_amount=0.4, grain_density=1.0)),
        ("grain colour", dict(grain_amount=0.4, grain_colour=0.0),
         dict(grain_amount=0.4, grain_colour=1.0)),
        ("grain seed", dict(grain_amount=0.4, seed=0), dict(grain_amount=0.4, seed=3)),
        ("mtf acutance", dict(mtf_acutance=0.0), dict(mtf_acutance=0.6)),
        ("mtf softness", dict(mtf_softness=0.0), dict(mtf_softness=0.6)),
        ("mtf radius", dict(mtf_acutance=0.6, mtf_radius=1.0),
         dict(mtf_acutance=0.6, mtf_radius=6.0)),
        ("screen base", dict(screen_base=0.0), dict(screen_base=0.05)),
        ("input conditioning", dict(input_range=0.0, target_range=0.0),
         dict(input_range=12.0, target_range=7.0)),
        ("condition pivot", dict(input_range=12.0, target_range=7.0, condition_pivot=0.18),
         dict(input_range=12.0, target_range=7.0, condition_pivot=0.5)),
        ("saturation awareness", dict(input_range=16.0, target_range=5.0, saturation_aware=0.0),
         dict(input_range=16.0, target_range=5.0, saturation_aware=1.0)),
        ("mtf pressure", dict(mtf_acutance=0.6, mtf_pressure=0.2),
         dict(mtf_acutance=0.6, mtf_pressure=1.0)),
        ("test pattern", dict(test_pattern=False), dict(test_pattern=True)),
        ("processing mode", dict(processing_mode=0), dict(processing_mode=1)),
        ("print only mode", dict(processing_mode=0), dict(processing_mode=2)),
        ("digital look mode", dict(processing_mode=0), dict(processing_mode=3)),
        ("digital contrast", dict(processing_mode=3, digital_contrast=1.0),
         dict(processing_mode=3, digital_contrast=1.5)),
        ("digital pivot", dict(processing_mode=3, digital_contrast=1.5, digital_pivot=0.05),
         dict(processing_mode=3, digital_contrast=1.5, digital_pivot=0.5)),
        ("camera filter", dict(film_filter="none"), dict(film_filter="85")),
        ("projector power", dict(projector_power=1.0), dict(projector_power=1.3)),
        ("projector tint", dict(projector_light=(1, 1, 1)),
         dict(projector_light=(1.1, 1.0, 0.9))),
        ("black point", dict(output_black=0.0), dict(output_black=0.05)),
        ("blue vs yellow", dict(blue_yellow_amount=0.0), dict(blue_yellow_amount=0.3)),
        ("midtone expansion", dict(midtone_expansion=0.0), dict(midtone_expansion=0.4)),
        ("chroma expansion", dict(chroma_expansion=0.0), dict(chroma_expansion=0.4)),
        ("highlight softness", dict(highlight_softness=0.0), dict(highlight_softness=0.6)),
        ("look amount", dict(amount=1.0), dict(amount=0.5)),
        ("print bleach", dict(prt_bleach=0.0), dict(prt_bleach=0.7)),
        ("stock lab neg toe", dict(neg_toe_scale=1.0), dict(neg_toe_scale=2.0)),
        ("stock lab neg shoulder", dict(neg_shoulder_scale=1.0), dict(neg_shoulder_scale=2.0)),
        ("stock lab neg base", dict(neg_dmin_offset=0.0), dict(neg_dmin_offset=0.08)),
        ("stock lab print toe", dict(prt_toe_scale=1.0), dict(prt_toe_scale=2.0)),
        ("stock lab print shoulder", dict(prt_shoulder_scale=1.0), dict(prt_shoulder_scale=2.0)),
        ("stock lab print base", dict(prt_dmin_offset=0.0), dict(prt_dmin_offset=0.08)),
        ("print grain", dict(texture_sync=False, prt_grain_amount=0.0),
         dict(texture_sync=False, prt_grain_amount=0.5)),
        ("print halation", dict(texture_sync=False, prt_halation_amount=0.0),
         dict(texture_sync=False, prt_halation_amount=1.0)),
        ("print mtf", dict(texture_sync=False, prt_mtf_acutance=0.0),
         dict(texture_sync=False, prt_mtf_acutance=0.6)),
        ("texture sync", dict(texture_sync=True, prt_grain_amount=0.5),
         dict(texture_sync=False, prt_grain_amount=0.5)),
    ]

    def test_each_control_changes_the_picture(self):
        for name, off, on in self.CASES:
            with self.subTest(control=name):
                a, b = _render(**off), _render(**on)
                self.assertFalse(
                    np.allclose(a, b, atol=1e-9),
                    f"{name} does not change the render at all - is it wired?",
                )


class TestDocumentedDirections(unittest.TestCase):
    """Where the docs claim a direction, the picture must move that way."""

    def test_exposure_brightens(self):
        self.assertGreater(_mean(_render(exposure=1.0)), _mean(_render(exposure=0.0)))

    def test_more_print_exposure_prints_denser(self):
        base = _mean(_render(printer=(0, 0, 0)))
        self.assertLess(_mean(_render(printer=(0.5, 0.5, 0.5))), base)

    def test_printer_power_prints_denser(self):
        base = _mean(_render(printer_power=0.0))
        self.assertLess(_mean(_render(printer_power=0.5)), base)

    def test_printer_points_follow_the_lab_convention(self):
        """25 is neutral, one point is 1/12 stop, and a higher point is more
        light - so it prints denser and darker, as README and the guide say."""
        neutral = _mean(_render(printer_points=(25, 25, 25)))
        higher = _mean(_render(printer_points=(28, 28, 28)))
        lower = _mean(_render(printer_points=(22, 22, 22)))
        self.assertLess(higher, neutral, "a higher printer point must print darker")
        self.assertGreater(lower, neutral, "a lower printer point must print brighter")

    def test_lamp_ceiling_rolls_a_pinched_light_toward_white(self):
        """One white lamp split three ways: a valve past the ceiling spills into
        the others, so a hard trim loses its tint instead of clipping to a colour.
        """
        trim = dict(printer_points=(33, 25, 17), halation_amount=0, grain_amount=0)
        opened = _render(lamp_ceiling=50.0, **trim)
        pinched = _render(lamp_ceiling=30.0, ceiling_softness=0.0, **trim)
        spread_open = float((opened[0, 0].max() - opened[0, 0].min()))
        spread_pinched = float((pinched[0, 0].max() - pinched[0, 0].min()))
        self.assertLess(spread_pinched, spread_open)

    def test_lamp_ceiling_is_inert_at_full_open(self):
        base = _render(printer_points=(30, 25, 20))
        self.assertTrue(np.array_equal(
            base, _render(printer_points=(30, 25, 20), lamp_ceiling=50.0)))

    def test_projector_power_brightens(self):
        self.assertGreater(_mean(_render(projector_power=1.3)),
                           _mean(_render(projector_power=1.0)))

    def test_black_point_lifts_and_crushes_the_floor(self):
        base = _render(output_black=0.0)
        lifted = _render(output_black=0.08)
        crushed = _render(output_black=-0.08)
        self.assertGreater(float(lifted.min()), float(base.min()))
        self.assertLess(float(_luma(crushed).min()), float(_luma(base).min()))

    def test_blue_vs_yellow_is_one_axis(self):
        neutral = _render(blue_yellow_amount=0.0)
        cool = _render(blue_yellow_amount=0.4)
        warm = _render(blue_yellow_amount=-0.4)

        def blue_over_red(x):
            return float(x[..., 2].mean() / max(x[..., 0].mean(), 1e-9))

        self.assertGreater(blue_over_red(cool), blue_over_red(neutral))
        self.assertLess(blue_over_red(warm), blue_over_red(neutral))

    def test_contrast_steepens_the_ramp(self):
        self.assertGreater(_span(_render(contrast=1.4)), _span(_render(contrast=1.0)))

    def test_print_bleach_greys_the_print(self):
        """Retained silver in the print, not the negative: the picture loses dye
        separation the same way, which is why Genesis offers it on both stages."""
        self.assertLess(_chroma(_render(prt_bleach=0.8)), _chroma(_render(prt_bleach=0.0)))

    def test_diffusion_is_optical_not_emulsive(self):
        """A mist filter lifts the blacks and drops local contrast evenly, and
        it must not tint: unlike halation, there is no red weighting."""
        base = _render(diffusion_amount=0.0)
        mist = _render(diffusion_amount=0.6, diffusion_radius=40.0)
        self.assertGreater(float(mist[0, 0].mean()), float(base[0, 0].mean()),
                           "diffusion must lift the blacks")
        span_base = float(_luma(base[20:24]).mean() - _luma(base[0:2]).mean())
        span_mist = float(_luma(mist[20:24]).mean() - _luma(mist[0:2]).mean())
        self.assertLess(span_mist, span_base, "diffusion must soften local contrast")
        # no tint of its own: a neutral mix of a neutral field stays neutral, so
        # the effect is checked directly rather than through the film's own
        # small drift away from its calibrated mid-grey
        grey = np.full((16, 16, 3), 0.2)
        grey[8:] = 0.7
        mixed = pipeline.diffusion(grey, 0.5, 20.0)
        self.assertLess(float(np.abs(mixed[..., 0] - mixed[..., 2]).max()), 1e-12,
                        "diffusion must not invent colour")
        self.assertGreater(float(mixed[0, 0, 0]), 0.2, "diffusion must lift the dark field")

    def test_diffusion_off_is_inert(self):
        base = _render(diffusion_amount=0.0)
        self.assertTrue(np.array_equal(base, _render(diffusion_amount=0.0,
                                                     diffusion_radius=120.0)))

    def test_bleach_desaturates(self):
        self.assertLess(_chroma(_render(bleach=0.8)), _chroma(_render(bleach=0.0)))

    def test_saturation_scales_interlayer_coupling(self):
        """saturation is the coupling dial, not a chroma dial: 1.0 is the stock as
        measured and <1 pulls the crosstalk apart, which separates the dyes. The
        plugin calls it "Interlayer coupling" for exactly this reason."""
        self.assertGreater(_chroma(_render(saturation=0.4)), _chroma(_render(saturation=1.0)))

    def test_chroma_expansion_boosts_colour_and_holds_luminance(self):
        base = _render(chroma_expansion=0.0)
        wide = _render(chroma_expansion=0.5)
        self.assertGreater(_chroma(wide), _chroma(base))
        self.assertLess(float(np.abs(_luma(wide) - _luma(base)).max()), 0.05)

    def test_halation_blooms_next_to_a_highlight(self):
        """The bright patch sits at rows 12..16, columns 4..8. Two rows below is
        inside the bleed; the opposite corner is ~18 px away, far outside a
        2 px sigma, so nothing may arrive there."""
        base = _render(halation_amount=0.0)
        bloom = _render(halation_amount=0.8, halation_radius=4.0, halation_threshold=0.2)
        near = float(_luma(bloom[18, 6]) - _luma(base[18, 6]))
        far = float(_luma(bloom[0, 23]) - _luma(base[0, 23]))
        self.assertGreater(near, 1e-3)
        self.assertLess(abs(far), 1e-6)

    def test_mtf_acutance_adds_edge_bite(self):
        """Steeper transition between the 0.18 band (rows 4..7) and the dark
        field above it: acutance is the adjacency overshoot."""
        def edge_jump(x):
            y = _luma(x)
            return float(abs(y[3, 10] - y[5, 10]))

        self.assertGreater(edge_jump(_render(mtf_acutance=0.6)),
                           edge_jump(_render(mtf_acutance=0.0)))

    def test_amount_zero_returns_the_source(self):
        """The blend is against the source as it entered the chain, so 0 is the
        input and 1 is the film."""
        img = _scene()
        # the blend source is captured after halation and MTF, so those must be
        # off for "amount 0" to mean the input itself
        out = pipeline.chain(img, stocks.get(STOCK), amount=0.0,
                             halation_amount=0, grain_amount=0,
                             mtf_acutance=0.0, mtf_softness=0.0)
        self.assertLess(float(np.abs(out - img).max()), 1e-9)

    def test_stock_lab_base_density_raises_the_floor(self):
        """A higher negative base prints from a denser floor, which lifts the
        blacks - the control a stock designer reaches for first."""
        base = _render()
        raised = _render(neg_dmin_offset=0.1)
        self.assertGreater(float(_luma(raised).min()), float(_luma(base).min()))

    def test_stock_lab_print_base_prints_darker(self):
        base = _render()
        denser = _render(prt_dmin_offset=0.08)
        self.assertLess(_mean(denser), _mean(base))

    def test_digital_path_is_the_light_itself(self):
        """No negative, no print, no textures: with the finishing controls at
        their inert settings the digital path returns the conditioned light."""
        img = _scene()
        out = pipeline.chain(img, stocks.get(STOCK), processing_mode=3,
                             highlight_softness=0.0, amount=1.0, display=False)
        want = np.clip(pipeline.srgb_to_linear(img), 0.0, 1.0)
        self.assertLess(float(np.abs(out - want).max()), 1e-12)

    def test_digital_contrast_hinges_on_the_pivot(self):
        img = np.full((1, 1, 3), 0.18)
        flat = pipeline.chain(img, stocks.get(STOCK), processing_mode=3,
                              input_is_linear=True)
        pushed = pipeline.chain(img, stocks.get(STOCK), processing_mode=3,
                                input_is_linear=True, digital_contrast=1.8)
        self.assertLess(float(np.abs(flat - pushed).max()), 1e-9)

    def test_digital_contrast_steepens_the_ramp(self):
        img = _scene()
        flat = pipeline.chain(img, stocks.get(STOCK), processing_mode=3,
                              highlight_softness=0.0)
        steep = pipeline.chain(img, stocks.get(STOCK), processing_mode=3,
                               highlight_softness=0.0, digital_contrast=1.5)
        self.assertGreater(_span(steep), _span(flat))

    def test_saturation_awareness_keeps_colour_relationships(self):
        """Compressing 16 stops into 5 per layer flattens saturated colour; the
        luma-preserving path keeps every channel's ratio to luminance."""
        cond = dict(input_range=16.0, target_range=5.0, halation_amount=0,
                    grain_amount=0)
        off = _render(saturation_aware=0.0, **cond)
        on = _render(saturation_aware=1.0, **cond)
        self.assertGreater(_chroma(on), _chroma(off))

    def test_mtf_pressure_is_the_master_strength(self):
        off = _render(mtf_acutance=0.6, mtf_pressure=0.0, halation_amount=0)
        none = _render(mtf_acutance=0.0, halation_amount=0)
        self.assertLess(float(np.abs(off - none).max()), 1e-12)

    def test_midtone_expansion_moves_the_middle_more_than_the_ends(self):
        base = _render(midtone_expansion=0.0)
        wide = _render(midtone_expansion=0.5)
        mid = abs(float(_luma(wide[6]).mean() - _luma(base[6]).mean()))
        low = abs(float(_luma(wide[0]).mean() - _luma(base[0]).mean()))
        high = abs(float(_luma(wide[20]).mean() - _luma(base[20]).mean()))
        self.assertGreater(mid, low)
        self.assertGreater(mid, high)


class TestDefaultsAreInert(unittest.TestCase):
    """A control left at its default must cost nothing."""

    def test_defaults_match_the_bare_render(self):
        img = _scene()
        stock = stocks.get(STOCK)
        bare = pipeline.chain(img, stock, halation_amount=0, grain_amount=0)
        explicit = pipeline.chain(
            img, stock,
            halation_amount=0, grain_amount=0,
            printer=(0.0, 0.0, 0.0), printer_power=0.0,
            printer_points=(25.0, 25.0, 25.0), printer_cal=(25.0, 25.0, 25.0),
            output_black=0.0, blue_yellow_amount=0.0, midtone_expansion=0.0,
            chroma_expansion=0.0, light_wrap_amount=0.0, projector_power=1.0,
            projector_light=(1.0, 1.0, 1.0), amount=1.0,
        )
        self.assertTrue(np.array_equal(bare, explicit))
