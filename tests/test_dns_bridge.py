"""Compile generated DCTL arithmetic with a minimal float3 stand-in."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.gen_dns_bridge import generate


@unittest.skipUnless(shutil.which("c++"), "C++ compiler required")
class DNSBridge(unittest.TestCase):
    def test_generated_pair_and_dns_print(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            generate(tmp)
            src = Path(tmp, "check.cpp")
            src.write_text(r"""
#include "filmlab_core.h"
#include <cassert>
#include <cstdio>
struct float3 { float x, y, z; };
float3 make_float3(float x,float y,float z) { return {x,y,z}; }
#define __DEVICE__
namespace enter {
#include "FilmLab_DNS_v1_Enter.dctl"
}
namespace leave {
#include "FilmLab_DNS_v1_Exit.dctl"
}
static float3 encode(float x,float y,float z) {
    return enter::transform(1,1,0,0,x,y,z);
}
static float3 decode(float3 q) {
    return leave::transform(1,1,0,0,q.x,q.y,q.z);
}
int main() {
    auto grey = encode(-4,0,4);
    assert(grey.x == 0 && grey.y == .5f && grey.z == 1);
    auto shifted = decode({.625f,.375f,.5f});
    assert(shifted.x == 1 && shifted.y == -1 && shifted.z == 0);
    float worst = 0;
    for (int i=-60000;i<=60000;++i) {
        const float d = i/10000.f;
        const auto q = encode(d,-d,0);
        if (d > 4) assert(q.x > 1 && q.y < 0);
        const auto r = decode(q);
        const float e = std::max(std::abs(r.x-d),std::abs(r.y+d));
        assert(std::isfinite(e) && e <= 4.768372e-7f && r.z == 0);
        worst = std::max(worst,e);
    }
    using namespace filmlab;
    for (const auto &stock : {kStocks[0], kStocks[3], kStocks[2]}) {
        auto cal = calibrate(stock,1.f);
        auto p = defaultParams();
        p.spectral = 1;
        p.grain = p.prtGrain = 0;
        auto neg = p, print = p;
        neg.processingMode = kModeDevelopedDensity;
        print.processingMode = kModePrintDevelopedDensity;
        float peak = 0;
        for (int i=-48;i<=48;++i) for (int mask=1;mask<=7;++mask) {
            float x = .18f*std::exp2(i*.25f);
            float r = mask&1 ? x : 0, g = mask&2 ? x : 0, b = mask&4 ? x : 0;
            float direct[3], density[3], paired[3];
            renderPixel(stock,cal,p,r,g,b,0,0,direct);
            renderPixel(stock,cal,neg,r,g,b,0,0,density);
            auto d = decode(encode(density[0],density[1],density[2]));
            renderPixel(stock,cal,print,d.x,d.y,d.z,0,0,paired);
            for (int c=0;c<3;++c) {
                const float e = std::abs(direct[c]-paired[c]);
                assert(std::isfinite(e) && e < 1e-5f);
                peak = std::max(peak,e);
            }
        }
        std::printf("%s, max density error %.9g, max print error %.9g\n",stock.label,worst,peak);
    }
}
""")
            binary = Path(tmp, "check")
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", src, "-o", binary],
                           cwd=root, check=True)
            subprocess.run([binary], cwd=tmp, check=True)
