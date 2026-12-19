import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from filmlab import xmppreset


class XmpLimits(unittest.TestCase):
    def test_preset_reader(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "neutral.xmp"
            path.write_text("<preset/>")
            self.assertEqual(xmppreset.read(path)["PresetName"], "neutral")
            for data in (b"<!DOCTYPE preset><preset/>", b" " * (4 * 1024**2 + 1)):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    xmppreset.read(path)
