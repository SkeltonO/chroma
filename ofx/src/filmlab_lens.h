#pragma once

#include <array>
#include <cstddef>

// Included by filmlab_ofx.cpp after the common OFX utilities.
namespace filmlab_lens {

constexpr char kSource[] = kOfxImageEffectSimpleSourceClipName;

struct Settings {
    bool srgb = false;
    float mix = 1.0f;
    float centreX = 0.0f, centreY = 0.0f;
    float zoom = 1.0f;
    float distortion = 0.0f, outerDistortion = 0.0f, aberration = 0.0f;
    float vignette = 0.0f, castRed = 0.0f, castBlue = 0.0f;
    float coma = 0.0f, bokeh = 0.0f, swirl = 0.0f;
    float fringe = 0.0f, fringeThreshold = 0.55f, fringeRadius = 0.25f, fringeTint = 1.0f;
    float contrastLow = 0.0f, contrastMid = 0.0f, contrastHigh = 0.0f;
    float bloom = 0.0f, bloomThreshold = 1.0f, bloomRadius = 1.0f;

    bool identity() const {
        return mix == 0.0f ||
            (zoom == 1.0f && distortion == 0.0f && outerDistortion == 0.0f &&
             aberration == 0.0f && vignette == 0.0f && castRed == 0.0f && castBlue == 0.0f &&
             coma == 0.0f && bokeh == 0.0f && fringe == 0.0f && bloom == 0.0f &&
             contrastLow == 0.0f && contrastMid == 0.0f && contrastHigh == 0.0f);
    }
};

struct Control {
    const char *name;
    const char *label;
    float Settings::*member;
    float initial, minimum, maximum, increment;
};

constexpr Control kControls[] = {
    {"lensMix", "Lens blend", &Settings::mix, 1, 0, 1, .01f},
    {"lensCentreX", "Optical centre X", &Settings::centreX, 0, -1, 1, .01f},
    {"lensCentreY", "Optical centre Y", &Settings::centreY, 0, -1, 1, .01f},
    {"lensZoom", "Frame scale", &Settings::zoom, 1, .5f, 2, .01f},
    {"lensDistortion", "Radial distortion", &Settings::distortion, 0, -.5f, .5f, .01f},
    {"lensOuterDistortion", "Outer distortion", &Settings::outerDistortion, 0, -.5f, .5f, .01f},
    {"lensAberration", "Lateral colour separation (%)", &Settings::aberration, 0, -2, 2, .01f},
    {"lensVignette", "Edge exposure (stops)", &Settings::vignette, 0, -4, 2, .05f},
    {"lensCastRed", "Edge red (stops)", &Settings::castRed, 0, -1, 1, .01f},
    {"lensCastBlue", "Edge blue (stops)", &Settings::castBlue, 0, -1, 1, .01f},
    {"lensComa", "Highlight coma (%)", &Settings::coma, 0, 0, 2, .01f},
    {"lensBokeh", "Edge bokeh radius (%)", &Settings::bokeh, 0, 0, 3, .01f},
    {"lensSwirl", "Bokeh swirl", &Settings::swirl, 0, -1, 1, .01f},
    {"lensFringe", "Highlight fringe amount", &Settings::fringe, 0, 0, 1, .01f},
    {"lensFringeThreshold", "Fringe threshold (linear)", &Settings::fringeThreshold, .55f, 0, 8, .05f},
    {"lensFringeRadius", "Fringe radius (%)", &Settings::fringeRadius, .25f, .05f, 2, .05f},
    {"lensFringeTint", "Fringe tint (green to magenta)", &Settings::fringeTint, 1, -1, 1, .01f},
    {"lensContrastLow", "Low-frequency contrast", &Settings::contrastLow, 0, -1, 1, .01f},
    {"lensContrastMid", "Mid-frequency contrast", &Settings::contrastMid, 0, -1, 1, .01f},
    {"lensContrastHigh", "High-frequency contrast", &Settings::contrastHigh, 0, -1, 1, .01f},
    {"lensBloom", "Bloom amount", &Settings::bloom, 0, 0, 1, .01f},
    {"lensBloomThreshold", "Bloom threshold (linear)", &Settings::bloomThreshold, 1, 0, 8, .05f},
    {"lensBloomRadius", "Bloom radius (%)", &Settings::bloomRadius, 1, .05f, 5, .05f},
};

static const std::vector<StagePreset> kPresets = {
    {"LensNode - Vintage Spherical", {{"lensDistortion", -.08}, {"lensVignette", -.55},
        {"lensAberration", .22}, {"lensComa", .23}, {"lensBokeh", .35}}},
    {"LensNode - Swirled Edges", {{"lensVignette", -.8}, {"lensBokeh", 1.1},
        {"lensSwirl", .65}, {"lensContrastHigh", -.15}}},
    {"Scatter - Soft Highlight Diffusion", {{"lensBloom", .28}, {"lensBloomThreshold", .5},
        {"lensBloomRadius", 1.5}, {"lensContrastHigh", -.12}}},
    {"SpektraFilm - Warm Glass", {{"lensBloom", .13}, {"lensCastRed", .09},
        {"lensCastBlue", -.06}, {"lensVignette", -.27}}},
    {"Mirage - Refracted Edges", {{"lensDistortion", .14}, {"lensOuterDistortion", -.12},
        {"lensAberration", .5}, {"lensFringe", .16}}},
};

static void applyPreset(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    const int selected = selectedStagePreset(set, in, "lensPreset", kPresets.size());
    if (!selected) return;
    for (const auto &control : kControls) setIfExists(set, control.name, control.initial);
    if (selected > 1)
        for (const auto &[name, value] : kPresets[selected - 2].values) setIfExists(set, name, value);
}

static Settings readSettings(OfxImageEffectHandle instance, OfxTime time) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    Settings settings;
    int encoding = 0;
    if (auto handle = getParam(set, "lensEncoding"))
        gParam->paramGetValueAtTime(handle, time, &encoding);
    settings.srgb = encoding == 1;
    for (const auto &control : kControls) {
        double value = control.initial;
        if (auto handle = getParam(set, control.name))
            gParam->paramGetValueAtTime(handle, time, &value);
        if (std::isfinite(value))
            settings.*(control.member) = std::clamp((float)value, control.minimum, control.maximum);
    }
    return settings;
}

