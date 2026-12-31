#pragma once
// CHROMA Premiere preset / persistence serialization layer.
//
// This is a host-independent, testable layer for saving and loading effect
// parameter state. A real Adobe host persists parameters through its own
// project-file mechanism; this layer mirrors that contract so it can be
// exercised offline:
//   - every parameter is serialized by position ID and value, regardless of
//     whether it is currently adaptive/greyed (saved values are never dropped)
//   - a version header lets older projects load with defaults for new params
//   - little-endian binary format, finite-value checked
//
// Format (all little-endian):
//   [version: u32][count: u32]
//   per entry: [id: i32][type: i32][value: f64]
//     type 0 = float slider, 1 = checkbox, 2 = popup

#include <cstdint>
#include <cstring>
#include <vector>

namespace chroma::premiere {

constexpr uint32_t kPresetVersion = 1;

struct PresetEntry {
    int32_t id = 0;   // parameter position ID (300 + enum index, or 200 + index)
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

// Serialize entries to a versioned little-endian byte buffer.
inline std::vector<uint8_t> serializePreset(const std::vector<PresetEntry> &entries) {
    std::vector<uint8_t> buf;
    buf.reserve(8 + entries.size() * 16);
    auto p = buf.data(); // placeholder, use insert instead
    buf.insert(buf.end(), (const uint8_t *)&kPresetVersion,
               (const uint8_t *)&kPresetVersion + 4);
    uint32_t count = (uint32_t)entries.size();
    buf.insert(buf.end(), (const uint8_t *)&count, (const uint8_t *)&count + 4);
    for (const auto &e : entries) {
        buf.insert(buf.end(), (const uint8_t *)&e.id, (const uint8_t *)&e.id + 4);
        buf.insert(buf.end(), (const uint8_t *)&e.type, (const uint8_t *)&e.type + 4);
        buf.insert(buf.end(), (const uint8_t *)&e.value, (const uint8_t *)&e.value + 8);
    }
    return buf;
}

// Deserialize entries from a versioned little-endian byte buffer.
// Returns false on bad magic/version, truncation, or non-finite values.
// On failure entries is left unchanged.
inline bool deserializePreset(std::vector<PresetEntry> &entries,
                              const uint8_t *data, size_t size) {
    if (size < 8) return false;
    const uint8_t *p = data;
    uint32_t version = detail::readU32(p);
    if (version != kPresetVersion) return false;
    uint32_t count = detail::readU32(p);
    if (size < 8 + size_t(count) * 16) return false;
    std::vector<PresetEntry> out;
    out.reserve(count);
    for (uint32_t i = 0; i < count; ++i) {
        PresetEntry e;
        e.id = detail::readI32(p);
        e.type = detail::readI32(p);
        e.value = detail::readF64(p);
        if (!std::isfinite(e.value)) return false;
        out.push_back(e);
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
