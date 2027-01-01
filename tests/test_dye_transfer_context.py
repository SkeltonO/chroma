"""Check separation rank through the shared buffer transforms and CPU render."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("c++"), "requires C++17")
class DyeTransferContext(unittest.TestCase):
    def test_separation_rank_across_buffers(self):
        program = r"""
#include "colour_context.h"
#include <cassert>
using B = chroma::BufferSpace;

int main() {
    struct Case { B space; float grey; int filmInput; };
    const Case cases[] = {
        {B::Linear709, .18f, 1}, {B::SRGB, .46135613f, 0},
        {B::ACEScctAP1, .41358840f, 4}, {B::IntermediateDWG, .33604327f, 5},
        {B::ACES2065, .18f, 9}, {B::Gamma24, .48943709f, -1}
    };
    filmlab::Params p{};
    p.amount = p.contrast = 1;
    p.transferChroma = 1.0f;
    p.transferDensity = 0.0f;
    for (int i=0; i<3; ++i) p.wb[i] = p.filmFilter[i] = 1;
    // New dye transfer controls default to identity (0 or 1)
    p.recordContrast[0] = p.recordContrast[1] = p.recordContrast[2] = 1.0f;
    for (auto test : cases) {
        chroma::ColourContext ctx{test.space};
        assert(std::abs(ctx.encodedGrey()-test.grey) < 1e-5f);
        // Cross product of the two Process III capture rows, scaled to
        // keep both samples positive. Only the third record can distinguish them.
        const float direction[] = {.0622f, -.2878f, .4922f};
        for (int mode : {filmlab::kDyeIII, filmlab::kDyeIV}) {
            p.processingMode = mode;
            float delta = 0;
            for (float sign : {-1.f, 1.f}) {
                float v[3], input[3], out[3];
                for (int i=0; i<3; ++i)
                    v[i] = input[i] = .18f + sign * .25f * direction[i];
                ctx.encode(v);
                if (test.filmInput >= 0) {
                    float film[] = {v[0], v[1], v[2]};
                    chroma::ColourContext::decodeFilmInput(film, test.filmInput, true);
                    for (int i=0; i<3; ++i) assert(std::abs(film[i]-input[i]) < 1e-5f);
                }
                ctx.decode(v);
                for (int i=0; i<3; ++i) assert(std::abs(v[i]-input[i]) < 1e-5f);
                filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out);
                if (mode == filmlab::kDyeIII)
                    for (float c : out) assert(std::abs(c-.18f) < 1e-5f);
                delta += sign*out[2];
            }
            if (mode == filmlab::kDyeIV) assert(delta > .1f);
        }
    }
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_context"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)

    def test_advanced_controls_through_render(self):
        """Test advanced dye transfer controls work through full renderPixel path."""
        program = r"""
#include "colour_context.h"
#include "filmlab_core.h"
#include <cassert>
#include <cmath>

int main() {
    filmlab::Params p{};
    p.amount = p.contrast = 1;
    p.transferChroma = 1.0f;
    p.transferDensity = 0.0f;
    for (int i=0; i<3; ++i) p.wb[i] = p.filmFilter[i] = 1;
    p.recordContrast[0] = p.recordContrast[1] = p.recordContrast[2] = 1.0f;
    p.processingMode = filmlab::kDyeIV;  // Process IV for full 3-record test
    
    // Baseline render
    float v[3] = {0.5f, 0.2f, 0.1f};
    float out_base[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_base);
    
    // Test recordSeparation
    p.recordSeparation = 1.0f;
    float out_sep[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_sep);
    float diff = 0;
    for (int c=0; c<3; ++c) diff += std::abs(out_base[c] - out_sep[c]);
    assert(diff > 1e-4f);
    p.recordSeparation = 0.0f;
    
    // Test recordContrast
    p.recordContrast[0] = 2.0f;
    float out_rc[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_rc);
    diff = 0;
    for (int c=0; c<3; ++c) diff += std::abs(out_base[c] - out_rc[c]);
    assert(diff > 1e-4f);
    p.recordContrast[0] = 1.0f;
    
    // Test dyePurity
    p.dyePurity = 1.0f;
    float out_pur[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_pur);
    diff = 0;
    for (int c=0; c<3; ++c) diff += std::abs(out_base[c] - out_pur[c]);
    assert(diff > 1e-4f);
    p.dyePurity = 0.0f;
    
    // Test densitySaturation
    p.densitySaturation = 1.0f;
    float out_ds[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_ds);
    diff = 0;
    for (int c=0; c<3; ++c) diff += std::abs(out_base[c] - out_ds[c]);
    assert(diff > 1e-5f);
    p.densitySaturation = 0.0f;
    
    // Test shadowSeparation
    p.shadowSeparation = 1.0f;
    float v_shadow[3] = {0.02f, 0.01f, 0.005f};
    float out_ss[3];
    filmlab::renderPixel({}, {}, p, v_shadow[0], v_shadow[1], v_shadow[2], 0, 0, out_ss);
    float out_ss0[3];
    p.shadowSeparation = 0.0f;
    filmlab::renderPixel({}, {}, p, v_shadow[0], v_shadow[1], v_shadow[2], 0, 0, out_ss0);
    diff = 0;
    for (int c=0; c<3; ++c) diff += std::abs(out_ss[c] - out_ss0[c]);
    assert(diff > 1e-5f);
    p.shadowSeparation = 0.0f;
    
    // Test highlightCompression
    p.highlightCompression = 1.0f;
    float v_high[3] = {5.0f, 3.0f, 1.0f};
    float out_hc[3];
    filmlab::renderPixel({}, {}, p, v_high[0], v_high[1], v_high[2], 0, 0, out_hc);
    float out_hc0[3];
    p.highlightCompression = 0.0f;
    filmlab::renderPixel({}, {}, p, v_high[0], v_high[1], v_high[2], 0, 0, out_hc0);
    diff = 0;
    for (int c=0; c<3; ++c) diff += std::abs(out_hc[c] - out_hc0[c]);
    assert(diff > 1e-5f);
    p.highlightCompression = 0.0f;
    
    // Test neutralLock
    p.neutralLock = 1.0f;
    float out_nl[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_nl);
    // With full neutral lock, output should be neutral
    for (float c : out_nl) assert(std::abs(c - out_nl[0]) < 1e-5f);
    p.neutralLock = 0.0f;
    
    // Test printDensityTrim
    p.printDensityTrim[0] = 0.5f;
    float out_pt[3];
    filmlab::renderPixel({}, {}, p, v[0], v[1], v[2], 0, 0, out_pt);
    assert(out_pt[0] < out_base[0]);  // Red channel darker
    assert(std::abs(out_pt[1] - out_base[1]) < 1e-5f);
    assert(std::abs(out_pt[2] - out_base[2]) < 1e-5f);
    p.printDensityTrim[0] = 0.0f;
    
    // Test gamutContain
    p.gamutContain = 1.0f;
    float v_extreme[3] = {100.0f, 0.001f, 0.001f};
    float out_gc[3];
    filmlab::renderPixel({}, {}, p, v_extreme[0], v_extreme[1], v_extreme[2], 0, 0, out_gc);
    for (float c : out_gc) assert(std::isfinite(c) && c >= 0);
    p.gamutContain = 0.0f;
    
    // Neutral preservation with all controls
    p.recordSeparation = 1.0f;
    p.recordContrast[0] = p.recordContrast[1] = p.recordContrast[2] = 2.0f;
    p.dyePurity = 1.0f;
    p.densitySaturation = 1.0f;
    p.shadowSeparation = 1.0f;
    p.highlightCompression = 1.0f;
    p.neutralLock = 1.0f;
    p.printDensityTrim[0] = p.printDensityTrim[1] = p.printDensityTrim[2] = 0.5f;
    p.gamutContain = 1.0f;
    float v_neut[3] = {0.18f, 0.18f, 0.18f};
    float out_neut[3];
    filmlab::renderPixel({}, {}, p, v_neut[0], v_neut[1], v_neut[2], 0, 0, out_neut);
    for (float c : out_neut) assert(std::abs(c - 0.18f) < 1e-5f);
}
"""
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "dye_adv_render"
            subprocess.run(["c++", "-std=c++17", "-O2", "-Iofx/src", "-x", "c++",
                            "-", "-o", exe], input=program, text=True, cwd=root, check=True)
            subprocess.run([exe], check=True)
