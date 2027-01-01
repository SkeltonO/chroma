"""Atomic OFX menu index for the editor's personal stock presets."""
import json
import os
from pathlib import Path
import re
import tempfile
import time

import numpy as np

from . import curve, look


def entry(name, doc):
    curves = doc.get("curves") or {}
    points = [v for stage in ("negative", "print")
              for layer in curves.get(stage, [[0.] * 9] * 3) for v in layer]
    basis = curve.response_basis("negative", "sensitivity")
    matrices = []
    for stage in ("negative", "print"):
        for kind in ("sensitivity", "dye"):
            base = curve.response_basis(stage, kind)
            delta = np.clip(base + curves.get(stage + "_" + kind, 0.), 0., 2.) - base
            matrices.extend(((delta @ basis.T) / (base * basis).sum(axis=1)[:, None]).ravel())
    extended = any(abs(v) > 1e-8 for v in matrices)
    if extended:
        points.extend(matrices)
    master = ("FL2 " if extended else "FL1 ") + " ".join(f"{v:.7f}" for v in points)
    raw = json.dumps(curves, allow_nan=False, separators=(",", ":"))
    stages = doc["stages"]
    return "\t".join([name, look.stock_name(doc), str(stages["negative"]["exposure"]),
                      str(stages["print"]["power"]), master + "|" + raw])


def sync(folder):
    folder = Path(folder)
    if not folder.is_dir():
        return
    rows = []
    for path in sorted(folder.glob("*.json"), key=lambda p: p.stem.casefold()):
        if path.is_symlink() or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,63}", path.stem):
            continue
        try:
            rows.append(entry(path.stem, look.load(path)))
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            continue
    with tempfile.TemporaryDirectory(dir=folder) as stage:
        index = Path(stage) / "menu"
        index.write_text("".join(row + "\n" for row in rows), encoding="utf8")
        os.replace(index, folder / ".ofx-menu")

def backup(path):
    """Keep the exact previous document, including unsupported legacy fields."""
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Only regular personal preset files can be backed up.")
    folder = path.parent / ".history"
    if folder.is_symlink():
        raise ValueError("Preset history cannot be a symbolic link.")
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as stage:
        snapshot = Path(stage) / "snapshot"
        snapshot.write_bytes(path.read_bytes())
        os.link(snapshot, folder / f"{path.stem}-{time.time_ns()}.json")
