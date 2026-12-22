"""Rebuild local SDR review materials. Requires NumPy and Pillow. No network access."""
import argparse
import colorsys
import hashlib
import json
from pathlib import Path
import sys
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--native', type=Path, help='Compiled tools/natural_parity.cpp')
parser.add_argument('--baseline', type=Path, help='Original source snapshot')
parser.add_argument('--plates', type=Path, default=root/'build/stock')
parser.add_argument('--out', type=Path, default=root/'build/natural')
args = parser.parse_args()
sys.path.insert(0, str(args.baseline or root))
from filmlab import pipeline, stocks, look, export_lut, lut, dctl

out = args.out
out.mkdir(exist_ok=True, parents=True)
key = 'vision3_500t@kodak_2383'
stock = stocks.get(key)
tag = 'baseline' if args.baseline else 'natural'
options = {} if args.baseline else {'natural_v1': True}
rng = np.random.default_rng(5219)
weights = np.array([.2126, .7152, .0722])


def render(linear):
    return pipeline.chain(linear, stock, input_is_linear=True, output='srgb',
                          grain_amount=0, halation_amount=0, **options)


def preview(rgb):
    return Image.fromarray(np.rint(np.clip(rgb, 0, 1)*255).astype('uint8'))


def save(name, array):
    assert np.isfinite(array).all()
    np.save(out/f'{tag}_{name}.npy', array)
    if not args.baseline:
        old = np.load(out/f'baseline_{name}.npy')
        actual = pipeline.chain(inputs[name], stock, input_is_linear=True, output='srgb',
                                grain_amount=0, halation_amount=0)
        np.testing.assert_array_equal(old, actual)
        if args.native:
            payload = inputs[name].astype(np.float32).tobytes()
            native = np.frombuffer(subprocess.check_output([args.native], input=payload),
                                   dtype=np.float32).reshape(array.shape)
            delta = np.abs(native - array)
            if not np.isfinite(delta).all() or delta.max() >= 5e-4:
                raise ValueError(f'{name}: native parity failure, peak {delta.max()}')
            parity[name] = dict(peak=float(delta.max()), p99=float(np.quantile(delta, .99)))


parity = {}
stops = np.arange(-768, 769)/64
wedge = np.repeat((.18*np.exp2(stops))[None, :, None], 3, axis=2)
hues = np.array([[colorsys.hsv_to_rgb(i/360, s, 1) for i in range(360)]
                 for s in (0., .01, .25, .5, .75, 1.)])
patches = np.array([np.eye(3), 1-np.eye(3), [[-.1, .2, 1.3], [2, 4, 8], [0, 0, 0]]])
inputs = dict(wedge=wedge, hues=np.concatenate([hues*2.**ev for ev in range(-5, 6)]),
              patches=patches, gradients=np.linspace(-.05, 2., 4096)[None,:,None]*[1., .65, .21])
for name, chart in inputs.items():
    save(name, render(chart))
ramp = pipeline.srgb_to_linear(render(wedge))[0]
log_y = np.log2(ramp @ weights)
slope = np.gradient(log_y, 1/64)
np.savetxt(out/f'{tag}_wedge.csv', np.column_stack([stops, ramp, slope, np.gradient(slope, 1/64)]),
           delimiter=',', header='EV,R,G,B,log_slope,log_curvature', comments='')
metrics = {'midgrey':ramp[768].tolist(), 'slope':float(slope[768]),
           'max_spread':float(np.ptp(ramp, axis=1).max()),
           'stops_0_to_6':ramp[768:1153:64,1].tolist(),
           'wedge_pixels_at_white':int(np.sum(ramp.min(axis=1)>=1-1e-12)),
           'minimum_green_increment':float(np.diff(ramp[:,1]).min())}
