// Standalone colour path. Host transfers, decode, spatial stages and display I/O excluded.
#include "metal_pixel.h"
#include "filmlab_rows.h"
#include <chrono>
#include <cstdio>
#include <sys/resource.h>

int main() {
    using namespace filmlab;
    const auto &stock = kStocks[kStockPairs[3][0]];
    auto p = defaultParams();
#ifdef NATURAL_V1
    p.naturalV1 = true;
#endif
    p.grain = 0;
    auto cal = calibrate(stock, p.contrast, p.push);
    for (int w : {1920,3840,4096,6144,7680,8192}) {
        int h = w==4096 ? 2160 : w==8192 ? 4320 : w*9/16;
        std::vector<float> source(size_t(w)*h*3), reference;
        for (size_t i=0;i<source.size();++i) source[i]=(i*37%1021)/800.f;
        for (bool gpu : {false,true}) {
            std::vector<double> times;
            float peak=0;
            for (int i=-1;i<(gpu ? 20 : 2);++i) {
                auto frame=source;
                auto start=std::chrono::steady_clock::now();
                if (gpu) {
                    if (!metalPixels(frame.data(),w,h,0,0,stock,cal,p,true,true)) return 2;
                } else {
                    auto pass = [&](int first,int last){
                        for(int y=first;y<last;++y) for(int x=0;x<w;++x) {
                            float *q=&frame[(y*w+x)*3];
                            renderPixel(stock,cal,p,q[0],q[1],q[2],x,y,q);
                        }
                    }; runRows(w,h,pass);
                    finishFrame(frame,h,w,p,stock,nullptr,true);
                }
                double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
                if(i>=0) times.push_back(ms); else printf("%dx%d %s first %.3f ms\n",w,h,gpu?"Metal":"CPU",ms);
                if(i==-1 && !gpu) reference=frame;
                for(size_t j=0;j<frame.size();++j) {
                    if(!std::isfinite(frame[j])) return 3;
                    peak=std::max(peak,std::abs(frame[j]-reference[j]));
                }
            }
            std::sort(times.begin(),times.end());
            rusage usage{}; getrusage(RUSAGE_SELF,&usage);
            printf("%dx%d %s median %.3f ms p95 %.3f ms max %.3f ms peak_error %.8g process_peak %.1f MiB\n",
                   w,h,gpu?"Metal":"CPU",(times[times.size()/2-1]+times[times.size()/2])/2,times[(times.size()*95+99)/100-1],times.back(),peak,usage.ru_maxrss/1048576.);
            fflush(stdout);
            if(peak>=5e-4f) return 4;
        }
    }
}
