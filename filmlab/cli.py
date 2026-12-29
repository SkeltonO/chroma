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

import json
import time

import numpy as np

from . import dctl as dctl_mod
from . import fit as fit_mod
from . import look as look_mod
from . import png, pipeline, stocks, xmppreset


def _triple(text):
    parts = [float(v) for v in text.split(",")]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("expected three comma-separated numbers")
    return tuple(parts)


def _sources():
    """Every stock, where it came from, and whether it was fitted to a sheet."""
    from . import provenance

    rows = []
    for name in stocks.STILLS:
        rows.append(("still", name, *provenance.source_for("still", name)))
    for name in stocks.NEGATIVE:
        rows.append(("negative", name, *provenance.source_for("negative", name)))
    for name in stocks.PRINT:
        rows.append(("print", name, *provenance.source_for("print", name)))

    for kind, name, status, pub in rows:
        ref = provenance.PUBLICATIONS.get(pub, "-") if pub else "no sheet digitised"
        print(f"  {kind:9s} {name:20s} {status:9s} {ref}")

    counts = provenance.summary()
    print()
    print(f"  {counts.get('measured', 0)} fitted to a published curve, "
          f"{counts.get('modelled', 0)} modelled within a published family")
    for key, (value, why) in provenance.CALIBRATION.items():
        print(f"  {key} = {value}  ({why})")
    return 0


def _render_one(job):
    """Worker: render one file. Top-level so it can be pickled."""
    src, dst, stock_name, look_path = job
    from . import look as look_mod

    img = png.read(src)
    if look_path:
        out = look_mod.apply(img, look_mod.load(look_path))
    else:
        out = pipeline.chain(img, stocks.get(stock_name))
    png.write(dst, out)
    return dst


def _batch(args):
    """Render a folder across processes.

    Images are independent, so this is the cheapest real speedup available:
    one process per core, no shared state. The chain is pure numpy and holds no
    global caches, which is what makes that safe.
    """
    import multiprocessing as mp

    src = os.path.abspath(args.src_dir)
    dst = os.path.abspath(args.dst_dir)
    if not os.path.isdir(src):
        print(f"no such folder: {src}", file=sys.stderr)
        return 2
    os.makedirs(dst, exist_ok=True)

    files = sorted(
        os.path.join(src, f) for f in os.listdir(src)
        if f.lower().endswith((".png", ".tif", ".tiff", ".jpg", ".jpeg"))
    )
    if not files:
        print(f"no images in {src}", file=sys.stderr)
        return 1

    jobs = [(f, os.path.join(dst, os.path.splitext(os.path.basename(f))[0] + args.ext),
             args.stock, args.look) for f in files]

    workers = args.jobs or (os.cpu_count() or 1)
    if workers <= 1 or len(jobs) == 1:
        for job in jobs:
            _render_one(job)
    else:
        with mp.get_context("spawn").Pool(workers) as pool:
            for _ in pool.imap_unordered(_render_one, jobs, chunksize=1):
                pass
    print(f"{len(jobs)} images -> {dst}  ({workers} workers)")
    return 0


def _bench(args):
    """Time the chain and report throughput. Numbers, not adjectives."""
    import time

    try:
        w, h = (int(v) for v in args.size.lower().split("x"))
    except ValueError:
        print("--size must look like 1920x1080", file=sys.stderr)
        return 2

    stock = stocks.get(args.stock)
    img = np.random.default_rng(0).random((h, w, 3))

    pipeline.chain(img[:64, :64], stock)  # warm up imports and any lazy paths

    best = float("inf")
    for _ in range(max(1, args.iters)):
        start = time.perf_counter()
        pipeline.chain(img, stock)
        best = min(best, time.perf_counter() - start)

    mp = (w * h) / 1e6
    print(f"{w}x{h}  {mp:.1f} MP  {best:.3f} s  {mp / best:.2f} MP/s  stock={args.stock}")
    per_mp = best / mp
    print(f"  1080p ≈ {per_mp * 2.07:.2f} s   4K ≈ {per_mp * 8.29:.2f} s   24 MP still ≈ {per_mp * 24:.2f} s")
    return 0


PRESET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "presets")


def _check_system_dctls(catalogue, system):
    """Resolve also lists prefixed copies outside the user's LUT directory."""
    copies = sorted(system.glob("ZZ_CHROMA_*.dctl"))
    if not copies or not catalogue.is_dir():
        return True
    stale = []
    for copy in copies:
        source = catalogue / copy.name.removeprefix("ZZ_CHROMA_")
        if not source.is_file() or source.read_bytes() != copy.read_bytes():
            stale.append(copy.name)
    print(f"system LUT  {len(copies)-len(stale)}/{len(copies)} prefixed copies match")
    if stale:
        print("            changed or unknown: " + ", ".join(stale))
    return not stale