plates = []
for code in ('33003462','1681010','1486222','2506923'):
    path = args.plates/f'{code}.jpg'
    if not path.exists():
        continue
    with Image.open(path) as im:
        img = ImageOps.exif_transpose(im).convert('RGB')
        img.thumbnail((640,640), Image.Resampling.LANCZOS)
        rgb = np.asarray(img)/255.
    inputs[code] = pipeline.srgb_to_linear(rgb)
    rendered = render(inputs[code])
    save(code, rendered)
    metrics[code] = {'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                     'fraction_any_channel_at_white':float(np.mean(rendered.max(axis=2)>=1-1e-12))}
    if not args.baseline:
        plates.append((code, rgb, np.load(out/f'baseline_{code}.npy'), rendered))

if not args.baseline:
    if parity:
        (out/'native_parity.json').write_text(json.dumps(parity,indent=2))
    preset = look.from_stock(key, name='Natural v1 - 500T / 2383')
    preset['rendering']='natural-v1'
    for stage in ('negative','print'):
        for effect in ('grain','halation'):
            preset['textures'][stage][effect]['enabled']=False
    look.save(preset, out/'Natural-v1.json')
    (out/'Natural-v1.dctl').write_text(dctl.build_preset(preset))
    probes = rng.random((1,8192,3))
    direct = look.apply(probes,preset)
    for size in (33,65):
        path = out/f'Natural-{size}.cube'
        export_lut.to_cube(key,path,size,preset,resolve=True)
        error = np.abs(lut.apply(lut.read_cube(path),probes)-direct)
        metrics[f'cube_{size}'] = dict(max=float(error.max()),p95=float(np.quantile(error,.95)),
                                       rms=float(np.sqrt(np.mean(error**2))))
    if plates:
        font = ImageFont.load_default(size=20)
        def sheet(file, rows, headings, width=410, height=360):
            canvas=Image.new('RGB',(width*len(headings),55+len(rows)*height),(27,27,27))
            draw=ImageDraw.Draw(canvas)
            for i,title in enumerate(headings):
                draw.text((i*width+15,15), title, font=font, fill='white')
            for j,row in enumerate(rows):
                for i,pic in enumerate(row):
                    tile=ImageOps.contain(preview(pic),(width-10,height-10))
                    canvas.paste(tile,(i*width+(width-tile.width)//2,55+j*height+(height-tile.height)//2))
            canvas.save(out/file)
        sheet('review.png',[p[1:] for p in plates],['sRGB source','Legacy 1.2.2','Natural v1'])
        order = rng.integers(0,2,len(plates))
        sheet('blind.png',[p[2:][::-1] if flip else p[2:] for flip,p in zip(order,plates)],['A','B'])
        (out/'blind-key.json').write_text(json.dumps({p[0]:('A' if flip else 'B') for flip,p in zip(order,plates)}))
        sheet('exposure.png',[[render(inputs[p[0]]*2.**ev) for ev in (-2,-1,0,1,2)]
                              for p in plates],['-2 EV','-1 EV','0 EV','+1 EV','+2 EV'],280,270)
        def crop(pic):
            h,w=pic.shape[:2]
            return pic[h//4:3*h//4,w//4:3*w//4]
        sheet('crops.png',[[crop(p[2]),crop(p[3])] for p in plates],['Legacy centre','Natural centre'])
        def waveform(pic):
            h,w=pic.shape[:2]
            levels=np.rint(255*(1-np.clip(pic@weights,0,1))).astype(int)
            hist=np.zeros((256,w))
            np.add.at(hist,(levels,np.arange(w)),1)
            return np.minimum(np.log1p(hist[...,None])/4,1)*np.array([.55,1.,.76])
        sheet('waveform.png',[[waveform(p[2]),waveform(p[3])] for p in plates],
              ['Legacy encoded luma','Natural encoded luma'],480,260)
(out/f'{tag}_metrics.json').write_text(json.dumps(metrics,indent=2)+'\n')
print(json.dumps(metrics,indent=2))