static OfxStatus describe(OfxImageEffectHandle instance) {
    OfxPropertySetHandle props = nullptr;
    gEffect->getPropertySet(instance, &props);
    static const std::string label = std::string("FilmLab Lens ") + kVersion;
    gProp->propSetString(props, kOfxPropLabel, 0, label.c_str());
    gProp->propSetString(props, kOfxImageEffectPluginPropGrouping, 0, "FilmLab");
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 0, kOfxImageEffectContextFilter);
    gProp->propSetString(props, kOfxImageEffectPropSupportedContexts, 1, kOfxImageEffectContextGeneral);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 0, kOfxBitDepthFloat);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 1, kOfxBitDepthShort);
    gProp->propSetString(props, kOfxImageEffectPropSupportedPixelDepths, 2, kOfxBitDepthByte);
    gProp->propSetString(props, kOfxImageEffectPluginRenderThreadSafety, 0, kOfxImageEffectRenderFullySafe);
    gProp->propSetInt(props, kOfxImageEffectPropSupportsTiles, 0, 0);
    gProp->propSetInt(props, kOfxImageEffectPluginPropHostFrameThreading, 0, 0);
    return kOfxStatOK;
}

static OfxStatus describeInContext(OfxImageEffectHandle instance) {
    for (const char *name : {kSource, kOfxImageEffectOutputClipName}) {
        OfxPropertySetHandle props = nullptr;
        gEffect->clipDefine(instance, name, &props);
        gProp->propSetString(props, kOfxImageEffectPropSupportedComponents, 0, kOfxImageComponentRGBA);
        gProp->propSetString(props, kOfxImageEffectPropSupportedComponents, 1, kOfxImageComponentRGB);
        gProp->propSetInt(props, kOfxImageEffectPropSupportsTiles, 0, 0);
    }
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    defineStagePresets(set, "lensPreset", kPresets);
    const char *encodings[] = {"Scene-linear", "sRGB"};
    defineChoice(set, "lensEncoding", "Input and output encoding", 2, encodings);
    for (const auto &control : kControls)
        defineDouble(set, control.name, control.label, control.initial,
                     control.minimum, control.maximum, control.increment);
    addPage(set, "lensGeometry", "Geometry", {"lensPreset", "lensEncoding", "lensMix", "lensCentreX",
            "lensCentreY", "lensZoom", "lensDistortion", "lensOuterDistortion"});
    addPage(set, "lensGlass", "Glass", {"lensAberration", "lensVignette", "lensCastRed",
            "lensCastBlue", "lensComa", "lensBokeh", "lensSwirl"});
    addPage(set, "lensLight", "Scattered light", {"lensFringe", "lensFringeThreshold",
            "lensFringeRadius", "lensFringeTint", "lensBloom", "lensBloomThreshold", "lensBloomRadius"});
    addPage(set, "lensContrast", "Optical contrast", {"lensContrastLow", "lensContrastMid",
            "lensContrastHigh"});
    return kOfxStatOK;
}

