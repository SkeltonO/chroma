"""Exercise the actual descriptor dispatch, including preset controls."""
import csv
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class DescriptorInventory(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "requires a C++17 compiler")
    def test_all_effects_and_preset_controls(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "defaults"
            subprocess.run(["c++", "-std=c++17", "-Iofx/src", "-Iofx/include",
                            "tools/ofx_defaults.cpp", "-o", exe], cwd=root, check=True)
            output = subprocess.check_output([exe], text=True)
        effects = {}
        for row in csv.DictReader(io.StringIO(output), delimiter="\t"):
            fields = effects.setdefault(row["effect"], {})
            self.assertNotIn(row["id"], fields)
            fields[row["id"]] = row
        self.assertEqual(list(effects), ["Light", "Studio", "Lab", "Lens", "LookDev",
                                         "Negative", "Print", "Diffusion", "NegativeSpace"])
        for name, fields in effects.items():
            for key in ("filmPresetFile", "filmPresetSave", "filmPresetLoad"):
                self.assertIn(key, fields, name)
        self.assertEqual(effects["NegativeSpace"]["fnwsAutoContext"]["explicit_default"], "1")
        for effect in ("Light", "Studio", "Lab", "Negative", "Print"):
            for key, value in (("naturalSkinBalance", .72), ("naturalShadowDetail", .65),
                               ("naturalShoulder", .35)):
                if effect in ("Studio", "Lab") or key in effects[effect]:
                    expected = value if effect in ("Studio", "Lab") else 0.0
                    self.assertEqual(float(effects[effect][key]["explicit_default"]), expected,
                                     (effect, key))
