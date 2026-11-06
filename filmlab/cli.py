"""Command line: the stills workflow (ingest -> develop -> print).

    python3 -m filmlab apply shot.tif shot_portra.png --stock portra400 --exposure 0.3
    python3 -m filmlab list
    python3 -m filmlab dctl portra400 out/          # writes out/portra400.dctl
"""

import argparse
import os
import sys

from . import dctl as dctl_mod
from . import png, pipeline, stocks


def _triple(text):
    parts = [float(v) for v in text.split(",")]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("expected three comma-separated numbers")
    return tuple(parts)


def main(argv=None):
    p = argparse.ArgumentParser(prog="filmlab", description="pure-math film emulation")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("apply", help="render an image through the chain")
    a.add_argument("src")
    a.add_argument("dst")
    a.add_argument("--stock", default="portra400")
    a.add_argument("--exposure", type=float, default=0.0)
    a.add_argument("--contrast", type=float, default=1.0)
    a.add_argument("--printer", type=_triple, default=(0.0, 0.0, 0.0))
    a.add_argument("--wb", type=_triple, default=(1.0, 1.0, 1.0))
    a.add_argument("--saturation", type=float, default=None)
    a.add_argument("--halation", type=float, default=None)
    a.add_argument("--halation-radius", type=float, default=9.0)
    a.add_argument("--grain", type=float, default=None)
    a.add_argument("--seed", type=int, default=0)

    sub.add_parser("list", help="show the stock list")

    d = sub.add_parser("dctl", help="emit a Resolve DCTL")
    d.add_argument("stock")
    d.add_argument("dst")

    args = p.parse_args(argv)

    if args.cmd == "list":
        for key, s in stocks.STOCKS.items():
            print(f"{key:14s} {s['label']}")
        return 0

    if args.cmd == "dctl":
        path = args.dst
        if os.path.isdir(path) or path.endswith(os.sep):
            os.makedirs(path, exist_ok=True)
            path = os.path.join(path, f"{args.stock}.dctl")
        dctl_mod.write(args.stock, path)
        print(path)
        return 0

    img = png.read(args.src)
    out = pipeline.render(
        img,
        args.stock,
        exposure=args.exposure,
        contrast=args.contrast,
        printer=args.printer,
        wb=args.wb,
        saturation=args.saturation,
        halation_amount=args.halation,
        halation_radius=args.halation_radius,
        grain_amount=args.grain,
        seed=args.seed,
    )
    png.write(args.dst, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
