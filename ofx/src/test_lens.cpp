#include <cassert>
#include <cstdio>
#include <cstring>
#include <set>
#include <string>

// Exercise the same optical functions the OFX Lens factory renders.
#include "filmlab_ofx.cpp"

using filmlab_lens::Frame;
using filmlab_lens::Settings;

static void testPresets() {
    const auto &presets = filmlab_lens::kPresets;
    assert(presets.size() == 54);
    const char *firstFive[] = {
        "Vintage Spherical", "Swirled Edges", "Soft Highlight Diffusion",
        "Warm Glass", "Refracted Edges",
    };
    for (int i = 0; i < 5; ++i)
        assert(std::strcmp(presets[i].label, firstFive[i]) == 0);
    std::set<std::string> labels;
    for (const auto &preset : presets) {
        assert(preset.label && *preset.label);
        assert(labels.insert(preset.label).second);
        assert(!preset.values.empty());
        for (const auto &entry : preset.values) {
            bool found = false;
            for (const auto &control : filmlab_lens::kControls) {
                if (std::strcmp(entry.first, control.name) == 0) {
                    found = true;
                    assert(entry.second >= control.minimum && entry.second <= control.maximum);
                }
            }
            assert(found);
        }
    }
    std::set<std::string> names;
    for (const auto &control : filmlab_lens::kControls) {
        assert(control.name && *control.name && control.label && *control.label);
        assert(names.insert(control.name).second);
        assert(control.minimum < control.maximum);
        assert(control.initial >= control.minimum && control.initial <= control.maximum);
        assert(control.increment > 0.0f);
    }
}

static float changeInAmplitude(float wavelength, const Settings &settings) {
    constexpr int width = 512, height = 16;
    Frame frame(width, height);
    auto wave = [wavelength](int x) { return std::sin(6.283185307f * x / wavelength); };
    for (int y = 0; y < height; ++y)
        for (int x = 0; x < width; ++x) {
            const float value = 0.5f + 0.1f * wave(x);
            frame.at(x, y) = {value, value, value, 1.0f};
        }
    filmlab_lens::applyOpticalContrast(frame, settings, 1080.0f, true);
    float projection = 0.0f, energy = 0.0f;
    for (int x = 32; x < width - 32; ++x) {
        const float w = wave(x);
        projection += (frame.at(x, height / 2)[0] - 0.5f) * w;
        energy += w * w;
    }
    return projection / (0.1f * energy) - 1.0f;
}

static void testOpticalContrast() {
    Settings settings;
    settings.contrastLow = 1.0f;
    assert(!settings.identity());
    assert(changeInAmplitude(24.0f, settings) > 0.4f);
    assert(changeInAmplitude(2.7f, settings) < 0.02f);

    settings = {};
    settings.contrastMid = 1.0f;
    assert(changeInAmplitude(8.0f, settings) > 0.5f);
    assert(changeInAmplitude(24.0f, settings) < 0.2f);

    settings = {};
    settings.contrastHigh = -1.0f;
    assert(changeInAmplitude(2.7f, settings) < -0.6f);
    assert(changeInAmplitude(24.0f, settings) > -0.03f);

    Frame frame(24, 15);
    for (int y = 0; y < frame.height; ++y)
        for (int x = 0; x < frame.width; ++x) {
            const float alpha = x < 12 ? 0.4f : 1.0f;
            frame.at(x, y) = {0.5f * alpha, 0.6f * alpha, 0.2f * alpha, alpha};
        }
    const Frame original = frame;
    settings.contrastLow = 0.7f;
    settings.contrastMid = -0.5f;
    filmlab_lens::applyOpticalContrast(frame, settings, 1080.0f, false);
    for (size_t i = 0; i < frame.pixels.size(); ++i)
        for (int c = 0; c < 4; ++c)
            assert(std::abs(frame.pixels[i][c] - original.pixels[i][c]) < 2e-6f);
}

static void testHighlightFringe() {
    Frame original(48, 24);
    for (int y = 0; y < original.height; ++y)
        for (int x = 0; x < original.width; ++x) {
            const float value = x < 24 ? 0.2f : 1.5f;
            original.at(x, y) = {value, value, value, 1.0f};
        }
    Settings settings;
    settings.fringe = 1.0f;
    assert(!settings.identity());
    auto magenta = original;
    filmlab_lens::applyHighlightFringe(magenta, settings, 10.8f);
    assert(magenta.at(23, 12)[0] > 0.4f);
    assert(magenta.at(23, 12)[0] == magenta.at(23, 12)[2]);
    assert(magenta.at(23, 12)[1] == 0.2f);
    assert(magenta.at(5, 12) == original.at(5, 12));
    for (int c = 0; c < 4; ++c)
        assert(std::abs(magenta.at(40, 12)[c] - original.at(40, 12)[c]) < 1e-6f);

    settings.fringeTint = -1.0f;
    auto green = original;
    filmlab_lens::applyHighlightFringe(green, settings, 10.8f);
    assert(green.at(23, 12)[0] == 0.2f);
    assert(green.at(23, 12)[1] > 0.4f);

    settings.fringeThreshold = 2.0f;
    auto belowThreshold = original;
    filmlab_lens::applyHighlightFringe(belowThreshold, settings, 10.8f);
    assert(belowThreshold.pixels == original.pixels);
}

static void testAperture() {
    using namespace filmlab_lens;
    Settings s;
    s.defocus = .2f;
    assert(!s.identity());
    s.distortion = .4f;
    s.outerDistortion = -.4f;
    s.autoFit = 1;
    assert(std::abs(cropFactor(s, 1) - 1.1f) < 1e-6f);
    for (int level : {0,1,2}) {
        s.detail = float(level);
        s.stretch = 1.8f;
        s.catEye = .65f;
        s.swirl = .5f;
        Aperture aperture(s);
        assert(aperture.count == (12 << level));
        auto gradient = [](float x, float y) { return Pixel{x,y,.125f,.5f}; };
        auto p = aperture.gather(gradient,3,4,12,6,1.33f,5,.8f,s);
        assert(std::abs(p[0]-3)<1e-5f && std::abs(p[1]-4)<1e-5f);
        assert(p[2]==.125f && p[3]==.5f);
        auto split = [](float x, float) { return Pixel{x>0 ? 4.f : 0.f,0,0,1}; };
        auto plain = aperture.gather(split,0,0,0,0,1,3,0,s);
        s.highlights=1;
        auto lit = aperture.gather(split,0,0,0,0,1,3,0,s);
        assert(lit[0]>plain[0] && lit[0]<4 && lit[3]==1);
        s.highlights=0;
    }
}

int main() {
    testAperture();
    assert(Settings{}.identity());
    testPresets();
    testOpticalContrast();
    testHighlightFringe();
    std::puts("Lens optics: frequency bands, alpha-normalized contrast and controlled fringe OK");
}
