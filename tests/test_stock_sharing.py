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
