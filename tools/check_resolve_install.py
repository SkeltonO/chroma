"""Read-only macOS check of the installed OFX binary and Resolve's live mapping."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from zipfile import ZipFile


def check(package):
    binary = Path('/Library/OFX/Plugins/FilmLab.ofx.bundle/Contents/MacOS/FilmLab.ofx')
    with ZipFile(package) as release:
        entry, = [n for n in release.namelist() if n.endswith('/' + str(binary.relative_to(binary.parents[3])))]
        expected = sha256(release.read(entry)).hexdigest()
    with binary.open('rb') as stream:
        actual = sha256(stream.read()).hexdigest()
    if expected != actual:
        raise SystemExit('Installed OFX differs from the supplied package')
    print('Installed binary SHA-256', actual)
    pids = subprocess.run(['pgrep', '-x', 'Resolve'], capture_output=True, text=True, check=False)
    if pids.returncode or not pids.stdout.strip():
        raise SystemExit('Resolve is not running')
    for pid in pids.stdout.split():
        result = subprocess.run(['lsof', '-nP', '-a', '-p', pid, '-d', 'txt', '-Fi', str(binary)],
                                capture_output=True, text=True)
        if result.returncode or f'i{binary.stat().st_ino}' not in result.stdout.splitlines():
            raise SystemExit(f'Resolve PID {pid} has no confirmed mapping of this binary')
        print(f'Resolve PID {pid} mapped the installed OFX file')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    check(parser.parse_args().package)
