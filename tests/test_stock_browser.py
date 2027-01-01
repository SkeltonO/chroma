"""Editor browser state is independent of the active grade and its live link."""
import copy
import json
import shutil
import subprocess
import tempfile
import unittest

from filmlab import panel, stocks


class StockBrowserTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.model = panel.PanelModel("portra400", presets_dir=self.folder)

    def test_fixed_finish_never_silently_substitutes_cinema_negative(self):
        model = self.model
        model.set("stages.negative.exposure", 1.25)
        model.set("curves", {"negative": [[.1]*9]*3, "print": [[.2]*9]*3})
        before = copy.deepcopy(model.look)
        pixels = model.render()
        for code in stocks.PRINT:
            with self.assertRaisesRegex(ValueError, "Fixed finish"):
                model.set("stock.print", code)
        self.assertEqual(model.look, before)
        self.assertIs(model.render(), pixels)
        model.set("stock.negative", "eterna_500t")
        self.assertEqual(model.look["stock"], {"negative": "eterna_500t", "print": "fuji_3513di"})
        self.assertEqual(model.look["stages"]["negative"]["exposure"], 1.25)
        self.assertEqual(model.look["curves"], {})

    def test_lists_persist_without_preset_or_render_changes(self):
        model = self.model
        pixels = model.render()
        model.stock_lists("star", "kodak_2383")
        model.stock_lists("star", "vision3_500t")
        model.stock_lists("recent", "portra400")
        model.stock_lists("recent", "portra400")
        other = panel.PanelModel(presets_dir=self.folder)
        self.assertEqual(other.editor_data()["lists"],
                         {"favourites": ["kodak_2383", "vision3_500t"], "recent": ["portra400"]})
        other.stock_lists("unstar", "vision3_500t")
        self.assertEqual(model.stock_lists()["favourites"], ["kodak_2383"])
        for bad in ("../portra400", "../", None, [], "no_such_stock"):
            with self.assertRaises(ValueError):
                model.stock_lists("star", bad)
        self.assertEqual(model.presets(), [])
        self.assertFalse(model.log)
        self.assertIs(model.render(), pixels)

    def test_evidence_covers_selectable_profiles(self):
        data = self.model.editor_data()
        self.assertEqual(set(data["negative"]) | set(data["print"]), set(data["evidence"]))
        self.assertIn("Reported H&D fit", data["evidence"]["portra400"])
        self.assertIn("Modelled", data["evidence"]["vision3_250d"])
        self.assertIn("no publication ID", data["evidence"]["eastman_5294_400t"])
        for code in stocks.NEGATIVE:
            self.assertIn(data["defaultPrint"][code], stocks.PRINT)

    @unittest.skipUnless(shutil.which("node"), "Node needed for editor script check")
    def test_search_real_browser_function(self):
        start = panel.PAGE.index("function stockMatch(")
        end = panel.PAGE.index("function stockInfo(", start)
        script = "const data=" + json.dumps(self.model.editor_data()) + ";\n" + panel.PAGE[start:end]
        script += """
const assert=require('node:assert/strict');
const matches=q=>Object.entries(data.negative).filter(([k,v])=>stockMatch(k,v,q)).map(([k])=>k);
assert.deepEqual(matches('Kodak 7207'), ['vision3_250d']);
assert.deepEqual(matches('Fujifilm 8663').sort(), ['eterna_250d','fuji_8563']);
assert.deepEqual(matches('Reversal 5294'), ['kodak_5294']);
assert.deepEqual(matches('5294 400T'), ['eastman_5294_400t']);
assert.deepEqual(matches('5294 500T'), []);
assert(stockMatch('vision3_250d@kodak_2383','', '5207 3383'));
"""
        subprocess.run(["node"], input=script, text=True, check=True)
