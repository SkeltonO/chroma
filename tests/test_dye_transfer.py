"""Opt-in transfer model. Compare CPU precision, never claim historical parity."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class DyeTransfer(unittest.TestCase):
    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_records(self):
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cstdio>
int main(){
    double worst=0;
    for(bool two:{false,true}){
        for(float gain:{.05f,.5f,1.f,2.f,8.f}){
            float last=0;
            for(int step=-160;step<=160;step++){
                float x=.18f*std::exp2(step/16.f);
                float v[]={x,x,x};
                chroma::dyeTransfer(v,two,gain);
                assert(v[0]+1.e-6f>=last);
                last=v[0];
                for(float c:v){
                    assert(std::abs(c-v[0])<2.e-6f);
                    if(!step)assert(std::abs(c-.18f)<1.e-6f);
                }
            }
            for(int i=0;i<360;i++)for(float level:{.001f,.18f,1.f,8.f}){
                float v[3];double ref[3];
                for(int c=0;c<3;c++){
                    v[c]=level*(.5f+.51f*std::cos((i+120*c)*.01745329252f));
                    ref[c]=v[c];
                }
                chroma::dyeTransfer(v,two,gain);
                chroma::dye_detail::transfer(ref,two,double(gain));
                for(int c=0;c<3;c++){
                    assert(v[c]>=0 && v[c]<=1);
                    worst=std::max(worst,std::abs(v[c]-ref[c]));
                }
            }
        }
        float skin[]={.49f,.24f,.14f},blue[]={0,0,1};
        chroma::dyeTransfer(skin,two,1);
        chroma::dyeTransfer(blue,two,1);
        assert(skin[0]>skin[1] && skin[1]>skin[2]);
        assert(blue[2]>blue[1] && blue[1]>blue[0]);
        if(two)assert(blue[1]>.1f);
        else assert(blue[1]<.05f);
    }
    printf("max float vs double %.9g\n",worst);
    assert(worst<1.e-5);
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)
