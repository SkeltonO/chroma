import math
from pathlib import Path
import unittest

from tools.qa7_stock_translation import translate


class LegacyStockTranslation(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1] / 'powergrades/natural/Zero-Studio.flpreset'
        self.base = source.read_text().replace('linearInput i 5', 'linearInput i 1').replace(
            'outputEncoding i 3', 'outputEncoding i 1')

    def test_noise_and_printer(self):
        converted = translate(self.base)
        amount = lambda s: float(next(x.split()[2] for x in s.splitlines()
                                      if x.startswith('grainAmount d ')))
        self.assertAlmostEqual(amount(converted), amount(self.base) * math.hypot(.65, .35))
        self.assertIn('ceilingSoftness d 0.5\n', converted)
        tinted = self.base.replace('printerR d 0\n', 'printerR d 0.07\n')
        self.assertIn('ceilingSoftness d 0\n', translate(tinted))

    def test_process_and_wrong_space(self):
        for mode in ('4', '5'):
            process = self.base.replace('processingMode i 0', 'processingMode i ' + mode)
            self.assertEqual(translate(process), process)
        with self.assertRaises(ValueError):
            translate(self.base.replace('linearInput i 1', 'linearInput i 5'))
