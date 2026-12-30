"""Check separation rank through the shared buffer transforms and CPU render."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("c++"), "requires C++17")
class DyeColourContext(unittest.TestCase):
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
    for (int i=0; i<3; ++i) p.wb[i] = p.filmFilter[i] = 1;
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
