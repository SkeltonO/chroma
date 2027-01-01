"""Generate single-node scene-linear DCTL reference starting points for PowerGrades.

Each production reference corresponds 1:1 to a recipe in powergrades/production/*.json.
The Combined Technicolor transfer models from tools/transfer_dctl.py are also
exported as PowerGrade references because they are single-node scene-linear
Rec.709 shaders. Their Negative/Print split stages carry floating-point log10
densities between two adjacent nodes and are therefore not single-node
PowerGrade references. These files are suitable for Resolve export and
verification in the isolated QA chart project. They do NOT replace multi-node
OFX master node trees (which must be constructed manually in Resolve because
Resolve's Graph API cannot add/connect nodes or set OFX parameters).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from filmlab import dctl  # noqa: E402
from tools.transfer_dctl import sources as transfer_sources  # noqa: E402

# (json_file, dctl_stem, stock_key, defaults_dict, natural_v1, preserve_negatives, note)
RECIPES = [
    ("01-natural.json", "pg-01-natural", "vision3_500t@kodak_2383",
     {"EXPOSURE": 0.0, "SATURATION": 1.0, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.0},
     True, False, "Universal starting point; Light default pair; texture off."),
    ("02-documentary.json", "pg-02-documentary", "vision3_250d@kodak_2383",
     {"EXPOSURE": 0.0, "SATURATION": 0.98, "BLEACH": 0.0, "AMOUNT": 0.95, "GRAIN": 0.0},
     True, False, "Mixed-camera documentary starting point; 250D/2383; texture off."),
    ("03-cinema.json", "pg-03-cinema", "vision3_500t@kodak_2383",
     {"EXPOSURE": 0.0, "SATURATION": 1.02, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.14},
     False, False, "Narrative cinema starting point; 500T/2383; restrained texture."),
    ("04-editorial.json", "pg-04-editorial", "portra400",
     {"EXPOSURE": 0.0, "SATURATION": 0.98, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.08},
     True, False, "Editorial portrait starting point; Portra 400 integrated paper print."),
    ("05-flash.json", "pg-05-flash", "portra800",
     {"EXPOSURE": 0.0, "SATURATION": 1.04, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.18},
     False, False, "Direct flash starting point; Portra 800 integrated paper print."),
    ("06-live.json", "pg-06-live", "vision3_500t@kodak_2383",
     {"EXPOSURE": 0.0, "SATURATION": 1.06, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.16},
     False, True, "Stage/live music starting point; preserves negative RGB extremes."),
    ("07-experimental.json", "pg-07-experimental", "eterna_250d@fuji_3513di",
     {"EXPOSURE": 0.0, "SATURATION": 1.08, "BLEACH": 0.18, "AMOUNT": 1.0, "GRAIN": 0.12},
     False, True, "Experimental lab starting point; Eterna 250D / Fuji 3513DI + bleach."),
    ("08-silver.json", "pg-08-silver", "trix400",
     {"EXPOSURE": 0.0, "SATURATION": 0.0, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.22},
     False, False, "Monochrome starting point; Tri-X 400 fixed finish (OFX uses Negative+Print)."),
    ("09-nocturne.json", "pg-09-nocturne", "vision3_500t@kodak_2383",
     {"EXPOSURE": 0.15, "SATURATION": 0.94, "BLEACH": 0.0, "AMOUNT": 0.95, "GRAIN": 0.20},
     True, True, "Low-light starting point; +0.15 EV shadow lift; negative RGB preserved."),
    ("10-fidelity.json", "pg-10-fidelity", "portra160",
     {"EXPOSURE": 0.0, "SATURATION": 0.96, "BLEACH": 0.0, "AMOUNT": 0.90, "GRAIN": 0.0},
     True, False, "Commercial/product fidelity starting point; Portra 160; texture off."),
    ("11-master-lab.json", "pg-11-master-lab", "vision3_500t@kodak_2383",
     {"EXPOSURE": 0.0, "SATURATION": 1.0, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.12},
     True, True, "Master Lab single-node reference; 500T/2383; full chain requires OFX."),
    ("12-calibration.json", "pg-12-calibration", "vision3_500t@kodak_2383",
     {"EXPOSURE": 0.0, "SATURATION": 1.0, "BLEACH": 0.0, "AMOUNT": 1.0, "GRAIN": 0.0},
     True, True, "Technical calibration reference; neutral controls; grain/texture off."),
]

# (process, dctl_stem, description)
# Only Combined is supported: the single-node PowerGrade generator cannot carry
# the separate Negative -> Print density-referenced pair.
TRANSFER_REFERENCES = [
    ("III", "Transfer_III_Combined", "two-record estimated dye transfer"),
    ("IV", "Transfer_IV_Combined", "three-record estimated dye transfer"),
]


def _set_default(text: str, name: str, value: float) -> str:
    return re.sub(
        rf"(DEFINE_UI_PARAMS\({name}, [^,]+, DCTLUI_SLIDER_FLOAT, )[^,]+",
        lambda m: f"{m.group(1)}{value:.6f}f",
        text,
        count=1,
    )


def generate(out_dir: str | Path, include_transfer: bool = True) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    prod_dir = ROOT / "powergrades" / "production"
    for filename, stem, stock_key, defaults, natural_v1, preserve_neg, note in RECIPES:
        meta = json.loads((prod_dir / filename).read_text(encoding="utf-8"))
        shader = dctl.build(
            stock_key,
            natural_v1=natural_v1,
            preserve_negatives=preserve_neg,
        )
        for ctrl, val in defaults.items():
            shader = _set_default(shader, ctrl, val)
        header = (
            f"// Production PowerGrade Reference: {meta['grade_id']} — {meta['name']}\n"
            f"// Recipe: powergrades/production/{filename} (arch: {meta['master_architecture']})\n"
            f"// Single-node scene-linear Rec.709 DCTL starting point. {note}\n"
            "// Spatial texture (halation/diffusion) and multi-node OFX routing require Resolve manual setup.\n"
        )
        target = out / f"{stem}.dctl"
        target.write_text(header + shader, encoding="utf-8")
        written.append(target)
    if include_transfer:
        available = dict(transfer_sources())
        for process, stem, description in TRANSFER_REFERENCES:
            name = f"Transfer_{process}_Combined.dctl"
            if name not in available:
                raise ValueError(f"Missing transfer DCTL source: {name}")
            content = available[name]
            # Avoid duplicating PowerGrade header if transfer_dctl.py already includes it
            header = (
                f"// PowerGrade Transfer Reference: Technicolor Process {process} — {description}\n"
                "// Model: tools/transfer_dctl.py Combined shader (estimated dyes; not a production recipe)\n"
                "// Single-node scene-linear Rec.709 DCTL starting point.\n"
                f"// Negative/Print is a split density pair; use Transfer_{process}_Negative then Transfer_{process}_Print.\n"
            )
            if not content.startswith(header.rstrip()):
                content = header + content
            target = out / f"{stem}.dctl"
            target.write_text(content, encoding="utf-8")
            written.append(target)
    return written


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "dctl"
    paths = generate(dest)
    print(f"wrote {len(paths)} production PowerGrade DCTLs to {dest}")
