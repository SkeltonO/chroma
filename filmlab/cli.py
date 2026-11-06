"""Command line: the stills workflow (ingest -> develop -> print) and fitting.

    python3 -m filmlab apply shot.png out.png --stock portra400 --exposure 0.3
    python3 -m filmlab list
    python3 -m filmlab dctl portra400 build/dctl/
    python3 -m filmlab fit --lut ref.cube --stock portra400 --out looks/portra400.json
    python3 -m filmlab report --look looks/portra400.json --lut ref.cube
"""

import argparse
import os
import sys

from . import dctl as dctl_mod
from . import fit as fit_mod
from . import png, pipeline, stocks, xmppreset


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
    a.add_argument("--look", help="fitted look JSON; overrides --stock")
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
    d.add_argument("stock", nargs="?")
    d.add_argument("dst")
    d.add_argument("--look", help="fitted look JSON")

    f = sub.add_parser("fit", help="fit a stock to a .cube or a Lightroom preset")
    f.add_argument("--stock", required=True)
    f.add_argument("--lut")
    f.add_argument("--preset")
    f.add_argument("--out", required=True)
    f.add_argument("--dctl", help="also write a DCTL to this path")
    f.add_argument("--tone-iters", type=int, default=1500)
    f.add_argument("--colour-iters", type=int, default=1500)

    r = sub.add_parser("report", help="score a fitted look against a reference")
    r.add_argument("--look", required=True)
    r.add_argument("--lut")
    r.add_argument("--preset")

    args = p.parse_args(argv)

    if args.cmd == "list":
        print("stills")
        for key, s in stocks.STILLS.items():
            print(f"  {key:20s} {s['label']}")
        print("cinema negatives        (pair with a print stock using NAME@PRINT)")
        for key, s in stocks.NEGATIVE.items():
            print(f"  {key:20s} {s['label']:28s} default print: {stocks.DEFAULT_PRINT[key]}")
        print("cinema print stocks")
        for key, s in stocks.PRINT.items():
            print(f"  {key:20s} {s['label']}")
        return 0

    if args.cmd == "dctl":
        if args.look:
            stock = fit_mod.load(args.look)
        else:
            stock = stocks.get(args.stock)
        path = args.dst
        if os.path.isdir(path) or path.endswith(os.sep):
            os.makedirs(path, exist_ok=True)
            name = stock.get("label", args.stock or "look").lower()
            name = "".join(ch if ch.isalnum() else "_" for ch in name).strip("_")
            while "__" in name:
                name = name.replace("__", "_")
            path = os.path.join(path, f"{name}.dctl")
        with open(path, "w") as fh:
            fh.write(dctl_mod.build(stock))
        print(path)
        return 0

    if args.cmd == "fit":
        if bool(args.lut) == bool(args.preset):
            p.error("give exactly one of --lut or --preset")
        base = stocks.get(args.stock)
        if args.lut:
            ref = fit_mod.cube_reference(args.lut)
        else:
            params = xmppreset.read(args.preset)
            params["PresetPath"] = args.preset
            ref = fit_mod.curve_reference(params)
        stock, info = fit_mod.fit(
            ref, base, tone_iters=args.tone_iters, colour_iters=args.colour_iters
        )
        stock["label"] = f"{base['label']} (fitted to {ref['name']})"
        stock["_fit"] = {**info, "reference": ref["source"], **fit_mod.report(ref, stock)}
        fit_mod.save(stock, args.out, extra=stock["_fit"])
        if args.dctl:
            with open(args.dctl, "w") as fh:
                fh.write(dctl_mod.build(stock))
        print(f"{args.out}  {stock['_fit']}")
        return 0

    if args.cmd == "report":
        if bool(args.lut) == bool(args.preset):
            p.error("give exactly one of --lut or --preset")
        stock = fit_mod.load(args.look)
        if args.lut:
            ref = fit_mod.cube_reference(args.lut)
        else:
            params = xmppreset.read(args.preset)
            params["PresetPath"] = args.preset
            ref = fit_mod.curve_reference(params)
        print(fit_mod.report(ref, stock))
        return 0

    stock = fit_mod.load(args.look) if args.look else stocks.get(args.stock)
    img = png.read(args.src)
    out = pipeline.chain(
        img,
        stock,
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
