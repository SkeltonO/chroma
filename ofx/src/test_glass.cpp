#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include <vector>

// Exercise the same virtual-glass functions the OFX Glass factory renders.
#include "filmlab_ofx.cpp"

using filmlab_lens::Frame;
using filmlab_lens::Pixel;
using filmlab_glass::Settings;

static Frame greyRamp(int width, int height) {
    Frame frame(width, height);
    for (int y = 0; y < height; ++y)
        for (int x = 0; x < width; ++x) {
            const float value = 0.05f + 0.5f * x / (width - 1) + 0.3f * y / (height - 1);
            frame.at(x, y) = {value, value, value, 1.0f};
        }
    return frame;
}

static void testPresetsAndControls() {
    const auto &presets = filmlab_glass::kPresets;
    assert(presets.size() == 12);
    std::set<std::string> labels;
    for (const auto &preset : presets) {
        assert(preset.label && *preset.label);
        assert(labels.insert(preset.label).second);
        assert(!preset.values.empty());
        for (const auto &entry : preset.values) {
            const char *name = entry.first;
            const float value = entry.second;
            bool found = false;
            for (const auto &control : filmlab_glass::kControls) {
                if (std::strcmp(name, control.name) == 0) {
                    found = true;
                    assert(value >= control.minimum && value <= control.maximum);
                }
            }
            if (std::strcmp(name, "glassShape") == 0) {
                found = true;
                assert(value >= 0.0f && value <= 7.0f);
            }
            assert(found);
        }
    }
    std::set<std::string> names;
    for (const auto &control : filmlab_glass::kControls) {
        assert(control.name && *control.name && control.label && *control.label);
        assert(names.insert(control.name).second);
        assert(control.minimum < control.maximum);
        assert(control.initial >= control.minimum && control.initial <= control.maximum);
        assert(control.increment > 0.0f);
    }
}

static void testIdentityMixAndAlpha() {
    using filmlab_glass::applyGlass;
    Settings defaults;
    assert(defaults.identity());
    Settings disabled = defaults;
    disabled.mix = 0.0f;
    assert(disabled.identity());
    Settings active;
    active.strength = 5.0f;
    assert(!active.identity());
    active = {};
    active.aperture = 11.0f;
    assert(!active.identity());
    active = {};
    active.highlightBoost = 0.2f;
    assert(!active.identity());

    const Frame source = greyRamp(64, 48);
    Frame out(1, 1);
    applyGlass(source, out, Settings{}, 1.0f);
    assert(out.pixels == source.pixels);
    applyGlass(source, out, disabled, 1.0f);
    assert(out.pixels == source.pixels);

    Settings full;
    full.shape = 3;
    full.strength = 12.0f;
    full.ior = 1.6f;
    full.aperture = 8.0f;
    full.softness = 1.5f;
    full.rotation = 15.0f;
    full.centreX = 0.1f;
    full.scale = 0.9f;
    full.aberration = 2.0f;
    full.focusShift = 0.4f;
    full.highlightBoost = 0.3f;
    full.reflection = 0.4f;
    Frame complete(1, 1);
    applyGlass(source, complete, full, 1.0f);

    Settings blended = full;
    blended.mix = 0.35f;
    Frame half(1, 1);
    applyGlass(source, half, blended, 1.0f);
    for (size_t i = 0; i < source.pixels.size(); ++i)
        for (int c = 0; c < 4; ++c) {
            const float expected = source.pixels[i][c] +
                                   0.35f * (complete.pixels[i][c] - source.pixels[i][c]);
            assert(std::fabs(half.pixels[i][c] - expected) < 1e-5f);
        }

    Frame translucent(64, 48);
    for (int y = 0; y < translucent.height; ++y)
        for (int x = 0; x < translucent.width; ++x) {
            const float alpha = (x + y) % 5 == 0 ? 0.25f : 1.0f;
            const float value = 0.4f + 0.3f * std::sin(x * 0.3f) * std::cos(y * 0.2f);
            translucent.at(x, y) = {0.6f * value, 0.4f * value, 0.2f * value, alpha};
        }
    applyGlass(translucent, out, full, 1.0f);
    for (size_t i = 0; i < translucent.pixels.size(); ++i) {
        assert(out.pixels[i][3] == translucent.pixels[i][3]);
        for (int c = 0; c < 3; ++c) assert(std::isfinite(out.pixels[i][c]));
    }
}

