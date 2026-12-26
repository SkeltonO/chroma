import importlib.util
import unittest

import numpy as np

from validation import colorimetry as c, metrics, transfers
from validation.__main__ import compare, verify


class OracleTests(unittest.TestCase):
    def test_sharma(self):
        for a, b, expected in [
            ([50, 2.6772, -79.7751], [50, 0, -82.7485], 2.0425),
            ([50, 0, 0], [50, -1, 2], 2.3669),
            ([50, 2.49, -0.001], [50, -2.49, 0.0011], 7.2195),
        ]:
            for x, y in [(a, b), (b, a)]:
                self.assertAlmostEqual(metrics.ciede2000(x, y), expected, places=4)

    def test_native_whites(self):
        for space, p in c.PRIMARIES.items():
            expected = c.xy_to_XYZ(p[6:]) * 100
            np.testing.assert_allclose(c.rgb_to_xyz(np.ones(3), space), expected)
            np.testing.assert_allclose(c.xyz_to_rgb(expected, space), 1)
            for method in ["CAT02", "CAT16", "scaled"]:
                np.testing.assert_allclose(c.adapt_xy(p[6:], p[6:], "D65", method), c.WHITES["D65"])

    def test_pq(self):
        np.testing.assert_allclose(transfers.pq_eotf([0, 0.508078421517399, 1]), [0, 100, 10000])

    def test_production(self):
        result = compare()
        self.assertTrue(result["passed"], result)

    @unittest.skipUnless(importlib.util.find_spec("colour"), "requires colour-science")
    def test_reference(self):
        import colour
        result = verify()
        self.assertTrue(result["passed"], result)
        for method in ("CAT02", "CAT16"):
            x = np.eye(3)
            a, b = c.D65_XYZ, c.D50_XYZ
            ref = colour.adaptation.chromatic_adaptation_VonKries(x, a, b, transform=method)
            np.testing.assert_allclose(c.chromatic_adaptation_vonkries(x, a, b, method), ref)

    def test_interpolation(self):
        from validation.interpolation import TetrahedralLUT, TrilinearLUT
        grid = np.moveaxis(np.indices((3, 3, 3)), 0, -1).astype(float)
        for model in (TetrahedralLUT, TrilinearLUT):
            table = grid * [0.2, 0.3, -0.2] + 0.1
            lut = model(table, -1, 1)
            np.testing.assert_allclose(lut(grid-1), table)
            np.testing.assert_allclose(lut([0.5, 0, -1]), [0.4, 0.4, 0.1])
        table = np.zeros((2, 2, 2, 3))
        table[1,1,1] = 1
        x = np.random.default_rng(37).random((50, 100, 3))
        np.testing.assert_allclose(TetrahedralLUT(table)(x)[..., 0], x.min(-1))
        np.testing.assert_allclose(TrilinearLUT(table)(x)[..., 0], x.prod(-1))

    def test_spectra(self):
        from validation import photochemical as p
        wl = [400, 450, 600]
        s = np.array([[0, 1], [1, 1], [4, 1]])
        white = np.ones(3)
        np.testing.assert_allclose(p.resample_spectrum(wl, s, [425, 500]), [[0.5, 1], [2, 1]])
        np.testing.assert_allclose(p.layer_exposure(wl, white, white, s), [400, 200])
        np.testing.assert_allclose(p.integral_density(white/10, white, white, wl), 1)
        self.assertTrue(np.isinf(p.density_from_transmittance(0)))
        with self.assertRaises(ValueError):
            p.density_from_transmittance(-1)
        with self.assertRaises(ValueError):
            p.integral_density(white, white*0, white, wl)
        with self.assertRaises(ValueError):
            p.resample_spectrum(wl[::-1], s, [500])

    def test_density(self):
        from validation import cineon, characteristic as hd
        np.testing.assert_allclose(cineon.linear_to_cineon([0, 1])*1023, [95, 685])
        params = dict(speed=-2, gamma=0.3, dmin=0.1, dmax=2, toe=0.01, shoulder=0.01)
        self.assertAlmostEqual(hd.hd_curve_slope(1., **params), 0.3)
        self.assertAlmostEqual(hd.hd_invert(0.9, **params), 1., places=5)
        self.assertTrue(hd.cross_check_hd_monotone()["pass"])

    def test_gamut(self):
        from validation import gamut
        self.assertTrue(gamut.cross_check_compression_bounds()["pass"])
        self.assertEqual(gamut.clipping_percentage([[0, 0.5, 1]]), 0)
        self.assertEqual(metrics.neutral_axis_deviation([1,1,1]), 0)
        self.assertEqual(metrics.exposure_error(0.36, 0.18), 1)

    def test_registry(self):
        from filmlab import stocks
        from validation.registry import reconcile
        data = reconcile()
        self.assertEqual(data["priorities"], {"P0":47, "P1":108, "P2":10})
        # The immutable discovery snapshot predates the separate 1983 negative.
        self.assertEqual(data["added"], [("negative", "eastman_5294_400t")])
        self.assertFalse(data["retired"])
        self.assertEqual(stocks.get("eastman_5294_400t")["processing"], "negative")
        self.assertEqual(stocks.get("kodak_5294")["processing"], "reversal")
        self.assertFalse(any(r["promotion"] for r in data["stocks"]))
        self.assertEqual(data["visual_only"], 37)

    def test_candidate_tools(self):
        import tempfile
        from pathlib import Path
        from validation.spatial import analyze
        from validation.calibration import fit_strip
        from validation.characteristic import hd_curve
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/"target.npy"
            step = np.zeros((32,32))
            step[:,16:] = 1
            np.save(target,step)
            np.testing.assert_allclose(analyze(target,"mtf")["mtf"],1)
            self.assertEqual(analyze(target,"grain")["rms"],0.5)
            impulse = np.zeros_like(step)
            impulse[16,16] = 1
            np.save(target,impulse)
            self.assertEqual(analyze(target,"halation")["energy_outside"]["1"],0)
            if importlib.util.find_spec("scipy"):
                x = np.linspace(-8,12,81)
                y = hd_curve(x, speed=-3,gamma=.23,dmin=.15,dmax=2.2,toe=.08,shoulder=.15)
                path = Path(folder)/"strip.csv"
                np.savetxt(path, np.c_[x,y,np.arange(len(x))%4==0], delimiter=",",
                           header="stops,density,holdout",comments="")
                result = fit_strip(path)
                self.assertLess(result["holdout_rms"],1e-6)
                self.assertFalse(result["applied"])

    def test_fit_lineage(self):
        import hashlib
        import json
        import tempfile
        from pathlib import Path
        from validation.calibration import fit_observations
        from validation.characteristic import hd_curve
        records = []
        for i, split in enumerate(("train","validation")):
            x = np.linspace(-8, 12, 41+i)
            d = hd_curve(x,speed=-3,gamma=.23,dmin=.15,dmax=2.2,toe=.08,shoulder=.15)
            values = dict(stops=x.tolist(),red=d.tolist(),green=d.tolist(),blue=d.tolist())
            digest = hashlib.sha256(json.dumps(values,sort_keys=True,separators=(",",":")).encode()).hexdigest()
            tag = "fixture-"+split
            records.append(dict(observation_id=tag,stock_id="vision3_500t",stage="negative",
                source_id=tag,source_url="https://example.invalid/"+tag,source_lineage=[tag],
                emulsion_revision="synthetic-test",source_version="fixture",acquired_at="2026-12-26T00:00:00Z",
                payload_sha256=digest,measurement_type="density_log_exposure",units="stops,D",
                conditions=dict(gauge="35mm",processing="test",exposure_reference="grey",
                    densitometry_status="test",illuminant_spd_id="test",batch=tag,roll=tag,
                    lab=tag,instrument=tag),uncertainty=dict(method="fixture",status="quantified",sigma=.01),
                rights=dict(status="authorized",permission_reference="fixture",redistributable=False),
                split=split,split_group=tag,values=values,review_status="verified"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"pair.json"
            path.write_text(json.dumps(records))
            result = fit_observations(path)
            self.assertFalse(result["applied"])
            self.assertLess(max(result["validation_rms"].values()),.001)
            records[1]["source_lineage"] = records[0]["source_lineage"]
            path.write_text(json.dumps(records))
            with self.assertRaisesRegex(ValueError, "non-independent"):
                fit_observations(path)

    def test_split_graph_labels(self):
        from filmlab import specdig
        runs = [(60,500+i*46,8,str(i)+".0") for i in range(5)]
        runs.extend([(74,489,8,"-3.0"),(111,489,8,"-2.0"),(148,489,8,"-1.00.01.02.0")])
        _, ticks = specdig._labels(runs, (81,500,266,684))
        self.assertEqual(ticks, [-3,-2,-1,0,1,2])
        self.assertTrue(specdig._monotone([(0,1),(1,.92)]))
        self.assertFalse(specdig._monotone([(0,1),(1,.92),(2,.84)]))
