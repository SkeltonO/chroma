"""Install or restore the private macOS QA set with Premiere closed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from tools.verify_premiere import CORE, STAGES, inventory, verify

ROOT = Path(__file__).resolve().parents[1]
MEDIA = Path.home() / "Library/Application Support/Adobe/Common/Plug-ins/7.0/MediaCore"


def digest(bundle):
    files = {}
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Unexpected link {path}")
        if path.is_file():
            files[str(path.relative_to(bundle))] = sha256(path.read_bytes()).hexdigest()
    return files


def install(media):
    if media.resolve() != media or not media.is_dir():
        raise ValueError("Expected existing MediaCore directory without links")
    trial = Path(tempfile.mkdtemp(prefix="chroma-qa-", dir=media.parent))
    for folder in ["new", "prior", "retired"]:
        (trial / folder).mkdir()
    record = {}
    hashes = set()
    for source, effects in (("premiere", CORE), ("stages", STAGES)):
        stage = ROOT / "build" / source
        inventory(stage, effects)
        for effect in effects:
            name = "CHROMA" + effect.replace(" ", "") + ".plugin"
            original = media / name
            if original.is_symlink() or (original.exists() and not original.is_dir()):
                raise ValueError(f"Invalid destination {original}")
            if original.exists():
                verify(media, effect)
            shutil.copytree(stage / name, trial / "new" / name)
            hashes.add(verify(trial / "new", effect))
            record[name] = dict(new=digest(trial / "new" / name),
                                prior=digest(original) if original.exists() else None)
    if len(hashes) != len(record):
        raise ValueError("Duplicate binaries")
    (trial / "manifest.json").write_text(json.dumps(record, indent=2))
    print("Recovery directory", trial, flush=True)
    try:
        for name in record:
            if (media / name).exists():
                (media / name).rename(trial / "prior" / name)
            (trial / "new" / name).rename(media / name)
    except BaseException:
        restore(media, trial)
        raise
    return trial


def restore(media, trial):
    if trial.resolve().parent != media.parent or not trial.name.startswith("chroma-qa-"):
        raise ValueError("Invalid recovery directory")
    record = json.loads((trial / "manifest.json").read_text())
    if set(record) != {"CHROMA"+e.replace(" ", "")+".plugin" for e in CORE+STAGES}:
        raise ValueError("Unexpected recovery inventory")
    pending = []
    for name, hashes in record.items():
        target, prior = media / name, trial / "prior" / name
        if target.is_symlink() or prior.is_symlink():
            raise ValueError("Unexpected link")
        if (trial / "new" / name).exists() and not prior.exists():
            continue
        if (digest(prior) if prior.exists() else None) != hashes["prior"]:
            raise ValueError(f"Backup mismatch {name}")
        if target.exists() and digest(target) != hashes["new"]:
            raise ValueError(f"Installed bundle changed {name}")
        pending.append((target, prior))
    for target, prior in pending:
        if target.exists():
            target.rename(trial / "retired" / target.name)
        if prior.exists():
            prior.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--install", action="store_true")
    group.add_argument("--restore", type=Path)
    args = parser.parse_args()
    if subprocess.run(["pgrep", "-x", "Adobe Premiere Pro 2026"],
                      stdout=subprocess.DEVNULL).returncode != 1:
        raise SystemExit("Close Premiere before changing the trial")
    if args.install:
        install(MEDIA)
    else:
        restore(MEDIA, args.restore)
