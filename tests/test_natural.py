import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
from filmlab import dctl, export_lut, look, lut, pipeline as p, stocks

KEY = 'vision3_500t@kodak_2383'


class NaturalTests(unittest.TestCase):
    def test_signed_input_and_timeline_roundtrip(self):
        v = np.array([.5, 0., 0.])
        self.assertEqual(p.decode_transfer(v,'davinci_wide')[1], 0.)
        np.testing.assert_allclose(p.decode_transfer(v,'davinci_wide',signed=True),
                                   [1.70084927,-.15135056,-.10887926],atol=1e-8)
        rgb = np.array([[[-.3,.1,1.2],[4.,-1.,.05],[-.2,-.3,-.4]]])
        for space in ('linear','acescct','davinci_intermediate'):
            encoded = p.chain(rgb, stocks.get(KEY), processing_mode=3, natural_v1=True,
                              input_is_linear=True, output=space)
            np.testing.assert_allclose(p.decode_output(encoded,space,signed=True),rgb,atol=1e-12)

    def test_display_shoulder_and_gamut(self):
        grey = np.repeat((.18*np.exp2(np.arange(-12,13)))[None,:,None],3,axis=2)
        kw = dict(input_is_linear=True,grain_amount=0.,halation_amount=0.,natural_v1=True)
        stock = stocks.get(KEY)
        full = p.chain(grey,stock,output='linear',**kw)
        sdr = p.srgb_to_linear(p.chain(grey,stock,output='srgb',**kw))
        np.testing.assert_allclose(sdr,p.natural_display(full),atol=1e-12)
        np.testing.assert_allclose(sdr[0,12],.18,atol=1e-12)
        self.assertGreater(full.max(),1.)
        self.assertTrue(np.all(np.diff(sdr[0,:,1])>0))
        samples = np.random.default_rng(5219).uniform(-1,4,(1000,3))
        bounded = p.natural_display(samples)
        self.assertTrue(np.all((bounded>=0)&(bounded<=1)))
        w = np.array([.2126,.7152,.0722])
        y = np.maximum(samples@w,0)
        high = np.maximum(y-.18,0)
        np.testing.assert_allclose(bounded@w,np.minimum(y,.18)+.82*high/(.82+high),atol=2e-15)

    def test_cube_axis_and_spatial_invariance(self):
        doc = look.from_stock(KEY)
        doc['rendering']='natural-v1'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp,'colour.cube')
            for resolve in (True,False):
                doc['diffusion']['amount']=0.
                doc['test_pattern']=False
                export_lut.to_cube(KEY,path,5,doc,resolve=resolve)
                original = path.read_bytes()
                grid = np.array([[[1.,0.,0.],[0.,0.,1.],[.25,.75,.5]]])
                expected = p.chain(grid,stocks.get(KEY),natural_v1=True,grain_amount=0,halation_amount=0,
                                   contrast=1.08, midtone_expansion=0.18, chroma_expansion=0.08)
                np.testing.assert_allclose(lut.apply(lut.read_cube(path),grid),expected,atol=5.1e-7)
                doc['diffusion']['amount']=.5
                doc['test_pattern']=True
                export_lut.to_cube(KEY,path,5,doc,resolve=resolve)
                self.assertEqual(original,path.read_bytes())

    def test_preset_contract(self):
        doc=look.from_stock(KEY)
        self.assertFalse(look.chain_kwargs(doc)['natural_v1'])
        doc['rendering']='natural-v1'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp,'look.json')
            look.save(doc,path)
            self.assertTrue(look.chain_kwargs(look.load(path))['natural_v1'])
        doc['rendering']='future'
        with self.assertRaises(ValueError):
            look.validate(doc)

    @unittest.skipUnless(shutil.which('c++'), 'C++ compiler required')
    def test_natural_dctl_math(self):
        doc=look.from_stock(KEY)
        doc['rendering']='natural-v1'
        doc['textures']['negative']['grain']['enabled']=False
        shader=dctl.build_preset(doc)
        self.assertNotIn('HIGHSOFT',shader)
        prefix = '''#include <cmath>
#include <cstdio>
#define TIMELINE_FRAME_INDEX 0
#define __DEVICE__
#define DEFINE_UI_PARAMS(key,label,kind,val,lo,hi,step) const auto key=val;
struct float3 { float x,y,z; };
float3 make_float3(float x,float y,float z) { return {x,y,z}; }
'''
        for fn in ('exp2f','expf','fmaxf','fminf','log2f','logf','powf'):
            prefix += f'#define _{fn} {fn}\n'
        main = '''
int main() {
    float r,g,b;
    while (scanf("%f %f %f",&r,&g,&b)==3) {
        auto q=transform(1,1,0,0,r,g,b);
        printf("%.9g %.9g %.9g\\n",q.x,q.y,q.z);
    }
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp,'test.cpp')
            src.write_text(prefix+shader+main)
            exe=Path(tmp,'check')
            subprocess.run(['c++','-std=c++17',str(src),'-o',str(exe)],check=True)
            rgb=np.random.default_rng(2383).uniform(-.05,4.,(1024,3))
            data=''.join('%g %g %g\n'%tuple(row) for row in rgb)
            result=subprocess.check_output([str(exe)],input=data,text=True)
            actual=np.fromstring(result,sep=' ').reshape(-1,3)
            reference=p.chain(rgb[None],stocks.get(KEY),natural_v1=True,input_is_linear=True,
                              grain_amount=0.,halation_amount=0.)
            np.testing.assert_allclose(actual,p.srgb_to_linear(reference)[0],atol=5e-4,rtol=0)
