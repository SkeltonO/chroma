"""Check reproducibility of the single-node PowerGrade references."""
import re
import tempfile
import unittest

from tools.gen_production_pg_dctls import RECIPES, ROOT, TRANSFER_REFERENCES, generate
from tools.transfer_dctl import sources as transfer_sources


class ProductionReferences(unittest.TestCase):
    def test_every_recipe_has_one_reproducible_reference(self):
        recipes = sorted(p.name for p in (ROOT / "powergrades/production").glob("*.json"))
        self.assertEqual([r[0] for r in RECIPES], recipes)
        with tempfile.TemporaryDirectory() as directory:
            files = generate(directory, include_transfer=False)
            self.assertEqual(len(set(files)), len(recipes))
            for path, recipe in zip(files, RECIPES):
                filename, stem, _, defaults, natural, preserve, _ = recipe
                with self.subTest(recipe=filename):
                    self.assertEqual(path.stem, stem)
                    self.assertEqual(path.read_bytes(), (ROOT / "dctl" / path.name).read_bytes())
                    shader = path.read_text()
                    self.assertIn("powergrades/production/" + filename, shader)
                    self.assertIn(f"#define NATURAL_V1 {int(natural)}", shader)
                    for param, expected in dict(defaults, PRESERVE_NEGATIVES=int(preserve)).items():
                        values = re.findall(
                            rf"^DEFINE_UI_PARAMS\({param}, [^,]+, [^,]+, ([^,]+),", shader, re.M
                        )
                        self.assertEqual(len(values), 1, param)
                        self.assertAlmostEqual(float(values[0].rstrip("f")), expected, msg=param)

    def test_transfer_references_use_supported_combined_sources(self):
        available = dict(transfer_sources())
        with tempfile.TemporaryDirectory() as directory:
            paths = generate(directory)
            self.assertEqual(len(paths), len(RECIPES) + len(TRANSFER_REFERENCES))
            # Existing production outputs remain byte-identical at the front.
            for path, recipe in zip(paths[:len(RECIPES)], RECIPES):
                self.assertEqual(path.stem, recipe[1])
                self.assertEqual(path.read_bytes(), (ROOT / "dctl" / path.name).read_bytes())
            transfer_paths = paths[len(RECIPES):]
            self.assertEqual(
                [path.stem for path in transfer_paths],
                [stem for _, stem, _ in TRANSFER_REFERENCES],
            )
            self.assertEqual(
                [process for process, _, _ in TRANSFER_REFERENCES], ["III", "IV"]
            )
            for path, (process, _, description) in zip(transfer_paths, TRANSFER_REFERENCES):
                with self.subTest(process=process):
                    source = available[f"Transfer_{process}_Combined.dctl"]
                    text = path.read_text()
                    self.assertIn(f"Technicolor Process {process}", text)
                    self.assertIn(description, text)
                    self.assertIn("Negative/Print is a split density pair", text)
                    self.assertTrue(text.endswith(source))
                    self.assertEqual(path.read_bytes(), (ROOT / "dctl" / path.name).read_bytes())
                    # Split stages need an adjacent float density node pair.
                    for stage in ("Negative", "Print"):
                        self.assertNotIn(f"Transfer_{process}_{stage}.dctl", text)
            names = {path.name for path in paths}
            for process in ("III", "IV"):
                for stage in ("Negative", "Print"):
                    self.assertNotIn(f"Transfer_{process}_{stage}.dctl", names)
