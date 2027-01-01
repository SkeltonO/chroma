"""Workflow manifest integrity. Resolve execution remains a host operation."""
import unittest

from tools.powergrade_collections import ROOT, read
from tools.powergrade_workflows import validate


class PowerGradeWorkflows(unittest.TestCase):
    def setUp(self):
        self.data = read(ROOT / "powergrades/manifests/workflows.json")

    def test_index(self):
        result = validate(self.data)
        self.assertEqual(result["native_status"], "pending")
        self.assertEqual(len(result["film_elements"]["recipes"]), 10)
        self.assertIn("default-resolve", result["workflows"])
        self.assertIn("group-pre-clip-idt", result["workflows"])
        utility = result["collections"]["Utility"]["grades"]
        self.assertEqual(utility, ["chroma-calibration-001"])
        grouped = {gid for ids in result["collections"]["Film Stock"]["groups"].values() for gid in ids}
        self.assertEqual(len(grouped), 11)
        self.assertNotIn("chroma-calibration-001", grouped)
        self.assertNotIn("chroma-calibration-001", result["collections"]["Foundation"]["grades"])
        self.assertEqual(len(result["collections"]["Film Stock"]["groups"]), 7)
        self.assertIn("chroma-natural-001",
                      result["collections"]["Film Stock"]["groups"]["Vision3 500T / Kodak 2383"])

    def test_unknown_control(self):
        workflow = next(w for w in self.data["workflows"] if w["id"] == "default-resolve")
        workflow["controls"].append("inventedControl")
        with self.assertRaisesRegex(ValueError, "unknown control identifier"):
            validate(self.data)

    def test_unverified_status_rejected(self):
        self.data["native_status"] = "verified"
        with self.assertRaisesRegex(ValueError, "native workflow status"):
            validate(self.data)

    def test_recipe_drift_rejected(self):
        workflow = next(w for w in self.data["workflows"] if w["id"] == "film-elements-starts")
        workflow["elements"]["recipes"] = workflow["elements"]["recipes"][:-1]
        with self.assertRaisesRegex(ValueError, "recipe list drifted"):
            validate(self.data)

    def test_film_elements_must_be_opt_in(self):
        workflow = next(w for w in self.data["workflows"] if w["id"] == "film-elements-starts")
        workflow["elements"]["defaults"]["feEnabled"] = 1
        with self.assertRaisesRegex(ValueError, "opt-in"):
            validate(self.data)
