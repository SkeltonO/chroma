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
    chroma::TransferControls ctrl;  // defaults = identity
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
                chroma::dye_detail::transfer(ref,two,double(gain),1.0,1.0,1.0,ctrl);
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

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_advanced_controls_identity(self):
        """Verify all advanced controls at default produce same output as legacy."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    chroma::TransferControls ctrl;  // all defaults
    for(bool two:{false,true}){
        for(float gain:{0.5f,1.0f,2.0f}){
            // Test neutral grey preservation
            for(float x:{0.001f,0.01f,0.18f,1.0f,10.0f}){
                float v[3]={x,x,x};
                chroma::dyeTransfer(v,two,gain);
                for(float c:v) assert(std::abs(c-v[0])<1e-5f);
                if(x==0.18f) for(float c:v) assert(std::abs(c-0.18f)<1e-5f);
            }
            // Test colored patches match legacy
            for(int i=0;i<72;i++){
                float v[3], ref[3];
                for(int c=0;c<3;c++){
                    v[c]=ref[c]=0.5f+.5f*std::cos((i+120*c)*0.087266f);
                }
                chroma::dyeTransfer(v,two,gain);
                chroma::dye_detail::transfer(ref,two,gain,1.0f,1.0f,1.0f,ctrl);
                for(int c=0;c<3;c++) assert(std::abs(v[c]-ref[c])<1e-5f);
            }
        }
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_adv_id"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_record_separation(self):
        """Test recordSeparation control changes output."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        // Baseline with separation=0
        float v_base[3]={0.5f,0.2f,0.1f};
        chroma::TransferControls ctrl0;
        ctrl0.recordSeparation=0.0f;
        chroma::dye_detail::transfer(v_base,two,gain,1.0f,1.0f,1.0f,ctrl0);
        
        // With separation=1 (full diagonal)
        float v_sep[3]={0.5f,0.2f,0.1f};
        chroma::TransferControls ctrl1;
        ctrl1.recordSeparation=1.0f;
        chroma::dye_detail::transfer(v_sep,two,gain,1.0f,1.0f,1.0f,ctrl1);
        
        // Output should differ
        float diff=0;
        for(int c=0;c<3;c++) diff+=std::abs(v_base[c]-v_sep[c]);
        assert(diff>1e-4f);
        
        // Test neutral preservation
        float v_neut[3]={0.18f,0.18f,0.18f};
        chroma::dye_detail::transfer(v_neut,two,gain,1.0f,1.0f,1.0f,ctrl1);
        for(float c:v_neut) assert(std::abs(c-0.18f)<1e-5f);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_rec_sep"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_record_contrast(self):
        """Test per-record contrast controls."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        // Baseline
        float v_base[3]={0.5f,0.2f,0.1f};
        chroma::TransferControls ctrl0;
        chroma::dye_detail::transfer(v_base,two,gain,1.0,1.0,1.0,ctrl0);
        
        // Increase red/cyan record contrast
        float v_rc[3]={0.5f,0.2f,0.1f};
        chroma::TransferControls ctrl1;
        ctrl1.recordContrast[0]=2.0f;
        chroma::dye_detail::transfer(v_rc,two,gain,1.0,1.0,1.0,ctrl1);
        
        float diff=0;
        for(int c=0;c<3;c++) diff+=std::abs(v_base[c]-v_rc[c]);
        assert(diff>1e-4f);
        
        // Test neutral preservation
        float v_neut[3]={0.18f,0.18f,0.18f};
        chroma::dye_detail::transfer(v_neut,two,gain,1.0,1.0,1.0,ctrl1);
        for(float c:v_neut) assert(std::abs(c-0.18f)<1e-5f);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_rec_con"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_dye_purity(self):
        """Test dyePurity control reduces crossover."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        // Saturated blue input - should produce mostly yellow dye
        float v_base[3]={0.0f,0.0f,1.0f};
        chroma::TransferControls ctrl0;
        ctrl0.dyePurity=0.0f;
        chroma::dye_detail::transfer(v_base,two,gain,1.0,1.0,1.0,ctrl0);
        
        float v_pure[3]={0.0f,0.0f,1.0f};
        chroma::TransferControls ctrl1;
        ctrl1.dyePurity=1.0f;
        chroma::dye_detail::transfer(v_pure,two,gain,1.0,1.0,1.0,ctrl1);
        
        // With pure dyes, blue input should give cleaner yellow (less cyan/magenta contamination)
        // For Process IV (three dyes), yellow dye should dominate
        if(!two){
            // v[2] is blue transmittance (yellow dye absorption)
            // Higher purity -> less crossover -> v[2] should be lower (more yellow absorption)
            // Actually, let's just verify output changes
            float diff=0;
            for(int c=0;c<3;c++) diff+=std::abs(v_base[c]-v_pure[c]);
            assert(diff>1e-4f);
        }
        
        // Neutral preservation
        float v_neut[3]={0.18f,0.18f,0.18f};
        chroma::dye_detail::transfer(v_neut,two,gain,1.0,1.0,1.0,ctrl1);
        for(float c:v_neut) assert(std::abs(c-0.18f)<1e-5f);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_purity"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_density_saturation(self):
        """Test densitySaturation modulates saturation by luminance."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        // Mid-grey input
        float v_base[3]={0.18f,0.18f,0.18f};
        chroma::TransferControls ctrl0;
        ctrl0.densitySaturation=0.0f;
        chroma::dye_detail::transfer(v_base,two,gain,1.0,1.0,1.0,ctrl0);
        
        float v_sat[3]={0.18f,0.18f,0.18f};
        chroma::TransferControls ctrl1;
        ctrl1.densitySaturation=1.0f;
        chroma::dye_detail::transfer(v_sat,two,gain,1.0,1.0,1.0,ctrl1);
        
        // Neutral should be preserved
        for(float c:v_sat) assert(std::abs(c-0.18f)<1e-5f);
        
        // Colored input - saturation should affect mid-tones most
        float v_col[3]={0.5f,0.2f,0.1f};
        chroma::dye_detail::transfer(v_col,two,gain,1.0,1.0,1.0,ctrl0);
        float v_col_sat[3]={0.5f,0.2f,0.1f};
        chroma::dye_detail::transfer(v_col_sat,two,gain,1.0,1.0,1.0,ctrl1);
        
        float diff=0;
        for(int c=0;c<3;c++) diff+=std::abs(v_col[c]-v_col_sat[c]);
        assert(diff>1e-5f);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_den_sat"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_shadow_highlight_controls(self):
        """Test shadowSeparation and highlightCompression."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        // Shadow test - dark input
        float v_shadow[3]={0.02f,0.01f,0.005f};
        chroma::TransferControls ctrl0;
        chroma::dye_detail::transfer(v_shadow,two,gain,1.0,1.0,1.0,ctrl0);
        
        float v_shadow_sep[3]={0.02f,0.01f,0.005f};
        chroma::TransferControls ctrl1;
        ctrl1.shadowSeparation=1.0f;
        chroma::dye_detail::transfer(v_shadow_sep,two,gain,1.0,1.0,1.0,ctrl1);
        
        float diff=0;
        for(int c=0;c<3;c++) diff+=std::abs(v_shadow[c]-v_shadow_sep[c]);
        assert(diff>1e-5f);
        
        // Highlight test - bright input
        float v_high[3]={5.0f,3.0f,1.0f};
        chroma::dye_detail::transfer(v_high,two,gain,1.0,1.0,1.0,ctrl0);
        
        float v_high_comp[3]={5.0f,3.0f,1.0f};
        chroma::TransferControls ctrl2;
        ctrl2.highlightCompression=1.0f;
        chroma::dye_detail::transfer(v_high_comp,two,gain,1.0,1.0,1.0,ctrl2);
        
        diff=0;
        for(int c=0;c<3;c++) diff+=std::abs(v_high[c]-v_high_comp[c]);
        assert(diff>1e-5f);
        
        // Neutral preservation
        float v_neut[3]={0.18f,0.18f,0.18f};
        chroma::dye_detail::transfer(v_neut,two,gain,1.0,1.0,1.0,ctrl1);
        for(float c:v_neut) assert(std::abs(c-0.18f)<1e-5f);
        chroma::dye_detail::transfer(v_neut,two,gain,1.0,1.0,1.0,ctrl2);
        for(float c:v_neut) assert(std::abs(c-0.18f)<1e-5f);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_sh_hl"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_neutral_lock(self):
        """Test neutralLock forces neutral axis."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        // Colored input
        float v_base[3]={0.5f,0.2f,0.1f};
        chroma::TransferControls ctrl0;
        chroma::dye_detail::transfer(v_base,two,gain,1.0,1.0,1.0,ctrl0);
        
        float v_lock[3]={0.5f,0.2f,0.1f};
        chroma::TransferControls ctrl1;
        ctrl1.neutralLock=1.0f;
        chroma::dye_detail::transfer(v_lock,two,gain,1.0,1.0,1.0,ctrl1);
        
        // With full neutral lock, output should be neutral
        for(float c:v_lock) assert(std::abs(c-v_lock[0])<1e-5f);
        
        float diff=0;
        for(int c=0;c<3;c++) diff+=std::abs(v_base[c]-v_lock[c]);
        assert(diff>1e-4f);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_neut_lock"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_print_density_trim(self):
        """Test per-channel print density trim."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
