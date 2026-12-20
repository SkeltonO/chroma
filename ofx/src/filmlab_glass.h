#pragma once

#include <array>
#include <cstddef>

// Included by filmlab_ofx.cpp after the common OFX utilities and filmlab_lens.h.
//
// FilmLab Glass: an approximate virtual glass filter. Shaped refraction bends
// the image through a cone, dome, prism, reeded panel, faceted crystal, diopter
// or ripple; aperture, softness, chromatic separation, highlight lift, focus
// shift and a ghost reflection round it out. This is an original 2D optical
// approximation, not a raytraced reconstruction of any commercial product.
namespace filmlab_glass {

using Pixel = filmlab_lens::Pixel;
using Frame = filmlab_lens::Frame;

constexpr char kSource[] = kOfxImageEffectSimpleSourceClipName;

struct Settings {
    bool srgb = false;
    int shape = 0;
    float mix = 1.0f;
    float centreX = 0.0f, centreY = 0.0f;
    float rotation = 0.0f, scale = 1.0f;
    float strength = 0.0f, ior = 1.5f;
    float aperture = 22.0f, softness = 0.0f, focusShift = 0.0f;
    float aberration = 0.0f, highlightBoost = 0.0f, reflection = 0.0f;

    bool identity() const {
        return mix == 0.0f ||
            (strength == 0.0f && aberration == 0.0f && aperture >= 22.0f &&
             softness == 0.0f && focusShift == 0.0f && highlightBoost == 0.0f &&
             reflection == 0.0f);
    }
};

struct Control {
    const char *name;
    const char *label;
    float Settings::*member;
    float initial, minimum, maximum, increment;
};

constexpr Control kControls[] = {
    {"glassMix", "Glass blend", &Settings::mix, 1, 0, 1, .01f},
    {"glassCentreX", "Glass centre X", &Settings::centreX, 0, -1, 1, .01f},
    {"glassCentreY", "Glass centre Y", &Settings::centreY, 0, -1, 1, .01f},
    {"glassRotation", "Glass rotation (degrees)", &Settings::rotation, 0, -180, 180, .5f},
    {"glassScale", "Glass scale", &Settings::scale, 1, .2f, 3, .01f},
    {"glassStrength", "Refraction strength (%)", &Settings::strength, 0, 0, 30, .05f},
    {"glassIor", "Index of refraction (IOR)", &Settings::ior, 1.5f, 1, 2.5f, .01f},
    {"glassAperture", "Aperture (F-stop)", &Settings::aperture, 22, 1.4f, 22, .1f},
    {"glassSoftness", "Focus softness (%)", &Settings::softness, 0, 0, 10, .05f},
    {"glassFocusShift", "Focus shift", &Settings::focusShift, 0, -1, 1, .01f},
    {"glassAberration", "Chromatic aberration (%)", &Settings::aberration, 0, 0, 10, .05f},
    {"glassHighlightBoost", "Highlight boost", &Settings::highlightBoost, 0, 0, 2, .01f},
    {"glassReflection", "Ghost reflection", &Settings::reflection, 0, 0, 1, .01f},
};

static const std::vector<StagePreset> kPresets = {
    {"Circular Cone", {{"glassShape", 0}, {"glassStrength", 9}, {"glassIor", 1.5},
        {"glassAberration", .8}, {"glassAperture", 16}, {"glassSoftness", .2}}},
    {"Dome Magnifier", {{"glassShape", 1}, {"glassStrength", 8}, {"glassIor", 1.55},
        {"glassScale", .85}, {"glassAberration", 1}, {"glassAperture", 16}}},
    {"Prism Wedge", {{"glassShape", 2}, {"glassStrength", 10}, {"glassIor", 1.5},
        {"glassAberration", 2.5}, {"glassHighlightBoost", .15}}},
    {"Reeded Glass", {{"glassShape", 3}, {"glassStrength", 9}, {"glassIor", 1.52},
        {"glassAberration", 1.2}, {"glassSoftness", .7}, {"glassAperture", 11}}},
    {"Fluted Horizontal", {{"glassShape", 4}, {"glassStrength", 8}, {"glassIor", 1.5},
        {"glassAberration", 1}, {"glassSoftness", .6}, {"glassAperture", 11}}},
    {"Faceted Crystal", {{"glassShape", 5}, {"glassStrength", 10}, {"glassIor", 1.6},
        {"glassAberration", 2}, {"glassHighlightBoost", .4}, {"glassScale", 1.15}}},
    {"Diopter Close-Up", {{"glassShape", 6}, {"glassStrength", 11}, {"glassIor", 1.6},
        {"glassScale", .75}, {"glassAperture", 5.6}, {"glassSoftness", 1.2},
        {"glassAberration", 1.5}}},
    {"Ripple Glass", {{"glassShape", 7}, {"glassStrength", 8}, {"glassIor", 1.5},
        {"glassAberration", 1.5}, {"glassSoftness", .4}, {"glassAperture", 8}}},
    {"Dreamy Diopter", {{"glassShape", 6}, {"glassStrength", 9}, {"glassIor", 1.55},
        {"glassScale", .6}, {"glassAperture", 4}, {"glassSoftness", 2.2},
        {"glassFocusShift", .4}, {"glassAberration", 2}, {"glassHighlightBoost", .25}}},
    {"Ghost Prism", {{"glassShape", 2}, {"glassStrength", 12}, {"glassIor", 1.6},
        {"glassRotation", 25}, {"glassAberration", 4}, {"glassHighlightBoost", .3},
        {"glassReflection", .5}}},
    {"Soft Cone", {{"glassShape", 0}, {"glassStrength", 7}, {"glassIor", 1.45},
        {"glassAperture", 5.6}, {"glassSoftness", 1.8}, {"glassFocusShift", .3},
        {"glassAberration", .8}}},
    {"Tilted Facets", {{"glassShape", 5}, {"glassStrength", 9}, {"glassIor", 1.55},
        {"glassRotation", -18}, {"glassScale", 1.2}, {"glassAberration", 1.8},
        {"glassHighlightBoost", .25}}},
};

static void applyPreset(OfxImageEffectHandle instance, OfxPropertySetHandle in) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    const int selected = selectedStagePreset(set, in, "glassPreset", kPresets.size());
    if (!selected) return;
    for (const auto &control : kControls) setIfExists(set, control.name, control.initial);
    setIfExists(set, "glassShape", 0);
    if (selected > 1)
        for (const auto &[name, value] : kPresets[selected - 2].values)
            setIfExists(set, name, value);
}