static void testPrismAndChromaticAberration() {
    using filmlab_glass::applyGlass;
    const Frame source = greyRamp(96, 64);
    Settings prism;
    prism.shape = 2;
    prism.strength = 10.0f;
    prism.ior = 1.5f;
    prism.aperture = 22.0f;

    Frame out(1, 1);
    applyGlass(source, out, prism, 1.0f);
    assert(out.at(48, 32)[0] != source.at(48, 32)[0]);
    // Prism bends horizontally: strength 10% of the short edge, IOR delta 0.5
    // and a 0.5 prism advance. Keep the formula explicit so a scaling change
    // is caught here rather than silently changing every saved grade.
    const float halfShort = 31.5f;
    const float shift = 0.5f * (10.0f / 100.0f) * (2.0f * halfShort) *
                        ((1.5f - 1.0f) / 0.5f) * 0.5f;
    for (int y = 4; y < 60; y += 7)
        for (int x = 4; x < 92; x += 11) {
            const Pixel expected = source.sample((float)x - shift, (float)y);
            for (int c = 0; c < 4; ++c)
                assert(std::fabs(out.at(x, y)[c] - expected[c]) < 1e-5f);
        }

    // No colour separation at zero aberration: grey stays neutral.
    assert(std::fabs(out.at(48, 32)[0] - out.at(48, 32)[1]) < 1e-6f);
    assert(std::fabs(out.at(48, 32)[1] - out.at(48, 32)[2]) < 1e-6f);

    Frame edge(96, 64);
    for (int y = 0; y < edge.height; ++y)
        for (int x = 0; x < edge.width; ++x) {
            const float value = x < 48 ? 0.1f : 0.9f;
            edge.at(x, y) = {value, value, value, 1.0f};
        }
    Settings chromatic = prism;
    chromatic.aberration = 5.0f;
    applyGlass(edge, out, chromatic, 1.0f);
    const Pixel p = out.at(49, 32);
    // The prism shifts the edge right; red advances furthest, blue least.
    assert(p[0] < p[1] && p[1] < p[2]);
    assert(p[2] - p[0] > 0.05f);
    applyGlass(edge, out, prism, 1.0f);
    const Pixel neutral = out.at(49, 32);
    assert(std::fabs(neutral[0] - neutral[1]) < 1e-6f);
    assert(std::fabs(neutral[1] - neutral[2]) < 1e-6f);
}

static void testShapes() {
    using filmlab_glass::applyGlass;
    Frame source(96, 96);
    for (int y = 0; y < 96; ++y)
        for (int x = 0; x < 96; ++x) {
            const float value = 0.5f + 0.4f * std::sin(x * 0.7f) * std::cos(y * 0.5f);
            source.at(x, y) = {value, value * 0.8f, value * 0.6f, 1.0f};
        }
    std::vector<Frame> outputs;
    for (int shape = 0; shape < 8; ++shape) {
        Settings settings;
        settings.shape = shape;
        settings.strength = 12.0f;
        settings.ior = 1.5f;
        settings.aperture = 22.0f;
        Frame out(1, 1);
        applyGlass(source, out, settings, 1.0f);
        int changed = 0;
        for (size_t i = 0; i < out.pixels.size(); ++i)
            for (int c = 0; c < 3; ++c)
                if (std::fabs(out.pixels[i][c] - source.pixels[i][c]) > 1e-5f) {
                    changed += 1;
                    break;
                }
        assert(changed > 50);
        outputs.push_back(out);
    }
    for (size_t i = 0; i < outputs.size(); ++i)
        for (size_t j = i + 1; j < outputs.size(); ++j) {
            float maxDifference = 0.0f;
            for (size_t k = 0; k < outputs[i].pixels.size(); ++k)
                for (int c = 0; c < 3; ++c)
                    maxDifference = std::max(maxDifference, std::fabs(
                        outputs[i].pixels[k][c] - outputs[j].pixels[k][c]));
            assert(maxDifference > 1e-3f);
        }
}

static Frame stepEdge(int width, int height, float left, float right) {
    Frame frame(width, height);
    for (int y = 0; y < height; ++y)
        for (int x = 0; x < width; ++x) {
            const float value = x < width / 2 ? left : right;
            frame.at(x, y) = {value, value, value, 1.0f};
        }
    return frame;
}

