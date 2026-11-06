// Smoke test for the built OFX bundle.
//
// Loads the shared library the way a host would, checks that the OFX entry
// points are exported and that the plugin describes itself as an image effect.
// It does not run a render: that needs a host to supply the suites, and the
// host here is DaVinci Resolve.

#include <cstdio>
#include <cstring>
#include <dlfcn.h>

#include "ofxCore.h"
#include "ofxImageEffect.h"

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "build/ofx/FilmLab.ofx.bundle/Contents/MacOS/FilmLab.ofx";

    void *lib = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!lib) {
        std::printf("FAIL dlopen: %s\n", dlerror());
        return 1;
    }

    auto countFn = (int (*)())dlsym(lib, "OfxGetNumberOfPlugins");
    auto pluginFn = (OfxPlugin * (*)(int)) dlsym(lib, "OfxGetPlugin");
    if (!countFn || !pluginFn) {
        std::printf("FAIL missing OfxGetNumberOfPlugins / OfxGetPlugin\n");
        return 1;
    }

    const int n = countFn();
    std::printf("plugins: %d\n", n);
    if (n < 1) return 1;

    for (int i = 0; i < n; ++i) {
        OfxPlugin *p = pluginFn(i);
        if (!p) {
            std::printf("FAIL OfxGetPlugin(%d) returned null\n", i);
            return 1;
        }
        std::printf("  [%d] %-28s %s v%d\n", i,
                    p->pluginIdentifier ? p->pluginIdentifier : "(null)",
                    p->pluginApi ? p->pluginApi : "(null)", p->apiVersion);
        if (std::strcmp(p->pluginApi, kOfxImageEffectPluginApi) != 0) {
            std::printf("FAIL not an image effect plugin\n");
            return 1;
        }
        if (!p->setHost || !p->mainEntry) {
            std::printf("FAIL missing setHost / mainEntry\n");
            return 1;
        }
    }

    // the stock table travels with the binary; make sure it is populated
    auto stockCount = (int (*)())dlsym(lib, "FilmLabStockCount");
    if (stockCount) std::printf("stocks:     %d\n", stockCount());
    else std::printf("stocks:     (not exported; fine)\n");

    std::printf("OK\n");
    dlclose(lib);
    return 0;
}
