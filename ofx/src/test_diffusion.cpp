#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>

// Exercise the same optical-diffusion functions the OFX Diffusion factory renders.
#include "filmlab_ofx.cpp"

using filmlab_lens::Frame;
using filmlab_lens::Pixel;
using filmlab_diffusion::Settings;

static Frame uniformFrame(int width, int height, float r, float g, float b, float alpha = 1.0f) {
    Frame frame(width, height);
    for (Pixel &p : frame.pixels) p = {r, g, b, alpha};
    return frame;
}

static Frame splitFrame(int width, int height, float left, float right) {
    Frame frame(width, height);
    for (int y = 0; y < height; ++y)
        for (int x = 0; x < width; ++x) {
            const float value = x < width / 2 ? left : right;
            frame.at(x, y) = {value, value, value, 1.0f};
        }
    return frame;
}

static void testPresetsAndControls() {
    const auto &presets = filmlab_diffusion::kPresets;
    assert(presets.size() == 25);
    std::set<std::string> labels;
    for (const auto &preset : presets) {
        assert(preset.label && *preset.label);
        assert(labels.insert(preset.label).second);
        assert(!preset.values.empty());
        for (const auto &entry : preset.values) {
            bool found = false;
            for (const auto &control : filmlab_diffusion::kControls) {
                if (std::strcmp(entry.first, control.name) == 0) {
                    found = true;
                    assert(entry.second >= control.minimum && entry.second <= control.maximum);
                }
            }
            assert(found);
        }
    }
    std::set<std::string> names;
    for (const auto &control : filmlab_diffusion::kControls) {
        assert(control.name && *control.name && control.label && *control.label);
        assert(names.insert(control.name).second);
        assert(control.minimum < control.maximum);
        assert(control.initial >= control.minimum && control.initial <= control.maximum);
        assert(control.increment > 0.0f);
    }
}

static void testIdentityAndUniformField() {
    using filmlab_diffusion::applyDiffusion;
    assert(Settings{}.identity());
    Settings tinted;
    tinted.tint = 1.0f;
    tinted.saturation = 1.0f;
    assert(tinted.identity());
    Settings disabled;
    disabled.mix = 0.0f;
    disabled.amount = 1.0f;
    disabled.veil = 1.0f;
    assert(disabled.identity());
    Settings active;
    active.amount = 0.2f;
    assert(!active.identity());
    active = {};
    active.veil = 0.2f;
    assert(!active.identity());

    const Frame uniform = uniformFrame(48, 32, 0.4f, 0.35f, 0.3f, 1.0f);
    Frame out(1, 1);
    applyDiffusion(uniform, out, Settings{});
    assert(out.pixels == uniform.pixels);
    applyDiffusion(uniform, out, disabled);
    assert(out.pixels == uniform.pixels);

    // Uniform light stays uniform under any emphasis.
    Settings flat;
    flat.amount = 0.5f;
    flat.radius = 10.0f;
    flat.emphasis = 0.0f;
    flat.threshold = 0.5f;
    applyDiffusion(uniform, out, flat);
    for (const Pixel &p : out.pixels)
        for (int c = 0; c < 3; ++c)
            assert(std::fabs(p[c] - uniform.at(0, 0)[c]) < 1e-5f);

    flat.threshold = 0.01f;
    flat.emphasis = 1.0f;
    applyDiffusion(uniform, out, flat);
    for (const Pixel &p : out.pixels)
        for (int c = 0; c < 3; ++c)
            assert(std::fabs(p[c] - uniform.at(0, 0)[c]) < 1e-5f);
}

static void testEmphasisAndThreshold() {
    using filmlab_diffusion::applyDiffusion;
    const Frame scene = splitFrame(128, 32, 0.05f, 0.9f);
    Settings uniform;
    uniform.amount = 0.5f;
    uniform.radius = 20.0f;
    uniform.threshold = 0.5f;
    uniform.emphasis = 0.0f;
    Frame flat(1, 1);
    applyDiffusion(scene, flat, uniform);

    Settings highlights = uniform;
    highlights.emphasis = 1.0f;
    Frame clean(1, 1);
    applyDiffusion(scene, clean, highlights);

    // Both spread light into the shadow, but highlight emphasis leaves shadow
    // pixels much cleaner than uniform blur.
    assert(flat.at(60, 16)[0] > 0.05f + 0.05f);
    assert(clean.at(60, 16)[0] < flat.at(60, 16)[0] - 0.03f);
    assert(clean.at(10, 16)[0] < 0.06f);

    // Raising the threshold above every highlight removes the glow entirely.
    Settings above;
    above.amount = 0.5f;
    above.radius = 20.0f;
    above.emphasis = 1.0f;
    above.threshold = 1.0f;
    const Frame dim = splitFrame(128, 32, 0.05f, 0.6f);
    Frame none(1, 1);
    applyDiffusion(dim, none, above);
    for (size_t i = 0; i < dim.pixels.size(); ++i)
        for (int c = 0; c < 4; ++c)
            assert(std::fabs(none.pixels[i][c] - dim.pixels[i][c]) < 1e-5f);
    Settings below = above;
    below.threshold = 0.4f;
    Frame glow(1, 1);
    applyDiffusion(dim, glow, below);
    assert(glow.at(60, 16)[0] > 0.05f + 0.01f);
    bool anyChanged = false;
    for (size_t i = 0; i < dim.pixels.size(); ++i)
        if (std::fabs(glow.pixels[i][0] - dim.pixels[i][0]) > 1e-5f) {
            anyChanged = true;
            break;
        }
    assert(anyChanged);
}

