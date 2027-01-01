"""The portable look document, and the preset library built from it."""

import glob
import json
import os
import tempfile
import unittest

import numpy as np

from filmlab import cli
from filmlab import look as look_mod
from filmlab import pipeline, png, stocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestLookDocument(unittest.TestCase):
    def test_roundtrip_through_disk(self):
        look = look_mod.from_stock("vision3_500t@fuji_3510")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "look.json")
            look_mod.save(look, path)
            back = look_mod.load(path)
        self.assertEqual(back["name"], look["name"])
        self.assertEqual(look_mod.stock_name(back), "vision3_500t@fuji_3510")

    def test_look_and_direct_chain_agree(self):
        img = np.array([[[0.4623, 0.4623, 0.4623], [0.8, 0.2, 0.1]]])
        look = look_mod.from_stock("portra400")
        b = pipeline.chain(img, stocks.get("portra400"), halation_amount=0, grain_amount=0,
                           contrast=1.08, midtone_expansion=0.18, chroma_expansion=0.08)
        # the look carries the stock's own halation and grain, so compare with
        # those switched off in both
        for side in ("negative", "print"):
            look["textures"][side]["halation"]["enabled"] = False
            look["textures"][side]["grain"]["enabled"] = False
        a = look_mod.apply(img, look)
        self.assertLess(float(np.abs(a - b).max()), 1e-12)

    def test_rejects_wrong_format(self):
        look = look_mod.from_stock("portra400")
        look["format"] = "something/else"
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("unsupported look format", str(ctx.exception))

    def test_rejects_out_of_range_with_the_field_named(self):
        look = look_mod.from_stock("portra400")
        look["stages"]["negative"]["push"] = 99
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("stages.negative.push", str(ctx.exception))

    def test_rejects_missing_stage(self):
        look = look_mod.from_stock("portra400")
        del look["textures"]["print"]["halation"]
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("textures.print.halation", str(ctx.exception))

    def test_rejects_unknown_stock(self):
        look = look_mod.from_stock("portra400")
        look["stock"] = {"still": "nope400"}
        with self.assertRaises(KeyError):
            look_mod.validate(look)

    def test_disabled_stage_does_nothing(self):
        look = look_mod.from_stock("portra400")
        look["textures"]["negative"]["grain"]["enabled"] = False
        look["textures"]["negative"]["grain"]["amount"] = 0.9
        kwargs = look_mod.chain_kwargs(look)
        self.assertEqual(kwargs["grain_amount"], 0.0)

    def test_print_bleach_travels_in_the_print_stage(self):
        look = look_mod.from_stock("portra400")
        look["stages"]["print"]["bleach"] = 0.6
        self.assertEqual(look_mod.chain_kwargs(look)["prt_bleach"], 0.6)
        del look["stages"]["print"]["bleach"]
        self.assertEqual(look_mod.chain_kwargs(look)["prt_bleach"], 0.0)
        look["stages"]["print"]["bleach"] = 9
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("stages.print.bleach", str(ctx.exception))

    def test_input_transfer_travels_in_the_look(self):
        look = look_mod.from_stock("portra400")
        for transfer in ("srgb", "linear", "acescct", "davinci_intermediate"):
            look["input"] = transfer
            self.assertEqual(look_mod.chain_kwargs(look)["input_transfer"], transfer)
        look["input"] = "logc4"
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("input must be one of", str(ctx.exception))

    def test_diffusion_travels_in_the_look(self):
        look = look_mod.from_stock("portra400")
        look["diffusion"] = {"amount": 0.4, "radius": 70.0}
        kw = look_mod.chain_kwargs(look)
        self.assertAlmostEqual(kw["diffusion_amount"], 0.4)
        self.assertAlmostEqual(kw["diffusion_radius"], 70.0)
        look["diffusion"]["radius"] = 999
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("diffusion.radius", str(ctx.exception))

    def test_stock_lab_trims_travel_in_the_look(self):
        look = look_mod.from_stock("portra400")
        look["stages"]["negative"]["toe_scale"] = 1.6
        look["stages"]["print"]["base_density"] = 0.02
        kw = look_mod.chain_kwargs(look)
        self.assertEqual(kw["neg_toe_scale"], 1.6)
        self.assertAlmostEqual(kw["prt_dmin_offset"], 0.02)
        # a look written before the Stock Lab fields existed still loads
        del look["stages"]["negative"]["toe_scale"]
        self.assertEqual(look_mod.chain_kwargs(look)["neg_toe_scale"], 1.0)
        look["stages"]["print"]["shoulder_scale"] = 9
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("stages.print.shoulder_scale", str(ctx.exception))

    def test_printer_power_travels_in_the_print_stage(self):
        look = look_mod.from_stock("portra400")
        look["stages"]["print"]["power"] = 0.6
        self.assertEqual(look_mod.chain_kwargs(look)["printer_power"], 0.6)
        # a look written before the field existed means zero, not an error
        del look["stages"]["print"]["power"]
        self.assertEqual(look_mod.chain_kwargs(look)["printer_power"], 0.0)
        look["stages"]["print"]["power"] = 99
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("stages.print.power", str(ctx.exception))

    def test_two_texture_stages_reach_the_chain(self):
        look = look_mod.from_stock("portra400")
        look["textures"]["sync"] = False
        look["textures"]["print"]["grain"]["amount"] = 0.55
        look["textures"]["print"]["halation"]["amount"] = 0.9
        look["textures"]["print"]["grain"]["seed"] = 7
        kw = look_mod.chain_kwargs(look)
        self.assertFalse(kw["texture_sync"])
        self.assertEqual(kw["prt_grain_amount"], 0.55)
        self.assertEqual(kw["prt_halation_amount"], 0.9)
        self.assertEqual(kw["prt_grain_seed"], 7)
        one = look_mod.apply(np.full((4, 4, 3), 0.3), look)
        look["textures"]["sync"] = True
        two = look_mod.apply(np.full((4, 4, 3), 0.3), look)
        self.assertFalse(np.allclose(one, two), "sync off must change the render")

    def test_version_one_look_still_loads_and_renders_the_same(self):
        """A /1 file had one texture stage, applied in the negative."""
        v1 = {
            "format": "filmlab.look/1",
            "name": "old",
            "stock": {"still": "portra400"},
            "stages": {
                "negative": {"enabled": True, "exposure": 0.0, "push": 0.0},
                "print": {"enabled": True, "contrast": 1.0, "printer": [0, 0, 0]},
                "halation": {"enabled": True, "amount": 0.26, "radius": 9.0,
                             "threshold": 0.55},
                "grain": {"enabled": True, "amount": 0.2, "size": 0.8, "seed": 0},
            },
            "bleach": 0.0,
            "saturation": 1.0,
            "amount": 1.0,
            "input": "srgb",
        }
        up = look_mod.validate(v1)
        self.assertEqual(up["format"], look_mod.FORMAT)
        self.assertTrue(up["textures"]["sync"])
        self.assertEqual(up["textures"]["negative"]["grain"]["amount"], 0.2)
        img = np.full((6, 6, 3), 0.42)
        self.assertTrue(np.array_equal(
            look_mod.apply(img, v1),
            pipeline.chain(img, stocks.get("portra400"),
                           halation_amount=0.26, grain_amount=0.2, seed=0)))

    def test_bleach_and_amount_reach_the_chain(self):
        img = np.array([[[0.8, 0.2, 0.1]]])
        strong = look_mod.from_stock("portra400")
        strong["bleach"] = 1.0
        none = look_mod.from_stock("portra400")
        a = look_mod.apply(img, strong)[0, 0]
        b = look_mod.apply(img, none)[0, 0]
        self.assertLess(float(a.max() - a.min()), float(b.max() - b.min()))


