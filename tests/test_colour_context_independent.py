#!/usr/bin/env python3
"""
Independent colour-space-aware processing contract verification.

This test:
- Runs the C++ harness (built by ofx/build.sh) against actual colour_context.h.
- Verifies decode/encode round-trips and middle-grey anchors for all 6 BufferSpace enums.
- Reports any mismatches.

Run with:
    python3 -m unittest tests.test_colour_context_independent
    python3 tests/test_colour_context_independent.py
"""

import subprocess
import tempfile
import unittest
from pathlib import Path


def run_harness():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as folder:
        harness = Path(folder) / "colour"
        subprocess.run(["c++", "-std=c++17", "-Iofx/src", "ofx/src/test_colour_context.cpp",
                        "-o", harness], cwd=root, check=True)
        return subprocess.check_output([harness], text=True)


def parse_output(output):
    """Parse the harness output into a structured dict."""
    lines = output.strip().split('\n')
    data = {}
    current_space = None

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if line.startswith('===') and line.endswith('==='):
            # New section header: === Linear709 ===
            current_space = line[3:-3].strip()
            data[current_space] = []
        elif current_space and line.startswith('value='):
            # Parse test result line:
            # value=0.180000 encoded=0.180000,0.180000,0.180000 decoded=0.180000,0.180000,0.180000 orig=0.180000,0.180000,0.180000 maxdiff=0.000000
            try:
                parts = line.split()
                value = float(parts[0].split('=')[1])

                encoded_str = parts[1].split('=')[1]
                encoded = [float(x) for x in encoded_str.split(',')]

                decoded_str = parts[2].split('=')[1]
                decoded = [float(x) for x in decoded_str.split(',')]

                orig_str = parts[3].split('=')[1]
                original = [float(x) for x in orig_str.split(',')]

                maxdiff = float(parts[4].split('=')[1])

                data[current_space].append({
                    'value': value,
                    'encoded': encoded,
                    'decoded': decoded,
                    'original': original,
                    'maxdiff': maxdiff,
                })
            except (IndexError, ValueError) as e:
                # Skip unparseable lines (like encodedGrey lines)
                continue

    return data


class ColourContextTests(unittest.TestCase):
    """Test colour context encode/decode round-trips and middle-grey anchors."""

    @classmethod
    def setUpClass(cls):
        cls.output = run_harness()
        cls.data = parse_output(cls.output)
        if not cls.data:
            raise ValueError("No test data parsed from harness output")

    def test_round_trip_all_spaces(self):
        """Verify that all round-trip diffs are within 1e-5 tolerance."""
        failures = []
        for space, tests in self.data.items():
            for test in tests:
                if test['maxdiff'] > 1e-5:
                    failures.append(f"{space} value {test['value']}: max diff {test['maxdiff']} > 1e-5")
        self.assertEqual(failures, [], "Round-trip failures:\n  " + "\n  ".join(failures))

    def test_middle_grey_all_spaces(self):
        """Verify middle-grey decode values are within 1e-3 tolerance."""
        failures = []
        for space, tests in self.data.items():
            for test in tests:
                if abs(test['value'] - 0.18) < 1e-6:
                    # For middle grey input, the decoded middle channel should be ~0.18
                    decoded_val = test['decoded'][1]  # middle channel (G)
                    if abs(decoded_val - 0.18) > 1e-3:
                        failures.append(
                            f"{space} middle-grey: decoded {decoded_val:.6f}, expected 0.18 (tolerance 1e-3)"
                        )
        self.assertEqual(failures, [], "Middle-grey failures:\n  " + "\n  ".join(failures))

    def test_all_six_spaces_present(self):
        """Verify all 6 BufferSpace enums are tested."""
        expected_spaces = {
            'Linear709', 'SRGB', 'ACEScctAP1',
            'IntermediateDWG', 'ACES2065', 'Gamma24'
        }
        actual_spaces = set(self.data.keys())
        self.assertEqual(actual_spaces, expected_spaces,
                         f"Expected spaces {expected_spaces}, got {actual_spaces}")

    def test_each_space_has_test_values(self):
        """Verify each space has all 7 test values."""
        expected_values = {0.0, 0.05, 0.18, 0.46, 0.8, 1.0, 4.0}
        for space, tests in self.data.items():
            actual_values = {round(t['value'], 6) for t in tests}
            self.assertEqual(actual_values, expected_values,
                             f"Space {space}: expected values {expected_values}, got {actual_values}")


if __name__ == "__main__":
    unittest.main()
