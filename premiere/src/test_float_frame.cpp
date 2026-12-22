#include "float_frame.h"
#include <cassert>
#include <cstdio>

struct Pixel { float alpha, red, green, blue; };

int main() {
    Pixel input[8]{}, output[8]{};
    for (int i=0; i<8; ++i) {
        input[i] = {i / 8.f, .1f + i/10.f, .18f, .75f};
        output[i].alpha = -1;
    }
    auto p = filmlab::defaultParams();
    auto run = [&](const FilmStock &stock, int stride, bool linear, float halo) {
        return filmlab_adobe::renderFloat(input + 4, stride, output, 4*sizeof(Pixel),
                                          3, 2, stock, p, linear, halo, .2f, 1.f);
    };
    assert(!run(kStocks[0], 1, true, 0));
    const int stride = -4 * int(sizeof(Pixel));
    for (int mono : {0,1}) {
        int n=0;
        while (n<kStockCount && kStocks[n].monochrome!=mono) ++n;
        assert(n<kStockCount);
        const auto &stock=kStocks[n];
        for (bool linear : {false,true}) {
            assert(run(stock, stride, linear, 0));
            auto cal = filmlab::calibrate(stock, p.contrast, p.push);
            for (int y=0; y<2; ++y) for (int x=0; x<3; ++x) {
                const auto &in=input[(1-y)*4+x];
                const auto &out=output[y*4+x];
                assert(in.alpha==out.alpha);
                std::vector<float> q{in.red,in.green,in.blue};
                if (!linear) filmlab::srgbToLinear(q.data(),q.data(),3);
                filmlab::foldMono(stock,q.data());
                filmlab::renderPixel(stock,cal,p,q[0],q[1],q[2],x,y,q.data());
                filmlab::finishFrame(q,1,1,p,stock,nullptr,!linear);
                assert(std::abs(out.red-q[0])<1e-6f && std::abs(out.green-q[1])<1e-6f &&
                       std::abs(out.blue-q[2])<1e-6f);
            }
            assert(run(stock,stride,linear,.25f));
            assert(output[3].alpha==-1 && output[7].alpha==-1);
        }
    }
    puts("Float frame: colour, mono, alpha, padded and negative strides passed");
}
