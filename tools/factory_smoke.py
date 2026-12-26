"""Probe the factory colour path on local JPEGs. No physical or spatial claims."""
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image


def main():
    looks = json.loads(Path('factory/looks.json').read_text())['looks']
    with tempfile.TemporaryDirectory(dir='build') as work:
        exe = Path(work)/'factory'
        subprocess.run(['clang++','-std=c++17','-O2','-Iofx/src','-Iofx/include',
                        '-x','c++','-','-o',str(exe)],input=b'''
#include "filmlab_ofx.cpp"
#include <cstdio>
int main(){
    using namespace filmlab;
    for(const auto &l:factoryLooks){
        auto p=defaultParams();
        p.naturalV1=1; p.grain=0; p.contrast=l.contrast;
        p.printSaturation=l.saturation; p.bleach=l.bleach;
        p.printer[0]=l.warmth; p.printer[2]=-l.warmth;
        p.naturalShoulder=l.shoulder; p.shadowDetail=l.shadows;
        p.printDensityTrim=l.density;
        const auto &s=kStocks[kPresets[l.preset].stockIndex];
        auto cal=calibrate(s,p.contrast,0,0,p.printDensityTrim);
        int n;
        if(fread(&n,sizeof(n),1,stdin)!=1) return 1;
        while(n--){
            float rgb[3];
            if(fread(rgb,sizeof(float),3,stdin)!=3) return 2;
            renderPixel(s,cal,p,rgb[0],rgb[1],rgb[2],0,0,rgb);
            projectPixel(rgb,p);
            linearToSrgb(rgb,rgb,3);
            if(fwrite(rgb,sizeof(float),3,stdout)!=3) return 3;
        }
    }
}
''',check=True)
        plates = sorted(Path('docs/plates').glob('*.jpg'))
        rgb = np.concatenate([np.asarray(Image.open(f).convert('RGB').resize((64,40)),
                                         dtype=np.float32).reshape(-1,3) for f in plates])/255
        buf = np.int32(len(rgb)).tobytes()+rgb.tobytes()
        result = subprocess.run([exe],input=buf*len(looks),capture_output=True,check=True)
        images = np.frombuffer(result.stdout,np.float32).reshape(len(looks),len(rgb),3)
        assert np.isfinite(images).all()
        assert len({im.tobytes() for im in images}) == len(looks)
        metrics = {}
        for look,im in zip(looks,images):
            spread = float(np.ptp(im,axis=1).max())
            if look['mono']:
                assert spread < 1e-4, (look['id'],spread)
            metrics[look['id']] = dict(min=float(im.min()),max=float(im.max()),
                                       channel_spread=spread,sd=float(im.std()))
            assert im.std() > .01
        print(json.dumps(dict(plates=len(plates),pixels_per_look=len(rgb),looks=metrics),indent=2))


if __name__ == '__main__':
    main()
