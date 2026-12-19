"""Cube LUT reader and applier. Used only to fit the math against references.

This module never ships into the plugin. The plugin stays closed-form; a LUT is
evidence here, nothing more.
"""

import numpy as np


def read_cube(path):
    """Parse an Iridas/Resolve .cube. Returns dict(size, data, domain_min, domain_max).

    data is (size, size, size, 3): index [r, g, b] with r the fastest-walking axis,
    which is the order .cube files store blue-fastest.
    """
    size = None
    domain_min = np.zeros(3)
    domain_max = np.ones(3)
    rows = []
    with open(path, "r", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            head = s.upper()
            if head.startswith("TITLE"):
                continue
            if head.startswith("LUT_3D_SIZE"):
                size = int(s.split()[-1])
                continue
            if head.startswith("LUT_1D_SIZE"):
                raise ValueError("1D LUTs are not a film reference; use a 3D cube")
            if head.startswith("DOMAIN_MIN"):
                domain_min = np.array([float(v) for v in s.split()[1:4]])
                continue
            if head.startswith("DOMAIN_MAX"):
                domain_max = np.array([float(v) for v in s.split()[1:4]])
                continue
            if head[0].isdigit() or head[0] == "-" or head[0] == ".":
                parts = s.replace(",", " ").split()
                if len(parts) >= 3:
                    rows.append((float(parts[0]), float(parts[1]), float(parts[2])))
    if size is None:
        raise ValueError(f"no LUT_3D_SIZE in {path}")
    if not 2 <= size <= 256:
        raise ValueError(f"{path}: LUT_3D_SIZE must be between 2 and 256")
    if (domain_min.shape != (3,) or domain_max.shape != (3,)
            or not np.all(np.isfinite(domain_min)) or not np.all(np.isfinite(domain_max))
            or not np.all(domain_max > domain_min)):
        raise ValueError(f"{path}: DOMAIN_MIN/MAX must be finite and DOMAIN_MAX > DOMAIN_MIN")
    data = np.asarray(rows, dtype=np.float64)
    if data.shape[0] != size ** 3:
        raise ValueError(f"{path}: expected {size**3} rows, got {data.shape[0]}")
    if not np.all(np.isfinite(data)):
        raise ValueError(f"{path}: LUT contains non-finite values")
    # .cube stores red fastest, then green, then blue
    data = data.reshape(size, size, size, 3).transpose(2, 1, 0, 3)
    return {
        "size": size,
        "data": data,
        "domain_min": domain_min,
        "domain_max": domain_max,
        "path": path,
    }


def apply(lut, rgb):
    """Trilinear lookup. rgb is HxWx3 (or Nx3) in 0..1 of the LUT's domain."""
    a = np.asarray(rgb, dtype=np.float64)
    shape = a.shape
    flat = a.reshape(-1, 3)
    lo, hi = lut["domain_min"], lut["domain_max"]
    if (lo.shape != (3,) or hi.shape != (3,)
            or not np.all(np.isfinite(lo)) or not np.all(np.isfinite(hi))
            or not np.all(hi > lo)):
        raise ValueError("LUT domain_min/domain_max must be finite with domain_max > domain_min")
    u = np.clip((flat - lo) / (hi - lo), 0.0, 1.0) * (lut["size"] - 1)

    i0 = np.floor(u).astype(np.int64)
    i1 = np.minimum(i0 + 1, lut["size"] - 1)
    f = u - i0

    d = lut["data"]
    n = lut["size"]
    out = np.zeros_like(flat)
    for dr in (0, 1):
        wr = f[:, 0] if dr else 1 - f[:, 0]
        ir = np.minimum(i0[:, 0] + dr, n - 1)
        for dg in (0, 1):
            wg = f[:, 1] if dg else 1 - f[:, 1]
            ig = np.minimum(i0[:, 1] + dg, n - 1)
            for db in (0, 1):
                wb = f[:, 2] if db else 1 - f[:, 2]
                ib = np.minimum(i0[:, 2] + db, n - 1)
                out += d[ir, ig, ib] * (wr * wg * wb)[:, None]
    return out.reshape(shape)


def identity(size=17):
    g = np.linspace(0, 1, size)
    r, gg, b = np.meshgrid(g, g, g, indexing="ij")
    return {
        "size": size,
        "data": np.stack([r, gg, b], axis=-1),
        "domain_min": np.zeros(3),
        "domain_max": np.ones(3),
        "path": None,
    }
