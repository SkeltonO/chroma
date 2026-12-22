#pragma once

#include "filmlab_core.h"
#include <cstddef>
#include <limits>

namespace filmlab_adobe {
// The caller must negotiate straight-alpha floating point RGB with the host.
// Each pointer addresses the first logical row, even with a negative stride.
template<class Pixel>
bool renderFloat(const Pixel *input, std::ptrdiff_t inputStride, Pixel *output,
                 std::ptrdiff_t outputStride, int width, int height, const FilmStock &film,
                 const filmlab::Params &p, bool linear, float amount, float threshold, float radius) {
    using Offset = std::ptrdiff_t;
    constexpr auto limit = std::numeric_limits<Offset>::max();
    if (!input || !output || width <= 0 || height <= 0 ||
        size_t(width) > size_t(limit) / sizeof(Pixel) ||
        size_t(width) > std::vector<float>().max_size() / 3 / size_t(height)) return false;
    const Offset bytes = Offset(width) * sizeof(Pixel);
    auto valid = [&](Offset stride) {
        if (stride == -limit - 1 || stride % alignof(Pixel)) return false;
        const Offset step = stride < 0 ? -stride : stride;
        return step >= bytes && (height == 1 || step <= (limit - bytes) / (height - 1));
    };
    if (!valid(inputStride) || !valid(outputStride)) return false;
    const filmlab::Calibration cal = filmlab::calibrate(film, p.contrast, p.push);

    // whole-frame buffer, because halation needs neighbours
    std::vector<float> buf((size_t)width * height * 3);
    for (int y = 0; y < height; ++y) {
        const Pixel *row = (const Pixel *)((const char *)input + std::ptrdiff_t(y) * inputStride);
        for (int x = 0; x < width; ++x) {
            float rgb[3] = {row[x].red, row[x].green, row[x].blue};
            if (!linear) filmlab::srgbToLinear(rgb, rgb, 3);
            filmlab::foldMono(film, rgb);
            const size_t o = ((size_t)y * width + x) * 3;
            buf[o] = rgb[0];
            buf[o + 1] = rgb[1];
            buf[o + 2] = rgb[2];
        }
    }

    filmlab::halation(buf, height, width, amount, threshold, radius, film.monochrome != 0);

    std::vector<float> source(p.amount < 1.f ? buf.size() : 0);
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t i = (size_t(y) * width + x) * 3;
            float *q = buf.data() + i;
            filmlab::renderPixel(film, cal, p, q[0], q[1], q[2], x, y, q,
                                 source.empty() ? nullptr : source.data() + i);
        }
    }
    filmlab::finishFrame(buf, height, width, p, film, &source, !linear);
    for (int y = 0; y < height; ++y) {
        auto *row = (Pixel *)((char *)output + std::ptrdiff_t(y) * outputStride);
        const auto *in = (const Pixel *)((const char *)input + std::ptrdiff_t(y) * inputStride);
        for (int x = 0; x < width; ++x) {
            const float *q = buf.data() + (size_t(y) * width + x) * 3;
            row[x].red = q[0];
            row[x].green = q[1];
            row[x].blue = q[2];
            row[x].alpha = in[x].alpha;
        }
    }

    return true;
}
} // namespace filmlab_adobe