def _check_dctls(catalogue, installed, version):
    expected = {f.name: f for f in catalogue.glob("*.dctl")}
    found = {f.name: f for f in installed.glob("*.dctl")}
    if expected:
        missing = sorted(expected.keys() - found.keys())
        changed = sorted(name for name in expected.keys() & found.keys()
                         if expected[name].read_bytes() != found[name].read_bytes())
        print(f"DCTLs       {len(expected)-len(missing)-len(changed)}/{len(expected)} exact matches, "
              f"{len(found.keys()-expected.keys())} additional files")
        for label, names in (("missing", missing), ("changed", changed)):
            if names:
                print(f"            {label}: {', '.join(names)}")
        return not missing and not changed
    # Installed Tools may lack the reference directory. Check CHROMA headers only.
    headers = []
    for path in found.values():
        with path.open("rb") as f:
            header = f.read(512)
        if b"// CHROMA " in header:
            headers.append(header)
    count = sum(f"// CHROMA {version} ".encode() in h for h in headers)
    print(f"DCTLs       {count}/{len(headers)} version matches (no reference catalogue)")
    return bool(headers) and count == len(headers)


def _resolve_plugin_state(binary):
    """Compare Resolve's mapped FilmLab inode with the installed binary."""
    import subprocess

    try:
        installed_inode = os.stat(binary).st_ino
        processes = subprocess.run(["pgrep", "-x", "Resolve"], capture_output=True, text=True)
        if processes.returncode != 0:
            return "unknown"
        pids = processes.stdout.split()
        if not pids or not all(pid.isdigit() for pid in pids):
            return "unknown"
        mapped = subprocess.run(["lsof", "-n", "-P", "-a", "-p", ",".join(pids), "-Ffin"],
                                capture_output=True, text=True)
        if mapped.returncode != 0:
            return "unknown"
        inodes = []
        inode = None
        for line in mapped.stdout.splitlines():
            if line.startswith("f"):
                inode = None
            elif line.startswith("i"):
                inode = line[1:]
            elif line.startswith("n"):
                path = line[1:].removesuffix(" (deleted)")
                # Atomic upgrades rename the old bundle while Resolve retains it.
                if path != binary and not (path.startswith("/Library/OFX/Plugins/.chroma-")
                                           and path.endswith("/Contents/MacOS/FilmLab.ofx")):
                    continue
                if inode is None or not inode.isdigit():
                    return "unknown"
                inodes.append(int(inode))
        if not inodes:
            return "unknown"
        return "current" if all(i == installed_inode for i in inodes) else "stale"
    except (OSError, ValueError):
        return "unknown"


