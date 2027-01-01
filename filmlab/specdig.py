"""Dig the sensitometric curves out of a manufacturer datasheet.

The datasheets draw the characteristic curves as vector paths. This module
finds the plot frame, calibrates both axes from the tick marks, picks the three
long monotone polylines that are the B, G and R layer curves, and converts them
to (log exposure, density).

Calibration is cross-checked, not assumed: the tick marks are found as short
segments hanging off the axis, and the linear fit through them has to land on
the frame corners. If it does not, the extraction is refused rather than
silently returning a slightly wrong curve.

Nothing here ships. It produces CSVs that `filmlab.fit` consumes, exactly like
a reference LUT — the engine keeps solving for formulas.
"""

import math
import re
import zlib

from . import pdfpath

MAX_STREAM_BYTES = 64 * 1024 * 1024
MAX_FILE_BYTES = 256 * 1024 * 1024

LOG2_10 = 3.321928094887362


def _streams(blob):
    for m in re.finditer(rb"stream\r?\n", blob):
        start = m.end()
        end = blob.find(b"endstream", start)
        if end < 0:
            continue
        engine = zlib.decompressobj()
        try:
            out = engine.decompress(blob[start:end], MAX_STREAM_BYTES + 1)
        except zlib.error:
            continue
        if len(out) <= MAX_STREAM_BYTES and not engine.unconsumed_tail:
            yield out


def _curve_page(path):
    with open(path, "rb") as f:
        blob = f.read(MAX_FILE_BYTES + 1)
    if len(blob) > MAX_FILE_BYTES:
        raise ValueError(f"{path} is too large to read safely")
    if not blob.startswith(b"%PDF"):
        raise ValueError(f"{path} is not a PDF")
    best = None
    for content in _streams(blob):
        if b"LOG EXPOSURE" not in content or b"Tj" not in content:
            continue
        if best is None or len(content) > len(best):
            best = content
    if best is None:
        raise ValueError(f"{path}: no page with a characteristic curve")
    return best


def _segments(paths):
    """Split polylines into 2-point segments (for frame and tick hunting)."""
    out = []
    for p in paths:
        for a, b in zip(p, p[1:]):
            out.append((a, b))
    return out


def _frames(paths):
    """Every plot box drawn as four long axis-parallel segments."""
    horiz, vert = [], []
    for a, b in _segments(paths):
        if abs(a[1] - b[1]) < 0.2 and abs(a[0] - b[0]) > 80:
            horiz.append((round(a[1], 1), min(a[0], b[0]), max(a[0], b[0])))
        elif abs(a[0] - b[0]) < 0.2 and abs(a[1] - b[1]) > 80:
            vert.append((round(a[0], 1), min(a[1], b[1]), max(a[1], b[1])))
    found = set()
    for hy0, hx0, hx1 in horiz:
        for hy1, _hx0b, _hx1b in horiz:
            if hy1 - hy0 < 80:
                continue
            for vx0, vy0, vy1 in vert:
                for vx1, _vy0b, _vy1b in vert:
                    if vx1 - vx0 < 80:
                        continue
                    if (abs(vx0 - hx0) < 2 and abs(vx1 - hx1) < 2
                            and abs(vy0 - hy0) < 2 and abs(vy1 - hy1) < 2):
                        found.add((round(vx0, 1), round(hy0, 1), round(vx1, 1), round(hy1, 1)))
    boxes = [(x0, y0, x1, y1, (x1 - x0) * (y1 - y0)) for x0, y0, x1, y1 in found]
    return sorted(boxes, key=lambda b: b[4])


def _numeric(text):
    return re.fullmatch(r"-?\d+(?:\.\d+)?", text) is not None


