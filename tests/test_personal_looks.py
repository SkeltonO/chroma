import json
import unittest
from pathlib import Path

from filmlab import dctl, look

REPO = Path(__file__).resolve().parent.parent
FOLDER = REPO / "personal-looks"
EXPECTED = (
    "Natural Editorial", "Direct Flash", "Flash and Ambient Balance",
    "Concert LED Control", "Low-Light Documentary", "Fashion Neutral",
    "Fashion Density", "Cinematic Natural", "Controlled Colour Separation",
    "Warm Print", "Cool Urban", "Monochrome Silver", "Monochrome Graphic",
    "Experimental Colour", "Clean Digital Master",
)


class PersonalLooks(unittest.TestCase):
    def test_fifteen_named_configurations_stay_separate_from_presets(self):
        files = sorted(FOLDER.glob("*.json"))
        self.assertEqual(len(files), 15)
        names = []
        for path in files:
            doc = look.load(path)
            self.assertEqual(doc["format"], "filmlab.look/2")
            names.append(doc["name"])
            # Each document is a usable starting look and renders to a DCTL.
            self.assertIn("float3 transform", dctl.build_preset(doc))
            for stage in ("negative", "print"):
                self.assertIn("enabled", doc["stages"][stage])
        self.assertEqual(sorted(names), sorted(EXPECTED))
        # Kept separate from the factory preset folder: no shared file names.
        factory_files = {p.name for p in (REPO / "presets").glob("z-look-*.json")}
        self.assertFalse(factory_files & {p.name for p in files})

    def test_my_looks_do_not_use_defaults_only(self):
        # Personal starting points must actually differ from the neutral stock.
        for path in sorted(FOLDER.glob("*.json")):
            doc = look.load(path)
            stock = look.stock_name(doc)
            neutral = look.from_stock(stock)
            self.assertNotEqual(doc, neutral, path.name)


if __name__ == "__main__":
    unittest.main()
