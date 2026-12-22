"""Run native grading and texture regressions without installing the plug-in."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
class ImageControls(unittest.TestCase):
    def test_native_image_controls(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp, "image_controls")
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/include", "-Iofx/src",
                            "ofx/src/test_image_controls.cpp", "-o", binary],
                           cwd=root, check=True)
            subprocess.run([binary], cwd=tmp, check=True)
