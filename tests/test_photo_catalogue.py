"""Check the generated private catalogues without touching installed presets."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile
from tools import photo_private as photo


class PhotoCatalogue(TestCase):
    def test_registry_and_determinism(self):
        with TemporaryDirectory() as tmp, mock.patch.object(photo, 'OUT', Path(tmp)):
            photo.main()
            package = Path(tmp) / 'CHROMA-Private-Photography.zip'
            first = package.read_bytes()
            photo.main()
            self.assertEqual(first, package.read_bytes())
            manifest = json.loads((Path(tmp) / 'manifest.json').read_text())
            rows = manifest['catalogue']
            factory = json.loads((photo.ROOT / 'factory/looks.json').read_text())
            self.assertEqual(set(rows), {look['id'] for look in factory['looks']})
            grain = {}
            files = set()
            for row in rows.values():
                self.assertEqual(len(row['assets']), 4)
                for kind, item in row['assets'].items():
                    with ZipFile(Path(tmp) / (kind + '.zip')) as archive:
                        blob = archive.read(item['path'])
                    self.assertEqual(sha256(blob).hexdigest(), item['sha256'])
                    files.add((kind, item['path']))
                    if kind == 'Capture One Grain Presets':
                        key = row['adjustments']['grain']
                        self.assertEqual(grain.setdefault(key, item['uuid']), item['uuid'])
            self.assertEqual(len(files), manifest['xml_verified'])