struct Image {
    OfxPropertySetHandle handle = nullptr;
    char *data = nullptr;
    OfxRectI bounds{};
    int stride = 0, channels = 0, depth = 0;
    bool premultiplied = false, opaque = false;

    Image() = default;
    Image(const Image &) = delete;
    Image &operator=(const Image &) = delete;

    ~Image() {
        if (handle) gEffect->clipReleaseImage(handle);
    }

    bool load(OfxImageClipHandle clip, OfxTime time) {
        if (gEffect->clipGetImage(clip, time, nullptr, &handle) != kOfxStatOK || !handle)
            return false;
        void *pixels = nullptr;
        if (gProp->propGetPointer(handle, kOfxImagePropData, 0, &pixels) != kOfxStatOK ||
            gProp->propGetInt(handle, kOfxImagePropRowBytes, 0, &stride) != kOfxStatOK ||
            gProp->propGetIntN(handle, kOfxImagePropBounds, 4, &bounds.x1) != kOfxStatOK)
            return false;
        data = static_cast<char *>(pixels);
        channels = channelsOf(handle);
        depth = depthOf(handle);
        char *alphaMode = nullptr;
        gProp->propGetString(handle, kOfxImageEffectPropPreMultiplication, 0, &alphaMode);
        premultiplied = alphaMode && std::strcmp(alphaMode, kOfxImagePreMultiplied) == 0;
        opaque = channels == 3 || (alphaMode && std::strcmp(alphaMode, kOfxImageOpaque) == 0);
        if (!data || depth <= 0 || channels < 3 || bounds.x1 >= bounds.x2 || bounds.y1 >= bounds.y2)
            return false;
        const long long rowBytes = (long long)(bounds.x2 - bounds.x1) * channels * depth;
        return stride > 0 && (long long)stride >= rowBytes;
    }

    char *row(int y) const {
        return data + std::ptrdiff_t(y - bounds.y1) * stride;
    }

    int index(int x) const {
        return (x - bounds.x1) * channels;
    }
};

using Pixel = std::array<float, 4>;

static Pixel interpolate(const Pixel &a, const Pixel &b, float t) {
    return {a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]),
            a[2] + t * (b[2] - a[2]), a[3] + t * (b[3] - a[3])};
}

struct Frame {
    int width, height;
    std::vector<Pixel> pixels;

    Frame(int w, int h) : width(w), height(h), pixels((size_t)w * h) {}

