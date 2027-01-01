from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from filmlab.cli import _check_dctls


class Inventory(unittest.TestCase):
    def test_resolve_mapped_binary(self):
        from filmlab.cli import _resolve_plugin_state
        binary = '/Library/OFX/Plugins/FilmLab.ofx.bundle/Contents/MacOS/FilmLab.ofx'
        def result(output, code=0):
            return SimpleNamespace(stdout=output, returncode=code)
        with patch('os.stat', return_value=SimpleNamespace(st_ino=42)), \
             patch('subprocess.run') as run:
            for inode, expected in [('42', 'current'), ('41', 'stale'), ('', 'unknown')]:
                run.side_effect = [result('123\n'), result(f'p123\nftxt\ni{inode}\nn{binary}\n')]
                self.assertEqual(_resolve_plugin_state(binary), expected)
            previous = binary.replace('FilmLab.ofx.bundle', '.chroma-ui-qa2-staging')
            run.side_effect = [result('123\n'), result(f'p123\nftxt\ni41\nn{previous}\n')]
            self.assertEqual(_resolve_plugin_state(binary), 'stale')
            run.side_effect = [result('123\n'), result('', 1)]
            self.assertEqual(_resolve_plugin_state(binary), 'unknown')
            run.side_effect = [result('', 1)]
            self.assertEqual(_resolve_plugin_state(binary), 'unknown')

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

    def test_system_aliases(self):
        from filmlab.cli import _check_system_dctls
        with TemporaryDirectory() as folder:
            root = Path(folder)
            lut = root / 'system'
            lut.mkdir()
            (root / 'FL_Balance.dctl').write_bytes(b'current')
            alias = lut / 'ZZ_CHROMA_FL_Balance.dctl'
            alias.write_bytes(b'old')
            self.assertFalse(_check_system_dctls(root, lut))
            alias.write_bytes(b'current')
            self.assertTrue(_check_system_dctls(root, lut))

    def test_portable_catalogue(self):
        files = list((Path(__file__).resolve().parents[1] / 'dctl').glob('*.dctl'))
        self.assertTrue(files)
        for path in files:
            with self.subTest(file=path.name):
                self.assertNotRegex(path.read_text(), r'\b_(?:fabsf|cbrtf)\b')
