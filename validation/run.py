"""Run reproducible local checks and write reports outside the release tree."""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheets", action="store_true", help="download pinned sheets unless cached")
    parser.add_argument("--native", action="store_true", help="rebuild and run native parity suite")
    args = parser.parse_args()
    output = Path("build/omega")
    output.mkdir(parents=True, exist_ok=True)
    tasks = {"registry": ["validation.registry"], "science": ["validation","report"],
             "target": ["validation.resolve_target"]}
    if args.sheets:
        tasks["sheets"] = ["validation.datasheets"]
        tasks["same-sheet"] = ["validation.sheet_holdout"]
    for key, cmd in tasks.items():
        result = subprocess.run([sys.executable, "-m", *cmd], stdout=subprocess.PIPE)
        if result.stdout:
            report = json.loads(result.stdout)
            (output/(key+".json")).write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
        result.check_returncode()
    subprocess.run([sys.executable, "-m", "unittest", "tests.test_omega",
                    "tests.test_calibration_delta", "tests.test_provenance", "tests.test_colour_science"], check=True)
    if args.native:
        subprocess.run(["./build.sh"], check=True)
    print("Local checks passed. Resolve certification and physical validation remain open.")


if __name__ == "__main__":
    main()
