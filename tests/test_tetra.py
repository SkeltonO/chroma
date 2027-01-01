import tempfile
import unittest
import numpy as np
from filmlab.dctl_tetra import build, VERTICES
from tests.test_precision_dctls import make_shader, params_of, run_shader


class Tetra(unittest.TestCase):
    def test_interpolation(self):
        source = build()
        order = [(p['name'], float(p['default'].rstrip('f')), p['kind']) for p in params_of(source)]
        vertices = np.array([[1,0,0],[0,1,0],[0,0,1],[0,1,1],[1,0,1],[1,1,0],[1,1,1]])
        rng = np.random.default_rng(27)
        grid = np.vstack([vertices, np.zeros(3), rng.uniform(-4,16,(500,3)),
                          np.repeat(np.linspace(-1,8,31)[:,None],3,axis=1)])
        with tempfile.TemporaryDirectory() as tmp:
            exe = make_shader(source,tmp,'tetra')
            def render(points, **params):
                return run_shader(exe,[dict(params,_order=order)],points)[0]
            np.testing.assert_allclose(render(grid),grid,rtol=1e-7)
            adjustments = rng.uniform(-2,2,(7,3))
            settings = {v.upper()+'_'+c: val for v,row in zip(VERTICES,adjustments)
                        for c,val in zip('RGB',row)}
            np.testing.assert_allclose(render(grid,AMOUNT=0,**settings),grid,rtol=1e-7)
            expected = []
            for rgb in grid:
                a,b,c = np.argsort(-rgb)
                expected.append(rgb + (rgb[a]-rgb[b])*adjustments[a]
                                + (rgb[b]-rgb[c])*adjustments[3+c] + rgb[c]*adjustments[6])
            np.testing.assert_allclose(render(grid,**settings),expected,atol=1e-5)
            np.testing.assert_allclose(render(grid[-31:],PROTECT=1,MAT_RG=2,**settings),grid[-31:],rtol=1e-7)
            y = np.array([.2126,.7152,.0722])
            np.testing.assert_allclose(render(grid,KEEP_Y=1,MAT_BR=-2,AMOUNT=2,**settings)@y,grid@y,atol=2e-5)
            for axis in range(3):
                ramp = np.full((1001,3),.5)
                ramp[:,axis] += np.linspace(-.01,.01,1001)
                self.assertLess(np.abs(np.diff(render(ramp,**settings),axis=0)).max(),.0002)
