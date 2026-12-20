"""Editor keys must address exactly the same stock as the OFX selector."""
import re
import unittest
from pathlib import Path

from filmlab import look, stocks


class EditorLaunch(unittest.TestCase):
    def test_every_generated_choice_resolves_to_the_same_profile(self):
        header = Path(__file__).resolve().parents[1] / "ofx/src/stocks_generated.h"
        keys = header.read_text().split("kStockKeys[] = {", 1)[1].split("};", 1)[0]
        identifiers = re.findall(r'"([a-z0-9_@]+)"', keys)
        self.assertEqual(identifiers, list(stocks.all_stocks()))
        for key in identifiers:
            selected = look.stock_name(look.from_stock(key))
            self.assertEqual(stocks.get(selected), stocks.get(key), key)

    def test_archive_response(self):
        def negative(code):
            return stocks.get("kodak_" + code)["neg"]

        self.assertGreater(negative("5260")["gamma"], negative("5218")["gamma"])
        self.assertGreater(negative("5218")["toe"], negative("5260")["toe"])
        self.assertGreater(negative("5298")["shoulder"], negative("5293_1992")["shoulder"])
        self.assertLess(stocks.get("fuji_8543")["crosstalk"][0][1],
                        stocks.get("fuji_8583")["crosstalk"][0][1])
