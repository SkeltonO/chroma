"""Regression tests for the failure modes a review found in the first build.

Each test here corresponds to a specific way the engine could quietly produce
a wrong image: halation wrapping round the frame, crosstalk leaving a colour
cast on neutral grey, a PNG writer mangling 16-bit input, the DCTL disagreeing
with the engine, or a knob whose sensible value is its worst.
"""

import os
import struct
import tempfile
import unittest
import zlib

import numpy as np

from filmlab import curve, dctl, pipeline, png, stocks


def _stock(name):
    return stocks.get(name)


class TestHalationDoesNotWrap(unittest.TestCase):
    def test_bright_corner_does_not_bloom_to_the_opposite_corner(self):
        img = np.zeros((64, 64, 3))
        img[:8, :8] = 1.0
        out = pipeline.halation(img, 0.8, threshold=0.5, radius=9.0)
        # the far corner is 56 px away; with a 4.5 px sigma it must stay black
        self.assertLess(float(out[-4:, -4:].max()), 1e-6)

    def test_halation_still_blooms_near_the_source(self):
        img = np.zeros((64, 64, 3))
        img[:8, :8] = 1.0
        out = pipeline.halation(img, 0.8, threshold=0.5, radius=9.0)
        self.assertGreater(float(out[10, 10, 0]), 0.0)


class TestCrosstalkIsEnergyPreserving(unittest.TestCase):
    def test_rows_sum_to_one(self):
        for name in stocks.STOCKS:
            m = pipeline.crosstalk_matrix(_stock(name))
            self.assertTrue(
                np.allclose(m.sum(axis=1), 1.0, atol=1e-12),
                f"{name}: crosstalk rows sum to {m.sum(axis=1)}",
            )

    def test_mid_grey_stays_neutral(self):
        for name in stocks.STOCKS:
            out = pipeline.chain(
                np.full((1, 1, 3), 0.18), _stock(name),
                input_is_linear=True, halation_amount=0, grain_amount=0,
            )
            spread = float(out.max() - out.min())
            self.assertLess(spread, 1e-6, f"{name}: mid-grey spread {spread:.6f}")

    def test_colour_drift_away_from_mid_grey_stays_small(self):
        # film layers are not perfectly matched in speed, so away from the
        # printer's balance point a neutral picks up a little colour; that is
        # part of the look, but it must stay a tint, not a cast
        for name in stocks.STOCKS:
            v = np.linspace(0.01, 1.0, 12).reshape(-1, 1, 1).repeat(3, axis=2)
            out = pipeline.chain(v, _stock(name), input_is_linear=True,
                                 halation_amount=0, grain_amount=0)
            spread = float((out.max(axis=2) - out.min(axis=2)).max())
            self.assertLess(spread, 0.02, f"{name}: drift {spread:.4f}")

    def test_mid_grey_lands_on_the_stock_print_density(self):
        for name in stocks.STOCKS:
            stock = _stock(name)
            neg, prt, speed, gain, balance = pipeline._calibrate(stock, 1.0)
            x_mid = np.asarray(stock["speed_balance"], dtype=np.float64)
            d_neg = curve.curve(x_mid, **neg) @ pipeline.crosstalk_matrix(stock).T
            x = -pipeline.LOG2_10 * d_neg + balance
            d_print = curve.curve(x, **{**prt, "speed": speed})
            self.assertTrue(
                np.allclose(d_print, stock["print_density"], atol=1e-6),
                f"{name}: print density {d_print} != {stock['print_density']}",
            )


class TestOutputRange(unittest.TestCase):
    def test_hdr_input_still_lands_in_range(self):
        for name in stocks.STOCKS:
            out = pipeline.chain(
                np.full((2, 2, 3), 40.0), _stock(name),
                input_is_linear=True, halation_amount=0, grain_amount=0,
            )
            self.assertTrue(np.all(np.isfinite(out)), name)
            self.assertLessEqual(float(out.max()), 1.0, name)
            self.assertGreaterEqual(float(out.min()), 0.0, name)


