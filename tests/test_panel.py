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
        self.assertEqual(pages, {
            "1 · Film and Development", "2 · Input Condition",
            "3 · Film Development", "4 · Print", "5 · Textures", "6 · Diffusion",
            "7 · Stock Lab", "8 · Digital Look", "9 · Input / Output",
            "10 · Advanced Photochemical"})
        paths = [c["path"] for c in model.controls()]
        self.assertIn("stages.negative.push", paths)
        self.assertIn("textures.print.grain.amount", paths)
        self.assertIn("output", paths)
        self.assertIn("photochemical.neg_response.0", paths)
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
                path = c["path"]
                # some controls are gated: the print stage does nothing while
                # Sync is on, and a blur radius does nothing at zero amount.
                # Satisfy the gate, then the control must move the picture.
                if path.startswith("textures.print."):
                    model.set("textures.sync", False)
                if "light_wrap." in path and not path.endswith(".enabled"):
                    model.set("textures.negative.light_wrap.enabled", True)
                if "halation." in path and not path.endswith(".enabled"):
                    model.set("textures.negative.halation.enabled", True)
                    if path.startswith("textures.print."):
                        model.set("textures.print.halation.enabled", True)
                if "grain." in path and not path.endswith(".enabled"):
                    model.set("textures.negative.grain.enabled", True)
                    if path.startswith("textures.print."):
                        model.set("textures.print.grain.enabled", True)
                if "mtf." in path or path == "textures.mtf_pressure":
                    model.set("textures.negative.mtf.acutance", 0.8)
                    model.set("textures.negative.mtf.softness", 0.2)
                    if path.startswith("textures.print."):
                        model.set("textures.print.mtf.acutance", 0.8)
                        model.set("textures.print.mtf.softness", 0.2)
                if path in ("diffusion.radius",):
                    model.set("diffusion.amount", 0.5)
                if path.startswith("stages.print.bleach_bias") or path == "stages.print.silver_tone":
                    model.set("stages.print.bleach", 0.5)
                    model.set("bleach", 0.5)
                if path == "bleach":
                    model.set("bleach", 0.5)
                if path.startswith("condition."):
                    model.set("condition.input_range", 6.0)
                    model.set("condition.target_range", 3.0)
                if path.startswith("lamp."):
                    model.set("lamp.ceiling", 20.0)
                    model.set("lamp.softness", 0.5)
                    model.set("stages.print.printer_points.0", 50.0)
                    model.set("stages.print.printer_points.1", 25.0)
                    model.set("stages.print.printer_points.2", 25.0)
                if path.startswith("digital."):
                    model.set("mode", 3)
                    model.set("digital.contrast", 1.5)
                    model.set("digital.pivot", 0.18)
                if path.startswith("photochemical.tonal_pivot") or path.startswith("photochemical.tonal_contrast"):
                    model.set("photochemical.tonal_contrast", 1.5)
                if path.startswith("test_pattern"):
                    pass
                c = next(item for item in model.controls() if item["path"] == path)
                before = model.render().copy()
                if c["kind"] == "bool":
                    value = not c["value"]
                elif c["kind"] == "choice":
                    other = next(o["value"] for o in c["options"] if o["value"] != c["value"])
                    value = other
                else:
                    value = c["min"] if c["value"] != c["min"] else c["max"]
                ok, message, _ = model.set(path, value)
                self.assertTrue(ok, f"{path}: {message}")
                self.assertFalse(np.allclose(model.render(), before),
                                 f"{path} changed nothing")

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

    def test_editor_exposes_every_still_and_grouped_selectors(self):
        model = panel.PanelModel("portra800_push1")
        data = model.editor_data()
        self.assertEqual(set(data["stills"]), set(stocks.STILLS))
        self.assertEqual(set(data["negative"]), set(stocks.NEGATIVE) | set(stocks.STILLS))
        self.assertEqual(set(data["print"]), set(stocks.PRINT))
        self.assertTrue(all(k in data["categories"] for k in (*stocks.STOCKS, *stocks.PRINT)))
        stock = next(c for c in model.controls() if c["kind"] == "stock")
        self.assertEqual(stock["labels"]["portra800_push1"], "Kodak Portra 800 Push 1")
        self.assertEqual(stock["categories"]["eastmanxx2302"], "B&W")
        self.assertEqual(stock["categories"]["kodak_5294"], "Reversal")
        self.assertEqual(data["categories"]["ilfobrom_galerie_fb1k"], "B&W")
        self.assertEqual(data["categoryOrder"], list(stocks.CATEGORY_ORDER))
        sidebar = panel._sidebar(model)
        self.assertIn('<optgroup label="B&amp;W">', sidebar)
        self.assertIn('<optgroup label="Reversal">', sidebar)
        self.assertNotIn('categories.get(key, "Cine")', panel.PAGE)
        self.assertIn("Kodak Portra 800 Push 1", sidebar)
        self.assertIn('value="portra800_push1" selected', sidebar)
        self.assertIn('id="stockFilter"', panel.PAGE)
        self.assertIn("stockFilter", panel.PAGE)
        self.assertIn('id="previewOnly"', panel.PAGE)
        self.assertIn("Preview only", panel.PAGE)
        self.assertIn("byId('previewOnly').hidden=true", panel.PAGE)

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
        with urllib.request.urlopen(cls.base + "/", timeout=10) as r:
            page = r.read().decode()
        cls.token = page.split("const TOKEN = '", 1)[1].split("'", 1)[0]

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
                                     headers={"content-type": "application/json",
                                              "x-filmlab-token": self.token})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    def _raw(self, method, path, headers, body=b""):
        import http.client

        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers)
            r = conn.getresponse()
            return r.status, r.read()
        finally:
            conn.close()

    def test_dns_rebinding_host_is_refused(self):
        status, _ = self._raw("GET", "/api/state", {"Host": "evil.example"})
        self.assertEqual(status, 403)
        status, _ = self._raw("GET", "/", {"Host": f"evil.example:{self.port}"})
        self.assertEqual(status, 403)

    def test_cross_site_posts_are_refused(self):
        payload = json.dumps({"path": "stages.print.contrast", "value": 1.4}).encode()
        status, _ = self._raw("POST", "/api/set",
                              {"Host": f"127.0.0.1:{self.port}",
                               "Origin": "http://evil.example",
                               "Content-Type": "application/json",
                               "X-CHROMA-Token": self.token}, payload)
        self.assertEqual(status, 403)
        # a cross-site form or fetch with text/plain has no preflight and no token
        status, _ = self._raw("POST", "/api/set",
                              {"Host": f"127.0.0.1:{self.port}",
                               "Content-Type": "text/plain"}, payload)
        self.assertEqual(status, 403)
        # a token alone is not enough: JSON content type forces a preflight
        status, _ = self._raw("POST", "/api/set",
                              {"Host": f"127.0.0.1:{self.port}",
                               "Content-Type": "text/plain",
                               "X-CHROMA-Token": self.token}, payload)
        self.assertEqual(status, 403)
        # a valid token and type but no token header
        status, _ = self._raw("POST", "/api/set",
                              {"Host": f"127.0.0.1:{self.port}",
                               "Content-Type": "application/json"}, payload)
        self.assertEqual(status, 403)

    def test_cross_site_save_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "pwned.json")
            status, _ = self._raw(
                "POST", "/api/save",
                {"Host": f"127.0.0.1:{self.port}", "Content-Type": "text/plain"},
                json.dumps({"path": path}).encode())
            self.assertEqual(status, 403)
            self.assertFalse(os.path.exists(path))

    def test_oversized_body_is_refused_before_reading(self):
        status, _ = self._raw(
            "POST", "/api/save",
            {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json",
             "X-CHROMA-Token": self.token,
             "Content-Length": str(panel.MAX_BODY + 1)}, b"")
        self.assertEqual(status, 413)

    def test_bad_content_length_is_400(self):
        status, _ = self._raw(
            "POST", "/api/save",
            {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json",
             "X-CHROMA-Token": self.token, "Content-Length": "nonsense"}, b"")
        self.assertEqual(status, 400)

    def test_unknown_stock_value_is_400_not_a_crash(self):
        status, body = self._post("/api/set", {"path": "stock", "value": "nope"})
        self.assertEqual(status, 400)
        self.assertIn("message", body)

    def test_draft_does_not_commit_edits(self):
        before = self._get("/api/state")
        status, body = self._post("/api/draft", {"curves": {"negative": [[.1]*9]*3}})
        self.assertEqual(status, 200)
        self.assertTrue(body["thumbnail"])
        self.assertEqual(before, self._get("/api/state"))
        self.assertEqual(self._post("/api/draft", {"curves": 1})[0], 400)

    def test_preview_plate_validates_size_and_pixels(self):
        for w, rgb in [(721, "AAAA"), (2, "AAAA"), (1, "???")]:
            status, _ = self._post("/api/plate", {"width": w, "height": 1, "rgb": rgb})
            self.assertEqual(status, 400)
        status, body = self._post("/api/plate", {"width": 2, "height": 1, "rgb": "/wAAAP8A"})
        self.assertEqual(status, 200)
        self.assertNotEqual(body["source"], body["thumbnail"])

    def test_preset_traversal_is_refused_by_the_endpoint(self):
        status, body = self._post("/api/preset", {"action": "save", "name": "../evil"})
        self.assertEqual(status, 400)
        self.assertIn("preset name", body["message"])

    def test_preset_labels_are_escaped_in_the_sidebar(self):
        with tempfile.TemporaryDirectory() as d:
            model = panel.PanelModel("portra400", presets_dir=d)
            doc = json.loads(json.dumps(model.look))
            doc["name"] = '"><script>alert(1)</script>'
            with open(os.path.join(d, "xss.json"), "w") as f:
                json.dump(doc, f)
            sidebar = panel._sidebar(model)
            self.assertNotIn("<script>alert", sidebar)
            self.assertIn("&lt;script&gt;", sidebar)

    def test_security_headers_are_sent(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        with urllib.request.urlopen(self.base + "/", timeout=10) as r:
            self.assertEqual(r.headers["x-content-type-options"], "nosniff")
            self.assertEqual(r.headers["x-frame-options"], "DENY")
            self.assertIn("default-src 'none'", r.headers["content-security-policy"])

    def test_page_lists_the_controls(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        text = body.decode()
        self.assertIn("CHROMA panel", text)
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
                with urllib.request.urlopen(base + "/", timeout=10) as r:
                    page = r.read().decode()
                token = page.split("const TOKEN = '", 1)[1].split("'", 1)[0]
                body = json.dumps({"action": "save", "name": "web-look"}).encode()
                req = urllib.request.Request(base + "/api/preset", data=body,
                                             headers={"content-type": "application/json",
                                                      "x-filmlab-token": token})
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

    @unittest.skipUnless(
        os.path.exists(os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "reference", "datasheets", "curves", "kodak-portra-400",
            "sensitometric-red.csv")),
        "requires local manufacturer datasheet curves")
    def test_datasheet_fitter_admits_its_residual(self):
        """The tool must keep reporting what it cannot do: it does not reproduce
        the shipped library, and a silent fitter would hide that."""
        import subprocess
        import sys

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        run = subprocess.run([sys.executable, os.path.join(root, "tools", "fit_datasheet.py"),
                              "kodak-portra-400"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr[-500:])
        self.assertIn("worst residual", run.stdout)
        self.assertIn("Not the recipe", open(os.path.join(
            root, "tools", "fit_datasheet.py")).read())
