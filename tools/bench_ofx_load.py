"""Compare fresh process startup and OFX enumeration. Run after ./build.sh."""
from pathlib import Path
import statistics
import subprocess
import time

def main():
    paths = list(Path('build/ofx').glob('*.bundle/Contents/MacOS/*.ofx'))
    paths += sorted(Path('/Library/OFX/Plugins').glob('*.bundle/Contents/MacOS/*.ofx'))
    timings = {path: [] for path in paths}
    for i in range(6):
        for path in paths:
            start = time.perf_counter()
            try:
                result = subprocess.run(['build/ofx/test_load', str(path)], timeout=10,
                                        capture_output=True, check=True)
            except (subprocess.SubprocessError, OSError) as error:
                print(path, error)
                continue
            if i:
                timings[path].append((time.perf_counter() - start) * 1000)
    for path, samples in timings.items():
        if samples:
            print(f'{statistics.median(samples):7.2f} ms  n={len(samples)}  {path}')

if __name__ == '__main__':
    main()
