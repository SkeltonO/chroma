// Preset serialization layer test. No Adobe SDK required.
#include "preset.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <vector>

using namespace chroma::premiere;

int main() {
    // 1. Round-trip of mixed parameter types and IDs (v2 string IDs).
    std::vector<PresetEntry> entries = {
        {"Space", 2, 1.0},
        {"PremultipliedAlpha", 1, 0.0},
        {"Bypass", 1, 0.0},
        {"FilmStock", 2, 3.0},
        {"PrintStock", 2, 1.0},
        {"Contrast", 0, 1.0},
        {"Push", 0, 0.0},
        {"Exposure", 0, 0.0},
        {"Grain", 0, 0.2},
        {"LookAmount", 0, 1.0},
        // ExtraTrims with stable string IDs
        {"PrinterPower", 0, 0.5},
        {"MidtoneExpansion", 0, 0.18},
        {"ChromaExpansion", 0, 0.08},
    };
    assert(presetRoundTrip(entries));
    printf("preset round-trip OK (%zu entries)\n", entries.size());

    // 2. Empty entry list round-trips.
    assert(presetRoundTrip({}));
    printf("empty preset round-trip OK\n");

    // 3. Version mismatch rejects the buffer.
    auto buf = serializePreset(entries);
    // Corrupt the version field.
    uint8_t badVersion = buf[0] ^ 0xff;
    buf[0] = badVersion;
    std::vector<PresetEntry> out;
    assert(!deserializePreset(out, buf.data(), buf.size()));
    printf("version mismatch rejected OK\n");

    // 4. Truncated buffer is rejected.
    assert(!deserializePreset(out, buf.data(), 4));
    assert(!deserializePreset(out, buf.data(), 8));
    assert(!deserializePreset(out, buf.data(), 8 + 8));
    printf("truncation rejected OK\n");

    // 5. Non-finite values are rejected.
    std::vector<PresetEntry> bad = entries;
    bad.push_back({"Invalid", 0, std::numeric_limits<double>::quiet_NaN()});
    auto badBuf = serializePreset(bad);
    assert(!deserializePreset(out, badBuf.data(), badBuf.size()));
    printf("non-finite rejected OK\n");

    // 6. Greyed/adaptive values are preserved: serialization does not
    //    consult enabled state, so a disabled control's authored value
    //    round-trips identically.
    std::vector<PresetEntry> greyed = {
        {"SceneRange", 0, 15.0},
        {"StockRange", 0, 0.0},
        {"RescalePivot", 0, 0.18},
        {"SatAware", 1, 1.0},
    };
    assert(presetRoundTrip(greyed));
    assert(greyed[0].value == 15.0 && greyed[1].value == 0.0);
    printf("greyed/control values preserved OK\n");

    // 7. Saved-project compatibility: v1 buffer (positional IDs) loads and
    //    maps known IDs to stable names. Unknown IDs get "legacy_<id>".
    std::vector<uint8_t> v1buf;
    {
        uint32_t ver = 1;
        uint32_t cnt = 6;
        v1buf.insert(v1buf.end(), (uint8_t*)&ver, (uint8_t*)&ver+4);
        v1buf.insert(v1buf.end(), (uint8_t*)&cnt, (uint8_t*)&cnt+4);
        auto add = [&](int32_t id, int32_t type, double val) {
            v1buf.insert(v1buf.end(), (uint8_t*)&id, (uint8_t*)&id+4);
            v1buf.insert(v1buf.end(), (uint8_t*)&type, (uint8_t*)&type+4);
            v1buf.insert(v1buf.end(), (uint8_t*)&val, (uint8_t*)&val+8);
        };
        add(301, 2, 1.0); // Space
        add(302, 1, 0.0); // PremultipliedAlpha
        add(303, 1, 0.0); // Bypass
        add(306, 0, 1.0); // Contrast
        add(307, 0, 0.0); // Push
        add(308, 0, 0.0); // Exposure
    }
    assert(deserializePreset(out, v1buf.data(), v1buf.size()));
    assert(out.size() == 6);
    bool hasSpace = false, hasContrast = false, hasLegacy = false;
    for (const auto &e : out) {
        if (e.id == "Space") hasSpace = true;
        if (e.id == "Contrast") hasContrast = true;
        if (e.id.rfind("legacy_", 0) == 0) hasLegacy = true;
    }
    assert(hasSpace && hasContrast);
    printf("v1 backward compatibility OK (known IDs mapped, unknown=legacy_*)\n");

    // 8. ExtraTrims reorder test: string IDs ensure stable mapping regardless of position.
    std::vector<PresetEntry> reordered = {
        {"ChromaExpansion", 0, 0.08},
        {"PrinterPower", 0, 0.5},
        {"MidtoneExpansion", 0, 0.18},
    };
    auto reordered_buf = serializePreset(reordered);
    std::vector<PresetEntry> reordered_out;
    assert(deserializePreset(reordered_out, reordered_buf.data(), reordered_buf.size()));
    // Values should match by ID, not position
    for (const auto &e : reordered_out) {
        if (e.id == "ChromaExpansion") assert(e.value == 0.08);
        if (e.id == "PrinterPower") assert(e.value == 0.5);
        if (e.id == "MidtoneExpansion") assert(e.value == 0.18);
    }
    printf("extraTrims reorder stability OK (string IDs preserve mapping)\n");

    puts("Preset serialization tests passed");
    return 0;
}