static Settings readSettings(OfxImageEffectHandle instance, OfxTime time) {
    OfxParamSetHandle set = nullptr;
    gEffect->getParamSet(instance, &set);
    Settings settings;
    int encoding = 0, shape = 0;
    if (auto handle = getParam(set, "glassEncoding"))
        gParam->paramGetValueAtTime(handle, time, &encoding);
    if (auto handle = getParam(set, "glassShape"))
        gParam->paramGetValueAtTime(handle, time, &shape);
    settings.srgb = encoding == 1;
    settings.shape = std::clamp(shape, 0, 7);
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
    static const std::string label = std::string("FilmLab Glass ") + kVersion;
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
    defineStagePresets(set, "glassPreset", kPresets);
    const char *encodings[] = {"Scene-linear", "sRGB"};
    defineChoice(set, "glassEncoding", "Input and output encoding", 2, encodings);
    const char *shapes[] = {"Circular Cone", "Dome", "Prism", "Reeded Vertical",
                            "Reeded Horizontal", "Faceted", "Diopter", "Ripple"};
    defineChoice(set, "glassShape", "Glass shape", 8, shapes);
    for (const auto &control : kControls)
        defineDouble(set, control.name, control.label, control.initial,
                     control.minimum, control.maximum, control.increment);
    addPage(set, "glassShapePage", "Glass and placement", {"glassPreset", "glassEncoding",
            "glassMix", "glassShape", "glassCentreX", "glassCentreY", "glassRotation",
            "glassScale"});
    addPage(set, "glassRefractionPage", "Refraction", {"glassStrength", "glassIor",
            "glassAberration"});
    addPage(set, "glassFocusPage", "Focus and light", {"glassAperture", "glassSoftness",
            "glassFocusShift", "glassHighlightBoost", "glassReflection"});
    return kOfxStatOK;
}

