"""The panel: our own look-dev surface, beside the plugin.

The plugin cannot draw a window, so the panel does. It must mirror the plugin's
pages, render through the same engine, and *register* every change: accepted
edits move the picture, rejected ones leave it alone and say why.
"""

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request

import numpy as np

from filmlab import look as look_mod
from filmlab import panel, pipeline, stocks


class TestPanelModel(unittest.TestCase):
    def test_controls_cover_every_page(self):
        model = panel.PanelModel()
        pages = {c["page"] for c in model.controls()}
        self.assertEqual(pages, {"Film", "Development", "Print", "Textures"})
        paths = [c["path"] for c in model.controls()]
        self.assertIn("stages.negative.push", paths)
        self.assertIn("textures.print.grain.amount", paths)
        self.assertEqual(len(paths), len(set(paths)), "a control is listed twice")

    def test_every_control_can_be_moved_and_reverted(self):
        """A page full of dead sliders is the failure this catches."""
        for c in panel.PanelModel().controls():
            if c["kind"] == "stock":
                continue
            with self.subTest(control=c["path"]):
                # a fresh panel per control: moving one control must not depend on
                # what the previous one did (amount 0 would hide everything after it)
                model = panel.PanelModel()
                # some controls are gated: the print stage does nothing while
                # Sync is on, and a blur radius does nothing at zero amount.
                # Satisfy the gate, then the control must move the picture.
                if c["path"].startswith("textures.print."):
                    model.set("textures.sync", False)
                if c["path"] == "diffusion.radius":
                    model.set("diffusion.amount", 0.5)
                before = model.render().copy()
                if c["kind"] == "bool":
                    value = not c["value"]
                else:
                    value = c["min"] if c["value"] != c["min"] else c["max"]
                ok, message, _ = model.set(c["path"], value)
                self.assertTrue(ok, f"{c['path']}: {message}")
                self.assertFalse(np.allclose(model.render(), before),
                                 f"{c['path']} changed nothing")

    def test_an_invalid_change_is_refused_and_named(self):
        model = panel.PanelModel()
        before = model.render().copy()
        ok, message, _ = model.set("stages.negative.push", 99)
        self.assertFalse(ok)
        self.assertIn("stages.negative.push", message)
        self.assertTrue(np.array_equal(model.render(), before), "a refused edit moved the image")
        self.assertFalse(model.log[-1]["ok"], "the refusal must be in the log")

    def test_every_change_is_registered(self):
        model = panel.PanelModel()
        model.set("stages.negative.push", 1.0)
        model.set("stages.negative.push", 99)
        self.assertEqual([e["ok"] for e in model.log], [True, False])
        self.assertEqual(model.log[0]["path"], "stages.negative.push")

    def test_save_writes_a_look_that_loads(self):
        model = panel.PanelModel()
        model.set("diffusion.amount", 0.3)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "panel.json")
            model.save(path)
            back = look_mod.load(path)
        self.assertEqual(back["diffusion"]["amount"], 0.3)

    def test_stock_switch_resets_the_look(self):
        model = panel.PanelModel("portra400")
        model.set("stages.negative.push", 1.0)
        model.set("stock", "hp5")
        self.assertEqual(look_mod.stock_name(model.look), "hp5")
        self.assertEqual(model.look["stages"]["negative"]["push"], 0.0)

    def test_curves_come_from_the_engine(self):
        """The plot is the render's own curve: more push must bend it."""
        gentle = panel.PanelModel("portra400")
        pushed = panel.PanelModel("portra400")
        pushed.set("stages.negative.push", 2.0)
        a, b = gentle.curves()["neg"], pushed.curves()["neg"]
        self.assertEqual(len(a), len(b))
        self.assertNotEqual([round(v[1], 4) for v in a], [round(v[1], 4) for v in b])
        # density rises with exposure, and never goes backwards
        ys = [v[1] for v in a]
        self.assertEqual(ys, sorted(ys), "the HD curve must be monotone")

    def test_preset_library_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            model = panel.PanelModel("portra400", presets_dir=d)
            model.set("stages.negative.push", 1.0)
            model.preset("save", "my-look")
            self.assertEqual([p["name"] for p in model.presets()], ["my-look"])
            model.set("stages.negative.push", 0.0)
            model.preset("load", "my-look")
            self.assertEqual(model.look["stages"]["negative"]["push"], 1.0)
            model.preset("delete", "my-look")
            self.assertEqual(model.presets(), [])

    def test_preset_names_cannot_escape_the_library(self):
        with tempfile.TemporaryDirectory() as d:
            model = panel.PanelModel("portra400", presets_dir=d)
            for bad in ("../evil", "", ".hidden"):
                with self.assertRaises(ValueError):
                    model.preset("save", bad)

    def test_thumbnail_is_a_png(self):
        import base64

        raw = base64.b64decode(panel.PanelModel().thumbnail())
        self.assertEqual(raw[:8], b"\x89PNG\r\n\x1a\n")


class TestPanelServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd, cls.thread = panel.serve(port=0, stock="portra400")
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path):
        with urllib.request.urlopen(self.base + path, timeout=10) as r:
            return r.status, r.read()

    def _post(self, path, body):
        data = json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data,
                                     headers={"content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def test_page_lists_the_controls(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        text = body.decode()
        self.assertIn("FilmLab panel", text)
        self.assertIn("Print contrast", text)
        self.assertIn("data-path=", text)

    def test_state_lists_controls_and_log(self):
        status, body = self._get("/api/state")
        state = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(state["controls"])
        self.assertIsInstance(state["log"], list)

    def test_a_change_returns_the_new_picture(self):
        status, body = self._post("/api/set", {"path": "stages.print.contrast", "value": 1.4})
        self.assertEqual(status, 200)
        self.assertTrue(body["thumbnail"])
        self.assertAlmostEqual(body["value"], 1.4)

    def test_a_bad_change_is_400_and_changes_nothing(self):
        before = json.loads(self._get("/api/state")[1])
        status, body = self._post("/api/set", {"path": "stages.print.contrast", "value": 9})
        self.assertEqual(status, 400)
        self.assertIn("stages.print.contrast", body["message"])
        after = json.loads(self._get("/api/state")[1])
        self.assertEqual([c["value"] for c in before["controls"]],
                         [c["value"] for c in after["controls"]])

    def test_curves_and_presets_are_in_the_state(self):
        status, body = self._get("/api/state")
        state = json.loads(body)
        self.assertEqual(status, 200)
        self.assertIn("neg", state["curves"])
        self.assertIn("print", state["curves"])
        self.assertIsInstance(state["presets"], list)

    def test_preset_endpoint_saves_and_lists(self):
        with tempfile.TemporaryDirectory() as d:
            httpd, thread = panel.serve(port=0, stock="portra400",
                                        model=panel.PanelModel("portra400", presets_dir=d))
            base = f"http://127.0.0.1:{httpd.server_address[1]}"
            try:
                body = json.dumps({"action": "save", "name": "web-look"}).encode()
                req = urllib.request.Request(base + "/api/preset", data=body,
                                             headers={"content-type": "application/json"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    out = json.loads(r.read())
                self.assertEqual([p["name"] for p in out["presets"]], ["web-look"])
                self.assertTrue(out["thumbnail"])
                self.assertTrue(out["curves"]["neg"])
            finally:
                httpd.shutdown()
                httpd.server_close()

    def test_save_writes_a_valid_look(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "from-panel.json")
            status, body = self._post("/api/save", {"path": path})
            self.assertEqual(status, 200)
            self.assertEqual(look_mod.stock_name(look_mod.load(path)), "portra400")

    def test_unknown_route_is_404(self):
        try:
            with urllib.request.urlopen(self.base + "/api/nope", timeout=10):
                self.fail("expected 404")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 404)


if __name__ == "__main__":
    unittest.main()


class TestDoctorAndDatasheet(unittest.TestCase):
    def test_doctor_reports_the_engine_and_a_verdict(self):
        import contextlib
        import io

        from filmlab import cli

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli._doctor()
        text = out.getvalue()
        self.assertIn("engine", text)
        self.assertIn("verdict", text)
        self.assertIn(code, (0, 1))

    def test_datasheet_fitter_admits_its_residual(self):
        """The tool must keep reporting what it cannot do: it does not reproduce
        the shipped library, and a silent fitter would hide that."""
        import os
        import subprocess
        import sys

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        run = subprocess.run([sys.executable, os.path.join(root, "tools", "fit_datasheet.py"),
                              "kodak-portra-400"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr[-500:])
        self.assertIn("worst residual", run.stdout)
        self.assertIn("Not the recipe", open(os.path.join(
            root, "tools", "fit_datasheet.py")).read())
