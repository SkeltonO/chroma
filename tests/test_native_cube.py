"""Exercise the native exporter with the same inputs for split and combined film."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import numpy as np


@unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
class NativeCube(unittest.TestCase):
    def test_native_lut_domains_and_rows(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "cube.cpp")
            src.write_text(r'''
#include "filmlab_ofx.cpp"
#include <cassert>
int main() {
    using namespace filmlab;
    const auto &s = kStocks[0];
    auto cal = calibrate(s,1.f,0.f);
    auto p = defaultParams();
    p.spectral=1;
    auto v=filmlab_cube::grid();
    assert(filmlab_cube::write("identity",v)==kOfxStatOK);
    assert(filmlab_cube::write("identity",v)==kOfxStatFailed);
    v[0]=NAN;
    assert(filmlab_cube::write("bad",v)==kOfxStatFailed);
    p.grain=.75f;
    assert(filmlab_cube::film("combined",s,cal,p,FilmStage::Combined,kTransferLinear,1,true)==kOfxStatOK);
    p.grain=0;
    p.processingMode=kModeDevelopedDensity;
    assert(filmlab_cube::film("neg",s,cal,p,FilmStage::Negative,kTransferLinear,1,true)==kOfxStatOK);
    p.processingMode=kModePrintDevelopedDensity;
    assert(filmlab_cube::film("print",s,cal,p,FilmStage::Print,0,1,true)==kOfxStatOK);
    float out[3];
    p.processingMode=0;
    renderPixel(s,cal,p,.25f,.5f,.75f,0,0,out);
    projectPixel(out,p);
    printf("%.9f %.9f %.9f",out[0],out[1],out[2]);
}
''')
            exe = Path(tmp, "cube")
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/include", "-Iofx/src",
                            str(src), "-o", str(exe)], cwd=root, check=True)
            expected = np.fromstring(subprocess.check_output([exe], cwd=tmp), sep=" ")
            self.assertFalse(Path(tmp, "bad.cube").exists())
            for name in ("identity", "combined", "neg", "print"):
                path = Path(tmp, name + ".cube")
                rows = np.loadtxt(path, skiprows=3 if name == "print" else 2)
                self.assertEqual(rows.shape, (33**3, 3))
                self.assertTrue(np.isfinite(rows).all())
                patch = rows[8 + 33*16 + 33*33*24]
                if name == "identity":
                    np.testing.assert_allclose(patch, [.25, .5, .75])
                elif name == "combined":
                    np.testing.assert_allclose(patch, expected, atol=1e-6)
                elif name == "neg":
                    self.assertLess(rows.min(), 0)
                else:
                    self.assertIn("LUT_3D_INPUT_RANGE -4.0 4.0", path.read_text())
