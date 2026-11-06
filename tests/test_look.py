"""The portable look document, and the preset library built from it."""

import glob
import json
import os
import tempfile
import unittest

import numpy as np

from filmlab import look as look_mod
from filmlab import pipeline, stocks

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
        a = look_mod.apply(img, look)
        b = pipeline.chain(img, stocks.get("portra400"), halation_amount=0, grain_amount=0)
        # the look carries the stock's own halation and grain, so compare with
        # those switched off in both
        look["stages"]["halation"]["enabled"] = False
        look["stages"]["grain"]["enabled"] = False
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
        del look["stages"]["halation"]
        with self.assertRaises(ValueError) as ctx:
            look_mod.validate(look)
        self.assertIn("halation", str(ctx.exception))

    def test_rejects_unknown_stock(self):
        look = look_mod.from_stock("portra400")
        look["stock"] = {"still": "nope400"}
        with self.assertRaises(KeyError):
            look_mod.validate(look)

    def test_disabled_stage_does_nothing(self):
        look = look_mod.from_stock("portra400")
        look["stages"]["grain"]["enabled"] = False
        look["stages"]["grain"]["amount"] = 0.9
        kwargs = look_mod.chain_kwargs(look)
        self.assertEqual(kwargs["grain_amount"], 0.0)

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


class TestGeneratedTables(unittest.TestCase):
    def test_plugin_tables_include_every_preset(self):
        """The plugin menu must match presets/, or users see a stale list."""
        header = open(os.path.join(ROOT, "ofx", "src", "stocks_generated.h")).read()
        for path in glob.glob(os.path.join(ROOT, "presets", "*.json")):
            name = json.load(open(path))["name"]
            self.assertIn(f'"{name}"', header, f"{name} missing from the plugin table")


if __name__ == "__main__":
    unittest.main()
