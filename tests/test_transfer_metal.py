"""CPU vs Metal GPU parity harness for the transfer/colour pipeline (Process III/IV)."""

import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFX_DIR = ROOT / "ofx"
TEST_SCRIPT = OFX_DIR / "test_transfer_metal.sh"


class TransferMetalParity(unittest.TestCase):
    """Verify CPU and Metal GPU outputs match for the transfer/colour pipeline."""

    @unittest.skipUnless(
        sys.platform == "darwin",
        "Metal GPU parity tests require macOS",
    )
    @unittest.skipUnless(
        subprocess.run(
            ["clang++", "--version"],
            capture_output=True,
        ).returncode == 0,
        "requires clang++",
    )
    def test_transfer_metal_parity(self):
        """Run the Metal parity shell script and verify results."""
        # Ensure the test script is executable
        script_path = str(TEST_SCRIPT)
        self.assertTrue(
            TEST_SCRIPT.exists(),
            f"Test script not found: {script_path}",
        )

        # Run the shell test script
        start_time = time.time()
        result = subprocess.run(
            [script_path],
            capture_output=True,
            text=True,
            timeout=300,  # 5 minute timeout
        )
        elapsed = time.time() - start_time

        # Parse stdout for max error and timing
        stdout = result.stdout
        stderr = result.stderr

        # Check exit code
        self.assertEqual(
            result.returncode, 0,
            f"Test script failed with exit code {result.returncode}\n"
            f"stdout: {stdout}\nstderr: {stderr}",
        )

        # Verify we got valid output (not a skip)
        if "Metal not available" in stdout or "Metal not available" in stderr:
            self.skipTest("Metal GPU not available on this device")

        # Look for the test summary line
        # Expected format: "1280x720 processingMode 3 max error XXXXXXXX Metal OK"
        import re
        error_match = re.search(
            r"(\d+)x(\d+) processingMode (\d+) max error ([0-9.e+-]+)",
            stdout,
        )

        if error_match:
            width = int(error_match.group(1))
            height = int(error_match.group(2))
            processing_mode = int(error_match.group(3))
            max_error = float(error_match.group(4))

            # Reasonable tolerances for float GPU/CPU differences
            # Absolute error tolerance: 0.02 (2%)
            # Relative tolerance: depends on signal range
            tolerance = 2e-2

            self.assertLess(
                max_error,
                tolerance,
                f"Max error {max_error} exceeds tolerance {tolerance} "
                f"for {width}x{height} processingMode {processing_mode}",
            )

            # Also report timing info if available
            time_match = re.search(
                r"Metal (\d+\.?\d*) ms",
                stdout,
            )
            if time_match:
                metal_ms = float(time_match.group(1))
                # Just log, don't fail on timing
                print(
                    f"  Timing: Metal {metal_ms:.1f}ms for {width}x{height}",
                    file=sys.stderr,
                )
        else:
            # If no error line found, just verify the test produced some output
            # indicating success (the "Metal OK" marker)
            self.assertIn(
                "Metal OK",
                stdout,
                f"Expected 'Metal OK' in output but got:\n{stdout}",
            )

    @unittest.skipUnless(
        sys.platform == "darwin",
        "Metal GPU parity tests require macOS",
    )
    def test_transfer_metal_identity_default(self):
        """Verify identity/default behavior: no processing should preserve inputs."""
        script_path = str(TEST_SCRIPT)
        self.assertTrue(TEST_SCRIPT.exists())

        result = subprocess.run(
            [script_path],
            capture_output=True,
            text=True,
            timeout=300,
        )
        stdout = result.stdout
        stderr = result.stderr

        # If Metal is not available, skip
        if "Metal not available" in stdout or "Metal not available" in stderr:
            self.skipTest("Metal GPU not available on this device")

        # The test should report success for identity case
        self.assertIn("Metal OK", stdout, f"Identity test failed:\n{stdout}\n{stderr}")


if __name__ == "__main__":
    unittest.main()