static void testFineAndWideFalloff() {
    using filmlab_diffusion::applyDiffusion;
    const Frame scene = splitFrame(128, 32, 0.9f, 0.05f);
    Settings wide;
    wide.amount = 0.5f;
    wide.radius = 20.0f;
    wide.emphasis = 0.0f;
    wide.threshold = 0.5f;
    Frame wideOut(1, 1);
    applyDiffusion(scene, wideOut, wide);

    Settings fine = wide;
    fine.fine = 1.0f;
    Frame fineOut(1, 1);
    applyDiffusion(scene, fineOut, fine);

    // The tight blur keeps the bright side brighter, but drops off faster into
    // the shadow side than the wide blur.
    assert(fineOut.at(60, 16)[0] > wideOut.at(60, 16)[0] + 0.03f);
    assert(wideOut.at(85, 16)[0] > fineOut.at(85, 16)[0] + 0.02f);
}

static void testVeilTintAndSaturation() {
    using filmlab_diffusion::applyDiffusion;
    const Frame dark = uniformFrame(32, 32, 0.05f, 0.05f, 0.05f);
    Settings veil;
    veil.veil = 0.5f;
    veil.radius = 20.0f;
    Frame out(1, 1);
    applyDiffusion(dark, out, veil);
    for (int c = 0; c < 3; ++c) {
        // Uniform fields cannot receive more light than they scatter.
        assert(std::fabs(out.at(4, 4)[c] - 0.05f) < 1e-4f);
    }
    assert(out.at(4, 4)[3] == dark.at(4, 4)[3]);

    const Frame grey = uniformFrame(32, 32, 0.4f, 0.4f, 0.4f);
    Settings tint;
    tint.amount = 1.0f;
    tint.radius = 10.0f;
    tint.emphasis = 0.0f;
    tint.threshold = 0.0f;
    tint.tint = 0.5f;
    applyDiffusion(grey, out, tint);
    const Pixel warm = out.at(4, 4);
    assert(std::fabs(warm[0] - 0.4f * 1.06f) < 1e-4f);
    assert(std::fabs(warm[1] - 0.4f * 1.01f) < 1e-4f);
    assert(std::fabs(warm[2] - 0.4f * 0.94f) < 1e-4f);
    assert(warm[0] > warm[1] && warm[1] > warm[2]);

    tint.tint = -0.5f;
    applyDiffusion(grey, out, tint);
    const Pixel cool = out.at(4, 4);
    assert(cool[2] > cool[1] && cool[1] > cool[0]);

    const float colour[3] = {0.8f, 0.4f, 0.2f};
    const Frame vivid = uniformFrame(32, 32, colour[0], colour[1], colour[2]);
    Settings saturation;
    saturation.amount = 1.0f;
    saturation.radius = 10.0f;
    saturation.emphasis = 0.0f;
    saturation.threshold = 0.0f;
    Frame neutral(1, 1);
    applyDiffusion(vivid, neutral, saturation);
    saturation.saturation = 1.0f;
    Frame more(1, 1);
    applyDiffusion(vivid, more, saturation);
    saturation.saturation = -1.0f;
    Frame less(1, 1);
    applyDiffusion(vivid, less, saturation);

    const float lum = 0.2126f * colour[0] + 0.7152f * colour[1] + 0.0722f * colour[2];
    for (int c = 0; c < 3; ++c) {
        assert(std::fabs(neutral.at(4, 4)[c] - colour[c]) < 1e-4f);
        assert(std::fabs(more.at(4, 4)[c] - (lum + (colour[c] - lum) * 1.5f)) < 1e-4f);
        assert(std::fabs(less.at(4, 4)[c] - (lum + (colour[c] - lum) * 0.5f)) < 1e-4f);
    }
    assert(more.at(4, 4)[0] > neutral.at(4, 4)[0]);
    assert(less.at(4, 4)[0] < neutral.at(4, 4)[0]);
}

static void testMixAndAlpha() {
    using filmlab_diffusion::applyDiffusion;
    Frame source(64, 48);
    for (int y = 0; y < 48; ++y)
        for (int x = 0; x < 64; ++x) {
            const float alpha = (x + y) % 4 == 0 ? 0.3f : 1.0f;
            const float r = 0.1f + 0.8f * x / 63.0f;
            const float g = 0.2f + 0.6f * std::sin(y * 0.4f);
            const float b = 0.05f + 0.5f * (x + y) / 110.0f;
            source.at(x, y) = {r * alpha, g * alpha, b * alpha, alpha};
        }
    Settings full;
    full.amount = 0.4f;
    full.radius = 15.0f;
    full.emphasis = 0.6f;
    full.threshold = 0.5f;
    full.veil = 0.1f;
    full.fine = 0.3f;
    full.tint = 0.2f;
    full.saturation = -0.1f;
    Frame complete(1, 1);
    applyDiffusion(source, complete, full);
    for (size_t i = 0; i < source.pixels.size(); ++i) {
        assert(complete.pixels[i][3] == source.pixels[i][3]);
        for (int c = 0; c < 3; ++c) assert(std::isfinite(complete.pixels[i][c]));
    }

    Settings blended = full;
    blended.mix = 0.35f;
    Frame half(1, 1);
    applyDiffusion(source, half, blended);
    for (size_t i = 0; i < source.pixels.size(); ++i)
        for (int c = 0; c < 4; ++c) {
            const float expected = source.pixels[i][c] +
                                   0.35f * (complete.pixels[i][c] - source.pixels[i][c]);
            assert(std::fabs(half.pixels[i][c] - expected) < 1e-5f);
        }
}

int main() {
    testPresetsAndControls();
    testIdentityAndUniformField();
    testEmphasisAndThreshold();
    testFineAndWideFalloff();
    testVeilTintAndSaturation();
    testMixAndAlpha();
    std::puts("Diffusion: presets, emphasis, fine falloff, veil, tint, saturation and mix OK");
}
