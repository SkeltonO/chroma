"""Collection integrity checks. Host validation is a separate operation."""
import unittest

from tools.powergrade_collections import ROOT, read, resolve


class PowerGradeCollections(unittest.TestCase):
    def setUp(self):
        self.data = read(ROOT / "powergrades/manifests/collections.json")

    def test_catalogue(self):
        result = resolve(self.data)
        self.assertEqual(len(result["collections"]), 10)
        self.assertEqual(len(result["definitions"]), 12)
        self.assertEqual(len({item["architecture"] for item in result["definitions"].values()}), 6)
        self.assertEqual(result["native_status"], "pending")
        self.assertNotIn("private_studio", self.data)
        self.assertEqual(len(result["private_studio"]), 4)
        self.assertIn("davinci_wide_gamut", result["profiles"])
        silver = result["definitions"]["chroma-silver-001"]
        self.assertEqual(silver["nodes"][1:4], ["Film Negative Space",
                         "CHROMA Negative (monochrome)", "CHROMA Print (monochrome)"])
        self.assertIn("com.filmlab.ofx.print", silver["required_plugins"])

    def test_incomplete_modular_dependencies(self):
        self.data["additional_plugins"].clear()
        with self.assertRaisesRegex(ValueError, "incomplete modular"):
            resolve(self.data)

    def test_invented_plugin(self):
        self.data["additional_plugins"]["chroma-natural-001"] = ["com.filmlab.ofx.rapid"]
        with self.assertRaisesRegex(ValueError, "OFX dependency"):
            resolve(self.data)

    def test_invalid_membership(self):
        for key in ("chroma-calibration-001", "invented", "chroma-natural-001"):
            with self.subTest(key=key):
                ids = self.data["collections"]["Rapid"]["grades"]
                ids.append(key)
                with self.assertRaisesRegex(ValueError, "invalid collection Rapid"):
                    resolve(self.data)
                ids.pop()

    def test_missing_family(self):
        del self.data["collections"]["Restoration"]
        with self.assertRaisesRegex(ValueError, "ten collection"):
            resolve(self.data)

    def test_unverified_host_claim(self):
        self.data["native_status"] = "verified"
        with self.assertRaisesRegex(ValueError, "native status"):
            resolve(self.data)
