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

    def test_namespaced_settings_and_curve(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "grade.xmp"
            path.write_text('<rdf:Description xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
                            'xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/" '
                            'crs:Exposure2012="0.75"><crs:ToneCurvePV2012><rdf:Seq>'
                            '<rdf:li>0, 0</rdf:li><rdf:li>255, 250</rdf:li>'
                            '</rdf:Seq></crs:ToneCurvePV2012></rdf:Description>')
            preset = xmppreset.read(path)
            self.assertEqual(preset["Exposure2012"], .75)
            self.assertEqual(preset["ToneCurvePV2012"], [(0, 0), (255, 250)])

    def test_reject_invalid_and_encoded_doctypes(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.xmp"
            for data in (b"<preset>", "<!DOCTYPE preset><preset/>".encode("utf-16"),
                         b'<!DOCTYPE preset [<!ENTITY label "text">]><preset>&label;</preset>'):
                with self.subTest(data=data):
                    path.write_bytes(data)
                    with self.assertRaises(ValueError):
                        xmppreset.read(path)
