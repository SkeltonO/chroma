"""CPU boundary test. Does not require or imply an Adobe installation."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class PremiereFrame(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_frame(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "frame"
            subprocess.run(["c++", "-std=c++17", "-O2", "-pthread", "-Iofx/src",
                            "premiere/test_frame.cpp", "-o", exe], cwd=root, check=True)
            subprocess.run([exe], check=True)
