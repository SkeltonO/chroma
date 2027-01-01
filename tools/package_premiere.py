"""Create and verify the private Apple Silicon Premiere plugin archive."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path
import plistlib
import stat
import sys
import tempfile
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.verify_premiere import CORE, STAGES, inventory, verify

EFFECTS = CORE + STAGES
DEFAULT_OUTPUT = ROOT / "build/private-125/CHROMA-1.2.5-Premiere-arm64.zip"


def expected_files():
    """Map every required archive member to its Unix permissions."""
    files = {}
    for name in EFFECTS:
        executable = "CHROMA" + name.replace(" ", "")
        bundle = f"{executable}.plugin"
        files.update({
            f"{bundle}/Contents/Info.plist": 0o644,
            f"{bundle}/Contents/_CodeSignature/CodeResources": 0o644,
            f"{bundle}/Contents/MacOS/{executable}": 0o755,
            f"{bundle}/Contents/Resources/{executable}.rsrc": 0o644,
        })
    return files


def collect(stage, effects):
    """Validate one staging directory and capture its exact bundle files."""
    inventory(stage, effects)
    expected = expected_files()
    captured = {}
    digests = {}
    for name in effects:
        with redirect_stdout(StringIO()):
            digest = verify(stage, name)
        if digest in digests.values():
            raise ValueError(f"duplicate Premiere executable content: {name}")
        digests[name] = digest

        executable = "CHROMA" + name.replace(" ", "")
        bundle = stage / f"{executable}.plugin"
        found = set()
        for path in (bundle, *bundle.rglob("*")):
            if path.is_symlink():
                raise ValueError(f"unexpected symlink in bundle: {path}")
            if path.is_file():
                found.add(path.relative_to(stage).as_posix())
            elif not path.is_dir():
                raise ValueError(f"unexpected non-regular path in bundle: {path}")
        wanted = {key for key in expected if key.startswith(f"{executable}.plugin/")}
        if found != wanted:
            missing = sorted(wanted - found)
            extra = sorted(found - wanted)
            raise ValueError(f"{bundle}: missing files {missing}, unexpected files {extra}")
        for relative in sorted(wanted):
            path = stage / relative
            if not path.is_file():
                raise ValueError(f"missing file: {path}")
            captured[relative] = (path.read_bytes(), expected[relative])
    return captured, digests


def verify_archive(archive_path, content=None, digests=None):
    """Extract an archive safely and verify its exact contents and signatures."""
    expected = expected_files()
    with ZipFile(archive_path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"corrupt archive member: {bad}")
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise ValueError("duplicate archive entries")
        if set(names) != set(expected):
            missing = sorted(set(expected) - set(names))
            extra = sorted(set(names) - set(expected))
            raise ValueError(f"archive missing files {missing}, unexpected files {extra}")
        for info in infos:
            if info.is_dir():
                raise ValueError(f"unexpected directory entry: {info.filename}")
            mode = info.external_attr >> 16
            if not stat.S_ISREG(mode):
                raise ValueError(f"unexpected archive entry type: {info.filename}")
            if stat.S_IMODE(mode) != expected[info.filename]:
                raise ValueError(f"unexpected permissions for {info.filename}")

        with tempfile.TemporaryDirectory(prefix="chroma-premiere-verify-") as folder:
            root = Path(folder)
            for info in infos:
                target = root / info.filename
                if not str(target.resolve()).startswith(str(root.resolve()) + os.sep):
                    raise ValueError(f"archive entry escapes destination: {info.filename}")
                target.parent.mkdir(parents=True, exist_ok=True)
                data = archive.read(info)
                if content is not None and sha256(data).hexdigest() != content[info.filename]:
                    raise ValueError(f"archive content changed: {info.filename}")
                target.write_bytes(data)
                os.chmod(target, expected[info.filename])

            extracted = {
                path.relative_to(root).as_posix()
                for path in root.rglob("*") if path.is_file() or path.is_symlink()
            }
            if extracted != set(expected):
                raise ValueError("extracted archive does not match the expected file set")

            inventory(root, EFFECTS)
            hashes = {}
            for name in EFFECTS:
                hashes[name] = verify(root, name)
            if len(set(hashes.values())) != len(EFFECTS):
                raise ValueError("duplicate Premiere executable content")
            if digests is not None and hashes != digests:
                raise ValueError("extracted binaries differ from the staged binaries")
            return hashes


def package(output, stage=ROOT / "build/premiere", stages=ROOT / "build/stages"):
    output = Path(output)
    if output.is_symlink() or output.is_dir():
        raise ValueError(f"invalid archive destination: {output}")
    core_files, core_hashes = collect(Path(stage), CORE)
    stage_files, stage_hashes = collect(Path(stages), STAGES)
    if set(core_files) & set(stage_files):
        raise ValueError("duplicate Premiere bundle names across staging directories")
    files = {**core_files, **stage_files}
    digests = {**core_hashes, **stage_hashes}
    if len(set(digests.values())) != len(EFFECTS):
        raise ValueError("duplicate Premiere executable content")
    content = {name: sha256(data).hexdigest() for name, (data, _) in files.items()}

    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{output.name}.", suffix=".tmp", dir=output.parent)
    os.close(descriptor)
    temp_path = Path(temporary)
    try:
        with ZipFile(temp_path, "w", compression=ZIP_DEFLATED) as archive:
            for name in sorted(files):
                data, mode = files[name]
                info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | mode) << 16
                archive.writestr(info, data, compress_type=ZIP_DEFLATED)
        os.chmod(temp_path, 0o644)
        verify_archive(temp_path, content, digests)
        os.replace(temp_path, output)
    finally:
        if temp_path.exists():
            temp_path.unlink()

    digest = sha256(output.read_bytes()).hexdigest()
    print(f"Packed {len(EFFECTS)} Premiere plugins, {len(files)} files, "
          f"{len(EFFECTS)} binaries and {len(EFFECTS)} resources into {output}")
    print(f"{digest}  {output.name}")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="output ZIP path")
    parser.add_argument("-o", "--output", type=Path, help="output ZIP path")
    parser.add_argument("--stage", type=Path, default=ROOT / "build/premiere",
                        help="core Grain and Studio staging directory")
    parser.add_argument("--stages", type=Path, default=ROOT / "build/stages",
                        help="eight additional staged effects directory")
    args = parser.parse_args()
    if args.archive and args.output:
        parser.error("specify either archive or --output, not both")
    output = args.output or args.archive or DEFAULT_OUTPUT
    try:
        package(output, args.stage, args.stages)
    except (OSError, ValueError, ExpatError, plistlib.InvalidFileException, BadZipFile) as error:
        sys.exit(f"Premiere archive check failed: {error}")


if __name__ == "__main__":
    main()
