#pragma once
// Shared preset loading state for OFX preset I/O.
// This header can be included by multiple translation units (filmlab_ofx.cpp,
// filmlab_preset_io.h, tools/ofx_defaults.cpp) to share the gPresetLoading flag.
// NOTE: This header is designed to be included inside 'namespace filmlab_presets { }'.

#include <thread>

inline thread_local bool gPresetLoading = false;

inline void setPresetLoading(bool loading) { gPresetLoading = loading; }
inline bool isPresetLoading() { return gPresetLoading; }