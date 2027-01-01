"""Package only the installed QA7 macOS build and inventory-approved DCTLs."""
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = Path('FilmLab.ofx.bundle')
NAME = 'CHROMA-v1.1.0-local-macOS-universal.zip'


def package(build, stage, installed):
    files = {name: ROOT / name for name in ('LICENSE', 'NOTICE', 'ofx/LICENSE.md')}
    files['README.md'] = ROOT / 'packaging/QA7.md'
    for name in ('MacOS/FilmLab.ofx', 'Info.plist', '_CodeSignature/CodeResources'):
        relative = BUNDLE / 'Contents' / name
        path = build / relative
        if path.read_bytes() != (installed / relative).read_bytes():
            raise ValueError(f'Installed file differs from candidate: {relative}')
        files[str(relative)] = path
    with (stage / 'Inventory/dctl.csv').open(newline='') as stream:
        for row in csv.DictReader(stream):
            if row['action'] != 'keep':
                continue
            name = row['file']
            key = 'DCTL/' + name
            if Path(name).name != name or not name.endswith('.dctl') or key in files:
                raise ValueError(f'Invalid inventory entry: {name}')
            path = stage / key
            if sha256(path.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError(f'Changed tool: {name}')
            candidate = ROOT / 'dctl' / name
            original = path.read_bytes().replace(b'// CHROMA 1.0.3 ', b'// CHROMA 1.1.0 ')
            if candidate.read_bytes() != original:
                raise ValueError(f'Unexpected processing change: {name}')
            files[key] = candidate
    if len(files) != 61:
        raise ValueError('Expected 54 DCTLs, three bundle files and four documents')
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        for name, path in sorted(files.items()):
            data = path.read_bytes()
            if path.is_symlink() or any(token in data for token in (
                    b'/Users/', b'/Volumes/', b'github_pat_', b'PRIVATE KEY', b'ghp_')):
                raise ValueError(f'Unexpected content: {name}')
            if name.endswith('.dctl') and b'#include' in data:
                raise ValueError(f'External dependency in {name}')
            info = ZipInfo(name, (2026, 12, 28, 0, 0, 0))
            info.external_attr = (0o100755 if name.endswith('.ofx') else 0o100644) << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        if archive.testzip() or set(archive.namelist()) != set(files):
            raise ValueError('ZIP verification failed')
    return output.getvalue()


if __name__ == '__main__':
    build = ROOT / 'build/ofx'
    qa = ROOT / 'build/qa7'
    subprocess.run(['codesign', '--verify', '--strict', build / BUNDLE], check=True)
    data = package(build, qa / 'stage', Path('/Library/OFX/Plugins'))
    path = qa / 'v110/local' / NAME
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists() and path.read_bytes() != data:
        raise FileExistsError(f'Archive the previous candidate first: {path}')
    if not path.exists():
        path.write_bytes(data)
    checksum = sha256(data).hexdigest() + '  ' + NAME
    path.with_suffix('.zip.sha256').write_text(checksum + '\n')
    print(checksum)
