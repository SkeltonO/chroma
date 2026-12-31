"""CHROMA local checks. No scheduling, network, installation or paid execution.

Run python3 tools/maintain.py [quick|audit|controls|assets|performance|build|full]
or --trigger sdk-change --dry-run. Build regenerates assets on an isolated branch.
Use --package ASSETS MANIFEST to additionally verify a candidate. A failed check
can emit an offline investigation request via --handoff, never a provider call.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads(Path(__file__).with_name("maintenance.json").read_text())


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def audit():
    for name in ("LICENSE", "NOTICE", "SECURITY.md", "README.md"):
        if not (ROOT / name).read_text().strip():
            raise ValueError("empty " + name)
    version = re.search(r'^__version__ = "([^"]+)"', (ROOT / "filmlab/__init__.py").read_text(), re.M)
    if not version or "CHROMA v" + version[1] not in (ROOT / "README.md").read_text():
        raise ValueError("README and engine version mismatch")
    forbidden = re.compile(r"(^|/)(\.env|id_rsa|AE_Effect\.h|PrSDK[^/]+\.h|[^/]+\.(pem|p12|pfx))$", re.I)
    for path in git("ls-files", "-z").split("\0"):
        if forbidden.search(path):
            raise ValueError("review restricted file: " + path)
    if git("diff", "--check", "HEAD"):
        raise ValueError("working tree whitespace errors")
    print("Required notices, version and restricted filename checks passed", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("profile", nargs="?", choices=[*CONFIG["profiles"], "audit", "build", "full"])
    p.add_argument("--trigger", choices=CONFIG["triggers"])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--package", type=Path, nargs=2, metavar=("ASSETS", "MANIFEST"))
    p.add_argument("--handoff", action="store_true")
    args = p.parse_args()
    if args.trigger and args.profile:
        p.error("choose a profile or a trigger")
    profile = CONFIG["triggers"].get(args.trigger, args.profile or "quick")
    py = sys.executable
    commands = []
    if profile == "build":
        commands.append(["./build.sh", "--no-tests"])
    elif profile == "full":
        commands.append([py, "tools/run_tests.py", "--jobs", "2"])
    elif profile != "audit":
        names = list(CONFIG["profiles"][profile])
        if profile == "quick" and (ROOT / "tests/test_dye_transfer.py").exists():
            names.append("dye_transfer")
        if profile == "quick" and (ROOT / "tests/test_dye_colour_context.py").exists():
            names.append("dye_colour_context")
        if profile == "quick" and (ROOT / "tests/test_transfer_dctl.py").exists():
            names.append("transfer_dctl")
        commands.append([py, "-m", "unittest", *("tests.test_" + n for n in names)])
    if args.package:
        commands.append([py, "tools/audit_candidate.py", *(str(f.resolve()) for f in args.package), "."])
    if args.dry_run:
        print(json.dumps(dict(profile=profile, audit=True, commands=commands, paid_execution=False)))
        return 0
    try:
        audit()
        if profile == "build" and (git("branch", "--show-current") in ("", "main", "master")
                                   or git("status", "--porcelain")):
            raise ValueError("build requires a clean isolated development branch")
        if profile != "audit" and not shutil.which("c++"):
            raise ValueError("C++ compiler unavailable")
        if profile == "performance" and not (ROOT / "build/benchmarks/bench_chroma").is_file():
            raise ValueError("build bench_chroma first to avoid a skipped performance test")
        for cmd in commands:
            subprocess.run(cmd, cwd=ROOT, check=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        if args.handoff:
            print(json.dumps(dict(profile=profile, trigger=args.trigger, policy=CONFIG["ai"],
                                  action="investigate on an isolated branch", paid_execution=False)))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