    const Pixel &at(int x, int y) const { return pixels[(size_t)y * width + x]; }
    Pixel &at(int x, int y) { return pixels[(size_t)y * width + x]; }

    Pixel sample(float x, float y) const {
        x = std::clamp(x, 0.0f, float(width - 1));
        y = std::clamp(y, 0.0f, float(height - 1));
        const int x0 = (int)x, y0 = (int)y;
        const int x1 = std::min(x0 + 1, width - 1), y1 = std::min(y0 + 1, height - 1);
        return interpolate(interpolate(at(x0, y0), at(x1, y0), x - x0),
                           interpolate(at(x0, y1), at(x1, y1), x - x0), y - y0);
    }
};

static float luminance(const Pixel &p) {
    return 0.2126f * p[0] + 0.7152f * p[1] + 0.0722f * p[2];
}

static void applyOpticalContrast(Frame &frame, const Settings &settings, float shortEdge,
                                 bool opaque) {
    const float low = settings.contrastLow, mid = settings.contrastMid, high = settings.contrastHigh;
    if (low == 0.0f && mid == 0.0f && high == 0.0f) return;

    // Differencing the three successive low-pass scales removes the DC
    // component, so a flat field stays at its original exposure for every gain.
    // Combining the weights before filtering also lets us skip unused scales.
    const float scale = shortEdge / 1080.0f;
    const struct Band { float gain, sigma; } bands[] = {
        {mid - high, 0.7f}, {low - mid, 2.2f}, {-low, 6.0f},
    };
    const size_t count = frame.pixels.size();
    std::vector<float> light(count), correction(count);
    for (size_t i = 0; i < count; ++i) {
        const Pixel &p = frame.pixels[i];
        light[i] = luminance(p);
        correction[i] = high * light[i];
    }
    std::vector<float> blurred, alpha;
    for (const auto &band : bands) {
        if (band.gain == 0.0f) continue;
        const float sigma = std::max(0.35f, band.sigma * scale);
        blurred = light;
        filmlab::blurPlane(blurred, frame.height, frame.width, sigma);
        if (!opaque) {
            alpha.resize(count);
            for (size_t i = 0; i < count; ++i) alpha[i] = frame.pixels[i][3];
            filmlab::blurPlane(alpha, frame.height, frame.width, sigma);
            for (size_t i = 0; i < count; ++i)
                blurred[i] = alpha[i] > 1e-6f
                    ? blurred[i] / alpha[i] * frame.pixels[i][3] : light[i];
        }
        for (size_t i = 0; i < count; ++i)
            correction[i] += band.gain * blurred[i];
    }
    for (size_t i = 0; i < count; ++i) {
        Pixel &p = frame.pixels[i];
        if (light[i] > 1e-6f) {
            const float ratio = std::max(0.0f, 1.0f + correction[i] / light[i]);
            for (int c = 0; c < 3; ++c) p[c] *= ratio;
        } else {
            for (int c = 0; c < 3; ++c) p[c] += correction[i];
        }
    }
}

