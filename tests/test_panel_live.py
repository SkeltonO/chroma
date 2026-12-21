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
