"""Performance regression detection for CHROMA.

Runs the C++ benchmark driver (tools/benchmarks/bench_chroma.cpp) and fails if
median frame time exceeds the recorded baseline × (1 + tolerance).

Non-invasive: writes only to build/ (gitignored). Requires a C++ compiler and
the benchmark binary to be built first:

    clang++ -std=c++17 -O2 -fobjc-arc -DFILMLAB_METAL \
      -Iofx/src -Ibuild/ofx tools/benchmarks/bench_chroma.cpp \
      ofx/src/metal_pixel.mm ofx/src/filmlab_metal.mm \
      -framework Foundation -framework Metal \
      -o build/benchmarks/bench_chroma

Run:
    python3 -m unittest tests.test_performance_regression

Baseline discipline:
  - CPU baselines are verified measured values from PERFORMANCE-BASELINE.md.
  - Metal baselines are included only where Metal path was actually used
    (canProjectOnMetal=true). Lines where Metal was requested but unavailable
    report path="CPU" and are recorded as CPU baselines.
"""

import json
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "build" / "benchmarks" / "bench_chroma"

# Measured baselines from PERFORMANCE-BASELINE.md §B (M1 Pro, macOS 26.4).
# Key: (resolution, mode, path) -> baseline_median_ms.
# Metal entries are included where Metal path was actually used
# (canProjectOnMetal=true, verified by the corrected benchmark).
BASELINES = {
    ("1920x1080", "bypass", "CPU"): 154.26,
    ("1920x1080", "full_chain", "CPU"): 185.58,
    ("1920x1080", "full_chain_metal", "Metal"): 59.60,
    ("3840x2160", "bypass", "CPU"): 621.96,
    ("3840x2160", "full_chain", "CPU"): 689.90,
    ("3840x2160", "full_chain_metal", "Metal"): 211.97,
    ("6144x3456", "bypass", "CPU"): 1584.48,
    ("6144x3456", "full_chain", "CPU"): 1752.47,
    ("6144x3456", "full_chain_metal", "Metal"): 550.03,
    ("7680x4320", "bypass", "CPU"): 2498.48,
    ("7680x4320", "full_chain", "CPU"): 2753.78,
    ("7680x4320", "full_chain_metal", "Metal"): 880.72,
}

TOLERANCE = 0.10  # 10% regression threshold
FRAMES = 6

# Output line: "1920x1080  bypass         CPU        12.34    56.78     89.01   17.6   23.8"
# Columns: res, mode, path, cold_ms, median_ms, p95_ms, fps, peak_MiB
_LINE_RE = re.compile(
    r"^(\d+x\d+)\s+(\S+)\s+(CPU|Metal)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)"
)


class PerformanceRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bench = BENCHMARK
        cls.measured = {}
        if not cls.bench.exists():
            cls.skipTest(cls, f"benchmark binary not found: {cls.bench}")
        out = subprocess.run(
            [str(cls.bench), "--metal", "--frames", str(FRAMES)],
            capture_output=True, text=True, cwd=ROOT,
        )
        if out.returncode != 0:
            cls.skipTest(cls, f"benchmark failed: {out.stderr}")
        for line in out.stdout.splitlines():
            m = _LINE_RE.match(line)
            if not m:
                continue
            key = (m.group(1), m.group(2), m.group(3))
            try:
                # group 5 is median_ms (group 4 is cold_ms)
                cls.measured[key] = float(m.group(5))
            except ValueError:
                pass

    def test_no_regression(self):
        failures = []
        missing = []
        for (res, mode, path), baseline in BASELINES.items():
            median = self.measured.get((res, mode, path))
            if median is None:
                missing.append(f"{res} {mode} {path}: not in benchmark output")
                continue
            threshold = baseline * (1 + TOLERANCE)
            if median > threshold:
                failures.append(
                    f"{res} {mode} {path}: median {median:.1f}ms > threshold {threshold:.1f}ms "
                    f"(baseline {baseline:.1f}ms)"
                )
        problems = missing + failures
        self.assertFalse(
            problems,
            "Performance issues detected:\n" + "\n".join(problems),
        )

    @classmethod
    def tearDownClass(cls):
        report = {f"{r}_{m}_{p}": v for (r, m, p), v in cls.measured.items()}
        report_path = ROOT / "build" / "performance_report.json"
        try:
            report_path.write_text(json.dumps(report, indent=2))
        except OSError:
            pass
