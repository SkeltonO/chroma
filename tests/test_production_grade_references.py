"""Check reproducibility of the single-node production references."""
import re
import tempfile
import unittest
from pathlib import Path

from tools.gen_production_pg_dctls import RECIPES, ROOT, generate


class ProductionReferences(unittest.TestCase):
    def test_every_recipe_has_one_reproducible_reference(self):
        recipes = sorted(p.name for p in (ROOT / "powergrades/production").glob("*.json"))
        self.assertEqual([r[0] for r in RECIPES], recipes)
        with tempfile.TemporaryDirectory() as directory:
            files = generate(Path(directory))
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
