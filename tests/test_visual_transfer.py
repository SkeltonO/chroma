"""Deterministic visual regression tests for the Process III/IV transfer harness.

Exercises tools/visual_transfer_regression.py: asserts the PNG/JSON/Markdown
artifacts are produced, outputs are deterministic and in range, neutrals track,
the split Negative->Print path matches Combined, the neutral ramp is monotonic,
Process III and IV differ as expected, and the C++ cross-check against
ofx/src/dye_transfer.h agrees with the Python port. Runtime is kept well under
30 s.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_tool():
    spec = importlib.util.spec_from_file_location(
        "visual_transfer_regression", ROOT / "tools" / "visual_transfer_regression.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strip_volatile(report):
    report = json.loads(json.dumps(report))  # deep copy
    report.pop("created", None)
    if "summary" in report and isinstance(report["summary"], dict):
        report["summary"].pop("runtime_sec", None)
    return report


class VisualTransferRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = load_tool()
        cls.t0 = time.time()
        cls.summary, cls.results = cls.tool.build()
        cls.elapsed = time.time() - cls.t0
        cls.report = json.loads((cls.tool.OUT / "report.json").read_text())
        cls.png_first = {name: (cls.tool.OUT / name).read_bytes()
                         for name in ("contact_default.png", "contact_settings.png")}

    def test_artifacts_produced(self):
        expected = ["contact_default.png", "contact_settings.png",
                    "negative_dye_III.png", "negative_dye_IV.png",
                    "gradient_shadow_III.png", "gradient_highlight_III.png",
                    "gradient_shadow_IV.png", "gradient_highlight_IV.png",
                    "gradient_shadow_III_input.png", "gradient_highlight_III_input.png",
                    "gradient_shadow_IV_input.png", "gradient_highlight_IV_input.png",
                    "report.json", "report.md"]
        for name in expected:
            self.assertTrue((self.tool.OUT / name).is_file(),
                            f"missing artifact build/visual-transfer/{name}")

    def test_json_structure(self):
        report = self.report
        for key in ("schema", "created", "commit", "processes", "settings", "patches",
                    "results", "summary", "artifacts"):
            self.assertIn(key, report, f"report missing {key}")
        self.assertIn("runtime_sec", report["summary"], "report missing runtime_sec in summary")
        self.assertEqual(set(report["processes"]), {"III", "IV"})
        self.assertEqual(set(report["settings"]), {"default", "pushed", "pulled"})
        self.assertGreater(len(report["patches"]), 0)
        self.assertGreater(len(report["results"]), 0)
        summary = report["summary"]
        for key in ("neutral_tracking_max_err", "ramp_monotonic",
                    "split_vs_combined_max_err", "iii_vs_iv_max_ciede2000",
                    "iii_vs_iv_mean_ciede2000", "anomalies", "cpp_crosscheck"):
            self.assertIn(key, summary, f"summary missing {key}")

    def test_outputs_in_range(self):
        for r in self.report["results"]:
            for channel, value in enumerate(r["rgb"]):
                self.assertGreaterEqual(value, 0.0,
                                        f"{r['name']} channel {channel} < 0")
                self.assertLessEqual(value, 1.0 + 1e-6,
                                     f"{r['name']} channel {channel} > 1: {value}")

    def test_neutral_tracking(self):
        self.assertLess(self.report["summary"]["neutral_tracking_max_err"], 1e-3)

    def test_split_matches_combined(self):
        # The Negative then Print node pair must equal the Combined node.
        self.assertLess(self.report["summary"]["split_vs_combined_max_err"], 1e-12)

    def test_ramp_monotonic(self):
        self.assertTrue(self.report["summary"]["ramp_monotonic"])

    def test_iii_and_iv_differ(self):
        s = self.report["summary"]
        self.assertGreater(s["iii_vs_iv_max_ciede2000"], 0.0,
                           "Process III and IV should produce different colour responses")
        self.assertLess(s["iii_vs_iv_max_ciede2000"], 100.0)

    def test_cpp_crosscheck(self):
        c = self.report["summary"]["cpp_crosscheck"]
        if c["available"]:
            self.assertLess(c["max_abs_diff"], 1e-4,
                            "Python port must match compiled dye_transfer.h")
        else:
            self.skipTest(f"C++ cross-check unavailable: {c['note']}")

    def test_anomalies_are_reported(self):
        self.assertIsInstance(self.report["summary"]["anomalies"], list)

    def test_runtime_under_thirty_seconds(self):
        self.assertLess(self.report["summary"]["runtime_sec"], 30.0)
        self.assertLess(self.elapsed, 30.0)

    def test_determinism(self):
        summary_b, _ = self.tool.build()
        report_b = json.loads((self.tool.OUT / "report.json").read_text())
        self.assertEqual(strip_volatile(self.report), strip_volatile(report_b),
                         "report metrics are not deterministic across runs")
        for name, first in self.png_first.items():
            second = (self.tool.OUT / name).read_bytes()
            self.assertEqual(hashlib.sha256(first).hexdigest(),
                             hashlib.sha256(second).hexdigest(),
                             f"PNG {name} is not byte-deterministic")


if __name__ == "__main__":
    unittest.main()
