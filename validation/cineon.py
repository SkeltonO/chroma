"""Independent Cineon / optical-density reference maths.

Mathematically independent of the production engine. Implements the Kodak Cineon
log encoding (Cineon DPX / .cin) and the optical-density relationship D = -log10(T).

Conventions
-----------
- All float64.
- Cineon: code value 0..1023 (10-bit), black at code 95 (0.18 density reference),
  white at code 685. Density range handled generically via reference density and
  density per code value.
- Optical density: D = -log10(T), T = 10^(-D). Transmission T in [0, +inf).
  D in [0, +inf) for physical media; negative D = transmission > 1 (specular).

References
----------
- Kodak Cineon specification (digital film encoding).
- CIE 15:2018 (optical density / transmittance).
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "density_to_transmittance",
    "transmittance_to_density",
    "cineon_encode",
    "cineon_decode",
    "cineon_density",
    "density_to_cineon",
    "cross_check_cineon",
]

# Kodak Cineon reference (10-bit, code 0..1023).
CINEON_BLACK_CODE = 95.0          # code value at density reference (0.18 grey)
CINEON_REFERENCE_DENSITY = 0.18   # density at the black reference
CINEON_DENSITY_PER_CODE = 0.002   # density units per code (approx.)


def density_to_transmittance(density):
    """D = -log10(T) -> T = 10^(-D).

    Parameters
    ----------
    density : (...,) float64
        Optical density, >= 0 for physical media.

    Returns
    -------
    (...,) float64
        Transmittance. >1 denotes specular highlights.
    """
    d = np.asarray(density, dtype=np.float64)
    return np.power(10.0, -d)


def transmittance_to_density(transmittance):
    """T -> D = -log10(T). Positive T required; T<=0 yields +inf."""
    t = np.asarray(transmittance, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        return -np.log10(np.maximum(t, 1e-300))


def cineon_encode(density, black_code=CINEON_BLACK_CODE,
                  density_per_code=CINEON_DENSITY_PER_CODE,
                  reference_density=CINEON_REFERENCE_DENSITY):
    """Optical density -> Cineon 10-bit code value.

    Equation:  code = black_code + (density - reference_density) / density_per_code

    Parameters
    ----------
    density : (...,) float64
    black_code : float
    density_per_code : float
    reference_density : float
        Density mapped to ``black_code``.

    Returns
    -------
    (...,) float64 (code values; round to int for 10-bit storage).
    """
    d = np.asarray(density, dtype=np.float64)
    return black_code + (d - reference_density) / density_per_code


def cineon_decode(code, black_code=CINEON_BLACK_CODE,
                  density_per_code=CINEON_DENSITY_PER_CODE,
                  reference_density=CINEON_REFERENCE_DENSITY):
    """Cineon 10-bit code value -> optical density."""
    c = np.asarray(code, dtype=np.float64)
    return reference_density + (c - black_code) * density_per_code


def cross_check_cineon(n=10000, tol=1e-9):
    """Round-trip density -> code -> density accuracy."""
    rng = np.random.default_rng(3)
    d = rng.uniform(0.0, 4.0, n)
    c = cineon_encode(d)
    d_back = cineon_decode(c)
    err = float(np.max(np.abs(d_back - d)))
    return {
        "max_abs_density_error": err,
        "pass": err < tol,
        "samples": int(n),
    }