def _doctor():
    """Report what is installed on this machine, and whether the host has loaded it.

    Written for the one question that is otherwise unanswerable from inside a
    plugin: "I reinstalled, why does nothing look different?" A host reads the
    plugin description at launch and keeps it, so the answer is usually a node
    created before the install, or a host that has not been restarted since.
    """
    from pathlib import Path
    import hashlib
    import subprocess

    from . import __version__

    ok = True
    bundle = "/Library/OFX/Plugins/FilmLab.ofx.bundle"
    plist = os.path.join(bundle, "Contents", "Info.plist")
    binary = os.path.join(bundle, "Contents", "MacOS", "FilmLab.ofx")
    print(f"engine      {__version__}")
    if os.path.isdir(bundle):
        ver = subprocess.run(["/usr/libexec/PlistBuddy", "-c",
                              "Print :CFBundleShortVersionString", plist],
                             capture_output=True, text=True).stdout.strip()
        with open(binary, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()[:16]
        print(f"plugin      {ver}  {digest}…")
        if ver != __version__:
            ok = False
            print("            installed plugin and engine disagree; rerun ./build.sh --install")
    else:
        ok = False
        print("plugin      NOT INSTALLED at /Library/OFX/Plugins")

    shadow = os.path.expanduser("~/Library/OFX/Plugins/FilmLab.ofx.bundle")
    if os.path.isdir(shadow):
        ok = False
        print(f"shadow      {shadow} exists and overrides the system copy")

    lut = os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT")
    catalogue = Path(__file__).resolve().parents[1] / "dctl"
    if not _check_dctls(catalogue, Path(lut), __version__):
        ok = False
    system = Path("/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT")
    if not _check_system_dctls(catalogue, system):
        ok = False

    log = os.path.expanduser(
        "~/Library/Application Support/Blackmagic Design/DaVinci Resolve/logs/davinci_resolve.log")
    if os.path.exists(log):
        with open(log, encoding="utf-8", errors="ignore") as stream:
            loads = [line for line in stream if "loading com.filmlab.ofx" in line]
        if loads:
            last = loads[-1].split("|")[3].strip()
            print(f"host log    CHROMA loaded at {last}")
            print("            a node created before that still shows the old panel;")
            print("            add a fresh CHROMA node to see the current controls")
        else:
            print("host log    no CHROMA load entry in the current log")
    else:
        print("host log    no Resolve log found")
    state = _resolve_plugin_state(binary)
    if state == "stale":
        ok = False
        print("host        Resolve has a stale CHROMA binary mapped; restart Resolve")
    elif state == "current":
        print("host        Resolve has the installed CHROMA binary mapped")
    else:
        print("host        loaded CHROMA binary unknown")
    print(f"verdict     {'consistent' if ok and state != 'unknown' else 'inconclusive - host state unknown' if ok else 'something is stale - see above'}")
    return 0 if ok else 1


def _look_command(args):
    if args.action == "list":
        if not os.path.isdir(PRESET_DIR):
            print("no presets/ directory", file=sys.stderr)
            return 1
        for name in sorted(os.listdir(PRESET_DIR)):
            if not name.endswith(".json"):
                continue
            path = os.path.join(PRESET_DIR, name)
            try:
                look = look_mod.load(path)
            except ValueError as exc:
                print(f"  {name:34s} INVALID: {exc}")
                continue
            print(f"  {name[:-5]:30s} {look['name']:26s} {look_mod.stock_name(look)}")
        return 0

    if args.action == "show":
        if not args.path:
            print("look show needs a preset name or a path", file=sys.stderr)
            return 2
        path = args.path
        if not os.path.exists(path):
            path = os.path.join(PRESET_DIR, args.path if args.path.endswith(".json") else args.path + ".json")
        print(json.dumps(look_mod.load(path), indent=2))
        return 0

    if args.action == "new":
        if not args.stock or not args.out:
            print("look new needs --stock and --out", file=sys.stderr)
            return 2
        look = look_mod.from_stock(args.stock, name=args.stock)
        look_mod.save(look, args.out)
        print(args.out)
        return 0

    if args.action == "apply":
        if not args.path or not args.dst:
            print("look apply needs a look and an output image", file=sys.stderr)
            return 2
        path = args.path
        if not os.path.exists(path):
            path = os.path.join(PRESET_DIR, args.path if args.path.endswith(".json") else args.path + ".json")
        look = look_mod.load(path)
        img = png.read(args.src) if getattr(args, "src", None) else None
        if img is None:
            print("look apply needs an input image; use `apply` instead", file=sys.stderr)
            return 2
        png.write(args.dst, look_mod.apply(img, look))
        return 0
    return 2


def main(argv=None):
    p = argparse.ArgumentParser(prog="filmlab", description="pure-math film emulation")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("apply", help="render an image through the chain")
    a.add_argument("src")
    a.add_argument("dst")
    a.add_argument("--stock", default="portra400")
    a.add_argument("--look", help="a filmlab.look document, or a fitted stock "
                                  "from `filmlab fit`; overrides --stock")
    # None means "not given", so a look document and the per-stage flags cannot
    # be passed together by accident; the fitted-stock path fills the defaults
    a.add_argument("--exposure", type=float, default=None)
    a.add_argument("--contrast", type=float, default=None)
    a.add_argument("--printer", type=_triple, default=None)
    a.add_argument("--printer-power", type=float, default=None,
                   help="the whole print light, added to all three printer lights")
    a.add_argument("--input-transfer", choices=pipeline.TRANSFERS, default=None,
                   help="what the file is encoded in; default srgb")
    a.add_argument("--wb", type=_triple, default=None)
    a.add_argument("--saturation", type=float, default=None)
    a.add_argument("--halation", type=float, default=None)
    a.add_argument("--halation-radius", type=float, default=None)
    a.add_argument("--grain", type=float, default=None)
    a.add_argument("--seed", type=int, default=None)

    pn = sub.add_parser("panel", help="open the look-dev panel in a browser")
    pn.add_argument("--port", type=int)
    pn.add_argument("--editor", choices=("stock", "print", "textures"))
    pn.add_argument("--stock", default="vision3_500t@kodak_2383")
    pn.add_argument("--image", help="a plate to render instead of the built-in chart")
    pn.add_argument("--no-browser", action="store_true")

    sub.add_parser("doctor", help="what is actually installed, and what the host loaded")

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

    lk = sub.add_parser("look", help="work with portable look files")
    lk.add_argument("action", choices=["list", "show", "new", "apply"])
    lk.add_argument("path", nargs="?", help="look file, or preset name")
    lk.add_argument("dst", nargs="?", help="output image for apply")
    lk.add_argument("--stock", help="stock for `new`")
    lk.add_argument("--out", help="output path for `new`")

    b = sub.add_parser("batch", help="render a folder of images")
    b.add_argument("src_dir")
    b.add_argument("dst_dir")
    b.add_argument("--stock", default="portra400")
    b.add_argument("--look", help="look JSON to apply to every file")
    b.add_argument("--jobs", type=int, default=0, help="worker processes; 0 = CPU count")
    b.add_argument("--ext", default=".png", help="output extension")

    sub.add_parser("sources", help="show where every stock's numbers come from")

    x = sub.add_parser("export-lut", help="write a .cube for hosts that cannot run the maths")
    x.add_argument("stock")
    x.add_argument("dst")
    x.add_argument("--size", type=int, default=33, choices=(17, 33, 65))
    x.add_argument("--look")

    bn = sub.add_parser("bench", help="measure throughput and peak memory")
    bn.add_argument("--size", default="1920x1080")
    bn.add_argument("--iters", type=int, default=3)
    bn.add_argument("--stock", default="portra400")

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

    if args.cmd == "export-lut":
        from . import export_lut

        look = look_mod.load(args.look) if args.look else None
        print(export_lut.to_cube(args.stock, args.dst, args.size, look))
        return 0

    if args.cmd == "sources":
        return _sources()

    if args.cmd == "batch":
        return _batch(args)

    if args.cmd == "bench":
        return _bench(args)

    if args.cmd == "doctor":
        return _doctor()

    if args.cmd == "look":
        return _look_command(args)

    if args.cmd == "panel":
        from . import panel

        httpd, _ = panel.serve(port=args.port if args.port is not None else (0 if args.editor else 8765), stock=args.stock, image=args.image)
        url = f"http://127.0.0.1:{httpd.server_port}/" + ("#" + args.editor if args.editor else "")
        print(f"CHROMA panel on {url}  (ctrl-c to stop)")
        if not args.no_browser:
            from .panel_window import run_window
            if run_window(url):
                httpd.shutdown()
                httpd.server_close()
                return 0
            import webbrowser
            webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            httpd.shutdown()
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

    img = png.read(args.src)

    if args.look:
        with open(args.look) as fh:
            doc = json.load(fh)
        if isinstance(doc, dict) and str(doc.get("format", "")).startswith("filmlab.look/"):
            # a portable look is the whole chain: stages and textures both
            given = [name for name, value in (
                ("--exposure", args.exposure), ("--contrast", args.contrast),
                ("--printer", args.printer), ("--printer-power", args.printer_power),
                ("--input-transfer", args.input_transfer),
                ("--wb", args.wb),
                ("--saturation", args.saturation), ("--halation", args.halation),
                ("--halation-radius", args.halation_radius),
                ("--grain", args.grain), ("--seed", args.seed),
            ) if value is not None]
            if given:
                p.error(f"{args.look} is a look document and carries its own stages; "
                        f"drop {', '.join(given)} or edit the look")
            png.write(args.dst, look_mod.apply(img, doc))
            return 0
        stock = fit_mod.load(args.look)
    else:
        stock = stocks.get(args.stock)

    out = pipeline.chain(
        img,
        stock,
        exposure=0.0 if args.exposure is None else args.exposure,
        contrast=1.0 if args.contrast is None else args.contrast,
        printer=(0.0, 0.0, 0.0) if args.printer is None else args.printer,
        printer_power=0.0 if args.printer_power is None else args.printer_power,
        input_transfer="srgb" if args.input_transfer is None else args.input_transfer,
        wb=(1.0, 1.0, 1.0) if args.wb is None else args.wb,
        saturation=args.saturation,
        halation_amount=args.halation,
        halation_radius=9.0 if args.halation_radius is None else args.halation_radius,
        grain_amount=args.grain,
        seed=0 if args.seed is None else args.seed,
    )
    png.write(args.dst, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
