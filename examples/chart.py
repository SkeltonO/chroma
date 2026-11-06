"""Build a test chart and render it through every stock, as a contact sheet.

    python3 examples/chart.py [--size 360]

The chart is synthetic on purpose: a grey ramp to read the tone curve, saturated
patches to read the dye crosstalk, and a blown window to read the halation.
"""

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from filmlab import png, pipeline, stocks  # noqa: E402

PATCHES = [
    (0.75, 0.55, 0.45),  # skin
    (0.20, 0.35, 0.15),  # foliage
    (0.10, 0.30, 0.62),  # sky
    (0.62, 0.60, 0.58),  # concrete
    (0.72, 0.15, 0.12),  # red
    (0.15, 0.60, 0.20),  # green
    (0.12, 0.22, 0.70),  # blue
    (0.78, 0.62, 0.10),  # yellow
]


def chart(w=960, h=360):
    img = np.zeros((h, w, 3), dtype=np.float32)

    ramp = np.linspace(0.0, 1.0, w)
    img[: h // 3, :, :] = ramp[None, :, None]

    band = h // 3
    pw = w // len(PATCHES)
    for i, c in enumerate(PATCHES):
        img[band : 2 * band, i * pw : (i + 1) * pw, :] = c

    img[2 * band :, :, :] = 0.06
    yy, xx = np.mgrid[0 : h - 2 * band, 0:w]
    cy, cx = (h - 2 * band) // 2, w // 2
    d = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    glow = np.clip(1.0 - d / (w * 0.16), 0, 1) ** 1.6
    img[2 * band :, :, :] += glow[..., None] * 2.2
    return np.clip(img, 0, 1)


def tile(img, size):
    step = max(1, img.shape[1] // size)
    return img[::step, ::step][:size, :size]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--size", type=int, default=360)
    p.add_argument("--out", default="examples/out")
    args = p.parse_args()

    os.makedirs(args.out, exist_ok=True)
    base = chart()
    rows = [("original", base)]
    for name in stocks.STOCKS:
        rows.append((name, pipeline.render(base, name, seed=11)))

    tiles = [tile(im, args.size) for _, im in rows]
    th, tw = tiles[0].shape[0], tiles[0].shape[1]
    cols = 3
    n = len(tiles)
    r = (n + cols - 1) // cols
    sheet = np.ones((r * th, cols * tw, 3), dtype=np.float32) * 0.5
    for i, t in enumerate(tiles):
        y, x = divmod(i, cols)
        sheet[y * th : y * th + th, x * tw : x * tw + tw] = t

    path = os.path.join(args.out, "contact-sheet.png")
    png.write(path, sheet)
    full = os.path.join(args.out, "portra400.png")
    png.write(full, rows[1][1])
    print(path)
    print(full)


if __name__ == "__main__":
    main()
