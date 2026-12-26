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