static inline float luminance(const Pixel &p) {
    return 0.2126f * p[0] + 0.7152f * p[1] + 0.0722f * p[2];
}

static inline float smooth01(float t) {
    t = std::clamp(t, 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

// Bend at a normalised, rotated and scaled point. Values are in normalised
// frame units; region marks where the glass itself acts, for focus shift.
static void shapeBend(int shape, float x, float y, float &bx, float &by, float &region) {
    bx = 0.0f;
    by = 0.0f;
    region = 0.0f;
    const float r = std::hypot(x, y);
    switch (shape) {
    case 0: {  // Circular Cone
        if (r < 1.0f) {
            const float m = 1.0f - r;
            bx = x * m;
            by = y * m;
            region = smooth01((1.0f - r) / 0.08f);
        }
        break;
    }
    case 1: {  // Dome
        const float r2 = x * x + y * y;
        if (r2 < 1.0f) {
            const float m = 1.0f - r2;
            bx = x * m;
            by = y * m;
            region = smooth01((1.0f - r) / 0.08f);
        }
        break;
    }
    case 2:  // Prism
        bx = 0.5f;
        region = 1.0f;
        break;
    case 3:  // Reeded Vertical
        bx = 0.5f * std::sin(x * 6.2831853f * 3.0f);
        region = 1.0f;
        break;
    case 4:  // Reeded Horizontal
        by = 0.5f * std::sin(y * 6.2831853f * 3.0f);
        region = 1.0f;
        break;
    case 5: {  // Faceted
        const float u = (x + y) * 1.6f, v = (x - y) * 1.6f;
        const int iu = (int)std::floor(u), iv = (int)std::floor(v);
        const unsigned h = (static_cast<unsigned>(iu) * 73856093u) ^
                           (static_cast<unsigned>(iv) * 19349663u);
        const float angle = ((h & 0xffffu) / 65535.0f) * 6.2831853f;
        const float mag = 0.25f + (((h >> 16) & 0xffffu) / 65535.0f) * 0.3f;
        bx = std::cos(angle) * mag;
        by = std::sin(angle) * mag;
        region = 1.0f;
        break;
    }
    case 6: {  // Diopter
        if (r < 1.0f) {
            const float rim = 1.0f - smooth01((r - 0.94f) / 0.06f);
            bx = x * 0.55f * rim;
            by = y * 0.55f * rim;
            region = rim;
        }
        break;
    }
    case 7:  // Ripple
        bx = 0.45f * std::sin(y * 9.0f + std::sin(x * 3.0f));
        by = 0.45f * std::sin(x * 8.0f + std::sin(y * 2.5f));
        region = 1.0f;
        break;
    default:
        break;
    }
}

// Gaussian blur on straight RGB with alpha weighting so transparent edges do
// not bleed black into the refracted image. Alpha itself is left untouched.
static void blurRgb(Frame &frame, float sigma) {
    if (sigma <= 0.05f) return;
    const size_t count = frame.pixels.size();
    std::vector<float> alpha(count), alphaBlur(count), plane(count);
    for (size_t i = 0; i < count; ++i) alpha[i] = frame.pixels[i][3];
    alphaBlur = alpha;
    filmlab::blurPlane(alphaBlur, frame.height, frame.width, sigma);
    for (int c = 0; c < 3; ++c) {
        for (size_t i = 0; i < count; ++i) plane[i] = frame.pixels[i][c] * alpha[i];
        filmlab::blurPlane(plane, frame.height, frame.width, sigma);
        for (size_t i = 0; i < count; ++i)
            frame.pixels[i][c] = alphaBlur[i] > 1e-6f ? plane[i] / alphaBlur[i] : 0.0f;
    }
}

static void applyGlass(const Frame &source, Frame &out, const Settings &settings, float par) {
    out = source;
    if (settings.identity()) return;
    const int width = source.width, height = source.height;
    const size_t count = source.pixels.size();
    if (width <= 0 || height <= 0) return;

    const float aspect = par > 0.0f && std::isfinite(par) ? par : 1.0f;
    const float halfW = 0.5f * (width - 1);
    const float halfH = 0.5f * (height - 1);
    const float halfShort = std::max(0.5f, std::min(halfW * aspect, halfH));
    const float shortEdge = 2.0f * halfShort;
    const float centreX = halfW * (1.0f + settings.centreX);
    const float centreY = halfH * (1.0f + settings.centreY);
    const float angle = settings.rotation * 0.0174532925f;
    const float cs = std::cos(angle), sn = std::sin(angle);
    const float scale = std::max(0.05f, settings.scale);
    const float dispScale = (settings.strength / 100.0f) * shortEdge *
                            std::max(0.0f, settings.ior - 1.0f) / 0.5f * 0.5f;
    const float ca = settings.aberration / 100.0f;
    const bool refract = dispScale > 1e-5f;

    static thread_local std::vector<float> coverage;
    coverage.assign(count, 1.0f);
    static thread_local Frame refracted(1, 1);
    refracted = source;

    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const int i = y * width + x;
            if (!refract && settings.focusShift == 0.0f) {
                coverage[i] = 1.0f;
                continue;
            }
            const float nx = (x - centreX) * aspect / halfShort;
            const float ny = (y - centreY) / halfShort;
            const float rx = (nx * cs + ny * sn) / scale;
            const float ry = (-nx * sn + ny * cs) / scale;
            float bx = 0.0f, by = 0.0f, region = 0.0f;
            shapeBend(settings.shape, rx, ry, bx, by, region);
            coverage[i] = region;
            if (!refract) continue;
            const float bxn = (bx * cs - by * sn) * dispScale / aspect;
            const float byn = (bx * sn + by * cs) * dispScale;
            if (std::fabs(bxn) < 1e-6f && std::fabs(byn) < 1e-6f) {
                refracted.at(x, y) = source.at(x, y);
                continue;
            }
            if (ca == 0.0f) {
                refracted.at(x, y) = source.sample((float)x - bxn, (float)y - byn);
            } else {
                const Pixel red = source.sample((float)x - bxn * (1.0f + ca),
                                                (float)y - byn * (1.0f + ca));
                const Pixel green = source.sample((float)x - bxn, (float)y - byn);
                const Pixel blue = source.sample((float)x - bxn * (1.0f - ca),
                                                 (float)y - byn * (1.0f - ca));
                refracted.at(x, y) = {red[0], green[1], blue[2], green[3]};
            }
        }
    }
    out = refracted;

    const float open = std::clamp((22.0f - settings.aperture) / (22.0f - 1.4f), 0.0f, 1.0f);
    const float baseSigma = settings.softness / 100.0f * shortEdge + open * 0.025f * shortEdge;
    blurRgb(out, baseSigma);

    if (settings.focusShift != 0.0f) {
        Frame partial = out;
        const float extra = baseSigma + std::fabs(settings.focusShift) * 0.025f * shortEdge + 0.35f;
        blurRgb(partial, extra);
        for (int y = 0; y < height; ++y) {
            for (int x = 0; x < width; ++x) {
                const int i = y * width + x;
                const float w = settings.focusShift > 0.0f
                    ? settings.focusShift * (1.0f - coverage[i])
                    : -settings.focusShift * coverage[i];
                const float t = std::clamp(w, 0.0f, 1.0f);
                for (int c = 0; c < 3; ++c)
                    out.pixels[i][c] = out.pixels[i][c] * (1.0f - t) + partial.pixels[i][c] * t;
            }
        }
    }

    if (settings.highlightBoost > 0.0f) {
        for (Pixel &p : out.pixels) {
            const float lum = luminance(p);
            if (lum > 0.5f) {
                const float lift = settings.highlightBoost * (lum - 0.5f);
                for (int c = 0; c < 3; ++c)
                    p[c] += lift * (p[c] / lum);
            }
        }
    }

    if (settings.reflection > 0.0f) {
        const Frame ghost = out;
        const float tint[3] = {0.85f, 0.95f, 1.0f};
        for (int y = 0; y < height; ++y) {
            for (int x = 0; x < width; ++x) {
                Pixel &p = out.at(x, y);
                const Pixel m = ghost.sample(2.0f * centreX - x, 2.0f * centreY - y);
                const float ml = luminance(m);
                if (ml <= 0.05f) continue;
                const float w = settings.reflection * 0.25f * std::min(1.0f, (ml - 0.05f) / 0.5f);
                for (int c = 0; c < 3; ++c)
                    p[c] += w * std::max(0.0f, m[c]) * tint[c];
            }
        }
    }

    if (settings.mix < 1.0f) {
        const float mix = std::clamp(settings.mix, 0.0f, 1.0f);
        for (size_t i = 0; i < count; ++i)
            for (int c = 0; c < 3; ++c)
                out.pixels[i][c] = source.pixels[i][c] +
                                   (out.pixels[i][c] - source.pixels[i][c]) * mix;
    }
    for (size_t i = 0; i < count; ++i) out.pixels[i][3] = source.pixels[i][3];
}

