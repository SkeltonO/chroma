"""Run the CHROMA test modules in parallel.

Each tests/test_*.py becomes its own `python3 -m unittest` process. All modules
run together; test_ofx_parity is the long pole, so serialising it would give up
most of the speedup. Its gen_stocks check rewrites identical content.

    python3 tools/run_tests.py [--jobs N]
"""
import argparse
import concurrent.futures
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
SERIAL = ()


def module_name(path):
    return f"tests.{path.stem}"


def command(module):
    return [sys.executable, "-m", "unittest", module]


def run(module, env):
    start = time.monotonic()
    proc = subprocess.run(command(module), cwd=ROOT, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return module, proc.returncode, proc.stdout, time.monotonic() - start


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=0,
                        help="parallel workers (default: CPU count, capped at 8)")
    args = parser.parse_args()

    tests = sorted((ROOT / "tests").glob("test_*.py"))
    serial = [m for m in (module_name(p) for p in tests) if m.split(".")[-1] in SERIAL]
    parallel = [m for m in (module_name(p) for p in tests) if m.split(".")[-1] not in SERIAL]
    env = dict(os.environ)
    env["PYTHONWARNINGS"] = env.get("PYTHONWARNINGS", "ignore::ResourceWarning")
    jobs = args.jobs or min(os.cpu_count() or 4, 8)

    began = time.monotonic()
    failed = []
    for module in serial:
        name, code, output, elapsed = run(module, env)
        status = "ok" if code == 0 else "FAIL"
        print(f"  {status:4} {name} ({elapsed:.1f}s)", flush=True)
        if code:
            failed.append((name, output))

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(run, module, env): module for module in parallel}
        for future in concurrent.futures.as_completed(futures):
            name, code, output, elapsed = future.result()
            status = "ok" if code == 0 else "FAIL"
            print(f"  {status:4} {name} ({elapsed:.1f}s)", flush=True)
            if code:
                failed.append((name, output))

    total = time.monotonic() - began
    if failed:
        for name, output in failed:
            print(f"\n===== {name} =====\n{output}", flush=True)
        print(f"\n{len(failed)} of {len(tests)} test modules failed in {total:.1f}s")
        return 1
    print(f"\n{len(tests)} test modules passed in {total:.1f}s ({jobs} workers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
