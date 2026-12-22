"""Live slider drafts are isolated, even when combined with a layer drag."""
import unittest
from filmlab.panel import PanelModel


class LivePreviewTests(unittest.TestCase):
    def test_live_edit(self):
        model = PanelModel()
        image = model.render()
        curves = model.curves()
        base = model.draft_preview({}, {})
        for path in ("stages.print.power", "stages.negative.exposure"):
            draft = model.draft_preview({}, {path: 1.})
            self.assertNotEqual(base["thumbnail"], draft["thumbnail"])
        edit = model.draft_preview({"negative": [[.12]*9]*3}, {"stages.negative.push": 1.})
        self.assertNotEqual(edit["curves"]["neg"], curves["neg"])
        self.assertIs(image, model.render())
        self.assertEqual(curves, model.curves())
        self.assertFalse(model.log)

    def test_invalid_slider(self):
        model = PanelModel()
        for edits in ([], {"stock": 1}, {"stages.negative.exposure": float("nan")},
                      {"stages.negative.exposure": 999}):
            with self.assertRaises(ValueError):
                model.draft_preview({}, edits)
        self.assertFalse(model.log)

    def test_stage_swap_preserves_master_and_other_layers(self):
        model = PanelModel()
        model.set("stages.negative.exposure", 1.)
        negative = [[.1]*9]*3
        model.set("curves", {"negative": negative, "negative_dye": negative,
                             "print": negative, "print_sensitivity": negative})
        old = model.thumbnail()
        model.set("stock.print", "fuji_3510")
        self.assertEqual(model.look["stages"]["negative"]["exposure"], 1.)
        self.assertEqual(model.curves()["offsets"], {"negative": negative,
                                                    "negative_dye": negative})
        self.assertNotEqual(model.thumbnail(), old)
        unchanged = model.render()
        with self.assertRaises(ValueError):
            model.set("stock.print", "invalid")
        self.assertIs(model.render(), unchanged)

    def test_all_six_charts_reach_master(self):
        model = PanelModel()
        base = model.thumbnail()
        for stage in ("negative", "print"):
            for suffix in ("", "_sensitivity", "_dye"):
                with self.subTest(chart=stage+suffix):
                    offsets = [[.15]*9, [0]*9, [0]*9]
                    model.set("curves", {stage+suffix: offsets})
                    self.assertNotEqual(base, model.thumbnail())