class TestCalibrationGuards(unittest.TestCase):
    def test_unreachable_print_density_raises(self):
        with self.assertRaises(ValueError):
            curve.calibrate_speed(0.5, dict(gamma=0.7, dmin=0.1, dmax=0.5, toe=0.3, shoulder=0.3), 3.0)

    def test_non_finite_input_raises(self):
        with self.assertRaises(ValueError):
            pipeline.chain(np.array([[[np.nan, 0.5, 0.5]]]), _stock("portra400"))

    def test_negative_input_does_not_warn(self):
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            pipeline.srgb_to_linear(np.array([-0.2, 0.0, 0.5]))


class TestGrainIsScaleInvariant(unittest.TestCase):
    def test_grain_size_zero_matches_no_blur(self):
        img = np.full((48, 48, 3), 0.4)
        stock = _stock("portra400")
        kw = dict(halation_amount=0, grain_amount=0.4, seed=7)
        a = pipeline.chain(img, stock, grain_size=0.0, **kw)
        b = pipeline.chain(img, stock, grain_size=4.0, **kw)
        ratio = float(a.std() / b.std())
        self.assertGreater(ratio, 0.8)
        self.assertLess(ratio, 1.25)


class TestInputTransfers(unittest.TestCase):
    """Log timelines without a CST node: the decode Contour offers as a control."""

    def test_acescct_decodes_the_published_mid_grey(self):
        # ACEScct(0.18 linear) = 0.4135884, from ACES S-2016-001
        out = pipeline.decode_transfer(np.array([0.4135884]), "acescct")
        self.assertAlmostEqual(float(out[0]), 0.18, places=6)

    def test_davinci_intermediate_round_trips(self):
        # Blackmagic's published pair, the same constants Resolve's DCTLs use
        def to_di(x):
            return (np.log2(x + 0.0075) + 7.0) * 0.07329248 if x > 0.00262409 else x * 10.44426855

        for v in (0.002, 0.018, 0.18, 0.9):
            back = pipeline.decode_transfer(np.array([to_di(v)]), "davinci_intermediate")
            self.assertAlmostEqual(float(back[0]), v, places=7, msg=f"at {v}")

    def test_unknown_transfer_names_itself(self):
        with self.assertRaises(ValueError) as ctx:
            pipeline.decode_transfer(np.array([0.5]), "logc4")
        self.assertIn("logc4", str(ctx.exception))

    def test_default_is_still_srgb(self):
        img = np.random.default_rng(19).random((6, 6, 3))
        a = pipeline.chain(img, _stock("portra400"))
        b = pipeline.chain(img, _stock("portra400"), input_transfer="srgb")
        self.assertTrue(np.array_equal(a, b))

    def test_linear_spelling_still_works(self):
        img = np.random.default_rng(20).random((4, 4, 3))
        a = pipeline.chain(img, _stock("portra400"), input_is_linear=True)
        b = pipeline.chain(img, _stock("portra400"), input_transfer="linear")
        self.assertTrue(np.array_equal(a, b))


class TestPrinterPower(unittest.TestCase):
    """PhotoChemist's Printer Power: one master light, per-channel lights trim it."""

    def test_it_is_the_neutral_offset_of_the_printer_lights(self):
        img = np.random.default_rng(16).random((8, 8, 3))
        stock = _stock("vision3_500t@kodak_2383")
        a = pipeline.chain(img, stock, printer_power=0.75)
        b = pipeline.chain(img, stock, printer=(0.75, 0.75, 0.75))
        self.assertTrue(np.allclose(a, b, atol=1e-15))

    def test_more_power_prints_denser(self):
        img = np.random.default_rng(17).random((8, 8, 3))
        stock = _stock("portra400")
        quiet = pipeline.chain(img, stock, printer_power=-0.5, halation_amount=0, grain_amount=0)
        loud = pipeline.chain(img, stock, printer_power=0.5, halation_amount=0, grain_amount=0)
        self.assertGreater(float(loud.mean()), 0.0)
        self.assertLess(float(loud.mean()), float(quiet.mean()),
                        "more printer power must not come out brighter")

    def test_zero_power_is_the_default_render(self):
        img = np.random.default_rng(18).random((6, 6, 3))
        a = pipeline.chain(img, _stock("portra400"))
        b = pipeline.chain(img, _stock("portra400"), printer_power=0.0)
        self.assertTrue(np.array_equal(a, b))


