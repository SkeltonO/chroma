"""Offline calibration checks with no manufacturer files required."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools import audit_stocks as audit


class StockAudit(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(audit.report() + "\n",
                         (audit.ROOT / "docs/STOCK_PROVENANCE_REPORT.md").read_text())
        for _, _, status, pub in audit.catalogue():
            if pub or status == "H&D fit":
                self.assertIn(pub, audit.provenance.PUBLICATIONS)

    def test_compiled_table_precision(self):
        result = audit.dns()
        self.assertLess(result["condition"], 5)
        for key in ("inverse_error", "neutral_relative_error", "capture_white_error"):
            self.assertLess(result[key], 4 * np.finfo(np.float32).eps)

    def test_known_log_axis(self):
        x = np.linspace(-8, 8, 101)
        d = audit.curve.curve(x, speed=-4, gamma=.3, dmin=.1, dmax=3, toe=.2, shoulder=.2)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.csv"
            np.savetxt(path, np.column_stack([x*np.log10(2)-2, d])[::-1], delimiter=",")
            fit = audit.analyse(path)
        self.assertAlmostEqual(fit["parameters"]["gamma"], .3, places=6)
        self.assertAlmostEqual(fit["parameters"]["speed"], -4, places=6)
        self.assertLess(fit["analytic_rmse"], 1e-7)
