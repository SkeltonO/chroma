"""Compare authorised, matched, local floating-point RGB arrays. Never uploads."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def compare(manifest):
    manifest = Path(manifest)
    a, b = json.loads(manifest.read_text())
    for field in ('source_sha256', 'frame', 'input', 'output', 'view', 'texture'):
        if field not in a or a[field] != b.get(field):
            raise ValueError(f'Unmatched or missing {field}')
    arrays = []
    hashes = []
    for record in (a, b):
        if not all(record.get(k) for k in ('product', 'version', 'settings', 'file')):
            raise ValueError('Record product, version, settings and file for both renders')
        path = manifest.parent / record['file']
        rgb = np.load(path, allow_pickle=False)
        if rgb.dtype.kind != 'f' or rgb.ndim != 3 or rgb.shape[-1] != 3 or not np.isfinite(rgb).all():
            raise ValueError('Expected finite floating point HxWx3 RGB')
        arrays.append(rgb.astype(np.float64))
        with path.open('rb') as stream:
            hashes.append(hashlib.file_digest(stream, 'sha256').hexdigest())
    if arrays[0].shape != arrays[1].shape:
        raise ValueError('Unmatched render dimensions')
    error = np.abs(arrays[0]-arrays[1])
    return dict(render_sha256=hashes, output=a['output'], shape=list(error.shape),
                max_abs=float(error.max()), rms=float(np.sqrt(np.mean(error**2))),
                p95_abs=float(np.quantile(error,.95)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    print(json.dumps(compare(parser.parse_args().manifest), indent=2))