class TestPrintStageTexture(unittest.TestCase):
    """The negative and the print each carry texture; Sync gangs them.

    The negative's grain and halation have always been here. What is new in 3.0
    is that the print has its own, applied in print density and on print
    transmittance, and that Sync keeps the pair behaving like the one stage this
    engine used to have.
    """

    def _scene(self):
        img = np.full((48, 48, 3), 0.02)
        img[23:26, 2:5] = 0.9
        return img

    def test_print_halation_does_not_wrap_at_the_frame_edge(self):
        img = self._scene()
        kw = dict(input_is_linear=True, halation_amount=0, grain_amount=0,
                  mtf_acutance=0.0, mtf_softness=0.0, display=False,
                  texture_sync=False)
        off = pipeline.chain(img, _stock("portra400"), prt_halation_amount=0.0, **kw)
        on = pipeline.chain(img, _stock("portra400"), prt_halation_amount=1.5,
                            prt_halation_radius=8.0, prt_halation_threshold=0.05, **kw)
        # the patch is 43 px from the right edge, far outside 3 sigma of the blur
        self.assertLess(float(np.abs(on[:, -1] - off[:, -1]).max()), 1e-6)
        self.assertGreater(float(np.abs(on[:, 9] - off[:, 9]).max()), 1e-3)

    def test_print_mtf_does_not_reach_across_the_frame(self):
        img = self._scene()
        kw = dict(input_is_linear=True, halation_amount=0, grain_amount=0,
                  mtf_acutance=0.0, mtf_softness=0.0, display=False,
                  texture_sync=False, prt_halation_amount=0.0)
        off = pipeline.chain(img, _stock("portra400"), prt_mtf_acutance=0.0, **kw)
        on = pipeline.chain(img, _stock("portra400"), prt_mtf_acutance=1.0,
                            prt_mtf_softness=0.0, prt_mtf_radius=2.0, **kw)
        # 1e-4 is 0.026 of one 8-bit code, and it is the FFT blur's numeric tail,
        # not a physical reach: the kernel's value 43 px out is 1.6e-4 of its
        # peak. The core's truncated kernel reads exactly zero there.
        self.assertLess(float(np.abs(on[:, -1] - off[:, -1]).max()), 1e-4)
        self.assertGreater(float(np.abs(on[:, 6] - off[:, 6]).max()), 1e-4)

    def test_light_wrap_is_wider_and_tinted(self):
        """Genesis's Light Wrap Halation: a second glow, further out, coloured."""
        img = np.zeros((64, 64, 3))
        img[28:36, 4:8] = 0.95
        kw = dict(input_is_linear=True, grain_amount=0,
                  mtf_acutance=0.0, mtf_softness=0.0)
        base = pipeline.chain(img, _stock("portra400"), halation_amount=0.0, **kw)
        tight = pipeline.chain(img, _stock("portra400"), halation_amount=0.3,
                               halation_radius=8.0, **kw)
        wrap = pipeline.chain(img, _stock("portra400"), halation_amount=0.0,
                              light_wrap_amount=0.6, light_wrap_radius=30.0,
                              light_wrap_threshold=0.2, **kw)
        # 16 px out the tight bleed is gone and the wrap is still there
        self.assertLess(float(np.abs(tight[32, 20] - base[32, 20]).max()), 1e-4)
        self.assertGreater(float((wrap[32, 20] - base[32, 20]).max()), 1e-4)
        # 40 px out, nothing reaches
        self.assertLess(float(np.abs(wrap[32, 44] - base[32, 44]).max()), 1e-4)
        # the tint moves off neutral, unlike the halation weights
        inc = wrap[32, 20] - base[32, 20]
        self.assertGreater(float(inc[0] - inc[2]), 1e-4, "wrap is not tinted")

    def test_light_wrap_off_is_a_passthrough(self):
        img = np.random.default_rng(15).random((12, 12, 3))
        a = pipeline.chain(img, _stock("portra400"), halation_amount=0)
        b = pipeline.chain(img, _stock("portra400"), halation_amount=0,
                           light_wrap_amount=0.0, light_wrap_radius=40.0)
        self.assertTrue(np.array_equal(a, b))

    def test_print_only_mode_renders(self):
        """Processing mode 2 used to raise: the crosstalk matrix was only built
        on the scene path, while the C++ core applies it in every mode."""
        img = np.full((6, 6, 3), 0.3)
        for stock in stocks.STOCKS:
            out = pipeline.chain(img, _stock(stock), processing_mode=2,
                                 halation_amount=0, grain_amount=0)
            self.assertTrue(np.all(np.isfinite(out)), stock)

    def test_finish_display_refuses_to_skip_the_blend(self):
        img = np.random.default_rng(14).random((4, 4, 3))
        mid = pipeline.chain(img, _stock("portra400"), stop_after="print_linear")
        with self.assertRaises(ValueError):
            pipeline.finish_display(mid, amount=0.5)

    def test_sync_is_one_texture_stage(self):
        img = np.random.default_rng(11).random((32, 32, 3))
        stock = _stock("portra400")
        kw = dict(halation_amount=0.7, grain_amount=0.35, seed=5)
        single = pipeline.chain(img, stock, **kw)

        # Sync on: the print block may hold anything and is not applied, so the
        # result must be the single-stage render exactly, not approximately
        synced = pipeline.chain(
            img, stock, texture_sync=True, prt_halation_amount=1.4,
            prt_halation_radius=20.0, prt_grain_amount=0.9, prt_grain_seed=42, **kw)
        self.assertTrue(np.array_equal(single, synced),
                        "texture_sync on must ignore the print block")

        # Sync off: the print's own grain and halation land, so the frame moves
        split = pipeline.chain(
            img, stock, texture_sync=False, prt_halation_amount=1.4,
            prt_halation_radius=20.0, prt_grain_amount=0.9, prt_grain_seed=42, **kw)
        self.assertFalse(np.allclose(single, split),
                         "texture_sync off must run the print stage")

    def test_stop_after_print_linear_is_where_chain_hands_over(self):
        """chain() is chain(stop_after) + finish_display, to the last bit."""
        img = np.random.default_rng(12).random((12, 10, 3))
        stock = _stock("portra400")
        tail = dict(projector_power=1.1, projector_light=(1.05, 1.0, 0.95),
                    chroma_expansion=0.4, blue_yellow_amount=0.2,
                    output_black=0.03, highlight_softness=0.5, amount=0.75,
                    display=False)
        # halation and MTF off, so the blend source is just the decoded input
        flat = dict(halation_amount=0, grain_amount=0, mtf_acutance=0.0, mtf_softness=0.0)
        whole = pipeline.chain(img, stock, **flat, **tail)
        mid = pipeline.chain(img, stock, stop_after="print_linear", **flat, **tail)
        source = np.clip(pipeline.srgb_to_linear(img), 0.0, 1.0)
        rebuilt = pipeline.finish_display(mid, source=source, **tail)
        self.assertTrue(np.allclose(whole, rebuilt, atol=1e-12),
                        f"split differs by {float(np.abs(whole - rebuilt).max()):.2e}")

    def test_old_parameter_names_are_the_negative_group(self):
        """dctl.py, look.py and every pre-3.0 caller keep their meaning."""
        img = np.random.default_rng(13).random((16, 16, 3))
        stock = _stock("portra400")
        old = pipeline.chain(img, stock, halation_amount=0.4, halation_radius=6.0,
                             grain_amount=0.3, grain_size=1.1, grain_density=0.6,
                             grain_colour=0.2, seed=9)
        new = pipeline.chain(img, stock, neg_halation_amount=0.4, neg_halation_radius=6.0,
                             neg_grain_amount=0.3, neg_grain_size=1.1,
                             neg_grain_density=0.6, neg_grain_colour=0.2, neg_grain_seed=9)
        self.assertTrue(np.array_equal(old, new))


