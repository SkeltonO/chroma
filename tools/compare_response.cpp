// DWG/Intermediate chart to Rec.709 gamma 2.4. Texture disabled on both paths.
#include "filmlab_core.h"
#include <cstdio>
int main() {
    using namespace filmlab;
    std::puts("stock,natural,contrast,expansion,grey18,white90,mean_rgb_span,split_max_error");
    for (int index : {2,3}) for (int natural : {0,1}) for (float contrast : {1.f,1.08f}) for (int expanded : {0,1}) {
        const auto &stock = kStocks[kStockPairs[index][0]];
        auto p = defaultParams();
        p.naturalV1 = natural;
        p.contrast = contrast;
        p.midtoneExpansion = expanded ? .18f : 0.f;
        p.chromaExpansion = expanded ? .08f : 0.f;
        auto cal = calibrate(stock, contrast, 0.f);
        auto neg = p, print = p;
        neg.processingMode = kModeDevelopedDensity;
        print.processingMode = kModePrintDevelopedDensity;
        float peak = 0, grey = 0, white = 0, chroma = 0;
        int count = 0;
        const float levels[] = {-.05f,0.f,.02f,.09f,.18f,.36f,.9f,1.8f,4.f};
        for (float r:levels) for (float g:levels) for (float b:levels) {
            float rgb[3], density[3], split[3];
            float source[] = {r,g,b}, dwg[3], lin[3];
            encodeTimeline(source,dwg,4);
            decodeCameraSpace(dwg,lin,5,natural);
            renderPixel(stock,cal,p,lin[0],lin[1],lin[2],0,0,rgb);
            renderPixel(stock,cal,neg,lin[0],lin[1],lin[2],0,0,density);
            renderPixel(stock,cal,print,density[0],density[1],density[2],0,0,split);
            for (float *pixel : {rgb,split}) {
                projectPixel(pixel,p);
                encodeTimeline(pixel,pixel,3);
            }
            for (int c=0;c<3;++c) {
                if (!std::isfinite(rgb[c]) || !std::isfinite(split[c])) return 1;
                peak = std::max(peak,std::abs(rgb[c]-split[c]));
            }
            float y = .2126f*rgb[0]+.7152f*rgb[1]+.0722f*rgb[2];
            if (r==g && g==b && r==.18f) grey = y;
            if (r==g && g==b && r==.9f) white = y;
            chroma += *std::max_element(rgb,rgb+3)-*std::min_element(rgb,rgb+3);
            ++count;
        }
        std::printf("%s,%d,%.2f,%d,%.7f,%.7f,%.7f,%.9g\n",stock.label,natural,contrast,expanded,grey,white,chroma/count,peak);
        if (peak != 0) return 2;
    }
}
