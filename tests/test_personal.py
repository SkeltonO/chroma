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
