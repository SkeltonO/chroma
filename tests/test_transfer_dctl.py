"""Compile generated DCTL with portable math shims and check both node paths."""
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TransferDctl(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_split_and_combined(self):
        sources = runpy.run_path(str(ROOT / "tools/transfer_dctl.py"))["sources"]
        code = r"""
#include "filmlab_core.h"
#include <cassert>
#include <cstdio>
#define __DEVICE__
#define DEFINE_UI_PARAMS(name,label,type,initial,lo,hi,step) float name=initial;
#define _expf expf
#define _logf logf
#define _exp2f exp2f
#define _log2f log2f
#define _fmaxf fmaxf
#define _fminf fminf
struct float3 {float x,y,z;};
float3 make_float3(float x,float y,float z){return {x,y,z};}
"""
        for name, source in sources():
            code += f"namespace {Path(name).stem} {{\n{source}\n}}\n"
        code += r"""
float worst=0;
void check(float3 x,float *expected){
    float values[]={x.x,x.y,x.z};
    for(int c=0;c<3;++c){
        float error=fabsf(values[c]-expected[c]);
        assert(error<1e-5f);
        worst=fmaxf(worst,error);
    }
}
int main(){
"""
        for process in ("III", "IV"):
            code += f"""
{{
    namespace C=Transfer_{process}_Combined;
    namespace N=Transfer_{process}_Negative;
    namespace P=Transfer_{process}_Print;
    const bool two={"true" if process == "III" else "false"};
"""
            code += r"""
    filmlab::Params p{};
    for(int variant=0;variant<2;++variant){
        if(variant){
            C::FL_RED=N::FL_RED=.7f;
            C::FL_GREEN=N::FL_GREEN=-.2f;
            C::FL_CONTRAST=N::FL_CONTRAST=1.3f;
            C::FL_DENSITY=P::FL_DENSITY=.12f;
            C::FL_CHROMA=P::FL_CHROMA=1.4f;
"""
            if process == "IV":
                code += "C::FL_BLUE=N::FL_BLUE=.4f;"
            code += r"""
        }
        p.transferDensity=C::FL_DENSITY;
        p.transferChroma=C::FL_CHROMA;
        for(float r:{-.04f,0.f,.18f,1.f,8.f})
        for(float g:{0.f,.18f,.5f,2.f})
        for(float b:{0.f,.18f,1.f,4.f}){
            float v[]={r,g,b};
            chroma::developRecords(v,two,C::FL_CONTRAST,exp2f(C::FL_RED),
                exp2f(C::FL_GREEN),exp2f(variant?.4f:0.f));
            auto n=N::transform(1,1,0,0,r,g,b);
            check(n,v);
            chroma::printRecords(v,two);
            filmlab::timeTransfer(v,p);
            check(P::transform(1,1,0,0,n.x,n.y,n.z),v);
            check(C::transform(1,1,0,0,r,g,b),v);
        }
    }
}
"""
        code += 'printf("Transfer DCTL max error %.9g\\n", worst); }'
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "transfer"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=code, text=True, cwd=ROOT, check=True)
            subprocess.run([exe], check=True)
