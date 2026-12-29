// Standalone deterministic UHD Natural colour-stage endurance test.
#include "metal_pixel.h"
#include "filmlab_rows.h"
#include <chrono>
#include <cstdio>
#include <cstring>
#include <sys/resource.h>
int main(){
 using namespace filmlab;
 using Clock=std::chrono::steady_clock;
 const int w=3840,h=2160;
 const auto &stock=kStocks[kStockPairs[3][0]];
 auto p=defaultParams();p.naturalV1=true;p.grain=0;
 auto cal=calibrate(stock,p.contrast,p.push);
 std::vector<float> src(size_t(w)*h*3),frame(src.size()),gold;
 for(size_t i=0;i<src.size();i++) src[i]=(i*37%1021)/800.f;
 auto start=Clock::now();
 puts("frame,elapsed_s,metal_ms,peak_mib");
 for(int i=0;;i++){
  frame=src;
  auto t=Clock::now();
  if(!metalPixels(frame.data(),w,h,0,0,stock,cal,p,true,true))return 2;
  auto end=Clock::now();
  if(i==0)gold=frame;
  else if(std::memcmp(frame.data(),gold.data(),frame.size()*sizeof(float)))return 3;
  rusage usage{};getrusage(RUSAGE_SELF,&usage);
  double elapsed=std::chrono::duration<double>(end-start).count();
  printf("%d,%.6f,%.6f,%.2f\n",i,elapsed,std::chrono::duration<double,std::milli>(end-t).count(),usage.ru_maxrss/1048576.);
  if(i%100==0)fflush(stdout);
  if(elapsed>=1800)break;
 }
}