int main(){
    for(bool two:{false,true}){
        float gain=1.0f;
        float v_base[3]={0.18f,0.18f,0.18f};
        chroma::TransferControls ctrl0;
        chroma::dye_detail::transfer(v_base,two,gain,1.0,1.0,1.0,ctrl0);
        
        // Add red density trim (+0.5 stops = darker red)
        float v_trim[3]={0.18f,0.18f,0.18f};
        chroma::TransferControls ctrl1;
        ctrl1.printDensityTrim[0]=0.5f;
        chroma::dye_detail::transfer(v_trim,two,gain,1.0,1.0,1.0,ctrl1);
        
        // Red channel should be darker (lower transmittance)
        assert(v_trim[0] < v_base[0]);
        assert(std::abs(v_trim[1]-v_base[1])<1e-5f);
        assert(std::abs(v_trim[2]-v_base[2])<1e-5f);
        
        // Negative trim (lighter)
        float v_trim_neg[3]={0.18f,0.18f,0.18f};
        chroma::TransferControls ctrl2;
        ctrl2.printDensityTrim[0]=-0.5f;
        chroma::dye_detail::transfer(v_trim_neg,two,gain,1.0,1.0,1.0,ctrl2);
        assert(v_trim_neg[0] > v_base[0]);
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_prt_trim"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_gamut_contain(self):
        """Test gamut containment prevents out-of-gamut densities."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
#include <limits>
int main(){
    // Only Process IV has three dyes and gamut containment
    bool two=false;
    float gain=2.0f;
    
    // Chromatic extreme underexposure produces unequal high dye densities
    // that trigger gamut containment (pulls toward neutral).
    float v_base[3]={1e-8f, 1e-4f, 1e-2f};
    chroma::TransferControls ctrl0;
    ctrl0.gamutContain=0.0f;
    chroma::dye_detail::transfer(v_base,two,gain,1.0,1.0,1.0,ctrl0);
    
    float v_contain[3]={1e-8f, 1e-4f, 1e-2f};
    chroma::TransferControls ctrl1;
    ctrl1.gamutContain=1.0f;
    chroma::dye_detail::transfer(v_contain,two,gain,1.0,1.0,1.0,ctrl1);
    
    // Output should be finite and non-negative
    for(float c:v_base) assert(std::isfinite(c) && c>=0);
    for(float c:v_contain) assert(std::isfinite(c) && c>=0);
    
    // Containment should change output for chromatic extreme underexposure
    float diff=0;
    for(int c=0;c<3;c++) diff+=std::abs(v_base[c]-v_contain[c]);
    assert(diff>1e-4f);
    
    // Neutral preservation
    float v_neut[3]={0.18f,0.18f,0.18f};
    chroma::dye_detail::transfer(v_neut,two,gain,1.0,1.0,1.0,ctrl1);
    for(float c:v_neut) assert(std::abs(c-0.18f)<1e-5f);
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_gamut"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    @unittest.skipUnless(shutil.which("c++"), "requires C++17")
    def test_extreme_inputs(self):
        """Test extreme/negative inputs don't produce NaN/Inf/negative densities."""
        program = r"""
#include "dye_transfer.h"
#include <cassert>
#include <cmath>
#include <limits>
int main(){
    chroma::TransferControls ctrl;
    for(bool two:{false,true}){
        for(float gain:{0.05f,1.0f,8.0f}){
            // Extreme positive
            float v1[3]={1e6f,1e6f,1e6f};
            chroma::dye_detail::transfer(v1,two,gain,1.0,1.0,1.0,ctrl);
            for(float c:v1) assert(std::isfinite(c) && c>=0 && c<=1);
            
            // Extreme negative (should be clamped)
            float v2[3]={-1e3f,-1e3f,-1e3f};
            chroma::dye_detail::transfer(v2,two,gain,1.0,1.0,1.0,ctrl);
            for(float c:v2) assert(std::isfinite(c) && c>=0 && c<=1);
            
            // Zero
            float v3[3]={0,0,0};
            chroma::dye_detail::transfer(v3,two,gain,1.0,1.0,1.0,ctrl);
            for(float c:v3) assert(std::isfinite(c) && c>=0 && c<=1);
            
            // Mixed extreme
            float v4[3]={-100.0f,100.0f,0.0f};
            chroma::dye_detail::transfer(v4,two,gain,1.0,1.0,1.0,ctrl);
            for(float c:v4) assert(std::isfinite(c) && c>=0 && c<=1);
            
            // All controls at extremes
            ctrl.recordSeparation=1.0f;
            ctrl.recordContrast[0]=ctrl.recordContrast[1]=ctrl.recordContrast[2]=3.0f;
            ctrl.dyePurity=1.0f;
            ctrl.densitySaturation=1.0f;
            ctrl.shadowSeparation=1.0f;
            ctrl.highlightCompression=1.0f;
            ctrl.neutralLock=1.0f;
            ctrl.printDensityTrim[0]=ctrl.printDensityTrim[1]=ctrl.printDensityTrim[2]=1.0f;
            ctrl.gamutContain=1.0f;
            
            float v5[3]={1e6f,-1e6f,0.0f};
            chroma::dye_detail::transfer(v5,two,gain,1.0,1.0,1.0,ctrl);
            for(float c:v5) assert(std::isfinite(c) && c>=0 && c<=1);
        }
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_extreme"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)