static void applyHighlightFringe(Frame &frame, const Settings &settings, float pixelUnit) {
    if (settings.fringe == 0.0f) return;

    // Scatter only the part of the linear signal above threshold. Subtract
    // the local highlight so a flat bright area does not acquire a cast.
    const auto highlight = [&](const Pixel &p) {
        return std::max(0.0f, luminance(p) - settings.fringeThreshold * p[3]);
    };
    const size_t count = frame.pixels.size();
    std::vector<float> spill(count);
    for (size_t i = 0; i < count; ++i) spill[i] = highlight(frame.pixels[i]);
    const float sigma = std::max(0.35f, settings.fringeRadius * pixelUnit / 2.0f);
    filmlab::blurPlane(spill, frame.height, frame.width, sigma);

    const float magenta = 0.5f * (1.0f + settings.fringeTint);
    const float green = 1.0f - magenta;
    for (size_t i = 0; i < count; ++i) {
        Pixel &p = frame.pixels[i];
        const float fringe = settings.fringe * std::max(0.0f, spill[i] - highlight(p)) * p[3];
        p[0] += fringe * magenta;
        p[1] += fringe * green;
        p[2] += fringe * magenta;
    }
}

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle args,
                        OfxTime time, const Settings &settings) {
    OfxImageClipHandle sourceClip = nullptr, outputClip = nullptr;
    gEffect->clipGetHandle(instance, kSource, &sourceClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &outputClip, nullptr);
    Image src, dst;
    if (!sourceClip || !outputClip || !src.load(sourceClip, time) || !dst.load(outputClip, time))
        return gEffect->abort(instance) ? kOfxStatOK : kOfxStatFailed;
    OfxRectI window{};
    if (gProp->propGetIntN(args, kOfxImageEffectPropRenderWindow, 4, &window.x1) != kOfxStatOK)
        return kOfxStatFailed;
    window.x1 = std::max(window.x1, dst.bounds.x1);
    window.y1 = std::max(window.y1, dst.bounds.y1);
    window.x2 = std::min(window.x2, dst.bounds.x2);
    window.y2 = std::min(window.y2, dst.bounds.y2);
    if (window.x2 <= window.x1 || window.y2 <= window.y1) return kOfxStatOK;
    const long long windowPixels = (long long)(window.x2 - window.x1) * (window.y2 - window.y1);
    if (windowPixels > 100000000LL) return kOfxStatErrMemory;

    if (settings.identity() && src.premultiplied == dst.premultiplied) {
        for (int y = window.y1; y < window.y2; ++y) {
            for (int x = window.x1; x < window.x2; ++x) {
                const char *input = src.row(std::clamp(y, src.bounds.y1, src.bounds.y2 - 1));
                const int from = src.index(std::clamp(x, src.bounds.x1, src.bounds.x2 - 1));
                char *output = dst.row(y);
                const int to = dst.index(x);
                for (int c = 0; c < 3; ++c)
                    writeChan(output, to + c, dst.depth, readChan(input, from + c, src.depth));
                if (dst.channels == 4)
                    writeChan(output, to + 3, dst.depth, src.opaque ? 1.0f : readChan(input, from + 3, src.depth));
            }
        }
        return kOfxStatOK;
    }

    const int width = src.bounds.x2 - src.bounds.x1, height = src.bounds.y2 - src.bounds.y1;
    Frame original(width, height), result(width, height);
    for (int y = 0; y < height; ++y) {
        if (gEffect->abort(instance)) return kOfxStatOK;
        const char *row = src.row(y + src.bounds.y1);
        for (int x = 0; x < width; ++x) {
            const int index = x * src.channels;
            Pixel &p = original.at(x, y);
            p[3] = src.opaque ? 1.0f : readChan(row, index + 3, src.depth);
            for (int c = 0; c < 3; ++c)
                p[c] = readChan(row, index + c, src.depth);
            if (src.premultiplied && !settings.srgb)
                continue;
            if (src.premultiplied && p[3] > 0.0f)
                for (int c = 0; c < 3; ++c) p[c] /= p[3];
            if (settings.srgb) filmlab::srgbToLinear(p.data(), p.data(), 3);
            for (int c = 0; c < 3; ++c) p[c] *= p[3];
        }
    }

    double sourcePAR = 1.0;
    gProp->propGetDouble(src.handle, kOfxImagePropPixelAspectRatio, 0, &sourcePAR);
    const float par = sourcePAR > 0.0 && std::isfinite(sourcePAR) ? (float)sourcePAR : 1.0f;
    const float halfW = 0.5f * (width - 1), halfH = 0.5f * (height - 1);
    const float halfDiagonal = std::max(1.0f, std::hypot(halfW * par, halfH));
    const float centreX = halfW * (1.0f + settings.centreX);
    const float centreY = halfH * (1.0f + settings.centreY);
    const float pixelUnit = std::min(width * par, (float)height) / 100.0f;

    for (int y = 0; y < height; ++y) {
        if (gEffect->abort(instance)) return kOfxStatOK;
        for (int x = 0; x < width; ++x) {
            const float dx = x - centreX, dy = y - centreY;
            const float r2 = (dx * dx * par * par + dy * dy) / (halfDiagonal * halfDiagonal);
            const float field = std::min(r2, 1.0f);
            const float scale = (1.0f + r2 * (settings.distortion + settings.outerDistortion * r2)) /
                                settings.zoom;
            const float sx = centreX + dx * scale, sy = centreY + dy * scale;
            const float chromaticOffset = settings.aberration * pixelUnit * field / halfDiagonal;
            auto sampleLens = [&](float sampleX, float sampleY) {
                Pixel pixel = original.sample(sampleX, sampleY);
                if (chromaticOffset != 0.0f) {
                    const auto red = original.sample(sampleX + dx * chromaticOffset, sampleY + dy * chromaticOffset);
                    const auto blue = original.sample(sampleX - dx * chromaticOffset, sampleY - dy * chromaticOffset);
                    if (red[3] > 0.0f) pixel[0] = red[0] / red[3] * pixel[3];
                    if (blue[3] > 0.0f) pixel[2] = blue[2] / blue[3] * pixel[3];
                }
                return pixel;
            };
            Pixel pixel = sampleLens(sx, sy);

            if (settings.bokeh > 0.0f && field > 0.0f) {
                const float radius = pixelUnit * settings.bokeh * field;
                const float angle = std::atan2(dy, dx * par);
                const float rx = std::cos(angle), ry = std::sin(angle);
                const float radial = radius * (1.0f - settings.swirl * 0.65f * field);
                const float tangent = radius * (1.0f + settings.swirl * 0.65f * field);
                Pixel sum = pixel;
                for (int tap = 0; tap < 8; ++tap) {
                    const float theta = tap * 0.7853981634f;
                    const float u = radial * std::cos(theta), v = tangent * std::sin(theta);
                    const auto sample = sampleLens(sx + (u * rx - v * ry) / par,
                                                   sy + u * ry + v * rx);
                    for (int c = 0; c < 4; ++c) sum[c] += sample[c];
                }
                for (int c = 0; c < 4; ++c) pixel[c] = sum[c] / 9.0f;
            }

            if (settings.coma > 0.0f && field > 0.0f) {
                const float offset = settings.coma * pixelUnit * field / halfDiagonal;
                for (int tap = 1; tap <= 3; ++tap) {
                    const float step = offset * tap / 3.0f;
                    const auto light = original.sample(sx - dx * step, sy - dy * step);
                    if (light[3] > 0.0f)
                        for (int c = 0; c < 3; ++c)
                            pixel[c] += std::max(0.0f, light[c] / light[3] * pixel[3] - pixel[c]) *
                                        field * 0.18f;
                }
            }

            const float edge = settings.vignette * field;
            pixel[0] *= std::exp2(edge + settings.castRed * field);
            pixel[1] *= std::exp2(edge);
            pixel[2] *= std::exp2(edge + settings.castBlue * field);
            result.at(x, y) = pixel;
        }
    }

    if (gEffect->abort(instance)) return kOfxStatOK;
    applyOpticalContrast(result, settings, pixelUnit * 100.0f, src.opaque);
    if (gEffect->abort(instance)) return kOfxStatOK;
    applyHighlightFringe(result, settings, pixelUnit);
    if (settings.bloom > 0.0f) {
        const float sigma = std::max(0.1f, settings.bloomRadius * pixelUnit / 2.0f);
        std::vector<float> plane(result.pixels.size());
        for (int c = 0; c < 3; ++c) {
            if (gEffect->abort(instance)) return kOfxStatOK;
            for (size_t i = 0; i < plane.size(); ++i) {
                const auto &p = result.pixels[i];
                plane[i] = std::max(0.0f, p[c] - settings.bloomThreshold * p[3]);
            }
            filmlab::blurPlane(plane, height, width, sigma);
            for (size_t i = 0; i < plane.size(); ++i)
                result.pixels[i][c] += settings.bloom * plane[i] * result.pixels[i][3];
        }
    }

    for (int y = window.y1; y < window.y2; ++y) {
        char *row = dst.row(y);
        const int sy = std::clamp(y - src.bounds.y1, 0, height - 1);
        for (int x = window.x1; x < window.x2; ++x) {
            const int sx = std::clamp(x - src.bounds.x1, 0, width - 1);
            Pixel p = interpolate(original.at(sx, sy), result.at(sx, sy), settings.mix);
            if (p[3] > 0.0f)
                for (int c = 0; c < 3; ++c) p[c] /= p[3];
            if (settings.srgb) filmlab::linearToSrgb(p.data(), p.data(), 3);
            if (dst.premultiplied)
                for (int c = 0; c < 3; ++c) p[c] *= p[3];
            const int to = dst.index(x);
            for (int c = 0; c < 3; ++c) writeChan(row, to + c, dst.depth, p[c]);
            if (dst.channels == 4) writeChan(row, to + 3, dst.depth, p[3]);
        }
    }
    return kOfxStatOK;
}

}  // namespace filmlab_lens

