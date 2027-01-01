import json
import os
import tempfile
import unittest

import numpy as np

from filmlab import fit, lut, pipeline, stocks, xmppreset

CUBE = """TITLE "test"
LUT_3D_SIZE 2
DOMAIN_MIN 0 0 0
DOMAIN_MAX 1 1 1
0 0 0
1 0 0
0 1 0
1 1 0
0 0 1
1 0 1
0 1 1
1 1 1
"""


class TestCube(unittest.TestCase):
    def test_read_write_order(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.cube")
            open(p, "w").write(CUBE)
            t = lut.read_cube(p)
        self.assertEqual(t["size"], 2)
        self.assertTrue(np.allclose(t["data"][0, 0, 0], [0, 0, 0]))
        self.assertTrue(np.allclose(t["data"][1, 0, 0], [1, 0, 0]))
        self.assertTrue(np.allclose(t["data"][0, 1, 0], [0, 1, 0]))
        self.assertTrue(np.allclose(t["data"][0, 0, 1], [0, 0, 1]))

    def test_apply_identity(self):
        ident = lut.identity(9)
        v = np.random.default_rng(1).random((40, 3))
        self.assertLess(np.abs(lut.apply(ident, v) - v).max(), 1e-12)

    def test_apply_extrapolates_by_clamping(self):
        ident = lut.identity(5)
        v = np.array([[-1.0, 0.5, 2.0]])
        out = lut.apply(ident, v)
        self.assertTrue(np.allclose(out, [[0.0, 0.5, 1.0]]))

    def test_apply_on_image_shape(self):
        ident = lut.identity(5)
        img = np.random.default_rng(2).random((3, 4, 3))
        out = lut.apply(ident, img)
        self.assertEqual(out.shape, img.shape)


PRESET = """<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
   xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
   crs:PresetName="Test Look"
   crs:Cluster="Kodakified"
   crs:Exposure2012="0.35">
   <crs:ToneCurvePV2012>
    <rdf:Seq>
     <rdf:li>0, 8</rdf:li>
     <rdf:li>128, 132</rdf:li>
     <rdf:li>255, 250</rdf:li>
    </rdf:Seq>
   </crs:ToneCurvePV2012>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
"""


class TestPreset(unittest.TestCase):
    def test_reads_attributes_and_curve(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.xmp")
            open(p, "w").write(PRESET)
            data = xmppreset.read(p)
        self.assertEqual(data["PresetName"], "Test Look")
        self.assertEqual(data["Cluster"], "Kodakified")
        self.assertAlmostEqual(data["Exposure2012"], 0.35)
        self.assertEqual(len(data["ToneCurvePV2012"]), 3)

    def test_tone_curve_interpolates(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.xmp")
            open(p, "w").write(PRESET)
            data = xmppreset.read(p)
        c = xmppreset.tone_curve(data, n=256)
        self.assertAlmostEqual(c[0], 8.0, places=6)
        self.assertAlmostEqual(c[255], 250.0, places=6)
        self.assertTrue(np.all(np.diff(c) >= -1e-9))


class TestFit(unittest.TestCase):
    def test_fitting_a_stock_to_itself_recovers_it(self):
        stock = stocks.get("portra400")
        ramp = fit.neutral_ramp(40)
        ref = {
            "name": "self",
            "tone_in": ramp,
            "tone_out": fit._apply(stock, ramp),
            "colour_in": None,
            "colour_out": None,
            "source": None,
        }
        got, _ = fit.fit_tone(ref, stock, iters=300, samples_n=400, polish_n=3)
        a = fit._apply(stock, ramp)
        b = fit._apply(got, ramp)
        self.assertLess(np.abs(a - b).max(), 0.02)

    def test_save_load_roundtrip(self):
        stock = stocks.get("ektar100")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "look.json")
            fit.save(stock, p)
            back = fit.load(p)
        self.assertEqual(back["label"], stock["label"])
        self.assertAlmostEqual(back["neg"]["gamma"], stock["neg"]["gamma"])
        a = fit._apply(stock, fit.neutral_ramp(8))
        b = fit._apply(back, fit.neutral_ramp(8))
        self.assertLess(np.abs(a - b).max(), 1e-9)

    def test_fitted_look_json_is_usable(self):
        stock = stocks.get("portra400")
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "look.json")
            fit.save(stock, p)
            back = fit.load(p)
        img = np.random.default_rng(6).random((16, 16, 3))
        out = pipeline.chain(img, back)
        self.assertTrue(np.all(np.isfinite(out)))


if __name__ == "__main__":
    unittest.main()
