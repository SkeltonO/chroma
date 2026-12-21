// Proves the 8/16/32-bit path: the same scene through each depth must agree
// with the float path to within that depth's quantisation.
//
// Deliberately compares byte and short against the actual float run, not
// against a hand-written reference, so a mistake in the shared maths cannot
// cancel itself out.

#include <cstdio>
#include <cmath>
#include <vector>

#include "filmlab_core.h"

static const int W = 33, H = 17;   // odd sizes on purpose

static void runDepth(int depth, int bytesPer, const std::vector<float> &scene,
                     const FilmStock &stock, const filmlab::Calibration &cal,
                     const filmlab::Params &params, std::vector<float> &out) {
    const int bpp = 3;
    const size_t rowBytes = (size_t)W * bpp * bytesPer;
    std::vector<char> src(rowBytes * H), dst(rowBytes * H);

    for (int y = 0; y < H; ++y) {
        char *row = src.data() + (size_t)y * rowBytes;
        for (int x = 0; x < W; ++x)
            for (int c = 0; c < 3; ++c)
                filmlab::packChan(row, x * bpp + c, depth,
                                  scene[((size_t)y * W + x) * 3 + c]);
    }

    // read back at this depth, run the per-pixel maths, then the second pass on
    // the whole frame: the display tail and its clamp live there now, and a
    // byte buffer that skipped it would clip where float does not
    std::vector<float> frame((size_t)W * H * 3);
    for (int y = 0; y < H; ++y) {
        const char *in = src.data() + (size_t)y * rowBytes;
        for (int x = 0; x < W; ++x) {
            const int i = x * bpp;
            float lin[3] = {filmlab::unpackChan(in, i, depth),
                            filmlab::unpackChan(in, i + 1, depth),
                            filmlab::unpackChan(in, i + 2, depth)};
            filmlab::srgbToLinear(lin, lin, 3);
            filmlab::foldMono(stock, lin);
            filmlab::renderPixel(stock, cal, params, lin[0], lin[1], lin[2], x, y,
                                 &frame[((size_t)y * W + x) * 3]);
        }
    }
    filmlab::finishFrame(frame, H, W, params, stock, nullptr, false);

    for (int y = 0; y < H; ++y) {
        char *outRow = dst.data() + (size_t)y * rowBytes;
        for (int x = 0; x < W; ++x)
            for (int c = 0; c < 3; ++c)
                filmlab::packChan(outRow, x * bpp + c, depth,
                                  frame[((size_t)y * W + x) * 3 + c]);
    }

    for (int y = 0; y < H; ++y) {
        const char *outRow = dst.data() + (size_t)y * rowBytes;
        for (int x = 0; x < W; ++x)
            for (int c = 0; c < 3; ++c)
                out[((size_t)y * W + x) * 3 + c] =
                    filmlab::unpackChan(outRow, x * bpp + c, depth);
    }
}

int main() {
    std::vector<float> scene((size_t)W * H * 3);
    for (int y = 0; y < H; ++y)
        for (int x = 0; x < W; ++x) {
            const size_t o = ((size_t)y * W + x) * 3;
            scene[o + 0] = (float)x / (W - 1);
            scene[o + 1] = (float)y / (H - 1);
            scene[o + 2] = 0.18f + 0.5f * (float)((x * y) % 7) / 7.0f;
        }

    const FilmStock &stock = kStocks[0];
    const filmlab::Params params = filmlab::defaultParams();
    const filmlab::Calibration cal = filmlab::calibrate(stock, params.contrast, params.push);

    const size_t n = (size_t)W * H * 3;
    std::vector<float> ref(n), got(n), sceneQ(n);

    // Compare against the float pipeline fed the SAME quantised input. That
    // isolates our conversion from the loss the format itself imposes: an 8-bit
    // buffer has already thrown the input precision away before we see it, and
    // the log curve amplifies that near black.
    runDepth(filmlab::kDepthFloat, 4, scene, stock, cal, params, ref);

    struct { int depth; int bytes; const char *name; double budget; } cases[] = {
        {filmlab::kDepthByte, 1, "byte", 1.0 / 255.0},
        {filmlab::kDepthShort, 2, "short", 1.0 / 65535.0},
        {filmlab::kDepthFloat, 4, "float", 0.0},
    };

    // Resolve expands intermediate source depths into supported OFX buffers.
    for (int bits=8; bits<=16; ++bits) {
        const int maxCode = (1 << bits)-1;
        const int depth = bits==8 ? filmlab::kDepthByte : filmlab::kDepthShort;
        for (int code=0; code<=maxCode; ++code) {
            alignas(float) char cell[4]{};
            filmlab::packChan(cell,0,depth,float(code)/maxCode);
            if (std::lround(filmlab::unpackChan(cell,0,depth)*maxCode)!=code) return 1;
        }
    }
    std::puts("8 through 16 bit source code round trips OK");
    int failures = 0;
    for (auto &c : cases) {
        for (size_t i = 0; i < n; ++i) {
            char cell[8] = {0};
            filmlab::packChan(cell, 0, c.depth, scene[i]);
            sceneQ[i] = filmlab::unpackChan(cell, 0, c.depth);
        }
        runDepth(filmlab::kDepthFloat, 4, sceneQ, stock, cal, params, ref);
        runDepth(c.depth, c.bytes, scene, stock, cal, params, got);
        double worst = 0.0;
        for (size_t i = 0; i < n; ++i) {
            const double e = std::fabs((double)got[i] - (double)ref[i]);
            if (e > worst) worst = e;
        }
        const bool ok = worst <= c.budget + 1e-9;
        std::printf("%-6s worst=%.8f budget=%.8f %s\n", c.name, worst, c.budget,
                    ok ? "ok" : "FAIL");
        if (!ok) ++failures;
    }
    return failures == 0 ? 0 : 1;
}
