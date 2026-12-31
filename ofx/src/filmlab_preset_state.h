#pragma once
// Shared preset loading state for OFX preset I/O.
// This header can be included by multiple translation units (filmlab_ofx.cpp,
// filmlab_preset_io.h, tools/ofx_defaults.cpp) to share the gPresetLoading flag.

#include <thread>

namespace filmlab_presets {

inline thread_local bool gPresetLoading = false;

inline void setPresetLoading(bool loading) { gPresetLoading = loading; }
inline bool isPresetLoading() { return gPresetLoading; }

} // namespace filmlab_presets