static void testFocusBlur() {
    using filmlab_glass::applyGlass;
    const Frame step = stepEdge(96, 64, 0.1f, 0.9f);
    Frame out(1, 1);

    // Default aperture 22 and no softness stays identical.
    applyGlass(step, out, Settings{}, 1.0f);
    assert(out.pixels == step.pixels);

    // Open aperture softens a step edge without touching far pixels.
    Settings aperture;
    aperture.aperture = 1.4f;
    applyGlass(step, out, aperture, 1.0f);
    assert(out.at(47, 32)[0] > 0.18f);
    assert(std::fabs(out.at(5, 32)[0] - 0.1f) < 1e-4f);

    Settings soft;
    soft.softness = 2.0f;
    applyGlass(step, out, soft, 1.0f);
    assert(out.at(47, 32)[0] > 0.18f);
    assert(std::fabs(out.at(5, 32)[0] - 0.1f) < 1e-3f);

    Settings softer = soft;
    softer.softness = 6.0f;
    Frame outSofter(1, 1);
    applyGlass(step, outSofter, softer, 1.0f);
    assert(outSofter.at(47, 32)[0] > out.at(47, 32)[0]);

    // Positive focus shift softens outside the circular glass element but
    // leaves its centre sharp; negative shift inverts the region.
    Settings positive;
    positive.shape = 0;
    positive.focusShift = 0.8f;
    applyGlass(step, out, positive, 1.0f);
    assert(std::fabs(out.at(47, 32)[0] - 0.1f) < 1e-4f);
    assert(out.at(47, 0)[0] > 0.2f);

    Settings negative = positive;
    negative.focusShift = -0.8f;
    applyGlass(step, out, negative, 1.0f);
    assert(out.at(47, 32)[0] > 0.2f);
    assert(std::fabs(out.at(47, 0)[0] - 0.1f) < 1e-4f);
}

static void testHighlightBoost() {
    using filmlab_glass::applyGlass;
    Frame source(64, 32);
    for (int y = 0; y < 32; ++y)
        for (int x = 0; x < 64; ++x) {
            const Pixel p = x < 32 ? Pixel{0.2f, 0.2f, 0.2f, 1.0f}
                                   : Pixel{0.8f, 0.8f, 0.8f, 1.0f};
            source.at(x, y) = p;
        }
    Settings boost;
    boost.highlightBoost = 1.0f;
    Frame out(1, 1);
    applyGlass(source, out, boost, 1.0f);
    for (int c = 0; c < 4; ++c) assert(out.at(10, 10)[c] == source.at(10, 10)[c]);
    assert(std::fabs(out.at(50, 10)[0] - 1.1f) < 1e-5f);
    assert(std::fabs(out.at(50, 10)[1] - 1.1f) < 1e-5f);
    assert(std::fabs(out.at(50, 10)[2] - 1.1f) < 1e-5f);
    assert(out.at(50, 10)[3] == 1.0f);

    Frame colored(8, 8);
    for (Pixel &p : colored.pixels) p = {1.0f, 0.6f, 0.2f, 1.0f};
    applyGlass(colored, out, boost, 1.0f);
    const Pixel q = out.at(4, 4);
    assert(q[0] > 1.0f);
    assert(std::fabs(q[0] / q[1] - 1.0f / 0.6f) < 1e-4f);
}

static void testReflection() {
    using filmlab_glass::applyGlass;
    Frame source(96, 64);
    for (Pixel &p : source.pixels) p = {0.0f, 0.0f, 0.0f, 1.0f};
    source.at(20, 32) = {1.0f, 1.0f, 1.0f, 1.0f};
    Settings ghost;
    ghost.reflection = 0.5f;
    Frame out(1, 1);
    applyGlass(source, out, ghost, 1.0f);
    // The image is mirrored about the frame centre (47.5, 31.5).
    assert(std::fabs(out.at(75, 31)[0] - 0.125f * 0.85f) < 1e-5f);
    assert(std::fabs(out.at(75, 31)[1] - 0.125f * 0.95f) < 1e-5f);
    assert(std::fabs(out.at(75, 31)[2] - 0.125f) < 1e-5f);
    assert(out.at(75, 31)[3] == 1.0f);
    assert(out.at(20, 32)[0] == 1.0f);
    assert(out.at(10, 10)[0] == 0.0f);

    Settings noGhost;
    applyGlass(source, out, noGhost, 1.0f);
    assert(out.at(75, 31)[0] == 0.0f);
}

int main() {
    testPresetsAndControls();
    testIdentityMixAndAlpha();
    testPrismAndChromaticAberration();
    testShapes();
    testFocusBlur();
    testHighlightBoost();
    testReflection();
    std::puts("Glass: presets, refraction, aberration, shapes, focus, highlights and reflection OK");
}