static OfxStatus render(OfxImageEffectHandle instance, OfxPropertySetHandle args,
                        OfxTime time, const Settings &settings) {
    OfxImageClipHandle sourceClip = nullptr, outputClip = nullptr;
    gEffect->clipGetHandle(instance, kSource, &sourceClip, nullptr);
    gEffect->clipGetHandle(instance, kOfxImageEffectOutputClipName, &outputClip, nullptr);
    filmlab_lens::Image src, dst;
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
            if (src.premultiplied && p[3] > 0.0f)
                for (int c = 0; c < 3; ++c) p[c] /= p[3];
            if (settings.srgb) filmlab::srgbToLinear(p.data(), p.data(), 3);
        }
    }
    double sourcePAR = 1.0;
    gProp->propGetDouble(src.handle, kOfxImagePropPixelAspectRatio, 0, &sourcePAR);
    const float par = sourcePAR > 0.0 && std::isfinite(sourcePAR) ? (float)sourcePAR : 1.0f;
    applyGlass(original, result, settings, par);
    if (gEffect->abort(instance)) return kOfxStatOK;

    for (int y = window.y1; y < window.y2; ++y) {
        char *row = dst.row(y);
        const int sy = std::clamp(y - src.bounds.y1, 0, height - 1);
        for (int x = window.x1; x < window.x2; ++x) {
            const int sx = std::clamp(x - src.bounds.x1, 0, width - 1);
            Pixel p = result.at(sx, sy);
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

}  // namespace filmlab_glass

static OfxStatus entryGlass(const char *action, const void *handle, OfxPropertySetHandle in,
                            OfxPropertySetHandle out) {
    using namespace filmlab_glass;
    auto instance = (OfxImageEffectHandle)handle;
    try {
        if (std::strcmp(action, kOfxActionLoad) == 0 || std::strcmp(action, kOfxActionUnload) == 0 ||
            std::strcmp(action, kOfxActionCreateInstance) == 0 ||
            std::strcmp(action, kOfxActionDestroyInstance) == 0)
            return kOfxStatOK;
        if (std::strcmp(action, kOfxActionInstanceChanged) == 0) {
            filmlab_glass::applyPreset(instance, in);
            return kOfxStatOK;
        }
        if (std::strcmp(action, kOfxActionDescribe) == 0) return filmlab_glass::describe(instance);
        if (std::strcmp(action, kOfxImageEffectActionDescribeInContext) == 0)
            return filmlab_glass::describeInContext(instance);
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
            return filmlab_glass::render(instance, in, time, readSettings(instance, time));
    } catch (...) {
        return kOfxStatFailed;
    }
    return kOfxStatReplyDefault;
}
