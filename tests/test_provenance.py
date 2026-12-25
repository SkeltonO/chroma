"""Every stock must be traceable to a manufacturer document.

This is the project's central claim: the looks are built on the datasheets, not
invented. A claim nobody checks decays, so this checks it.
"""

import os
import unittest

from filmlab import provenance, stocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestEveryStockHasAProvenance(unittest.TestCase):
    def test_every_still_film(self):
        for name in stocks.STILLS:
            status, pub = provenance.source_for("still", name)
            self.assertIn(status, ("measured", "modelled"), name)
            if pub is not None:
                self.assertIn(pub, provenance.PUBLICATIONS, f"{name}: unknown publication {pub}")

    def test_every_negative_and_print(self):
        for name in stocks.NEGATIVE:
            provenance.source_for("negative", name)
        for name in stocks.PRINT:
            provenance.source_for("print", name)

    def test_unknown_stock_raises(self):
        with self.assertRaises(KeyError):
            provenance.source_for("still", "not-a-stock")

    def test_measured_stocks_name_their_publication(self):
        """A 'measured' claim without a document would be the worst kind of lie."""
        for table in (provenance.STILL_SOURCE, provenance.NEGATIVE_SOURCE, provenance.PRINT_SOURCE):
            for name, (status, pub) in table.items():
                if status == "measured":
                    self.assertIsNotNone(pub, f"{name} is claimed measured with no source")
                    self.assertIn(pub, provenance.PUBLICATIONS, name)


class TestTheDatasheetsAreStillTheBasis(unittest.TestCase):
    def test_sources_file_exists_and_names_the_publications(self):
        path = os.path.join(ROOT, "reference", "SOURCES.md")
        self.assertTrue(os.path.exists(path), "reference/SOURCES.md is the provenance record")
        text = open(path).read()
        for pub in ("E-4050", "E-4051", "E-4046", "H-1-2383t"):
            self.assertIn(pub, text, f"{pub} missing from reference/SOURCES.md")

    def test_grey_card_and_lad_aims_are_recorded(self):
        self.assertAlmostEqual(provenance.CALIBRATION["print_density_stills"][0], 0.82)
        self.assertAlmostEqual(provenance.CALIBRATION["print_density_cinema"][0], 1.06)
        for key, (_value, why) in provenance.CALIBRATION.items():
            self.assertGreater(len(why), 20, f"{key} needs a real citation, not a label")

    def test_stills_print_on_paper_and_cinema_prints_on_film(self):
        """The 0.82 vs 1.06 split must survive in the stock data itself."""
        still = stocks.get("portra400")["print_density"]
        cinema = stocks.get("vision3_500t@kodak_2383")["print_density"]
        self.assertAlmostEqual(still, 0.82, places=3)
        self.assertGreater(cinema, 1.0)

    def test_gold200_is_modelled_and_sources_agree(self):
        self.assertEqual(provenance.source_for("still", "gold200"), ("modelled", None))
        text = open(os.path.join(ROOT, "reference", "SOURCES.md")).read()
        self.assertNotIn("| Gold 200 |", text)
        self.assertIn("Gold 200 is modelled", text)
        self.assertNotIn("E-7022", text)


class TestStockMetadata(unittest.TestCase):
    def test_catalogue_labels_and_reversal_processing(self):
        self.assertEqual(stocks.get("kodak_5294")["label"],
                         "Kodak Ektachrome 100D 5294 / Kodak 2383")
        self.assertEqual(stocks.NEGATIVE["kodak_5294"]["label"], "Kodak Ektachrome 100D 5294")
        self.assertEqual(stocks.get("kodak_5294")["processing"], "reversal")
        self.assertNotIn("400T", stocks.get("kodak_5294")["label"])
        self.assertEqual(stocks.get("kodakchrome100")["label"], "Kodak Kodachrome 100")
        self.assertEqual(stocks.get("ektachromee6")["processing"], "reversal")
        self.assertEqual(stocks.get("vision3_500t@kodak_2383")["processing"], "negative")

    def test_stock_categories_are_explicit(self):
        self.assertEqual(stocks.stock_category("ilfobrom_galerie_fb1k"), "B&W")
        self.assertEqual(stocks.stock_category("vision3_500t@kodak_2302"), "B&W")
        self.assertEqual(stocks.stock_category("kodak_5294"), "Reversal")
        self.assertEqual(stocks.stock_category("kodak_5294@kodak_2383"), "Reversal")
        self.assertEqual(stocks.stock_category("ektachromee6"), "Reversal")
        self.assertEqual(stocks.stock_category("supra_endura"), "Photo")
        self.assertEqual(stocks.stock_category("kodak_2383"), "Cine")
        self.assertEqual(stocks.stock_category("vision3_500t@kodak_2302"), "B&W")
        self.assertEqual(stocks.stock_category("vision3_50d@kodak_2383"), "Cine")
        with self.assertRaises(KeyError):
            stocks.stock_category("bogus")
        with self.assertRaises(KeyError):
            stocks.stock_category("vision3_500t@bogus")
        self.assertEqual(stocks.CATEGORY_ORDER,
                         ("Cine", "Reversal", "Photo", "B&W", "Old Cine"))


if __name__ == "__main__":
    unittest.main()
