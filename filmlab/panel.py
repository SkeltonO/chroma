"""The FilmLab panel: a look-dev surface that is ours, not the host's.

OpenFX plugins cannot draw their own window, so PhotoChemist ships an external
app beside the plugin. This is ours: a local page that mirrors the plugin's
pages, renders through the same engine, and writes the same look document the
presets are built from.

Every change goes through `look.validate` before it touches the render, and the
accepted and rejected ones are both recorded in a change log, so "what did I just
do" has an answer.

    python3 -m filmlab panel                 # http://127.0.0.1:8765
    python3 -m filmlab panel --port 9000 --image plate.png

Standard library only. No build step, no dependency, no network beyond loopback.
"""

import base64
import hmac
import html
import io
import json
import os
import re
import secrets
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from . import look as look_mod
from . import curve as C
from . import pipeline, png, stocks

# (page, path into the look document, label, kind, min, max, step)
CONTROLS = [
    ("Film", "stock", "Stock", "stock", None, None, None),
    ("Film", "amount", "Look amount", "float", 0.0, 1.0, 0.01),
    ("Film", "saturation", "Interlayer coupling", "float", 0.0, 2.0, 0.01),
    ("Film", "bleach", "Bleach bypass (negative)", "float", 0.0, 1.0, 0.01),
    ("Film", "diffusion.amount", "Diffusion amount", "float", 0.0, 1.0, 0.01),
    ("Film", "diffusion.radius", "Diffusion radius", "float", 1.0, 200.0, 1.0),
    ("Development", "stages.negative.exposure", "Exposure (stops)", "float", -4.0, 4.0, 0.01),
    ("Development", "stages.negative.push", "Push / pull (stops)", "float", -2.0, 2.0, 0.1),
    ("Development", "stages.negative.toe_scale", "Neg toe softness", "float", 0.2, 3.0, 0.01),
    ("Development", "stages.negative.shoulder_scale", "Neg shoulder softness", "float", 0.2, 3.0, 0.01),
    ("Development", "stages.negative.base_density", "Neg base density", "float", -0.1, 0.2, 0.005),
    ("Print", "stages.print.contrast", "Print contrast", "float", 0.4, 2.0, 0.01),
    ("Print", "stages.print.power", "Printer power", "float", -2.0, 2.0, 0.01),
    ("Print", "stages.print.bleach", "Print bleach bypass", "float", 0.0, 1.0, 0.01),
    ("Print", "stages.print.toe_scale", "Print toe softness", "float", 0.2, 3.0, 0.01),
    ("Print", "stages.print.shoulder_scale", "Print shoulder softness", "float", 0.2, 3.0, 0.01),
    ("Print", "stages.print.base_density", "Print base density", "float", -0.1, 0.2, 0.005),
    ("Textures", "textures.sync", "Sync neg / print", "bool", None, None, None),
    ("Textures", "textures.negative.halation.enabled", "Neg halation", "bool", None, None, None),
    ("Textures", "textures.negative.halation.amount", "Neg halation amount", "float", 0.0, 1.5, 0.01),
    ("Textures", "textures.negative.halation.radius", "Neg halo radius (px)", "float", 0.0, 60.0, 0.5),
    ("Textures", "textures.negative.grain.enabled", "Neg grain", "bool", None, None, None),
    ("Textures", "textures.negative.grain.amount", "Neg grain amount", "float", 0.0, 1.0, 0.01),
    ("Textures", "textures.negative.grain.size", "Neg grain size", "float", 0.0, 8.0, 0.1),
    ("Textures", "textures.print.halation.enabled", "Print halation", "bool", None, None, None),
    ("Textures", "textures.print.halation.amount", "Print halation amount", "float", 0.0, 1.5, 0.01),
    ("Textures", "textures.print.grain.enabled", "Print grain", "bool", None, None, None),
    ("Textures", "textures.print.grain.amount", "Print grain amount", "float", 0.0, 1.0, 0.01),
]

