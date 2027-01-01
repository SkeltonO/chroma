"""Read-only checks for the private Apple Silicon Premiere staging directory.

Ad hoc signatures are acceptable for local testing. This does not establish
publisher identity, notarization or host compatibility.
"""
import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import subprocess
import sys
from xml.parsers.expat import ExpatError

CORE = ("Grain", "Studio", "CST")
STAGES = ("Light", "Lab", "Negative", "Print", "Negative Space",
          "Look Development", "Lens", "Diffusion")


def command(*args):
    result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, errors="replace")
    if result.returncode:
        raise ValueError(f"{args[0]} failed: {result.stdout.strip()}")
    return result.stdout.strip()


def inventory(stage, effects):
    """Require exactly the expected top-level bundles, including no renamed copies."""
    if not stage.is_dir() or stage.is_symlink():
        raise ValueError(f"expected a staging directory at {stage}")
    expected = {stage / f"CHROMA{name.replace(' ', '')}.plugin" for name in effects}
    found = set()

    def fail(error):
        raise error

    for directory, dirs, files in os.walk(stage, onerror=fail):
        for name in dirs + files:
            path = Path(directory) / name
            if path.is_symlink():
                raise ValueError(f"unexpected symlink in staging directory: {path}")
            if name.lower().replace(" ", "").endswith(".plugin") or (
                name == "Info.plist" and path.parent.name == "Contents"
            ):
                found.add(path.parent.parent if name == "Info.plist" else path)
    if found != expected:
        missing = sorted(map(str, expected - found))
        extra = sorted(map(str, found - expected))
        raise ValueError(f"missing bundles {missing}, unexpected or duplicate bundles {extra}")


def verify(stage, name):
    executable = "CHROMA" + name.replace(" ", "")
    bundle = stage / f"{executable}.plugin"
    contents = bundle / "Contents"
    binary = contents / "MacOS" / executable
    resource = contents / "Resources" / f"{executable}.rsrc"
    identifier = f"com.chroma.premiere.{name.lower().replace(" ", "")}"
    expected = dict(CFBundleName=f"CHROMA {name}", CFBundleExecutable=executable,
                    CFBundleIdentifier=identifier, CFBundleVersion="1.2.5",
                    CFBundleShortVersionString="1.2.5", CFBundlePackageType="eFKT",
                    CFBundleSignature="FXTC")
    with (contents / "Info.plist").open("rb") as stream:
        info = plistlib.load(stream)
    if not isinstance(info, dict):
        raise ValueError(f"{bundle}: invalid property list")
    for key, value in expected.items():
        if info.get(key) != value:
            raise ValueError(f"{bundle}: expected {key}={value}, got {info.get(key)!r}")
    if not binary.is_file() or not os.access(binary, os.X_OK):
        raise ValueError(f"missing or non-executable binary: {binary}")
    if not resource.is_file() or not resource.stat().st_size:
        raise ValueError(f"missing or empty Adobe resource: {resource}")
    pipl = resource.read_bytes()
    label = expected["CFBundleName"].encode("ascii")
    if pipl.count(bytes([len(label)]) + label) != 2 or b"EffectMain" not in pipl:
        raise ValueError(f"{bundle}: unexpected PiPL name, match name or entry point")
    arch = command("lipo", "-archs", binary)
    if arch != "arm64":
        raise ValueError(f"{binary}: expected arm64, got {arch}")
    command("codesign", "--verify", "--strict", "--deep", bundle)
    details = command("codesign", "-dv", bundle).splitlines()
    if f"Identifier={identifier}" not in details:
        raise ValueError(f"{bundle}: signed identifier mismatch")
    signature = "ad hoc" if "Signature=adhoc" in details else "signed"
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    print(f"{identifier} {info['CFBundleVersion']} {arch} {signature} SHA-256 {digest}")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", nargs="?", type=Path, default=Path("build/premiere"))
    parser.add_argument("--stages", type=Path, default=Path("build/stages"))
    args = parser.parse_args()
    try:
        hashes = set()
        for stage, effects in ((args.stage, CORE), (args.stages, STAGES)):
            inventory(stage, effects)
            hashes.update(verify(stage, name) for name in effects)
        if len(hashes) != len(CORE) + len(STAGES):
            raise ValueError("duplicate Premiere executable content")
    except (OSError, ValueError, ExpatError, plistlib.InvalidFileException) as error:
        sys.exit(f"Premiere staging check failed: {error}")


if __name__ == "__main__":
    main()
