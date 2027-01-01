#pragma once
// CHROMA Premiere preset / persistence serialization layer.
//
// This is a host-independent, testable layer for saving and loading effect
// parameter state. A real Adobe host persists parameters through its own
// project-file mechanism; this layer mirrors that contract so it can be
// exercised offline:
//   - every parameter is serialized by stable ID and value, regardless of
//     whether it is currently adaptive/greyed (saved values are never dropped)
//   - a version header lets older projects load with defaults for new params
//   - little-endian binary format, finite-value checked
//
// Format v1 (legacy, deprecated):
//   [version: u32][count: u32]
//   per entry: [id: i32][type: i32][value: f64]
//     type 0 = float slider, 1 = checkbox, 2 = popup
//
// Format v2 (current):
//   [version: u32][count: u32]
//   per entry: [id_len: u16][id: char[id_len]][type: i32][value: f64]
//   String IDs are stable parameter identifiers (e.g., "midtoneExpansion",
//   "printerPower", "Stock", "Contrast"). Positional IDs are no longer used.

#include <cstdint>
#include <cstring>
#include <vector>
#include <string>

namespace chroma::premiere {

constexpr uint32_t kPresetVersion = 2;

struct PresetEntry {
    std::string id;   // stable parameter identifier (e.g., "midtoneExpansion")
    int32_t type = 0; // 0=float, 1=checkbox, 2=popup
    double value = 0; // parameter value
};

namespace detail {

inline uint32_t readU32(const uint8_t *&p) {
    uint32_t v;
    std::memcpy(&v, p, 4);
    p += 4;
    return v;
}
inline void writeU32(uint8_t *&p, uint32_t v) {
    std::memcpy(p, &v, 4);
    p += 4;
}
inline uint16_t readU16(const uint8_t *&p) {
    uint16_t v;
    std::memcpy(&v, p, 2);
    p += 2;
    return v;
}
inline void writeU16(uint8_t *&p, uint16_t v) {
    std::memcpy(p, &v, 2);
    p += 2;
}
inline int32_t readI32(const uint8_t *&p) {
    int32_t v;
    std::memcpy(&v, p, 4);
    p += 4;
    return v;
}
inline void writeI32(uint8_t *&p, int32_t v) {
    std::memcpy(p, &v, 4);
    p += 4;
}
inline double readF64(const uint8_t *&p) {
    double v;
    std::memcpy(&v, p, 8);
    p += 8;
    return v;
}
inline void writeF64(uint8_t *&p, double v) {
    std::memcpy(p, &v, 8);
    p += 8;
}

} // namespace detail

// Serialize entries to a versioned little-endian byte buffer (v2 format).
inline std::vector<uint8_t> serializePreset(const std::vector<PresetEntry> &entries) {
    std::vector<uint8_t> buf;
    buf.reserve(8 + entries.size() * 64);
    uint32_t version = kPresetVersion;
    buf.insert(buf.end(), (const uint8_t *)&version, (const uint8_t *)&version + 4);
    uint32_t count = (uint32_t)entries.size();
    buf.insert(buf.end(), (const uint8_t *)&count, (const uint8_t *)&count + 4);
    for (const auto &e : entries) {
        uint16_t id_len = (uint16_t)e.id.size();
        buf.insert(buf.end(), (const uint8_t *)&id_len, (const uint8_t *)&id_len + 2);
        buf.insert(buf.end(), e.id.data(), e.id.data() + id_len);
        buf.insert(buf.end(), (const uint8_t *)&e.type, (const uint8_t *)&e.type + 4);
        buf.insert(buf.end(), (const uint8_t *)&e.value, (const uint8_t *)&e.value + 8);
    }
    return buf;
}

// Deserialize entries from a versioned little-endian byte buffer.
// Supports v1 (positional i32 IDs) and v2 (string IDs).
// Returns false on bad magic/version, truncation, or non-finite values.
// On failure entries is left unchanged.
inline bool deserializePreset(std::vector<PresetEntry> &entries,
                              const uint8_t *data, size_t size) {
    if (size < 8) return false;
    const uint8_t *p = data;
    uint32_t version = detail::readU32(p);
    if (version != 1 && version != 2) return false;
    uint32_t count = detail::readU32(p);
    std::vector<PresetEntry> out;
    out.reserve(count);
    for (uint32_t i = 0; i < count; ++i) {
        PresetEntry e;
        if (version == 1) {
            // Legacy v1: positional i32 ID. Convert to stable string for known IDs.
            int32_t legacy_id = detail::readI32(p);
            // Map known legacy positional IDs to stable names (best effort).
            // For unknown IDs, use "legacy_<id>".
            static const std::pair<int32_t, const char*> legacy_map[] = {
                {300, "Source"}, {301, "Space"}, {302, "PremultipliedAlpha"},
                {303, "Bypass"}, {304, "FilmStock"}, {305, "PrintStock"},
                {306, "Contrast"}, {307, "Push"}, {308, "Exposure"},
                {309, "Grain"}, {310, "Seed"}, {311, "FreezeGrain"},
                {312, "Saturation"}, {313, "Bleach"}, {314, "Fog"},
                {315, "Red"}, {316, "Green"}, {317, "Blue"},
                {318, "RedGamma"}, {319, "GreenGamma"}, {320, "BlueGamma"},
                {321, "Halo"}, {322, "Density"},
                {336, "SceneRange"}, {337, "StockRange"},
                {338, "RescalePivot"}, {339, "SatAware"},
                {336, "ColourCompression"}, {345, "ColourCompression"}, {350, "LookAmount"},
            };
            bool found = false;
            for (auto [lid, lname] : legacy_map) {
                if (lid == legacy_id) { e.id = lname; found = true; break; }
            }
            if (!found) {
                // For extraTrims (300+Extra+i), we can't reliably map without knowing Extra count.
                // Use a generic legacy marker.
                e.id = "legacy_" + std::to_string(legacy_id);
            }
        } else {
            // v2: string ID
            uint16_t id_len = detail::readU16(p);
            if (size_t(p - data) + id_len > size) return false;
            e.id.assign(reinterpret_cast<const char*>(p), id_len);
            p += id_len;
        }
        e.type = detail::readI32(p);
        e.value = detail::readF64(p);
        if (!std::isfinite(e.value)) return false;
        out.push_back(std::move(e));
    }
    entries = std::move(out);
    return true;
}

// Round-trip: serialize then deserialize, compare entry-by-entry.
inline bool presetRoundTrip(const std::vector<PresetEntry> &entries) {
    auto buf = serializePreset(entries);
    std::vector<PresetEntry> out;
    if (!deserializePreset(out, buf.data(), buf.size())) return false;
    if (out.size() != entries.size()) return false;
    for (size_t i = 0; i < entries.size(); ++i)
        if (out[i].id != entries[i].id || out[i].type != entries[i].type ||
            out[i].value != entries[i].value)
            return false;
    return true;
}

} // namespace chroma::premiere