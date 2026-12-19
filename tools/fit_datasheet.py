"""Fit a stock entry from the datasheet curves in reference/datasheets/curves/.

The stock model is six numbers per stage, so a datasheet is only usable if those
six can be solved to reproduce it. This does that solve and *reports the residual*,
because a fit you cannot check is a guess with a decimal point.

    python3 tools/fit_datasheet.py kodak-portra-800

It reads `sensitometric-{red,green,blue}.csv` (log exposure vs Status M density),
fits the characteristic curve, and prints the dict a stock entry needs. The green
channel sets speed and gamma, as the printer's green does; the other two set the
per-layer spread, which our still stocks keep neutral.

**Not the recipe the library was built with.** Run this on `kodak-portra-400` and
it returns gamma 0.353 where the shipped stock has 0.169, and a 0.028 density
residual against the 0.002-0.005 the library claims. So the existing stills were
fitted some other way - most likely through `filmlab/fit.py` against a reference
transform rather than against the raw curve. **Do not add stocks from this tool**
until it reproduces a shipped stock's numbers; that is the gate. It is kept
because it measures how far the two approaches differ, which is the first thing
needed to close the gap.
"""

import csv
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from filmlab import curve as C  # noqa: E402

LOG2_10 = 3.321928094887362


def read_curve(path):
    xs, ys = [], []
    with open(path) as fh:
        for row in csv.reader(fh):
            if not row or row[0].startswith("#"):
                continue
            xs.append(float(row[0]))
            ys.append(float(row[1]))
    order = np.argsort(xs)
    return np.asarray(xs)[order], np.asarray(ys)[order]


def model(x, p):
    return C.curve(x, **p)


def fit(xs, ys, iters=600):
    """Coordinate descent on the six parameters. Crude on purpose: no scipy."""
    x = xs * LOG2_10                      # log10 exposure -> log2 stops
    p = {"gamma": 0.45, "speed": float(np.median(x)), "dmin": float(ys.min()),
         "dmax": float(ys.max()), "toe": 0.15, "shoulder": 0.25}
    steps = {"gamma": 0.05, "speed": 0.5, "dmin": 0.05, "dmax": 0.3,
             "toe": 0.05, "shoulder": 0.05}

    def loss(q):
        return float(np.sqrt(np.mean((model(x, q) - ys) ** 2)))

    best = loss(p)
    for _ in range(iters):
        improved = False
        for key in p:
            for sign in (+1, -1):
                trial = dict(p)
                trial[key] = p[key] + sign * steps[key]
                if key in ("dmin", "dmax", "toe", "shoulder", "gamma") and trial[key] <= 0:
                    continue
                value = loss(trial)
                if value < best - 1e-9:
                    p, best, improved = trial, value, True
                    break
            else:
                steps[key] *= 0.55
        if not improved and max(steps.values()) < 1e-5:
            break
    return p, best


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    folder = os.path.join(ROOT, "reference", "datasheets", "curves", sys.argv[1])
    out = {}
    for channel in ("red", "green", "blue"):
        path = os.path.join(folder, f"sensitometric-{channel}.csv")
        if not os.path.exists(path):
            raise SystemExit(f"missing {path}")
        xs, ys = read_curve(path)
        p, rmse = fit(xs, ys)
        out[channel] = (p, rmse, len(xs))
        print(f"{channel:5s} n={len(xs):3d}  rmse={rmse:.4f} density  "
              f"gamma={p['gamma']:.4f} speed={p['speed']:.3f} dmin={p['dmin']:.3f} "
              f"dmax={p['dmax']:.3f} toe={p['toe']:.3f} shoulder={p['shoulder']:.3f}")
    g = out["green"][0]
    worst = max(v[1] for v in out.values())
    print(f"\nworst residual {worst:.4f} density")
    print("stock fields (green sets the curve, as the printer's green does):")
    print(f'    "neg": {{"speed": {g["speed"]:.2f}, "gamma": {g["gamma"]:.4f}, '
          f'"dmin": {g["dmin"]:.3f}, "dmax": {g["dmax"]:.3f}, '
          f'"toe": {g["toe"]:.3f}, "shoulder": {g["shoulder"]:.3f}}},')
    return 0 if worst < 0.05 else 1


if __name__ == "__main__":
    sys.exit(main())