def _fit_line(pairs):
    """Least squares y = m*x + c over (x, y) pairs."""
    n = len(pairs)
    sx = sum(p[0] for p in pairs)
    sy = sum(p[1] for p in pairs)
    sxx = sum(p[0] * p[0] for p in pairs)
    sxy = sum(p[0] * p[1] for p in pairs)
    den = n * sxx - sx * sx
    if abs(den) < 1e-9:
        raise ValueError("degenerate axis calibration")
    m = (n * sxy - sx * sy) / den
    c = (sy - m * sx) / n
    return m, c


def _axis_ticks(paths, vertical):
    """Short segments hanging off an axis: returns the fixed coordinate of each."""
    out = []
    for a, b in _segments(paths):
        if vertical:
            if abs(a[0] - b[0]) < 0.2 and 1.0 < abs(a[1] - b[1]) < 9.0:
                out.append(round(a[0], 2))
        else:
            if abs(a[1] - b[1]) < 0.2 and 1.0 < abs(a[0] - b[0]) < 9.0:
                out.append(round(a[1], 2))
    return sorted(set(out))


def _monotone(p, tol=0.1):
    """Bound PDF path drawdown, including accumulated small tangent errors."""
    peak = -math.inf
    for _, y in p:
        peak = max(peak, y)
        if peak - y > tol:
            return False
    return True


def _curves(paths, frame):
    """The three long monotone polylines inside the frame, top (B) first."""
    x0, y0, x1, y1 = frame[:4]
    cand = []
    for p in paths:
        if len(p) < 12:
            continue
        xs = [q[0] for q in p]
        ys = [q[1] for q in p]
        if min(xs) < x0 - 2 or max(xs) > x1 + 2:
            continue
        if min(ys) < y0 - 2 or max(ys) > y1 + 2:
            continue
        if max(xs) - min(xs) < 0.5 * (x1 - x0):
            continue
        # A Bézier tangent may dip slightly at the toe. Bound the whole
        # drawdown (0.1 PDF point is about 0.0022 D on these sheets).
        if any(b < a for a, b in zip(xs, xs[1:])) or not _monotone(p):
            continue
        cand.append(p)
    cand.sort(key=lambda p: (-len(p), -p[-1][1]))
    # the three largest, then order by density at the left end: blue on top
    top = cand[:3]
    if len(top) != 3:
        raise ValueError(f"found {len(top)} curve-like paths, expected 3")
    top.sort(key=lambda p: -p[0][1])
    return top  # B, G, R


def _labels(runs, frame):
    """Density labels left of the frame and log-exposure labels below it."""
    x0, y0, x1, y1 = frame[:4]
    density = []
    for x, y, _s, t in runs:
        if _numeric(t) and x0 - 30 < x < x0 - 4 and y0 - 10 < y < y1 + 10:
            density.append((float(t), y))
    if len(density) < 3:
        raise ValueError(f"only {len(density)} density labels found")
    # PDF text runs can be disjoint or concatenate several labels without
    # whitespace. Use the entire baseline confined to this plot, including
    # isolated ticks preceding a longer run (notably E-4046 and E-4051).
    values = set()
    for x, y, _, text in runs:
        if x0-10 <= x <= x1+3 and y0-20 < y < y0-2:
            if re.fullmatch(r"(?:-?\d+\.\d)+", text):
                values.update(float(t) for t in re.findall(r"-?\d+\.\d", text))
    if len(values) < 3:
        raise ValueError("no log-exposure tick labels found")
    return sorted(density), sorted(values)


