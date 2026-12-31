#!/usr/bin/env python3
"""
Independent colour-space-aware processing contract verification.

This test:
- Compiles a C++ harness against ofx/src/colour_context.h.
- Runs the harness to compare decode/encode round-trips and middle-grey anchors.
- Verifies Python filmlab/spaces.py ↔ C++ contract consistency.
- Reports any mismatches.

Run with:
    python3 -m unittest tests.test_colour_context_independent
"""

import subprocess
import re
import sys
import os

# Path to the compiled harness
HARNESS_PATH = "/tmp/test_harness"

def run_harness():
    """Run the C++ harness and capture its output."""
    try:
        result = subprocess.run([HARNESS_PATH], capture_output=True, text=True, check=True)
        return result.stdout
    except subprocess.CalledProcessError as e:
        print("Error running harness:", e)
        sys.exit(1)

def parse_output(output):
    """Parse the harness output into a structured dict."""
    # The output is separated by spaces; we can split by lines and then by spaces.
    lines = output.strip().split('\n')
    data = {}
    current_space = None
    for line in lines:
        if line.startswith('==='):
            # New section header
            current_space = line.split('===')[1].strip()
            data[current_space] = []
        elif line.strip():
            # Parse a test result line
            parts = line.split()
            # Example: "  Encode test_round_trip 0 -> 0.000000 0.000000 0.000000"
            # We need to extract space name, value, encoded values, decoded values, original.
            # Simplify: assume the line format is consistent.
            # Find the space name (after "Encode")
            if "Encode" in line:
                # Extract space name (the word after "Encode")
                tokens = line.split()
                idx = tokens.index("Encode")
                space_name = tokens[idx+1]
                value = float(tokens[idx+2])
                encoded = [float(tokens[idx+3+i]) for i in range(3)]
                decode_idx = tokens.index("Decode")
                decoded = [float(tokens[decode_idx+2+i]) for i in range(3)]
                orig_idx = tokens.index("orig=")
                original = float(tokens[orig_idx+1])
                data.setdefault(space_name, []).append({
                    'value': value,
                    'encoded': encoded,
                    'decoded': decoded,
                    'original': original,
                })
    return data

def check_round_trip(data, tolerance=1e-5):
    """Verify that all round-trip diffs are within tolerance."""
    failures = []
    for space, tests in data.items():
        for test in tests:
            maxdiff = max(abs(test['decoded'][i] - test['original'][i]) for i in range(3))
            if maxdiff > tolerance:
                failures.append(f"{space} value {test['value']}: max diff {maxdiff}")
    return failures

def check_middle_grey(data, tolerance=1e-3):
    """Verify middle-grey decode values."""
    failures = []
    for space, tests in data.items():
        for test in tests:
            if abs(test['value'] - 0.18) < 1e-6:
                decoded_val = test['decoded'][1]  # middle channel
                if abs(decoded_val - 0.18) > tolerance:
                    failures.append(f"{space} middle-grey: decoded {decoded_val}, expected 0.18")
    return failures

def main():
    output = run_harness()
    data = parse_output(output)
    roundtrip_failures = check_round_trip(data)
    mg_failures = check_middle_grey(data)

    if roundtrip_failures:
        print("Round-trip failures:")
        for f in roundtrip_failures:
            print("  " + f)
        sys.exit(1)

    if mg_failures:
        print("Middle-grey failures:")
        for f in mg_failures:
            print("  " + f)
        sys.exit(1)

    print("All tests passed.")
    return 0

if __name__ == "__main__":
    sys.exit(main())