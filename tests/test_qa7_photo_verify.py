"""Verify the actual nested package with fresh, isolated factory fixtures."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from zipfile import ZipFile

from tools import photo_private as photo
from tools.qa7_photo_verify import GRAIN, audit


class PackageAudit(TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        with mock.patch.object(photo, 'OUT', Path(tmp.name)), redirect_stdout(StringIO()):
            photo.main()
            cls.data = (photo.OUT / 'CHROMA-Private-Photography.zip').read_bytes()

    def test_shipped_members(self):
        counts = audit(BytesIO(self.data))
        self.assertEqual(sum(counts.values()), 124)
        self.assertEqual(counts[GRAIN], 22)

    def test_rejects_inconsistent_packages(self):
        with ZipFile(BytesIO(self.data)) as archive:
            files = {name: archive.read(name) for name in archive.namelist()}
        for defect in ('stale', 'duplicate', 'alias', 'missing', 'invalid', 'hash'):
            with self.subTest(defect=defect):
                parts = files.copy()
                manifest = json.loads(files['manifest.json'])
                rows = list(manifest['catalogue'].values())
                kind = 'Lightroom Profiles'
                first = rows[0]['assets'][kind]
                if defect == 'stale':
                    manifest['factory_sha256'] = 'old'
                elif defect == 'duplicate':
                    rows[1]['assets'][kind]['uuid'] = first['uuid']
                elif defect == 'alias':
                    rows[1]['adjustments']['grain'] = rows[0]['adjustments']['grain']
                    rows[1]['assets'][GRAIN] = dict(rows[0]['assets'][GRAIN], sha256='wrong')
                elif defect == 'missing':
                    del parts[kind+'.zip']
                elif defect == 'invalid':
                    parts[kind+'.zip'] = photo.archive({'extra.xmp': b'unknown'})
                else:
                    first['sha256'] = 'wrong'
                parts['manifest.json'] = json.dumps(manifest).encode()
                with self.assertRaises(ValueError):
                    audit(BytesIO(photo.archive(parts)))
