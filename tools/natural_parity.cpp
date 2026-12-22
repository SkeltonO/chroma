// Emit float32 RGB for comparison against saved Python SDR renders.
#include "filmlab_core.h"
#include <cstdio>
int main() {
    using namespace filmlab;
    const auto &stock = kStocks[kStockPairs[3][0]];
    auto p = defaultParams();
    p.naturalV1 = 1;
    p.grain = 0;
    const auto cal = calibrate(stock,p.contrast,p.push);
    float rgb[3];
    while (fread(rgb,sizeof(float),3,stdin)==3) {
        renderPixel(stock,cal,p,rgb[0],rgb[1],rgb[2],0,0,rgb);
        projectPixel(rgb,p);
        linearToSrgb(rgb,rgb,3);
        if (fwrite(rgb,sizeof(float),3,stdout)!=3) return 1;
    }
    return ferror(stdin) ? 1 : 0;
}
