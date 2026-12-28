"""Audit the shipped private archive in memory, including shared grain files."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from uuid import UUID
from zipfile import ZipFile

if __package__:
    from . import photo_private as photo
else:
    import photo_private as photo

GRAIN = 'Capture One Grain Presets'
KINDS = ('Lightroom Presets', 'Lightroom Profiles', 'Capture One Styles', GRAIN)


def check_names(archive, expected):
    names = archive.namelist()
    if len(names) != len(expected) or set(names) != set(expected):
        raise ValueError('Missing, extra or duplicate archive member')


def audit(package):
    factory = (photo.ROOT / 'factory/looks.json').read_bytes()
    with ZipFile(package) as outer:
        check_names(outer, ['manifest.json', 'README.txt', *(k+'.zip' for k in KINDS)])
        outer.read('README.txt')
        manifest = json.loads(outer.read('manifest.json'))
        rows = manifest['catalogue']
        ids = {item['id'] for item in json.loads(factory)['looks']}
        if (manifest['factory_sha256'] != sha256(factory).hexdigest()
                or set(rows) != ids or manifest['looks'] != len(ids)):
            raise ValueError('Stale factory catalogue')
        files = {kind: {} for kind in KINDS}
        grains = {}
        seen = set()
        for row in rows.values():
            if set(row['assets']) != set(KINDS):
                raise ValueError('Incomplete look')
            for kind, item in row['assets'].items():
                path = item['path']
                if Path(path).is_absolute() or '..' in Path(path).parts or '\\' in path:
                    raise ValueError('Invalid asset path')
                if kind == GRAIN:
                    amount = row['adjustments']['grain']
                    if amount in grains:
                        if grains[amount] != item:
                            raise ValueError('Inconsistent grain alias')
                        continue
                    grains[amount] = item
                uid = UUID(item['uuid'])
                if uid in seen or path in files[kind]:
                    raise ValueError('Conflicting UUID or path')
                seen.add(uid)
                files[kind][path] = (uid, item['sha256'])
        if len(seen) != manifest['xml_verified']:
            raise ValueError('Unexpected unique file count')
        for kind, assets in files.items():
            with ZipFile(BytesIO(outer.read(kind+'.zip'))) as inner:
                check_names(inner, assets)
                for path, (uid, digest) in assets.items():
                    blob = inner.read(path)
                    if sha256(blob).hexdigest() != digest:
                        raise ValueError('Hash mismatch: ' + path)
                    photo.verify(blob, uid, kind)
    return {kind: len(items) for kind, items in files.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    print(json.dumps(audit(parser.parse_args().package), indent=2))
