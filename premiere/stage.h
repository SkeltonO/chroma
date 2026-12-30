#pragma once
#include <string>
#if defined(LENS) || defined(DIFFUSION)
struct StagePreset {
    const char *label;
    std::vector<std::pair<const char *, double>> values;
};
#define CHROMA_OPTICS_ONLY
#include "filmlab_lens.h"
#ifdef DIFFUSION
#include "filmlab_diffusion.h"
namespace optics=filmlab_diffusion;
#else
namespace optics=filmlab_lens;
#endif
#undef CHROMA_OPTICS_ONLY
#elif defined(LOOKDEV)
#include "filmlab_lookdev.h"
#elif defined(FNWS)
#include "filmlab_fnws.h"
#else
#include "grade.h"
#endif
