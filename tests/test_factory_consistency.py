"""Factory catalogue consistency against native rows, presets and Film Elements."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from filmlab import __version__
from tools import factory_consistency as fc
from tools.factory_consistency import check, load


class FactoryConsistency(unittest.TestCase):
    def copy_root(self, tmp, data):
        root = Path(tmp)
        (root / "presets").mkdir()
        (root / "factory").mkdir()
        (root / "ofx/src").mkdir(parents=True)
        for path in (fc.ROOT / "presets").glob("*.json"):
            (root / "presets" / path.name).write_bytes(path.read_bytes())
        (root / "factory/looks.json").write_text(json.dumps(data))
        for name in ("factory_rows.inc", "element_controls.h"):
            (root / "ofx/src" / name).write_bytes((fc.ROOT / "ofx/src" / name).read_bytes())
        return root

    def test_catalogue(self):
        result = check()
        self.assertEqual(result["looks"], 34)
        self.assertEqual(result["presets"], 29)
        self.assertEqual(len(result["families"]), 8)
        self.assertEqual(len(result["film_elements_recipes"]), 10)
        self.assertEqual(load()["engine"], __version__)

    def test_process_swap_rejected(self):
        data = load()
        data["looks"][-1]["dependencies"]["processingMode"] = 8
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "native process mismatch"):
                check(self.copy_root(tmp, data))

    def test_duplicate_name_rejected(self):
        data = load()
        data["looks"][1]["name"] = data["looks"][0]["name"]
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "duplicate or malformed"):
                check(self.copy_root(tmp, data))

    def test_out_of_range_value_rejected(self):
        data = load()
        data["looks"][0]["parameters"]["contrast"] = 9
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "out-of-range contrast"):
                check(self.copy_root(tmp, data))

    def test_monochrome_saturation_rejected(self):
        data = load()
        index = next(i for i, look in enumerate(data["looks"]) if look["mono"])
        data["looks"][index]["parameters"]["saturation"] = 0.2
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "must have zero saturation"):
                check(self.copy_root(tmp, data))
