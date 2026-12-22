from pathlib import Path
import tempfile
import unittest

import numpy as np

from filmlab import look

try:
    import tifffile
except ImportError:
    tifffile = None

PROFILE = Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc")


@unittest.skipUnless(tifffile and PROFILE.exists(), "requires photo exchange environment on macOS")
class PhotoExchange(unittest.TestCase):
    def setUp(self):
        from tools.photo_exchange import render
        self.render = render
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "source.tif"
        self.doc = look.load(Path(__file__).resolve().parents[1] / "presets/portra-400.json")
        self.rgb = np.arange(64 * 64 * 3, dtype=np.uint16).reshape(64, 64, 3) * 5

    def test_roundtrip(self):
        profile = PROFILE.read_bytes()
        tifffile.imwrite(self.path, self.rgb, photometric="rgb", iccprofile=profile,
                         resolution=(300, 300), extratags=[(315, 's', 0, 'FilmLab QA', False)])
        original = self.path.read_bytes()
        out = self.render(self.path, self.doc)
        with tifffile.TiffFile(out) as f:
            page = f.pages[0]
            self.assertEqual(page.dtype, np.uint16)
            self.assertEqual(page.tags[34675].value, profile)
            self.assertEqual(page.tags[315].value, 'FilmLab QA')
            self.assertEqual(page.tags[282].value, (300, 1))
            expected = look.apply(self.rgb / 65535, self.doc)
            np.testing.assert_allclose(page.asarray() / 65535, np.clip(expected, 0, 1), atol=0.5/65535)
        with self.assertRaises(FileExistsError):
            self.render(self.path, self.doc)
        self.assertEqual(self.path.read_bytes(), original)

    def test_refuses_unsupported_sources(self):
        for pixels, profile in [(self.rgb, None), (self.rgb, b'unknown'), (self.rgb.astype('uint8'), PROFILE.read_bytes())]:
            tifffile.imwrite(self.path, pixels, photometric="rgb", iccprofile=profile)
            with self.assertRaises(ValueError):
                self.render(self.path, self.doc)
        with self.assertRaises(ValueError):
            self.render(self.path.with_suffix(".cr3"), self.doc)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
