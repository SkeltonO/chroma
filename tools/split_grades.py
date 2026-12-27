"""Author and render matched .flpreset pairs through the native OFX test host."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.sync_split_calibration import NEGATIVES, stocks

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "powergrades/split"

# ID, name, stock IDs, exposure, slope, push, shoulder, mid expansion, aim,
# print saturation, grain amount/size, halation, diffusion, optional opponent trim.
LOOKS = [
    ("PG01", "Naturalism", "vision3_250d", "kodak_2383", 0, 1.05, 0, 1.08, .06, 0, .96, .08, .7, .04, 0, .01, .02),
    ("PG02", "Dimensional", "vision3_200t", "kodak_2393", .10, 1.13, .1, 1.16, .18, .01, .90, .12, .8, .06, .01, 0, .07),
    ("PG03", "Photochemical", "vision3_500t", "kodak_2383", .08, 1.09, .3, 1.12, .12, .02, .94, .21, 1, .14, .04, .02, .04),
    ("PG04", "Architectural", "vision3_50d", "fuji_3513di", -.05, 1.12, 0, 1.10, .14, 0, .82, .05, .6, .02, 0, -.03, .06),
    ("PG05", "Intimacy", "eterna_250d", "fuji_3510", .16, .97, -.2, 1.28, .04, -.01, .92, .11, .8, .08, .06, .03, .01),
    ("PG06", "Silver", "kodak_5231", "kodak_2302", .08, 1.02, -.2, 1.23, .06, 0, 0, .15, .9, .07, .03, 0, 0),
    ("F01", "50D", "vision3_50d", "kodak_2383", 0, 1.08, 0, 1.14, .08, 0, .98, .06, .6, .03, .01, 0, .03),
    ("F02", "250D", "vision3_250d", "kodak_2383", 0, 1.15, 0, 1.18, .16, .01, .88, .14, .8, .06, .02, .01, .05),
    ("F03", "200T", "vision3_200t", "kodak_2383", .08, 1.07, 0, 1.20, .11, 0, .94, .13, .8, .10, .02, .02, .03),
    ("F04", "500T", "vision3_500t", "kodak_2393", .15, 1.03, .4, 1.27, .09, .015, .86, .24, 1.1, .15, .03, -.02, .04),
    ("F05", "Eterna", "eterna_500t", "fuji_3510", .05, .98, -.1, 1.22, .05, -.005, .90, .17, .9, .09, .05, -.01, .02),
    ("F06", "Technicolor", "vision3_50d", "kodak_5385_1962", .04, 1.06, 0, 1.10, .10, .01, 1.08, .10, .7, .04, .02, .02, .09),
    ("F07", "Reversal", "ektachrome_ecn2", "kodak_2383", -.08, 1.10, 0, .96, .12, .02, 1.02, .12, .8, .05, 0, 0, .08),
    ("F08", "Silver", "kodak_5222", "kodak_2302", .12, 1.16, .3, 1.06, .14, .015, 0, .25, 1.2, .11, .01, 0, 0),
]


# Projection trims after inspecting held-out performance footage. Preserve
# extended highlights in DWG and let the existing output transform display them.
COMPENSATION = {
    "PG01": -.65, "PG02": -1.10, "PG03": -.90, "PG04": -.72, "PG05": -.42, "PG06": -.60,
    "F01": -.70, "F02": -.80, "F03": -.75, "F04": -1.08,
    "F05": -.45, "F06": -.65, "F07": -.93, "F08": -.75,
}


def author(directory, frame=None):
    """Generate inside a scratch directory. Input is float32 DWG/Intermediate RGB."""
    import numpy as np
    if frame is None:
        ramp = np.linspace(-.05, .85, 64, dtype=np.float32)
        frame = np.stack([np.column_stack([ramp, ramp * g, ramp * b])
                          for g, b in [(1, 1), (.83, .73), (.5, 1), (1, .2)]])
    h, w, channels = frame.shape
    if channels != 3:
        raise ValueError("RGB required")
    frame.astype(np.float32).tofile(directory / "input.rgb")
    (directory / "size.txt").write_text(f"{w} {h}")
    lines = {5: [], 6: []}
    manifest = {}
    for key, title, n, p, ev, slope, push, shoulder, mid, aim, sat, grain, size, halo, diff, warm, sep in LOOKS:
        shared = dict(negativeStock=NEGATIVES.index(n), printStock=list(stocks.PRINT).index(p),
                      naturalV1=1, digitalNegativeSpace=int(key in {"PG03", "F06"}),
                      contrast=slope, push=push, negShoulderScale=shoulder, textureUhd=1)
        neg = dict(shared, linearInput=5, exposure=ev, midtoneExpansion=mid, grainOn=1,
                   grainAmount=grain, grainSize=size, grainColour=.22 if sat else 0,
                   halationOn=1, halationAmount=halo, halationRadius=13, halationThreshold=.8)
        prt = dict(shared, outputEncoding=4, printDensityTrim=aim, printSaturation=sat,
                   printExposureCompensation=COMPENSATION[key], textureSync=1, prtGrainOn=0, prtHalationOn=0, chromaExpansion=0,
                   diffusionAmount=diff, diffusionRadius=24,
                   dyeSeparation={"PG03": .12, "F06": .40}.get(key, 0))
        if key == "PG04":
            neg.update(mtfAcutance=.08, mtfRadius=2)
        if key == "F08":
            prt.update(prtBleach=.12)
        for stage, values in ((5, neg), (6, prt)):
            settings = " ".join(f"{k} {v}" for k, v in values.items())
            lines[stage].append(f"{key} {n}@{p} {len(values)} {settings}\n")
        manifest[key] = dict(name=title, negative=n, print=p, optional_FL_Separation=(
            dict(WARM_COOL=warm, GREEN_MAGENTA=0, SEPARATION=sep, NEUTRAL_GUARD=1) if sat else None))
    (directory / "looks.json").write_text(json.dumps(manifest, indent=2) + "\n")
    for i, rows in lines.items():
        (directory / f"{i}.txt").write_text("".join(rows))
    src = ROOT / "ofx/src"
    # Use the same mock as the native regression suite, capturing descriptor
    # defaults before its max-value stress pass. No production source changes.
    mock = (src / "test_presets.h").read_text()
    for match, addition in [
        ("static void roundTrip()", '#include "split_grade_host.h"\n'),
        ("if (!strcmp(key,kOfxParamPropMin)) p.lo=v;", "if (!strcmp(key,kOfxParamPropDefault)) p.value=v;\n"),
        ('fields["filmPresetFile"].text=file;', "grades(i);\n"),
    ]:
        if mock.count(match) != 1:
            raise ValueError(f"OFX mock changed near {match}")
        mock = mock.replace(match, addition + match)
    source = (src / "test_controls.cpp").read_text().replace('#include "test_presets.h"', mock)
    exe = directory / "host"
    subprocess.run(["c++", "-std=c++17", "-O1", "-I", str(src), "-I", str(ROOT / "tools"),
                    "-I", str(ROOT / "ofx/include"), "-x", "c++", "-", "-o", str(exe)],
                   input=source, text=True, check=True)
    subprocess.run([exe], cwd=ROOT, env={**os.environ, "CHROMA_GRADE_DIR": str(directory)}, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frame", type=Path, help="DWG/Intermediate RGB .npy for preview")
    parser.add_argument("--output", type=Path, default=DEST)
    args = parser.parse_args()
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as temp:
        import numpy as np
        folder = Path(temp)
        author(folder, np.load(args.frame) if args.frame else None)
        args.output.mkdir(exist_ok=True, parents=True)
        for item in folder.iterdir():
            if item.suffix in {".json", ".flpreset"}:
                shutil.copyfile(item, args.output / item.name)
            if args.frame and item.suffix == ".rgb" and item.stem != "input":
                preview = np.fromfile(item, np.float32).reshape(np.load(args.frame, mmap_mode="r").shape)
                np.save(args.output / (item.stem + ".npy"), preview)
