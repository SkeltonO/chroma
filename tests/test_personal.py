from pathlib import Path
import tempfile
import unittest

from filmlab.panel import PanelModel


class PersonalMenu(unittest.TestCase):
    def test_menu_follows_library(self):
        with tempfile.TemporaryDirectory() as folder:
            model = PanelModel(presets_dir=folder)
            menu = Path(folder) / ".ofx-menu"
            model.set("stages.negative.exposure", .75)
            model.set("stages.print.power", -.25)
            model.set("curves", {"negative_dye": [[.05]*9]*3})
            model.preset("save", "Sample")
            self.assertIn("Sample\tvision3_500t@kodak_2383\t0.75\t-0.25\tFL2 ", menu.read_text())
            model.preset("rename", "Sample", new_name="Portrait")
            self.assertTrue(menu.read_text().startswith("Portrait\t"))
            model.preset("delete", "Portrait")
            self.assertEqual(menu.read_text(), "")

    def test_duplicate_and_history_preserve_originals(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as factory:
            root = Path(folder)
            model = PanelModel(presets_dir=folder)
            model.factory_dir = factory
            source = Path(factory) / "Film.json"
            model.save(source)
            original = source.read_bytes()
            model.set("stages.negative.exposure", .75)
            model.preset("duplicate", "Film", new_name="Copy")
            self.assertEqual(model.look["stages"]["negative"]["exposure"], .75)
            self.assertEqual(source.read_bytes(), original)
            self.assertIn("Copy\t", (root / ".ofx-menu").read_text())
            first = (root / "Copy.json").read_bytes()
            with self.assertRaises(ValueError):
                model.preset("duplicate", "Film", new_name="Copy")
            model.preset("save", "Copy")
            second = (root / "Copy.json").read_bytes()
            self.assertNotEqual(first, second)
            model.preset("delete", "Copy")
            self.assertEqual({p.read_bytes() for p in (root / ".history").glob("*.json")},
                             {first, second})
            self.assertEqual([p["name"] for p in model.presets()], ["Film"])