static OfxStatus entryLens(const char *action, const void *handle, OfxPropertySetHandle in,
                           OfxPropertySetHandle out) {
    using namespace filmlab_lens;
    auto instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionLoad) == 0 || std::strcmp(action, kOfxActionUnload) == 0 ||
            std::strcmp(action, kOfxActionCreateInstance) == 0 ||
            std::strcmp(action, kOfxActionDestroyInstance) == 0)
            return kOfxStatOK;
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            filmlab_lens::applyPreset(instance, in);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDescribe) == 0) return filmlab_lens::describe(instance);
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return filmlab_lens::describeInContext(instance);
        if (std::strcmp(action, kOfxImageEffectActionGetClipPreferences) == 0) {
            OfxImageClipHandle clip = nullptr;
            OfxPropertySetHandle props = nullptr;
            char *alphaMode = nullptr;
            if (gEffect->clipGetHandle(instance, kSource, &clip, &props) == kOfxStatOK &&
                gProp->propGetString(props, kOfxImageEffectPropPreMultiplication, 0, &alphaMode) == kOfxStatOK &&
                alphaMode) {
                gProp->propSetString(out, kOfxImageEffectPropPreMultiplication, 0, alphaMode);
                return kOfxStatOK;
            }
            return kOfxStatReplyDefault;
        }
        OfxTime time = 0.0;
        if (in) gProp->propGetDouble(in, kOfxPropTime, 0, &time);
        if (std::strcmp(action, kOfxImageEffectActionGetRegionsOfInterest) == 0) {
            OfxImageClipHandle clip = nullptr;
            OfxRectD rod{};
            if (gEffect->clipGetHandle(instance, kSource, &clip, nullptr) == kOfxStatOK &&
                gEffect->clipGetRegionOfDefinition(clip, time, &rod) == kOfxStatOK) {
                gProp->propSetDoubleN(out, "OfxImageClipPropRoI_Source", 4, &rod.x1);
                return kOfxStatOK;
            }
        }
        if (std::strcmp(action, kOfxImageEffectActionIsIdentity) == 0 &&
            readSettings(instance, time).identity()) {
            gProp->propSetString(out, kOfxPropName, 0, kSource);
            gProp->propSetDouble(out, kOfxPropTime, 0, time);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxImageEffectActionRender) == 0)
            return filmlab_lens::render(instance, in, time, readSettings(instance, time));
    } catch (...) {
        return kOfxStatFailed;
    }
    return kOfxStatReplyDefault;
}
