"""Mirror CHROMA into Resolve's macOS system LUT picker without deleting other LUTs."""
from pathlib import Path
import tempfile

SYSTEM = Path('/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT')


def sync(source, destination, backup):
    files = sorted(source.glob('*.dctl'))
    if not files or not destination.is_dir():
        raise ValueError('Missing catalogue or Resolve LUT directory')
    for src in files:
        target = destination / ('ZZ_CHROMA_' + src.name)
        if target.is_symlink() or not src.is_file() or src.is_symlink():
            raise ValueError(f'Unexpected link or non-file for {src.name}')
        if target.exists():
            if target.read_bytes() == src.read_bytes():
                continue
            backup.mkdir(parents=True, exist_ok=True)
            with (backup / target.name).open('xb') as out:
                out.write(target.read_bytes())
        with tempfile.NamedTemporaryFile(dir=destination, delete=False) as stream:
            staged = Path(stream.name)
            stream.write(src.read_bytes())
        try:
            staged.chmod(0o644)
            staged.replace(target)
        finally:
            staged.unlink(missing_ok=True)
    if any((destination / ('ZZ_CHROMA_' + f.name)).read_bytes() != f.read_bytes() for f in files):
        raise IOError('System DCTL verification failed')
    return len(files)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    folder = Path.home() / 'Library/Application Support/CHROMA/Backups'
    folder.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix='chroma-lut-', dir=folder))
    print('Backup:', backup)
    print(sync(root / 'dctl', SYSTEM, backup), 'system DCTLs verified')