class TestPresetLibrary(unittest.TestCase):
    def test_every_shipped_preset_is_valid_and_renders(self):
        paths = sorted(glob.glob(os.path.join(ROOT, "presets", "*.json")))
        self.assertGreater(len(paths), 5)
        img = np.full((2, 2, 3), 0.42)
        for path in paths:
            look = look_mod.load(path)
            out = look_mod.apply(img, look)
            self.assertTrue(np.all(np.isfinite(out)), path)
            self.assertLessEqual(float(out.max()), 1.0, path)

    def test_preset_names_are_unique(self):
        names = [look_mod.load(p)["name"] for p in glob.glob(os.path.join(ROOT, "presets", "*.json"))]
        self.assertEqual(len(names), len(set(names)))

    def test_presets_cover_stills_and_cinema(self):
        paths = glob.glob(os.path.join(ROOT, "presets", "*.json"))
        keys = [look_mod.stock_name(look_mod.load(p)) for p in paths]
        self.assertTrue(any("@" in k for k in keys), "no cinema pairing in the library")
        self.assertTrue(any("@" not in k for k in keys), "no still film in the library")


class TestCommandLine(unittest.TestCase):
    """The CLI is a documented path, so it gets a test, not a claim."""

    def _scene(self, d):
        src = os.path.join(d, "in.png")
        ramp = np.linspace(0, 1, 16)[None, :, None].repeat(4, 0).repeat(3, 2)
        png.write(src, (ramp * 65535).astype(np.uint16))
        return src

    def test_apply_renders_a_look_document(self):
        """`filmlab apply in.png out.png --look presets/x.json`, as the README says."""
        look_path = os.path.join(ROOT, "presets", "portra-400.json")
        with tempfile.TemporaryDirectory() as d:
            src = self._scene(d)
            dst = os.path.join(d, "out.png")
            self.assertEqual(cli.main(["apply", src, dst, "--look", look_path]), 0)
            got = png.read(dst)
            want = look_mod.apply(png.read(src), look_mod.load(look_path))
            self.assertLess(float(np.abs(got - want).max()), 1e-3)

    def test_apply_still_takes_a_fitted_stock_and_flags(self):
        with tempfile.TemporaryDirectory() as d:
            src = self._scene(d)
            dst = os.path.join(d, "out.png")
            self.assertEqual(cli.main(["apply", src, dst, "--stock", "portra400",
                                       "--grain", "0.4", "--exposure", "0.5",
                                       "--printer-power", "0.4"]), 0)
            want = pipeline.chain(png.read(src), stocks.get("portra400"),
                                  grain_amount=0.4, exposure=0.5, printer_power=0.4)
            self.assertLess(float(np.abs(png.read(dst) - want).max()), 1e-3)

    def test_apply_refuses_to_mix_a_look_with_stage_flags(self):
        look_path = os.path.join(ROOT, "presets", "portra-400.json")
        with tempfile.TemporaryDirectory() as d:
            src = self._scene(d)
            dst = os.path.join(d, "out.png")
            with self.assertRaises(SystemExit):
                cli.main(["apply", src, dst, "--look", look_path, "--grain", "0.4"])


class TestGeneratedTables(unittest.TestCase):
    def test_plugin_tables_include_every_preset(self):
        """The plugin menu must match presets/, or users see a stale list."""
        header = open(os.path.join(ROOT, "ofx", "src", "stocks_generated.h")).read()
        for path in glob.glob(os.path.join(ROOT, "presets", "*.json")):
            name = json.load(open(path))["name"]
            self.assertIn(f'"{name}"', header, f"{name} missing from the plugin table")


if __name__ == "__main__":
    unittest.main()
