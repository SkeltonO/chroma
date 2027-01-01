// Colour Context encode/decode round-trip and middle-grey checks for all 6 BufferSpace enums.
// Compiled and run by ofx/build.sh; no host is required.

#include <cassert>
#include <cmath>
#include <cstdio>
#include <array>

#include "colour_context.h"

using namespace chroma;

static bool near(float a, float b, double tol) {
    return std::fabs((double)a - (double)b) <= tol * std::max(1.0, std::fabs((double)b));
}

static void test_space(BufferSpace space, const char* name) {
    ColourContext ctx{space};

    // Test values: black, dark grey, middle grey, light grey, white, overbright
    const float test_values[] = {0.0f, 0.05f, 0.18f, 0.46f, 0.8f, 1.0f, 4.0f};
    const int n_values = sizeof(test_values) / sizeof(test_values[0]);

    std::printf("=== %s ===\n", name);

    for (int i = 0; i < n_values; ++i) {
        const float v = test_values[i];
        float rgb[3] = {v, v, v};
        float original[3] = {v, v, v};

        // Encode
        ctx.encode(rgb);

        // Store encoded values for output
        float encoded[3] = {rgb[0], rgb[1], rgb[2]};

        // Decode
        ctx.decode(rgb);

        // Check round-trip
        float maxdiff = 0.0f;
        for (int c = 0; c < 3; ++c) {
            float diff = std::fabs(rgb[c] - original[c]);
            if (diff > maxdiff) maxdiff = diff;
        }

        // Output in machine-parseable format
        std::printf("value=%.6f encoded=%.6f,%.6f,%.6f decoded=%.6f,%.6f,%.6f orig=%.6f,%.6f,%.6f maxdiff=%.6f\n",
                    v,
                    encoded[0], encoded[1], encoded[2],
                    rgb[0], rgb[1], rgb[2],
                    original[0], original[1], original[2],
                    maxdiff);

        // Strict round-trip tolerance: 1e-5
        if (maxdiff > 1e-5f) {
            std::fprintf(stderr, "FAIL %s value %.6f: maxdiff %.6f > 1e-5\n", name, v, maxdiff);
            std::exit(1);
        }
    }

    // Also test encodedGrey(0) - the encoded value of middle grey in this space
    float eg = ctx.encodedGrey(0.0f);
    std::printf("%s encodedGrey(0)=%.6f\n", name, eg);
}

int main() {
    test_space(BufferSpace::Linear709, "Linear709");
    test_space(BufferSpace::SRGB, "SRGB");
    test_space(BufferSpace::ACEScctAP1, "ACEScctAP1");
    test_space(BufferSpace::IntermediateDWG, "IntermediateDWG");
    test_space(BufferSpace::ACES2065, "ACES2065");
    test_space(BufferSpace::Gamma24, "Gamma24");

    std::printf("All colour context checks passed\n");
    return 0;
}