class TestPngWriter(unittest.TestCase):
    def test_uint16_survives_a_roundtrip(self):
        a = np.array([[[0, 32768, 65535], [1000, 2000, 3000]]], dtype=np.uint16)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.png")
            png.write(p, a)
            back = png.read(p)
        self.assertTrue(np.allclose(back * 65535, a, atol=1.0))

    def test_float_roundtrip(self):
        a = np.random.default_rng(3).random((8, 6, 3))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.png")
            png.write(p, a)
            back = png.read(p)
        self.assertLess(float(np.abs(back - a).max()), 2e-5)

    def test_odd_integer_dtype_is_refused_not_mangled(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                png.write(os.path.join(d, "t.png"), np.zeros((2, 2, 3), dtype=np.int32))

    def test_palette_png_is_refused_with_a_clear_message(self):
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 3, 0, 0, 0)
        blob = (
            png.SIG
            + png._chunk(b"IHDR", ihdr)
            + png._chunk(b"IDAT", zlib.compress(b"\x00\x00"))
            + png._chunk(b"IEND", b"")
        )
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "pal.png")
            open(p, "wb").write(blob)
            with self.assertRaises(ValueError) as ctx:
                png.read(p)
        self.assertIn("colour type", str(ctx.exception))

    def test_corrupt_chunk_is_detected(self):
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        data = png._chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00"))
        blob = bytearray(png.SIG + png._chunk(b"IHDR", ihdr) + data + png._chunk(b"IEND", b""))
        blob[-6] ^= 0xFF  # damage the IEND CRC
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.png")
            open(p, "wb").write(bytes(blob))
            with self.assertRaises(ValueError):
                png.read(p)


