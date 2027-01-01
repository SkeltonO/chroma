"""Resolve stores choice indices, so the stock look menu must remain stable."""
import json
from pathlib import Path
import unittest


class PresetOrderTests(unittest.TestCase):
    def test_film_look_menu(self):
        root = Path(__file__).resolve().parents[1]
        presets = sorted((root / "presets").glob("*.json"))
        labels = [json.loads(path.read_text(encoding="utf-8"))["name"]
                  for path in presets[14:29]]
        self.assertEqual(labels, [
            "Fine Grain", "Print Timing", "Small Format", "Warm Print",
            "250D Print", "500T Silver", "Fine Colour", "Dual Emulsion", "Eterna Print",
            "Daylight 2383", "Tungsten Premier", "Eterna Chrome",
            "Night 3510", "Eterna Pastel", "Silver 2302",
        ])
        for label in labels:
            filename = label.lower().replace(" ", "-") + "-look.dctl"
            self.assertTrue((root / "dctl" / filename).is_file(), filename)
