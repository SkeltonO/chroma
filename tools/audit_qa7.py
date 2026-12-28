"""Read Resolve 21.1 DRX dependency strings without modifying the grade.

Requires Python 3.14 for zstd. This supplements Resolve graph and render checks.
"""
import argparse
import hashlib
import json
import re
from compression import zstd
from pathlib import Path


def inspect_grade(path):
    bodies = re.findall(rb"<Body>([0-9a-fA-F]+)</Body>", path.read_bytes())
    if not bodies or any(not b.startswith(b"8128b52ffd") for b in bodies):
        raise ValueError(f"Unrecognized Resolve grade body in {path}")
    data = b"".join(zstd.decompress(bytes.fromhex(b.decode())[1:]) for b in bodies)
    names = re.findall(rb"([\w.-]+\.dctle?)\*", data)
    ids = set(re.findall(rb"(?:org|com)\.[.\w]+", data))
    return {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "dctl": [n.decode() for n in names],
        "effects": sorted(n.decode() for n in ids),
        "blocked_reference": bool(re.search(
            rb"filmmatch|photochemist|\.(?:cube|3dl|csp|vlt)\b", data, re.I)),
    }


def audit(root):
    tools = {p.name for p in (root / "DCTL").glob("*.dctl")}
    if not tools:
        raise ValueError("Missing staged DCTL inventory")
    results = {}
    for file in sorted(root.rglob("*.drx")):
        row = inspect_grade(file)
        if row["blocked_reference"] or not file.with_suffix(".dpx").is_file():
            raise ValueError(f"Excluded dependency or missing thumbnail in {file}")
        for name in row["dctl"]:
            if name.startswith("ZZ_CHROMA_") and name.removeprefix("ZZ_CHROMA_") not in tools:
                raise ValueError(f"Unstaged CHROMA dependency {name} in {file}")
        results[str(file.relative_to(root))] = row
    if not results:
        raise ValueError("No grades found")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(audit(parser.parse_args().directory), indent=2))
