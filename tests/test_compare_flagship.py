"""Independent offline chain should reproduce the pre-display engine."""
import unittest

import numpy as np

from tools import compare_flagship as study


class Flagship(unittest.TestCase):
    def test_legacy(self):
        stock = study.stocks.get("vision3_500t@kodak_2383")
        rgb = np.random.default_rng(17).uniform(.001, 3., (5, 9, 3))
        out = study.density_response(rgb, stock["neg"], stock["prt"],
                                     stock["speed_balance"], study.pipeline.crosstalk_matrix(stock),
                                     stock["print_density"])
        reference = study.pipeline.chain(rgb, stock, input_is_linear=True,
                                         grain_amount=0., halation_amount=0.,
                                         stop_after="print_linear")
        np.testing.assert_allclose(out, reference, rtol=1e-9, atol=1e-12)