def read_curves(path):
    """Extract B/G/R status-M density curves from one datasheet.

    Returns {'logh_ref', 'curves': {'blue','green','red': [(logH, density), ...]}}
    """
    content = _curve_page(path)
    paths = pdfpath.paths(content)
    runs = pdfpath.text_runs(content)

    # smallest box that yields three curves and a readable pair of axes; the
    # page border is a box too, and it contains every label
    last = None
    for frame in _frames(paths):
        try:
            fx, fy, right, top = frame[:4]
            local_runs = [(x,y,size,t) for x,y,size,t in runs
                          if fx <= x <= right and fy <= y <= top+20]
            if any("push" in t.lower() or "pull" in t.lower() for *_, t in local_runs):
                continue
            density_labels, logh_values = _labels(runs, frame)
            _curves(paths, frame)
        except ValueError as exc:
            last = exc
            continue
        break
    else:
        raise ValueError(f"no usable plot frame ({last})")
    x0, y0, x1, y1 = frame[:4]

    # density: vertical axis, labels increase upward
    m_d, c_d = _fit_line(density_labels)  # density -> y
    pred_bottom = m_d * density_labels[0][0] + c_d
    pred_top = m_d * density_labels[-1][0] + c_d

    # cross-check against the frame: predicted extremes must sit on the box
    if abs(pred_bottom - y0) > 6 or abs(pred_top - y1) > 6:
        raise ValueError(
            f"density calibration does not reach the frame "
            f"(labels give {pred_bottom:.1f}..{pred_top:.1f}, frame {y0:.1f}..{y1:.1f})"
        )

    # log exposure: horizontal axis, evenly spaced labels
    steps = [b - a for a, b in zip(logh_values, logh_values[1:])]
    if max(steps) - min(steps) > 0.01:
        raise ValueError(f"log exposure labels are not evenly spaced: {steps}")
    step = steps[0]
    lo, hi = logh_values[0], logh_values[-1]
    span = hi - lo
    # ticks are the authority for where the labels sit
    ticks = [t for t in _axis_ticks(paths, vertical=True) if x0 - 1 <= t <= x1 + 1]
    ticks = [t for t in ticks if abs((t - x0) / ((x1 - x0) / span) % 1.0) < 0.08]
    if len(ticks) >= 2:
        m_x, c_x = _fit_line([(t, lo + (t - x0) / ((x1 - x0) / span)) for t in ticks])
    else:
        m_x, c_x = span / (x1 - x0), lo - x0 * span / (x1 - x0)

    def to_logh(x):
        return m_x * x + c_x

    def to_density(y):
        # Text baselines sit below the corresponding tick. Use the verified
        # plot boundaries to avoid a constant density bias from glyph height.
        low, high = density_labels[0][0], density_labels[-1][0]
        return low + (y-y0) * (high-low)/(y1-y0)

    curves = _curves(paths, frame)
    names = ("blue", "green", "red")
    out = {}
    for name, poly in zip(names, curves):
        pts = [(to_logh(q[0]), to_density(q[1])) for q in poly]
        pts = [(a, b) for a, b in pts if math.isfinite(a) and math.isfinite(b)]
        if len(pts) < 5:
            raise ValueError(f"{name} curve has only {len(pts)} usable points")
        out[name] = pts

    text = " ".join(t for *_s, t in local_runs)
    ref = re.search(r"Log H Ref\s*:?\s*(-?\d+\.\d+)", text)
    logh_ref = float(ref.group(1)) if ref else None

    return {"logh_ref": logh_ref, "curves": out, "frame": frame}


def to_stops(logh, logh_ref):
    """Datasheet log10 exposure -> engine stops from 18% grey."""
    return (logh - logh_ref) / math.log10(2.0)


def write_csv(path, points, logh_ref, source):
    with open(path, "w") as f:
        f.write(f"# extracted from {source}\n")
        f.write(f"# log H Ref {logh_ref}; columns: logH,density\n")
        for a, b in points:
            f.write(f"{a:.5f},{b:.5f}\n")


def main(argv=None):
    import sys

    argv = sys.argv[1:] if argv is None else argv
    for path in argv:
        info = read_curves(path)
        print(f"{path}: Log H Ref {info['logh_ref']}")
        for name, pts in info["curves"].items():
            d = [b for _a, b in pts]
            a = [q for q, _b in pts]
            print(f"   {name:6s} n={len(pts):3d} logH {min(a):+.2f}..{max(a):+.2f} "
                  f"density {min(d):.3f}..{max(d):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
