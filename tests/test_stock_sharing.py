"""Round-trip stock editor documents across independent user libraries."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from filmlab import panel


class TestStockSharing(unittest.TestCase):
    def test_share_and_reopen(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
            source = panel.PanelModel("portra400")
            source.set("stages.negative.push", 1.)
            curves = {"negative_dye": [[.05]*9, [.01]*9, [-.03]*9]}
            source.set("curves", curves)
            source.preset("save", "My film")
            source.preset("export", "My film")
            exported = Path(home)/"Downloads/FilmLab-My film.json"
            doc = json.loads(exported.read_text())
            self.assertEqual(doc["curves"], curves)
            self.assertEqual(doc["stages"]["negative"]["push"], 1.)
            reopened = panel.PanelModel()
            reopened.preset("load", "My film")
            self.assertEqual(reopened.look, doc)
            library = Path(home)/"recipient"
            dest = panel.PanelModel(presets_dir=library)
            dest.preset("import", "My film", doc)
            self.assertEqual(dest.look, doc)
            with self.assertRaises(ValueError):
                dest.preset("import", "My film", doc)
            with self.assertRaises(ValueError):
                source.preset("export", "My film")
            again = panel.PanelModel(presets_dir=library)
            again.preset("load", "My film")
            self.assertEqual(again.look, doc)
            with patch.dict(os.environ, {"FILMLAB_LUT_DIR": home}):
                again.preset("cube", "My film")
            cube = Path(home)/"FilmLab-My film.cube"
            self.assertIn("LUT_3D_SIZE 33", cube.read_text())

    def test_bad_file_leaves_library_and_look_unchanged(self):
        with tempfile.TemporaryDirectory() as home:
            model = panel.PanelModel(presets_dir=home)
            original = model.look
            for name, doc in (("../escape", original), ("wrong", {}), ("bad", {"format": "unknown"})):
                with self.assertRaises(ValueError):
                    model.preset("import", name, doc)
            self.assertIs(model.look, original)
            self.assertEqual(os.listdir(home), [])

    def test_standalone_cube_grid_order_and_collision(self):
        import numpy as np
        from filmlab import pipeline, stocks, look
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}):
            model = panel.PanelModel()
            model.set("curves", {"print": [[.13]*9, [0]*9, [0]*9]})
            model.set("textures.negative.grain.enabled", False)
            model.set("textures.negative.halation.enabled", False)
            model.preset("download", "Review", size=17)
            path = Path(home)/"Downloads/FilmLab-Review.cube"
            contents = path.read_text()
            self.assertIn("LUT_3D_SIZE 17", contents)
            grid = np.loadtxt(path, skiprows=4)
            self.assertEqual(grid.shape, (17**3, 3))
            patches = np.array([[[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]])
            expected = pipeline.chain(patches, stocks.get(look.stock_name(model.look)),
                                      **look.chain_kwargs(model.look))
            np.testing.assert_allclose(grid[[16, 16*17, 16*17**2]], expected[0].clip(0, 1), atol=1e-6)
            with self.assertRaises(ValueError):
                model.preset("download", "Review", size=17)
            self.assertEqual(path.read_text(), contents)
            with self.assertRaises(ValueError):
                model.preset("download", "Too big", size=999)

    def test_manage_personal_presets(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as factory:
            model = panel.PanelModel(presets_dir=folder)
            model.factory_dir = factory
            model.save(Path(factory)/"Factory.json")
            self.assertFalse(model.presets()[0]["custom"])
            for action in ("delete", "rename", "save"):
                with self.assertRaises(ValueError):
                    model.preset(action, "Factory", new_name="User")
            model.preset("save", "First")
            model.set("stages.negative.push", 1.)
            model.preset("rename", "First", new_name="Second")
            self.assertEqual(model.look["stages"]["negative"]["push"], 1.)
            self.assertFalse((Path(folder)/"First.json").exists())
            self.assertEqual([(item["name"], item["custom"]) for item in model.presets()],
                             [("Second", True), ("Factory", False)])
            model.preset("save", "Second")
            model.preset("load", "Second")
            self.assertEqual(model.look["stages"]["negative"]["push"], 1.)
            model.preset("save", "Third")
            for target in ("Third", "../bad"):
                with self.assertRaises(ValueError):
                    model.preset("rename", "Second", new_name=target)
            self.assertTrue((Path(folder)/"Second.json").exists())
            model.preset("delete", "Second")
            self.assertFalse((Path(folder)/"Second.json").exists())
