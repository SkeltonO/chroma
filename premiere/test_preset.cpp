// Preset serialization layer test. No Adobe SDK required.
#include "premiere/preset.h"
#include <cassert>
#include <cstdio>
#include <limits>
#include <vector>

using namespace chroma::premiere;

int main() {
    // 1. Round-trip of mixed parameter types and IDs.
    std::vector<PresetEntry> entries = {
        {301, 2, 1.0},   // Buffer space popup
        {302, 1, 0.0},   // Premultiplied alpha checkbox
        {303, 1, 0.0},   // Bypass checkbox
        {304, 2, 3.0},   // Film stock popup
        {305, 2, 1.0},   // Print stock popup
        {306, 0, 1.0},   // Contrast float
        {307, 0, 0.0},   // Push float
        {308, 0, 0.0},   // Exposure float
        {309, 0, 0.2},   // Grain float
        {350, 0, 1.0},   // Look amount (new control)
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
    bad.push_back({999, 0, std::numeric_limits<double>::quiet_NaN()});
    auto badBuf = serializePreset(bad);
    assert(!deserializePreset(out, badBuf.data(), badBuf.size()));
    printf("non-finite rejected OK\n");

    // 6. Greyed/adaptive values are preserved: serialization does not
    //    consult enabled state, so a disabled control's authored value
    //    round-trips identically.
    std::vector<PresetEntry> greyed = {
        {336, 0, 15.0},  // Scene range authored while gated off
        {337, 0, 0.0},   // Stock range zero while gated off
        {338, 0, 0.18},  // Pivot authored while gated off
        {339, 1, 1.0},   // Sat awareness authored while gated off
    };
    assert(presetRoundTrip(greyed));
    assert(greyed[0].value == 15.0 && greyed[1].value == 0.0);
    printf("greyed/control values preserved OK\n");

    // 7. Saved-project compatibility: an older buffer missing the new
    //    LookAmount entry loads fine; the host supplies defaults for it.
    std::vector<PresetEntry> oldProject = {
        {301, 2, 1.0}, {302, 1, 0.0}, {303, 1, 0.0},
        {306, 0, 1.0}, {307, 0, 0.0}, {308, 0, 0.0},
    };
    auto oldBuf = serializePreset(oldProject);
    assert(deserializePreset(out, oldBuf.data(), oldBuf.size()));
    assert(out.size() == oldProject.size());
    bool hasLookAmount = false;
    for (const auto &e : out)
        if (e.id == 350) hasLookAmount = true;
    assert(!hasLookAmount); // older project has no LookAmount entry
    printf("saved-project compatibility OK (old project loads without new control)\n");

    puts("Preset serialization tests passed");
    return 0;
}
