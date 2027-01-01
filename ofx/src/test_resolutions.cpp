// Standalone resolution sweep. Run with sh ofx/test_resolutions.sh on macOS.
#include "filmlab_ofx.cpp"
#include <chrono>
#include <cstdio>

static bool checkSize(int w, int h, bool gpu) {
    using namespace filmlab;
    const auto &stock = kStocks[kStockPairs[(w+h)%kCinemaCount][w%std::size(kPrintMenu)]];
    auto params = defaultParams();
    auto cal = calibrate(stock, params.contrast, params.push);
    size_t count = size_t(w)*h;
    if (gpu) {
        std::vector<float> rgb(count*3);
        for (size_t i=0; i<rgb.size(); ++i) rgb[i] = float(i%257)/200.f;
        if (!metalPixels(rgb.data(), w, h, -3, 7, stock, cal, params)) return false;
        for (float x : rgb) if (!std::isfinite(x)) return false;
        for (size_t i : {size_t(0), count/2, count-1}) {
            float expected[3];
            renderPixel(stock, cal, params, float((3*i)%257)/200.f, float((3*i+1)%257)/200.f,
                        float((3*i+2)%257)/200.f, int(i%w)-3, int(i/w)+7, expected);
            for (int c=0;c<3;++c)
                if (!(fabsf(expected[c]-rgb[3*i+c]) < 5e-4f)) return false;
        }
    }
    filmlab_lens::Frame source(w,h), result(1,1);
    for (size_t i=0; i<count; ++i)
        source.pixels[i] = {float(i%113)/90.f,.21f,.43f, !gpu && i%5==0 ? 0.f : 1.f};
    filmlab_diffusion::Settings s;
    s.amount=.35f; s.radius=gpu ? 8.f : 1.5f; s.emphasis=.5f; s.fine=.3f; s.veil=.1f;
    filmlab_diffusion::applyDiffusion(source,result,s);
    if (result.pixels.size()!=count) return false;
    for (size_t i=0;i<count;++i) {
        if (result.pixels[i][3]!=source.pixels[i][3]) return false;
        for (float x:result.pixels[i]) if (!std::isfinite(x)) return false;
    }
    return true;
}

// Minimal float RGBA host for the actual Lens render path, with nonzero bounds.
static bool checkLens(int width, int height) {
    static int w, h;
    static float *input, *output;
    w=width; h=height;
    const size_t n = size_t(w)*h*4;
    std::vector<float> src(n), dst(n, NAN);
    input=src.data(); output=dst.data();
    for (size_t i=0;i<n;i+=4) {
        src[i]=float(i%257)/155.f;
        src[i+1]=.32f; src[i+2]=.56f; src[i+3]=1;
    }
    static OfxImageEffectSuiteV1 fx{};
    static OfxPropertySuiteV1 prop{};
    gEffect=&fx; gProp=&prop;
    fx.clipGetHandle=[](OfxImageEffectHandle,const char *name,OfxImageClipHandle *out,OfxPropertySetHandle *) {
        *out=(OfxImageClipHandle)(!strcmp(name,filmlab_lens::kSource)?input:output);
        return kOfxStatOK;
    };
    fx.clipGetImage=[](OfxImageClipHandle clip,OfxTime,const OfxRectD *,OfxPropertySetHandle *out) {
        *out=(OfxPropertySetHandle)clip; return kOfxStatOK;
    };
    fx.abort=[](OfxImageEffectHandle){return 0;};
    fx.clipReleaseImage=[](OfxPropertySetHandle){return kOfxStatOK;};
    prop.propGetPointer=[](OfxPropertySetHandle image,const char *,int,void **out){
        *out=image;return kOfxStatOK;
    };
    prop.propGetInt=[](OfxPropertySetHandle,const char *,int,int *out){
        *out=w*4*sizeof(float);return kOfxStatOK;
    };
    prop.propGetIntN=[](OfxPropertySetHandle,const char *,int,int *out){
        out[0]=-5;out[1]=7;out[2]=w-5;out[3]=h+7;return kOfxStatOK;
    };
    prop.propGetDouble=[](OfxPropertySetHandle,const char *,int,double *out){
        *out=w==720?1.33:1.;return kOfxStatOK;
    };
    prop.propGetString=[](OfxPropertySetHandle,const char *key,int,char **out){
        *out=const_cast<char *>(!strcmp(key,kOfxImageEffectPropPixelDepth)?kOfxBitDepthFloat:
            !strcmp(key,kOfxImageEffectPropComponents)?kOfxImageComponentRGBA:kOfxImageOpaque);
        return kOfxStatOK;
    };
    filmlab_lens::Settings lens;
    lens.defocus=.2f; lens.bokeh=.4f; lens.swirl=.5f; lens.catEye=.6f;
    lens.stretch=1.4f; lens.distortion=.075f; lens.autoFit=1; lens.highlights=.4f;
    if (filmlab_lens::render(nullptr,nullptr,0,lens)!=kOfxStatOK) return false;
    for(size_t i=0;i<n;i+=4)
        if(!std::isfinite(dst[i]) || !(fabsf(dst[i+1]-.32f)<1e-5f) ||
           !(fabsf(dst[i+2]-.56f)<1e-5f) || dst[i+3]!=1) return false;
    return true;
}

int main(int argc, char **argv) {
    const bool lensOnly = argc==2 && !strcmp(argv[1],"--lens");
    if (!lensOnly) {
        // Exercise every axis length without allocating a 16K square frame.
        for (int n=65;n<=16384;++n) {
            if (!checkSize(n,1,false) || !checkSize(1,n,false)) {
                std::printf("FAIL thin frame length %d\n",n);
                return 1;
            }
        }
        std::puts("32640 thin Diffusion frames OK");
        for (int w=1;w<=64;++w) for (int h=1;h<=64;++h)
            if (!checkSize(w,h,false)) { std::printf("FAIL %dx%d\n",w,h); return 1; }
        std::puts("4096 small Diffusion frames OK");
    }
    const int sizes[][2] = {
        {1,1},{1,8192},{8192,1},{127,81},{320,240},{640,360},{640,480},{720,480},
        {720,576},{854,480},{960,540},{1024,768},{1280,720},{720,1280},{1280,960},
        {1366,768},{1440,1080},{1080,1080},{1080,1350},{1080,1920},{1920,800},
        {1920,1080},{1919,1079},{1921,1081},{1920,1200},{1998,1080},{2048,858},
        {2048,1080},{2048,1556},{2560,1080},{2560,1440},{1440,2560},{2880,1620},
        {3440,1440},{3840,1600},{3840,2160},{2160,3840},{3841,2161},{3996,2160},
        {4096,1716},{4096,2160},{4096,3112},{4608,2592},{5120,2160},{5120,2700},
        {5120,2880},{5760,3240},{6048,4032},{6144,3160},{6144,3456},{7680,4320},
        {4320,7680},{8192,4320},{8192,5464},{9216,5184},{10240,4320},
        {10240,5760},{11520,6480},{12288,5112},{12288,6480}
    };
    for (const auto &size:sizes) {
        std::printf("%dx%d ",size[0],size[1]); std::fflush(stdout);
        auto start=std::chrono::steady_clock::now();
        if (!(lensOnly ? checkLens(size[0],size[1]) : checkSize(size[0],size[1],true))) { std::puts("FAIL"); return 1; }
        std::printf("OK %.3fs\n", std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count());
    }
}
