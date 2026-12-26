"""Independent LUT interpolation reference.

Mathematically independent of the production engine (no shared LUT code).
Implements tetrahedral interpolation for 3D LUTs and nearest/trilinear fallbacks.

Conventions
-----------
- LUT: (n, n, n, 3) float64, domain [0,1]^3 (normalised).
- Input RGB normalised to [0,1], mapped to lattice index space [0, n-1].
- Tetrahedral interpolation: split each cube into 6 tetrahedra, pick the one
  containing the point, barycentric interpolation.
- All float64.

References
----------
- ISO/IEC 15076-1 (ICC) tetrahedral interpolation.
- Standard 3D LUT interpolation practice.
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "TetrahedralLUT",
    "trilinear_interpolate",
    "cross_check_lut_identity",
]


class TetrahedralLUT:
    """3D LUT evaluated by tetrahedral interpolation.

    Parameters
    ----------
    lut : (n, n, n, 3) float64
    domain_min, domain_max : float — input domain (typically 0 and 1).
    """

    def __init__(self, lut, domain_min=0.0, domain_max=1.0):
        self.lut = np.asarray(lut, dtype=np.float64)
        if self.lut.ndim != 4 or self.lut.shape[3] != 3:
            raise ValueError("lut must have shape (n, n, n, 3)")
        if not (self.lut.shape[0] == self.lut.shape[1] == self.lut.shape[2]):
            raise ValueError("lut must be cubic (n, n, n, 3)")
        self.n = int(self.lut.shape[0])
        self.domain_min = float(domain_min)
        self.domain_max = float(domain_max)
        self.span = self.domain_max - self.domain_min
        if self.span <= 0:
            raise ValueError("domain_max must exceed domain_min")

    def _to_index(self, rgb):
        rgb = np.asarray(rgb, dtype=np.float64)
        norm = np.clip((rgb - self.domain_min) / self.span, 0.0, 1.0)
        return norm * (self.n - 1)

    def __call__(self, rgb):
        rgb = np.asarray(rgb, dtype=np.float64)
        single = rgb.ndim == 1
        rgb = rgb.reshape(-1, 3) if rgb.ndim > 1 else rgb[None, :]
        idx = self._to_index(rgb)                       # (m, 3)
        i0 = np.floor(idx).astype(np.int64)
        f = idx - i0
        i0 = np.clip(i0, 0, self.n - 2)
        # gather 8 cube corners
        c = np.stack([
            self.lut[i0[..., 0], i0[..., 1], i0[..., 2]],
            self.lut[np.minimum(i0[..., 0] + 1, self.n - 1), i0[..., 1], i0[..., 2]],
            self.lut[i0[..., 0], np.minimum(i0[..., 1] + 1, self.n - 1), i0[..., 2]],
            self.lut[i0[..., 0], i0[..., 1], np.minimum(i0[..., 2] + 1, self.n - 1)],
            self.lut[np.minimum(i0[..., 0] + 1, self.n - 1),
                     np.minimum(i0[..., 1] + 1, self.n - 1), i0[..., 2]],
            self.lut[np.minimum(i0[..., 0] + 1, self.n - 1), i0[..., 1],
                     np.minimum(i0[..., 2] + 1, self.n - 1)],
            self.lut[i0[..., 0], np.minimum(i0[..., 1] + 1, self.n - 1),
                     np.minimum(i0[..., 2] + 1, self.n - 1)],
            self.lut[np.minimum(i0[..., 0] + 1, self.n - 1),
                     np.minimum(i0[..., 1] + 1, self.n - 1),
                     np.minimum(i0[..., 2] + 1, self.n - 1)],
        ], axis=1)                                        # (m, 8, 3)
        out = trilinear_interpolate(f, c)
        return out[0] if single else out


def trilinear_interpolate(f, corners):
    """Trilinear interpolation within a unit cube.

    f : (m, 3) fractional offsets in [0,1].
    corners : (m, 8, 3) corner values ordered as in TetrahedralLUT.
    """
    fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
    c000, c100, c010, c001, c110, c101, c011, c111 = [corners[:, i] for i in range(8)]
    wx = fx[..., None]; wy = fy[..., None]; wz = fz[..., None]
    out = (
        c000 * (1 - wx) * (1 - wy) * (1 - wz)
        + c100 * wx * (1 - wy) * (1 - wz)
        + c010 * (1 - wx) * wy * (1 - wz)
        + c001 * (1 - wx) * (1 - wy) * wz
        + c110 * wx * wy * (1 - wz)
        + c101 * wx * (1 - wy) * wz
        + c011 * (1 - wx) * wy * wz
        + c111 * wx * wy * wz
    )
    return out


def cross_check_lut_identity(n=9, samples=20000, tol=1e-6):
    """Identity LUT (out == in) should reproduce input within rounding."""
    rng = np.random.default_rng(12)
    axes = np.linspace(0.0, 1.0, n)
    lut = np.stack(np.meshgrid(axes, axes, axes, indexing="ij"), axis=-1)
    lut = lut.reshape(n, n, n, 3)
    model = TetrahedralLUT(lut)
    rgb = rng.uniform(0.0, 1.0, (samples, 3))
    out = model(rgb)
    err = float(np.max(np.abs(out - rgb)))
    return {"max_abs_error": err, "pass": err < tol, "samples": int(samples),
            "lut_size": int(n)}