def _reference_unfilter(raw, h, w, bpp):
    """The straightforward spec implementation, used as an oracle."""
    stride = w * bpp
    out = np.zeros((h, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.uint8)
    pos = 0
    for y in range(h):
        f = raw[pos]
        line = np.frombuffer(raw[pos + 1 : pos + 1 + stride], dtype=np.uint8).copy()
        pos += 1 + stride
        cur = line.copy()
        if f == 0:
            pass
        elif f == 1:
            for i in range(bpp, stride):
                cur[i] = (int(cur[i]) + int(cur[i - bpp])) & 0xFF
        elif f == 2:
            cur = (line.astype(np.int32) + prev.astype(np.int32)).astype(np.uint8)
        elif f == 3:
            for i in range(stride):
                left = int(cur[i - bpp]) if i >= bpp else 0
                cur[i] = (int(cur[i]) + ((left + int(prev[i])) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = int(cur[i - bpp]) if i >= bpp else 0
                b = int(prev[i])
                c = int(prev[i - bpp]) if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (int(cur[i]) + pred) & 0xFF
        out[y] = cur
        prev = cur
    return out


class TestUnfilter(unittest.TestCase):
    def test_all_filters_match_the_spec(self):
        rng = np.random.default_rng(11)
        h, w, bpp = 6, 9, 3
        stride = w * bpp
        for f in range(5):
            rows = []
            for _ in range(h):
                rows.append(bytes([f]) + rng.integers(0, 256, stride, dtype=np.uint8).tobytes())
            raw = b"".join(rows)
            got = png._unfilter(raw, h, w, bpp)
            want = _reference_unfilter(raw, h, w, bpp)
            self.assertTrue(np.array_equal(got, want), f"filter {f}")

    def test_truncated_data_raises(self):
        with self.assertRaises(ValueError):
            png._unfilter(b"\x00\x01\x02", 2, 2, 3)


class TestDctl(unittest.TestCase):
    def test_no_contrast_slider(self):
        text = dctl.build("portra400")
        self.assertNotIn("DEFINE_UI_PARAMS(CONTRAST", text)

    def test_monochrome_flag(self):
        self.assertIn("#define MONO 1", dctl.build("hp5"))
        self.assertIn("#define MONO 0", dctl.build("portra400"))

    def test_grain_noise_is_sigma_matched(self):
        text = dctl.build("portra400")
        self.assertIn("3.4641016f", text)
        self.assertEqual(text.count("0.65f * nc"), 3)

    def test_braces_balance(self):
        for name in stocks.STOCKS:
            text = dctl.build(name)
            self.assertEqual(text.count("{"), text.count("}"), name)
            self.assertEqual(text.count("("), text.count(")"), name)

    def test_printer_balance_is_baked(self):
        stock = _stock("portra400")
        _, _, _, _, balance = pipeline._calibrate(stock, 1.0)
        text = dctl.build(stock)
        for i, tag in enumerate(("PB0", "PB1", "PB2")):
            line = [l for l in text.splitlines() if l.startswith(f"#define {tag}")][0]
            self.assertAlmostEqual(float(line.split()[-1].rstrip("f")), balance[i], places=5)


class TestCinemaStocks(unittest.TestCase):
    def test_composition_is_explicit(self):
        a = stocks.get("vision3_500t@kodak_2383")
        b = stocks.get("vision3_500t@fuji_3510")
        self.assertEqual(a["neg"], b["neg"])
        self.assertNotEqual(a["prt"], b["prt"])

    def test_default_print_applies(self):
        self.assertEqual(stocks.get("vision3_500t")["label"], "Kodak Vision3 500T / Kodak 2383")

    def test_unknown_print_names_itself(self):
        with self.assertRaises(KeyError) as ctx:
            stocks.get("vision3_500t@nope")
        self.assertIn("unknown print stock", str(ctx.exception))

    def test_every_cinema_pair_renders(self):
        for neg in stocks.NEGATIVE:
            for prt in stocks.PRINT:
                stock = stocks.compose(neg, prt)
                out = pipeline.chain(np.full((2, 2, 3), 0.18), stock,
                                     halation_amount=0, grain_amount=0)
                self.assertTrue(np.all(np.isfinite(out)), f"{neg}@{prt}")



class TestCatalogueFreeze(unittest.TestCase):
    def test_original_817_keys_keep_their_order(self):
        import hashlib

        keys = list(stocks.all_stocks())[:817]
        self.assertEqual(keys[0], "vision3_50d")
        self.assertEqual(keys[816], "fuji_8532@fuji_3513d")
        self.assertEqual(hashlib.sha256("\n".join(keys).encode()).hexdigest(),
                         "7f924bb2a45d3e1486957e70f3069cd28d67576b6756108b4590399cc2ba3e72")

    def test_new_reference_stocks_are_available(self):
        self.assertIn("ilfobrom_galerie_fb1k", stocks.PRINT)
        for key in ("fuji_8563", "portra800_push1",
                    "portra800_push2", "verita200d", "fujifilmc200",
                    "fujifilmxtra400", "kodakektachrome100", "violetshift",
                    "kodakchrome100", "fujivelvet100", "fujichrome100f",
                    "eastmanxx2302"):
            self.assertIn(key, stocks.STOCKS)
        self.assertIn("eastmanxx2302", stocks.STILLS)

if __name__ == "__main__":
    unittest.main()


class TestEveryFrameSize(unittest.TestCase):
    """Small to big: the chain must survive any shape a host hands it."""

    SHAPES = [(1, 1, 3), (2, 7, 3), (7, 2, 3), (16, 16, 3), (64, 64, 3),
              (513, 257, 3), (1, 4096, 3), (4096, 1, 3)]

    def test_extreme_shapes_render_finite_and_in_range(self):
        stock = _stock("portra400")
        for shape in self.SHAPES:
            img = np.random.default_rng(3).random(shape)
            out = pipeline.chain(img, stock, halation_amount=1.0, grain_amount=0.3)
            self.assertEqual(out.shape, shape)
            self.assertTrue(np.all(np.isfinite(out)), shape)
            self.assertGreaterEqual(float(out.min()), 0.0, shape)
            self.assertLessEqual(float(out.max()), 1.0, shape)

    def test_large_radius_on_a_tiny_frame_does_not_explode(self):
        img = np.random.default_rng(4).random((8, 8, 3))
        out = pipeline.chain(img, _stock("portra400"), halation_amount=1.5,
                             halation_radius=60.0, grain_amount=0.0)
        self.assertTrue(np.all(np.isfinite(out)))
