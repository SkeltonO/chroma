"""Portable scalar helpers for self-contained Resolve DCTLs."""

ABS = """
__DEVICE__ float fl_abs(float x)
{
    return _fmaxf(x, -x);
}
"""

SIGNED_CBRT = """
__DEVICE__ float fl_cbrt(float x)
{
    if (x == 0.0f) return x;
    float magnitude = _powf(fl_abs(x), 1.0f / 3.0f);
    return x < 0.0f ? -magnitude : magnitude;
}
"""

# Same unsigned frame permutation as frameSeed in element_frame.h. ResolveFX
# supplies timeline time. Applying a DCTL as a LUT supplies a constant index.
FRAME_SEED = """unsigned int flFrame = (unsigned int)TIMELINE_FRAME_INDEX;
    flFrame ^= flFrame >> 16; flFrame *= 0x7feb352du;
    flFrame ^= flFrame >> 15; flFrame *= 0x846ca68bu;
    flFrame ^= flFrame >> 16;
    int flSeed = (int)(flFrame ^ (unsigned int)SEED);"""