THUMB_WIDTH = 360
PRESET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "presets")


def chart(width=THUMB_WIDTH, height=None):
    """The test image: a ramp, a mid-grey field, and saturated patches.

    Enough for a colour control to show itself and for a texture control to have
    an edge to work on, without needing a plate on disk.
    """
    height = height or max(1, int(round(width * 9 / 16)))
    x = np.linspace(0.0, 1.0, width)[None, :, None]
    img = np.repeat(np.repeat(x, height, axis=0), 3, axis=2)
    band = max(1, height // 5)
    img[0:band, :, :] = 0.18
    img[-band:, :, :] = 0.0
    for i, colour in enumerate([(0.85, 0.15, 0.1), (0.15, 0.6, 0.2), (0.1, 0.25, 0.8)]):
        x0 = int(width * (0.1 + 0.28 * i))
        img[band:2 * band, x0:x0 + width // 12] = colour
    return np.clip(img, 0.0, 1.0)


def _get(doc, path):
    node = doc
    for key in path.split("."):
        node = node[key]
    return node


def _set(doc, path, value):
    keys = path.split(".")
    node = doc
    for key in keys[:-1]:
        node = node[key]
    node[keys[-1]] = value


def curve_points(look, n=64):
    """The negative and print HD curves, sampled from the engine's own maths.

    This is what the Film Stock Editor draws: density against log exposure, per
    layer. It is computed with the same `_calibrate` the render uses, so what the
    panel plots is what the panel renders.
    """
    kw = look_mod.chain_kwargs(look)
    stock = stocks.get(look_mod.stock_name(look))
    neg, prt, speed, _, _ = pipeline._calibrate(
        stock, kw["contrast"], kw["push"], 0.0, 0.0,
        (1.0, 1.0, 1.0), (1.0, 1.0, 1.0), (0.0, 0.0, 0.0),
        kw["neg_toe_scale"], kw["neg_shoulder_scale"], kw["neg_dmin_offset"],
        kw["prt_toe_scale"], kw["prt_shoulder_scale"], kw["prt_dmin_offset"])
    def sample(params, xs):
        """Per-layer curves: the stock parameters are three-element vectors."""
        out = np.zeros((xs.size, 3))
        for c in range(3):
            one = {k: (float(np.asarray(v).ravel()[c]) if np.ndim(v) else float(v))
                   for k, v in params.items()}
            out[:, c] = C.curve(xs, **one)
        return out

    xs = np.linspace(-6.0, 6.0, n)
    neg_d = sample(neg, xs)
    xp = np.linspace(-3.0, 3.0, n)
    prt_d = sample({**prt, "speed": speed}, xp)
    return {
        "neg": [[float(xs[i])] + [float(neg_d[i][c]) for c in range(3)] for i in range(n)],
        "print": [[float(xp[i])] + [float(prt_d[i][c]) for c in range(3)] for i in range(n)],
    }


class PanelModel:
    """The look being edited, and the rules about changing it.

    A change is applied, validated, and then either kept or rolled back. The log
    records both, with the validator's own message, so a rejected edit is as
    visible as an accepted one.
    """

    def __init__(self, stock_name="vision3_500t@kodak_2383", image=None, presets_dir=None):
        self.look = look_mod.from_stock(stock_name)
        self.image = chart() if image is None else self._load_image(image)
        self.presets_dir = presets_dir or PRESET_DIR
        self.log = []
        self._render = None

    @staticmethod
    def _load_image(path):
        img = png.read(path)
        if img.ndim != 3 or img.shape[2] != 3:
            raise ValueError("panel image must be RGB")
        scale = max(1, int(round(img.shape[1] / THUMB_WIDTH)))
        return np.ascontiguousarray(img[::scale, ::scale])

    # ---- state -----------------------------------------------------------

    def controls(self):
        out = []
        for page, path, label, kind, lo, hi, step in CONTROLS:
            if kind == "stock":
                out.append({"page": page, "path": path, "label": label,
                            "kind": kind, "value": look_mod.stock_name(self.look),
                            "options": list(stocks.all_stocks())})
                continue
            out.append({"page": page, "path": path, "label": label, "kind": kind,
                        "value": _get(self.look, path),
                        "min": lo, "max": hi, "step": step})
        return out

    def render(self):
        """The current look, rendered. Cached until something changes."""
        if self._render is None:
            self._render = np.clip(pipeline.chain(self.image, stocks.get(look_mod.stock_name(self.look)),
                                                  **look_mod.chain_kwargs(self.look)), 0.0, 1.0)
        return self._render

    def curves(self):
        return curve_points(self.look)

    def presets(self):
        if not os.path.isdir(self.presets_dir):
            return []
        out = []
        for name in sorted(os.listdir(self.presets_dir)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(self.presets_dir, name)
            try:
                doc = look_mod.load(path)
            except (OSError, ValueError, KeyError):
                continue
            out.append({"name": name[:-5], "label": doc["name"],
                        "stock": look_mod.stock_name(doc)})
        return out

    def preset(self, action, name):
        """Load, save or delete a look in the preset library the plugin builds from."""
        safe = str(name)
        # a preset is one file inside the library: reject anything that is not a
        # plain name rather than silently rewriting it
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", safe):
            raise ValueError("preset name must start with a letter or digit and use only letters, digits, dots, dashes and underscores (max 64)")
        path = os.path.join(self.presets_dir, safe + ".json")
        if action == "load":
            self.look = look_mod.load(path)
            self._render = None
            return f"loaded {safe}"
        if action == "save":
            os.makedirs(self.presets_dir, exist_ok=True)
            doc = json.loads(json.dumps(self.look))
            doc["name"] = safe
            look_mod.save(doc, path)
            return f"saved {safe}"
        if action == "delete":
            os.remove(path)
            return f"deleted {safe}"
        raise ValueError(f"unknown preset action {action!r}")

    def thumbnail(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.png")
            png.write(path, self.render())
            with open(path, "rb") as fh:
                return base64.b64encode(fh.read()).decode("ascii")

    # ---- changes ---------------------------------------------------------

    def set(self, path, value):
        """Apply one edit, keeping it only if the look still validates."""
        if path == "stock":
            candidate = look_mod.from_stock(str(value))
            self.look = candidate
            self._render = None
            return self._record(path, value, True, "stock loaded")
        before = _get(self.look, path)
        candidate = json.loads(json.dumps(self.look))
        try:
            _set(candidate, path, value)
            look_mod.validate(candidate)
        except (KeyError, TypeError, ValueError) as exc:
            self.log.append({"path": path, "value": value, "ok": False, "message": str(exc)})
            return False, str(exc), before
        self.look = candidate
        self._render = None
        return self._record(path, value, True, "ok")

    def _record(self, path, value, ok, message):
        self.log.append({"path": path, "value": value, "ok": ok, "message": message})
        return True, message, _get(self.look, path) if path != "stock" else look_mod.stock_name(self.look)

    def save(self, path):
        look_mod.save(self.look, path)
        self.log.append({"path": path, "value": None, "ok": True, "message": "saved"})
        return path


PAGE = """<!doctype html>
<meta charset="utf-8">
<title>FilmLab panel</title>
<style>
 :root{color-scheme:dark}
 body{font:13px/1.4 -apple-system,BlinkMacSystemFont,sans-serif;margin:0;display:flex;height:100vh}
 #side{width:340px;overflow-y:auto;padding:12px;border-right:1px solid #333}
 #main{flex:1;display:flex;align-items:center;justify-content:center;background:#111}
 img{max-width:100%;max-height:100%;image-rendering:auto}
 h2{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#8a8a8a;margin:14px 0 6px}
 .row{display:grid;grid-template-columns:1fr 46px;gap:6px;align-items:center;margin:3px 0}
 .row label{grid-column:1/3;font-size:12px;color:#ccc}
 input[type=range]{width:100%}
 input[type=number]{width:46px;background:#222;color:#eee;border:1px solid #444}
 select{width:100%;background:#222;color:#eee;border:1px solid #444}
 #msg{position:fixed;bottom:0;left:0;right:0;padding:4px 8px;background:#1b1b1b;color:#9ad;font-size:12px}
 .cap{font-size:11px;color:#8a8a8a;margin:2px 0 4px}
 canvas{background:#0b0b0b;border:1px solid #2a2a2a}
 .prow{display:flex;gap:4px;margin:3px 0}
 .prow select{flex:1}
 button{background:#2a2a2a;color:#ddd;border:1px solid #444;padding:3px 7px;font-size:12px}
 .bad{color:#e88}
</style>
%SIDEBAR%
<div id="main" style="flex-direction:column;gap:10px">
 <img id="preview" src="data:image/png;base64,%THUMB%">
 <div style="display:flex;gap:16px">
   <div><div class="cap">Negative HD curve</div><canvas id="neg" width="300" height="150"></canvas></div>
   <div><div class="cap">Print HD curve</div><canvas id="prt" width="300" height="150"></canvas></div>
 </div>
</div>
<div id="msg">&nbsp;</div>
<script>
const TOKEN = '%TOKEN%';
const preview = document.getElementById('preview');
const msg = document.getElementById('msg');
function say(text, bad){ msg.textContent = text; msg.className = bad ? 'bad' : ''; }
async function post(url, body){
  const r = await fetch(url, {method:'POST',
                              headers:{'content-type':'application/json', 'x-filmlab-token': TOKEN},
                              body: JSON.stringify(body || {})});
  return [r.status, await r.json()];
}
document.querySelectorAll('[data-path]').forEach(el => {
  const path = el.dataset.path;
  const kind = el.dataset.kind;
  const num = document.querySelector(`[data-num="${path}"]`);
  let timer = null;
  const send = async (value) => {
    const [status, body] = await post('/api/set', {path, value});
    if (status !== 200) { say(body.message || 'rejected', true); return; }
    if (num) num.value = Number(body.value).toFixed(3);
    preview.src = 'data:image/png;base64,' + body.thumbnail;
    drawCurves(body.curves);
    say(path + ' = ' + body.value);
  };
  if (kind === 'bool') el.onchange = () => send(el.checked);
  else if (kind === 'stock') el.onchange = () => send(el.value);
  else {
    el.oninput = () => { clearTimeout(timer); const v = parseFloat(el.value);
                         if (num) num.value = v.toFixed(3);
                         timer = setTimeout(() => send(v), 120); };
    if (num) num.onchange = () => { el.value = num.value; send(parseFloat(num.value)); };
  }
});
function drawPlot(cv, pts, xr, yr){
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height, pad = 6;
  ctx.clearRect(0, 0, W, H);
  ctx.strokeStyle = '#2a2a2a'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, H/2); ctx.lineTo(W-pad, H/2); ctx.stroke();
  const X = v => pad + (v - xr[0]) / (xr[1] - xr[0]) * (W - 2*pad);
  const Y = v => H - pad - (v - yr[0]) / (yr[1] - yr[0]) * (H - 2*pad);
  const colours = ['#ff6b6b', '#6bff8f', '#6b9bff'];
  for (let c = 0; c < 3; c++) {
    ctx.beginPath();
    pts.forEach((p, i) => { const x = X(p[0]), y = Y(p[c+1]);
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
    ctx.strokeStyle = colours[c]; ctx.lineWidth = 1.5; ctx.stroke();
  }
}
function drawCurves(curves){
  if (!curves) return;
  drawPlot(document.getElementById('neg'), curves.neg, [-6, 6], [0, 3]);
  drawPlot(document.getElementById('prt'), curves.print, [-3, 3], [0, 3]);
}
drawCurves(%CURVES%);
async function preset(action){
  const name = action === 'save' ? document.getElementById('pname').value
                                 : document.getElementById('preset').value;
  if (!name) { say('pick or type a name first', true); return; }
  const [status, body] = await post('/api/preset', {action, name});
  if (status !== 200) { say(body.message, true); return; }
  say(body.message);
  if (action === 'load') { location.reload(); return; }
  refreshPresets(body.presets);
}
function refreshPresets(list){
  const sel = document.getElementById('preset');
  const keep = sel.value;
  sel.innerHTML = '';
  list.forEach(p => { const o = document.createElement('option');
                      o.value = p.name; o.textContent = p.label; sel.appendChild(o); });
  if (keep) sel.value = keep;
}
document.getElementById('pload').onclick = () => preset('load');
document.getElementById('psave').onclick = () => preset('save');
document.getElementById('pdel').onclick = () => preset('delete');
document.getElementById('save').onclick = async () => {
  const [status, body] = await post('/api/save', {path: document.getElementById('path').value});
  say(status === 200 ? 'saved ' + body.path : body.message, status !== 200);
};
</script>
"""


def _esc(value):
    return html.escape(str(value), quote=True)


def _sidebar(model):
    rows, page_now = [], None
    for c in model.controls():
        if c["page"] != page_now:
            page_now = c["page"]
            rows.append(f"<h2>{_esc(page_now)}</h2>")
        if c["kind"] == "stock":
            opts = "".join(f'<option value="{_esc(o)}"{" selected" if o == c["value"] else ""}>'
                           f'{_esc(o)}</option>'
                           for o in c["options"])
            rows.append(f'<div class="row"><label>{_esc(c["label"])}</label>'
                        f'<select data-path="stock" data-kind="stock">{opts}</select></div>')
        elif c["kind"] == "bool":
            checked = " checked" if c["value"] else ""
            rows.append(f'<div class="row"><label><input type="checkbox" '
                        f'data-path="{_esc(c["path"])}" '
                        f'data-kind="bool"{checked}> {_esc(c["label"])}</label></div>')
        else:
            rows.append(
                f'<div class="row"><label>{_esc(c["label"])}</label>'
                f'<input type="range" min="{_esc(c["min"])}" max="{_esc(c["max"])}" '
                f'step="{_esc(c["step"])}" value="{_esc(c["value"])}" '
                f'data-path="{_esc(c["path"])}" data-kind="float">'
                f'<input type="number" step="{_esc(c["step"])}" '
                f'value="{float(c["value"]):.3f}" '
                f'data-num="{_esc(c["path"])}"></div>')
    opts = "".join(f'<option value="{_esc(p["name"])}">{_esc(p["label"])}</option>'
                   for p in model.presets())
    rows.append('<h2>Presets</h2>'
                f'<div class="prow"><select id="preset">{opts}</select></div>'
                '<div class="prow"><button id="pload">Load</button>'
                '<button id="pdel">Delete</button></div>'
                '<div class="prow"><input id="pname" placeholder="new preset name" '
                'style="flex:1;background:#222;color:#eee;border:1px solid #444">'
                '<button id="psave">Save</button></div>')
    rows.append('<h2>Save</h2><div class="row">'
                '<input id="path" value="panel-look.json" style="grid-column:1/3;background:#222;'
                'color:#eee;border:1px solid #444"><button id="save">Save look</button></div>')
    return '<div id="side">' + "".join(rows) + "</div>"


MAX_BODY = 1 << 20


class _Handler(BaseHTTPRequestHandler):
    model = None  # set by serve()
    token = ""

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(raw)))
        self.send_header("x-content-type-options", "nosniff")
        self.send_header("x-frame-options", "DENY")
        self.send_header("referrer-policy", "no-referrer")
        self.send_header("cache-control", "no-store")
        self.send_header(
            "content-security-policy",
            "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
            "script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(raw)

    def _hosts(self):
        port = self.server.server_address[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}

    def _trusted(self, method):
        """Same-host only, and writes need the page's token and JSON type.

        The Host check defeats DNS rebinding. Origin rejects a cross-site page
        even when it can reach loopback. The per-run token (readable only from
        the page served here) plus a JSON content type forces a CORS preflight
        for browsers, which this server never answers.
        """
        host = (self.headers.get("host") or "").strip().lower()
        if host not in self._hosts():
            return False
        origin = self.headers.get("origin")
        if origin is not None and origin.strip().lower() not in {
                f"http://{h}" for h in self._hosts()}:
            return False
        if method == "POST":
            supplied = self.headers.get("x-filmlab-token") or ""
            if not self.token or not hmac.compare_digest(supplied, self.token):
                return False
            ctype = (self.headers.get("content-type") or "").split(";")[0]
            if ctype.strip().lower() != "application/json":
                return False
        return True

    def do_GET(self):
        if not self._trusted("GET"):
            return self._send(403, json.dumps({"message": "forbidden"}))
        if self.path in ("/", "/index.html"):
            page = (PAGE.replace("%SIDEBAR%", _sidebar(self.model))
                        .replace("%THUMB%", self.model.thumbnail())
                        .replace("%CURVES%", json.dumps(self.model.curves()))
                        .replace("%TOKEN%", self.token))
            self._send(200, page, "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self._send(200, json.dumps({"controls": self.model.controls(),
                                        "curves": self.model.curves(),
                                        "presets": self.model.presets(),
                                        "log": self.model.log}))
        else:
            self._send(404, json.dumps({"message": "no such route"}))

    def do_POST(self):
        if not self._trusted("POST"):
            return self._send(403, json.dumps({"message": "forbidden"}))
        try:
            length = int(self.headers.get("content-length", 0) or 0)
        except (TypeError, ValueError):
            return self._send(400, json.dumps({"message": "invalid content-length"}))
        if length < 0:
            return self._send(400, json.dumps({"message": "invalid content-length"}))
        if length > MAX_BODY:
            return self._send(413, json.dumps({"message": "request body too large"}))
        self.connection.settimeout(10)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except (json.JSONDecodeError, TimeoutError, OSError):
            return self._send(400, json.dumps({"message": "body must be JSON"}))
        if not isinstance(body, dict):
            return self._send(400, json.dumps({"message": "body must be a JSON object"}))
        if self.path == "/api/set":
            if "path" not in body or not isinstance(body.get("path"), str):
                return self._send(400, json.dumps({"message": "path is required"}))
            try:
                ok, message, value = self.model.set(body["path"], body.get("value"))
            except (KeyError, TypeError, ValueError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            if not ok:
                return self._send(400, json.dumps({"message": message}))
            return self._send(200, json.dumps({"value": value, "message": message,
                                               "thumbnail": self.model.thumbnail(),
                                               "curves": self.model.curves()}))
        if self.path == "/api/preset":
            try:
                message = self.model.preset(body.get("action"), body.get("name") or "")
            except (OSError, ValueError, KeyError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            return self._send(200, json.dumps({"message": message,
                                               "presets": self.model.presets(),
                                               "thumbnail": self.model.thumbnail(),
                                               "curves": self.model.curves()}))
        if self.path == "/api/save":
            path = body.get("path")
            if (not isinstance(path, str) or not path.strip() or len(path) > 1024
                    or "\x00" in path or not path.lower().endswith(".json")):
                return self._send(400, json.dumps(
                    {"message": "save path must be a .json file"}))
            try:
                saved = self.model.save(path)
            except (OSError, ValueError) as exc:
                return self._send(400, json.dumps({"message": str(exc)}))
            return self._send(200, json.dumps({"path": saved}))
        self._send(404, json.dumps({"message": "no such route"}))


def serve(port=8765, host="127.0.0.1", stock="vision3_500t@kodak_2383", image=None,
          model=None):
    """Run the panel. Returns (server, thread) so a test can drive it."""
    model = model or PanelModel(stock_name=stock, image=image)
    handler = type("Handler", (_Handler,),
                   {"model": model, "token": secrets.token_urlsafe(24)})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, thread
