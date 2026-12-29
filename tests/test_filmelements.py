import unittest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'ofx', 'src'))

# We cannot import C++ directly from Python, so we test via a compiled
# test helper or verify the source compiles. For now, this test verifies
# that the header compiles and the structure is correct by including it
# in a small C++ test program compiled on the fly.

import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILM_ELEMENTS_HEADER = ROOT / "ofx" / "src" / "filmlab_filmelements.h"
FILM_ELEMENTS_MM = ROOT / "ofx" / "src" / "filmlab_filmelements.mm"


class FilmElementsStructureTest(unittest.TestCase):
    """Verify that Film Elements headers compile cleanly."""

    def test_header_compiles(self):
        """filmlab_filmelements.h must compile as standalone C++."""
        src = f'#include "filmlab_filmelements.h"\nint main() {{ return 0; }}\n'
        with tempfile.NamedTemporaryFile(suffix='.cpp', mode='w', delete=False) as f:
            f.write(src)
            f.flush()
            tmpfile = f.name
        try:
            result = subprocess.run(
                ['clang++', '-std=c++17', '-O2', '-fsyntax-only',
                 '-I' + str(ROOT / 'ofx' / 'src'),
                 tmpfile],
                capture_output=True, text=True, timeout=30
            )
            self.assertEqual(result.returncode, 0,
                             f"Header failed to compile: {result.stderr}")
        finally:
            os.unlink(tmpfile)

    @unittest.skipUnless(sys.platform=="darwin","Objective-C++ on macOS")
    def test_implementation_compiles(self):
        """filmlab_filmelements.mm must compile with Metal enabled."""
        # Just syntax-check; full Metal linking requires frameworks
        result = subprocess.run(
            ['clang++', '-std=c++17', '-O2', '-DFILMLAB_METAL',
             '-fsyntax-only',
             '-I' + str(ROOT / 'ofx' / 'src'),
             '-I' + str(ROOT / 'ofx' / 'include'),
             str(FILM_ELEMENTS_MM)],
            capture_output=True, text=True, timeout=60
        )
        self.assertEqual(result.returncode, 0,
                         f"Implementation failed to compile: {result.stderr}")


class FilmElementsBehaviorTest(unittest.TestCase):
    def test_cpu_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "reference"
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-O2",
                            "-Iofx/src", "tests/test_filmelements_cpu.cpp",
                            "ofx/src/filmlab_filmelements.mm",
                            "-o", binary], cwd=ROOT, check=True)
            result = subprocess.run([binary], check=True, capture_output=True, text=True)
            self.assertIn("15 passed, 0 failed", result.stdout)

    def test_cpu_fidelity(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "fidelity"
            subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-O2",
                            "-Iofx/src", "-Iofx/include",
                            "tests/test_filmelements_fidelity.cpp",
                            "ofx/src/filmlab_filmelements.mm",
                            "-framework", "Metal", "-framework", "Foundation",
                            "-o", binary], cwd=ROOT, check=True)
            result = subprocess.run([binary], check=True, capture_output=True, text=True)
            self.assertIn("21 passed, 0 failed", result.stdout)


if __name__ == "__main__":
    unittest.main()
