from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from filmlab.cli import _check_dctls


class Inventory(unittest.TestCase):
    def test_only_current_catalogue_must_match(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            lut = root / 'LUT'
            lut.mkdir()
            (root / 'film.dctl').write_bytes(b'current')
            (lut / 'legacy.dctl').write_bytes(b'old')
            self.assertFalse(_check_dctls(root, lut, '1'))
            (lut / 'film.dctl').write_bytes(b'previous')
            self.assertFalse(_check_dctls(root, lut, '1'))
            (lut / 'film.dctl').write_bytes(b'current')
            self.assertTrue(_check_dctls(root, lut, '1'))
