"""Reproducible scientific checks. The production adapter is loaded only for compare."""
import argparse
import hashlib
import importlib
import json
import platform
import subprocess
import sys

import numpy as np


def doctor():
    info = dict(python=sys.version, executable=sys.executable, machine=platform.machine(),
                venv=sys.prefix != sys.base_prefix)
    for name in ("numpy", "scipy", "colour", "PyOpenColorIO"):
        try:
            mod = importlib.import_module(name)
            info[name] = [mod.__version__, mod.__file__]
        except ImportError as exc:
            info[name] = str(exc)
    return info


def verify():
    import colour
    from .colorimetry import PRIMARIES, cross_check_rgb_xyz
    matrices = [cross_check_rgb_xyz(k) for k in PRIMARIES]
    from .metrics import cross_check_ciede2000, delta_e_itp
    from .transfers import TRANSFERS, cross_check_transfer
    rows = [cross_check_transfer(k) for k in TRANSFERS]
    cie = cross_check_ciede2000(5000, 1e-10)
    a, b = np.random.default_rng(42).uniform(0, 10000, (2, 5000, 3))
    ref = colour.difference.delta_E_ITP(colour.RGB_to_ICtCp(a), colour.RGB_to_ICtCp(b))
    err = float(np.max(np.abs(delta_e_itp(a, b) - ref)))
    passed = all(r["colour_absolute_pass"] and r["round_trip_pass"] for r in rows)
    return dict(matrices=matrices, transfers=rows, ciede2000=cie, itp_max_error=err,
                passed=passed and all(m["passed"] for m in matrices) and cie["pass"] and err < 1e-8)


def dataset():
    grid = np.linspace(0, 1, 8193)
    cuts = np.array([0.149657834105, 0.149658, 171.2102946929/1023, 0.5, 0.04045, 0.081])
    return np.unique(np.r_[grid, cuts, np.nextafter(cuts, 0), np.nextafter(cuts, 1)])


def compare(extended=False):
    from filmlab import spaces
    from .transfers import eotf
    x = dataset()
    rows = {}
    for name, fn in (("pq", spaces.pq_to_linear), ("logc3", spaces.logc3_to_linear),
                     ("slog3", spaces.slog3_to_linear), ("log3g10", spaces.log3g10_to_linear)):
        expected = eotf(x, name)
        if name == "log3g10":
            expected = np.maximum(expected, 0)  # Legacy production clamps below black.
        diff = np.abs(fn(x) - expected)
        limit = 1e-7 if name == "pq" else 1e-9
        rows[name] = dict(max_error=float(diff.max()), p99=float(np.percentile(diff, 99)),
                          worst_code=float(x[diff.argmax()]), tolerance=limit,
                          passed=bool(np.all(diff <= limit)))
    if extended:
        import colour.models as models
        for name, model in zip(("logc4","vlog","flog","flog2","dlog","apple_log"),
                               ("ARRILogC4","VLog","FLog","FLog2","DJIDLog","AppleLogProfile")):
            diff = np.abs(getattr(spaces, name+"_to_linear")(x) -
                          getattr(models, "log_decoding_"+model)(x))
            rows[name] = dict(max_error=float(diff.max()), p99=float(np.percentile(diff, 99)),
                              worst_code=float(x[diff.argmax()]), tolerance=1e-9,
                              passed=bool(np.all(diff <= 1e-9)))
    return dict(samples=len(x), sha256=hashlib.sha256(x.astype("<f8").tobytes()).hexdigest(),
                decoders=rows, passed=all(r["passed"] for r in rows.values()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["doctor", "verify-oracle", "dataset", "compare",
                                            "report", "regression", "certify", "calibrate-strip", "fit-observations",
                                            "grain", "mtf", "halation"])
    parser.add_argument("--input")
    args = parser.parse_args()
    cmd = args.command
    if cmd in ("calibrate-strip", "fit-observations", "grain", "mtf", "halation"):
        if not args.input:
            parser.error("--input is required")
        from .calibration import fit_strip, fit_observations
        from .spatial import analyze
        if cmd == "fit-observations":
            result = fit_observations(args.input)
        else:
            result = fit_strip(args.input) if cmd == "calibrate-strip" else analyze(args.input, cmd)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    if cmd == "regression":
        return subprocess.call([sys.executable, "tools/run_tests.py"])
    if cmd == "dataset":
        np.savetxt(sys.stdout, dataset(), header="normalized_code")
        return 0
    result = {"environment": doctor()}
    if cmd != "doctor":
        result["oracle"] = verify()
        if cmd != "verify-oracle" and result["oracle"]["passed"]:
            result["production"] = compare(extended=True)
        result["release_certified"] = False
    print(json.dumps(result, indent=2, allow_nan=False))
    return int(cmd == "certify" or any(not result[k]["passed"] for k in
               ("oracle", "production") if k in result))


if __name__ == "__main__":
    sys.exit(main())
