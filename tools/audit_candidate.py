"""Check local release digests and licence payloads against the public source tree."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
from zipfile import ZipFile


def inspect_payload(name, files, source):
    required = {"LICENSE": "LICENSE", "NOTICE": "NOTICE"}
    if not name.endswith("-Natural-extras.zip"):
        required["ofx/LICENSE.md"] = "ofx/LICENSE.md"
        for leaf in ("LICENSE", "ElementTree.py", "common.py", "__init__.py"):
            required["Tools/filmlab/_defusedxml/" + leaf] = "filmlab/_defusedxml/" + leaf
    for member, path in required.items():
        candidates = [key for key in files if key.endswith("/" + member)
                      and key.count("/") == member.count("/") + 1]
        if len(candidates) != 1 or files[candidates[0]] != (source / path).read_bytes():
            raise ValueError(f"{name}: missing or modified {member}")
    return len(required)


def audit(root, manifest, source):
    records = {}
    for name, digest in manifest["sha256"].items():
        if Path(name).name != name:
            raise ValueError("Invalid asset name")
        asset = root / name
        if sha256(asset.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{name}: digest mismatch")
        if name.endswith(".zip"):
            with ZipFile(asset) as z:
                if len(set(z.namelist())) != len(z.namelist()) or z.testzip():
                    raise ValueError(f"{name}: duplicate or corrupt members")
                files = {p: z.read(p) for p in z.namelist() if not p.endswith("/")}
        elif name.endswith(".tar.gz"):
            with tarfile.open(asset) as t:
                files = {m.name: t.extractfile(m).read() for m in t if m.isfile()}
        elif name.endswith(".pkg"):
            with tempfile.TemporaryDirectory() as tmp:
                dest = Path(tmp) / "expanded"
                subprocess.run(["pkgutil", "--expand-full", str(asset), str(dest)], check=True)
                setup = dest / "Payload/Library/Application Support/FilmLab/Setup"
                files = {str(p.relative_to(setup.parent)): p.read_bytes()
                         for p in setup.rglob("*") if p.is_file()}
        else:
            records[name] = "digest only"
            continue
        count = inspect_payload(name, files, source)
        records[name] = f"digest and {count} source files matched"
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.assets, json.loads(args.manifest.read_text()), args.source), indent=2))
