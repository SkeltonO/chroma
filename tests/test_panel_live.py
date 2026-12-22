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


class NodeLinkTests(unittest.TestCase):
    def test_receipt_and_render_are_distinct(self):
        import json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from filmlab.panel import LiveNode
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "initial.json").write_text(json.dumps({"stock":"portra400", "renderFeedback":True}))
            link = LiveNode(root, PanelModel())
            link.exchange(dict(stock="portra400", master="FL1 " + "0 "*54,
                               curves={}, exposure=1, power=0))
            (root / "ack").write_text("1")
            self.assertEqual(link.exchange({}), {"sequence":1, "ack":1, "rendered":0})
            (root / "rendered").write_text("1")
            self.assertEqual(link.exchange({})["rendered"], 1)

    def test_handshake_and_close(self):
        import json
        import os
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        from filmlab.panel import serve

        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"FILMLAB_LIVE_DIR": folder}):
            root = Path(folder)
            stock = "vision3_500t@fuji_3510"
            curves = {"negative": [[.12]*9]*3}
            (root/"initial.json").write_text(json.dumps({"stock": stock, "curves": curves, "exposure": .75, "power": -.25}))
            model = PanelModel()
            server, _ = serve(port=0, model=model)
            try:
                link = server.RequestHandlerClass.live
                self.assertEqual(model.look["stock"]["print"], "fuji_3510")
                self.assertEqual(model.look["curves"], curves)
                self.assertEqual(link.exchange({}), {"sequence": 0, "ack": 0})
                self.assertFalse((root/"update").exists())
                data = {"stock": stock, "curves": curves, "exposure": .5, "power": -.2, "master": "FL1 "+" ".join(["0.12"]*27+["0"]*27)}
                self.assertEqual(link.exchange(data)["sequence"], 1)
                lines = (root/"update").read_text().splitlines()
                self.assertEqual(lines[:3], ["1", stock, data["master"]])
                self.assertEqual(json.loads(lines[3]), curves)
                self.assertEqual(lines[4], "0.5 -0.2")
                self.assertEqual(model.look["stages"]["negative"]["exposure"], .75)
                self.assertEqual(model.look["stages"]["print"]["power"], -.25)
                with self.assertRaises(ValueError):
                    link.exchange({**data, "exposure": 5})
                (root/"ack").write_text("1")
                self.assertEqual(link.exchange({})["ack"], 1)
                for bad in ("FL1 0", "FL1 "+"100 "*54, data["master"]+"\ninjection"):
                    with self.assertRaises(ValueError):
                        link.exchange({**data, "master": bad})
                self.assertEqual(link.exchange({**data, "master": "FL2 "+"0 "*90})["sequence"], 2)
            finally:
                server.shutdown()
                server.server_close()
            self.assertTrue((root/"closed").exists())
