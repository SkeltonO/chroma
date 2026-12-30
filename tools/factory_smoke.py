"""Render Studio/Lab recipes with native CPU code. Run from the project root.

The default fixtures are already graded sRGB guide illustrations. Optional
--dwg TIFFs must be DWG/Intermediate exports. Outputs are sRGB thumbnails,
with fixed seed and pixel radii at preview resolution, for comparison only.
"""
import argparse
from html import escape
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np

RENDER = r'''
#include "filmlab_ofx.cpp"
#include <cstdio>
int main(int argc, char **) {
    using namespace filmlab;
    int w, h;
    if (fread(&w,sizeof(w),1,stdin)!=1 || fread(&h,sizeof(h),1,stdin)!=1) return 1;
    std::vector<float> input(size_t(w)*h*3);
    if (fread(input.data(),sizeof(float),input.size(),stdin)!=input.size()) return 2;
    for (size_t i=0; i<input.size(); i+=3) {
        float decoded[3];
        if (argc == 2) decodeCameraSpace(input.data()+i,decoded,5,true);
        else srgbToLinear(input.data()+i,decoded,3);
        std::copy(decoded,decoded+3,input.data()+i);
    }
    for (const auto &l:factoryLooks) {
        auto p=defaultParams();
        p.processingMode=l.processingMode;
        p.naturalV1=1; p.skinBalance=.72f; p.grain=l.grain; p.contrast=l.contrast;
        p.printSaturation=l.saturation; p.bleach=l.bleach;
        p.printer[0]=l.warmth; p.printer[2]=-l.warmth;
        p.naturalShoulder=l.shoulder; p.shadowDetail=l.shadows;
        p.printDensityTrim=l.density; p.diffusionAmount=l.diffusion;
        const auto &s=kStocks[kPresets[l.preset].stockIndex];
        auto cal=calibrate(s,p.contrast,0,0,p.printDensityTrim);
        auto buf=input;
        if (s.monochrome) for (auto &weight:p.halationWeights) weight=1;
        for (size_t i=0; i<buf.size(); i+=3) foldMono(s,buf.data()+i);
        halation(buf,h,w,l.halation,.55f,9.f,s.monochrome!=0,p.halationWeights,p.negSpread);
        for (int y=0; y<h; y++) for (int x=0; x<w; x++) {
            float *q=buf.data()+3*(y*w+x);
            renderPixel(s,cal,p,q[0],q[1],q[2],x,y,q);
        }
        finishFrame(buf,h,w,p,s,nullptr,true);
        if (fwrite(buf.data(),sizeof(float),buf.size(),stdout)!=buf.size()) return 3;
    }
}
'''


def render(exe, path, looks, dwg, size):
    w,h = size
    raw = subprocess.check_output([
        'ffmpeg','-v','error','-i',str(path),'-frames:v','1',
        '-vf',f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}',
        '-pix_fmt','rgb48le','-f','rawvideo','-'])
    rgb = np.frombuffer(raw,'<u2').astype(np.float32)/65535
    data = np.array(size,np.int32).tobytes()+rgb.tobytes()
    out = subprocess.check_output([exe]+(['dwg'] if dwg else []),input=data)
    images = np.frombuffer(out,np.float32).reshape(len(looks),h,w,3)
    assert np.isfinite(images).all(), path
    assert len({image.tobytes() for image in images}) == len(looks), path
    return images


def gallery(folder, looks, plates, images):
    folder.mkdir(parents=True,exist_ok=True)
    html = ['<!doctype html><meta charset="utf-8"><title>CHROMA factory previews</title>',
            '<style>body{background:#191919;color:white;font:16px system-ui;margin:3vw}'
            'main{display:grid;gap:24px;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}'
            'img{width:100%}p{color:#ccc}</style><h1>CHROMA Studio and Lab</h1>',
            '<p>Offline CPU previews · sRGB · fixed grain seed · radii at thumbnail resolution. '
            'Guide photographs are already graded. Inspect texture at full size in Resolve.</p>']
    for plate, series in zip(plates, images, strict=True):
        html.append(f'<h2>{escape(plate.stem)}</h2><main>')
        names = folder/(plate.stem+'-%02d.png')
        h,w = series.shape[1:3]
        subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24',
                        '-s',f'{w}x{h}','-i','-',str(names)],check=True,
                       input=np.rint(np.clip(series,0,1)*255).astype('uint8').tobytes())
        for j,look in enumerate(looks,1):
            html.append(f'<article><img src="{escape(plate.stem)}-{j:02}.png" loading="lazy">'
                        f'<h3>{j:02} · {escape(look["name"])}</h3><p>{escape(look["workflow"])}</p></article>')
        html.append('</main>')
    (folder/'index.html').write_text('\n'.join(html))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gallery',type=Path)
    parser.add_argument('--dwg',type=Path,nargs='+',default=[])
    args = parser.parse_args()
    looks = json.loads(Path('factory/looks.json').read_text())['looks']
    plates = sorted(Path('docs/plates').glob('*.jpg'))
    selected = [Path('docs/plates')/name for name in ('cover-1120-980.jpg','lens-1049-641.jpg')]
    if args.gallery:
        plates = selected
    plates += args.dwg
    if len({p.stem for p in plates}) != len(plates):
        parser.error('Use different source names for each plate')
    with tempfile.TemporaryDirectory(dir='build') as work:
        exe = Path(work)/'factory'
        subprocess.run(['clang++','-std=c++17','-O2','-Iofx/src','-Iofx/include',
                        '-x','c++','-','-o',str(exe)],input=RENDER.encode(),check=True)
        size = (384,216) if args.gallery else (64,40)
        images = [render(exe,p,looks,p in args.dwg,size) for p in plates]
        metrics = {}
        for look,im in zip(looks,np.stack(images,axis=1),strict=True):
            spread = float(np.ptp(im,axis=-1).max())
            if look['mono']:
                assert spread < 1e-4, (look['id'],spread)
            metrics[look['id']] = dict(min=float(im.min()),max=float(im.max()),
                                       channel_spread=spread,sd=float(im.std()))
            assert im.std() > .01
        if args.gallery:
            gallery(args.gallery,looks,plates,images)
        print(json.dumps(dict(plates=len(plates),pixels_per_look=len(plates)*size[0]*size[1],
                              looks=metrics),indent=2))


if __name__ == '__main__':
    main()
