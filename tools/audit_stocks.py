"""Offline catalogue, DNS and optional local sensitometry audit. Writes only stdout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from filmlab import curve, provenance, solver, stocks


def catalogue():
    rows = []
    for kind, library in (("still", stocks.STILLS), ("negative", stocks.NEGATIVE),
                          ("print", stocks.PRINT)):
        for name in sorted(library):
            status, pub = provenance.source_for(kind, name)
            rows.append((kind, name, "H&D fit" if status == "measured" else status, pub))
    return rows


def report():
    lines = ["# Stock provenance report", "",
             "Regenerate with `python3 tools/audit_stocks.py`. Source keys come from "
             "`filmlab/provenance.py`. An H&D fit is a reported fit to a plotted "
             "characteristic curve. It establishes neither spectral calibration nor independent "
             "physical measurements. A dash means no publication ID is attached. Modelled entries "
             "include family derivatives and creative variants. See `filmlab/stocks.py` for their "
             "construction and `reference/SOURCES.md` for the published residual claims.", ""]
    rows = catalogue()
    lines += [f"{len(rows)} entries, {sum(r[2]=='modelled' for r in rows)} modelled, "
              f"{sum(r[2]=='H&D fit' for r in rows)} reported fits, "
              f"{sum(r[3] is None for r in rows)} without publication IDs.", "",
              "Stage | Key | Curve evidence | Publication", "---|---|---|---"]
    lines.extend(f"{kind} | `{name}` | {status} | {pub or '—'}"
                 for kind, name, status, pub in rows)
    return "\n".join(lines)


def dns():
    header = (ROOT / "ofx/src/dns_tables.h").read_text()

    def table(name, size):
        body = header.split(" " + name + "[", 1)[1].split("=", 1)[1].split("};", 1)[0]
        values = re.findall(r"([-+.0-9eE]+)f", body)
        return np.array(values, dtype=np.float32).astype(float).reshape(size)

    capture = table("kCapture", (3, 3))
    separation = table("kSeparation", (3, 3))
    bands = table("kBands", (81, 12))
    neg, printer, dye, observer = np.split(bands, 4, axis=1)
    coupling = observer.T @ dye @ printer.T @ neg @ capture
    grey = np.linspace(-4, 4, 33)[:, None]
    errors = []
    for absorb, weights in ((neg, printer), (dye, observer)):
        transmitted = np.power(10., -(grey @ np.ones((1, 3))) @ absorb.T) @ weights
        errors.append(abs(transmitted / np.power(10., -grey) - 1).max())
    return dict(condition=float(np.linalg.cond(coupling)),
                inverse_error=float(abs(coupling @ separation - np.eye(3)).max()),
                neutral_relative_error=float(max(errors)),
                capture_white_error=float(abs(capture.sum(axis=1) - 1).max()))


def analyse(path):
    # Fit shape only. Centre the independent variable for conditioning, never infer grey.
    raw = np.loadtxt(path, delimiter=",")
    if raw.ndim != 2 or raw.shape[1] != 2 or len(raw) < 16 or not np.isfinite(raw).all():
        raise ValueError(f"Invalid characteristic curve {path}")
    h, y = raw[np.argsort(raw[:, 0])].T
    if h[-1] <= h[0] or y[-1] <= y[0]:
        raise ValueError(f"Check axes {path}")
    origin = (h[0] + h[-1]) / 2
    x = (h - origin) / np.log10(2)
    train = np.arange(len(h)) % 2 == 0
    train[-1] = True
    keys = ("speed", "gamma", "dmin", "dmax", "toe", "shoulder")

    def residual(p):
        return curve.curve(x, **dict(zip(keys, p))) - y

    p, _ = solver.multistart(lambda p: residual(p)[train], [-30, .001, 0, 1, .001, .001],
                             [10, 3, 2, 8, 2, 2], [-5, .3, .1, 3, .2, .2], starts=4)
    hold = ~train
    # Monotone piecewise-linear comparator with cumulative maximum on training knots.
    xp, idx = np.unique(x[train], return_index=True)
    yp = np.maximum.accumulate(y[train][idx])
    linear = np.interp(x[hold], xp, yp) - y[hold]
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(), samples=len(x),
                log10_origin=float(origin), parameters=dict(zip(keys, map(float, p))),
                analytic_rmse=float(np.sqrt(np.mean(residual(p)[hold]**2))),
                linear_rmse=float(np.sqrt(np.mean(linear**2))),
                decreasing_segments=int((np.diff(y) < 0).sum()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dns", action="store_true")
    parser.add_argument("--curves", type=Path, help="Local digitised curve parent folder")
    args = parser.parse_args()
    if args.curves:
        result = {f"{stock}/{channel}": analyse(args.curves / stock / f"sensitometric-{channel}.csv")
                  for stock in ("kodak-5219", "kodak-2383-v3")
                  for channel in ("red", "green", "blue")}
        print(json.dumps(result, indent=2))
    elif args.dns:
        print(json.dumps(dns(), indent=2))
    else:
        print(report())
