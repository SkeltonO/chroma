"""Compare aligned Resolve TIFF exports with offline 250D/2383 renders.

Run from the project root with a private directory of FRAME-0.tif (input)
and FRAME-18.tif (Genesis) pairs followed by the frame numbers. The input
must already be DWG/Intermediate. This tool does not infer a colour space.
Only signal statistics are emitted. Use independent footage before approval.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

RENDER = r"""
#include "filmlab_core.h"
#include <cstdio>
int main(int argc, char **) {
    using namespace filmlab;
    const auto &stock = kStocks[kStockPairs[2][0]];
    auto p = defaultParams();
    p.naturalV1 = 1;
    if (argc == 2) {
        p.contrast = 1.25f;
        p.printSaturation = .83f;
        p.naturalShoulder = .23f;
        p.projectorPower = exp2f(-1.10f);
    }
    auto cal = calibrate(stock, p.contrast, 0);
    float src[3], linear[3], q[3], out[3];
    while (std::fread(src, sizeof(float), 3, stdin) == 3) {
        decodeCameraSpace(src,linear,5,true);
        renderPixel(stock,cal,p,linear[0],linear[1],linear[2],0,0,q);
        projectPixel(q,p);
        encodeTimeline(q,out,3);
        if (std::fwrite(out,sizeof(float),3,stdout) != 3) return 1;
    }
    return std::ferror(stdin) ? 1 : 0;
}
"""


def read_frame(path):
    cmd = ['ffmpeg', '-v', 'error', '-i', str(path), '-frames:v', '1',
           '-pix_fmt', 'rgb48le', '-f', 'rawvideo', '-']
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, '<u2').reshape(-1, 3).astype(np.float32) / 65535


def metrics(image, reference):
    if image.shape != reference.shape or not np.isfinite(image).all():
        raise ValueError('Expected finite, matching RGB frames')
    weights = np.array([.2126, .7152, .0722])
    y, target = image @ weights, reference @ weights
    levels = [2, 10, 25, 50, 75, 90, 98]
    tone = np.percentile(y, levels) - np.percentile(target, levels)
    span = [np.percentile(np.ptp(a, axis=1), [50, 75, 90]) for a in (image, reference)]
    # Use identical reference masks for both candidate renders.
    low, high = np.percentile(target, [10, 90])
    error = np.abs(y - target)
    return dict(signal_mae=float(np.abs(np.r_[tone, span[0]-span[1]]).mean()),
                aligned_luma_mae=float(error.mean()),
                shadow_mae=float(error[target <= low].mean()),
                highlight_mae=float(error[target >= high].mean()),
                signed_percentile_delta=tone.tolist())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('frames', type=int, nargs='+')
    args = parser.parse_args()
    rows = {}
    with tempfile.TemporaryDirectory() as tmp:
        exe = str(Path(tmp) / 'reference')
        subprocess.run(['c++', '-O3', '-std=c++17', '-Iofx/src', '-x', 'c++', '-',
                        '-o', exe], input=RENDER, text=True, check=True)
        for frame in args.frames:
            src, ref = [read_frame(args.directory / f'{frame}-{node}.tif') for node in (0,18)]
            if src.shape != ref.shape or np.array_equal(src, ref):
                raise ValueError(f'Invalid or identical pair at frame {frame}')
            rows[frame] = {}
            for name, flags in [('base', []), ('reference_button', ['reference'])]:
                raw = subprocess.check_output([exe, *flags], input=src.tobytes())
                image = np.frombuffer(raw, np.float32).reshape(src.shape)
                rows[frame][name] = metrics(image, ref)
    print(json.dumps(rows, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
