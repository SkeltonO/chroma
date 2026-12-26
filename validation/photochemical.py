"""Independent photochemical reference model (spectral, density, dye).

Mathematically independent of the production engine. Computes film-layer exposure
by spectral integration, optical density, and dye-density models from first
principles.

Conventions
-----------
- Wavelengths in nm, typically sampled 380..780 nm.
- Spectral power distributions (SPDs) and spectral sensitivities as
  (wavelength, value) pairs resampled onto a common grid.
- All float64.

Equations
---------
Layer exposure:  H_i = integral[ E(lambda) * R(lambda) * S_i(lambda) d lambda ]
Optical density: D = -log10(T)
Spectral transmission: T(lambda) = 10^(-D(lambda))

References
----------
- CIE 15:2018 (illuminants, standard observer).
- Published Kodak Vision3 sensitometry / spectral sensitivity (family shape).
- Published dye absorption curves (independent approximations where measured
  data unavailable — explicitly flagged).
- McCamy / spectral dye density theory.

WARNING
-------
Three-channel RGB does NOT uniquely identify the original scene spectrum
(metamerism). This module never claims physical film-stock equivalence where only
aesthetic approximations exist.
"""

from __future__ import annotations

import numpy as np

__all__ = [
    "resample_spectrum",
    "layer_exposure",
    "density_from_transmittance",
    "transmittance_from_density",
    "dye_density",
    "spectral_transmission_curve",
    "integral_density",
    "cross_check_density_transmittance",
]


def resample_spectrum(wavelengths, values, new_wavelengths):
    """Linear resample of a spectrum onto a new wavelength grid.

    Parameters
    ----------
    wavelengths : (m,) float64, ascending.
    values : (m,) or (m, k) float64.
    new_wavelengths : (p,) float64.

    Returns
    -------
    (p,) or (p, k) float64.
    """
    wavelengths = np.asarray(wavelengths, dtype=np.float64)
    values = np.asarray(values, dtype=np.float64)
    new_wavelengths = np.asarray(new_wavelengths, dtype=np.float64)
    return np.interp(new_wavelengths, wavelengths, values)


def layer_exposure(wavelengths, illuminant, reflectance, sensitivity,
                   integrate_trapezoid=True):
    """Compute film-layer exposure by spectral integration.

    H_i = sum[ E(lambda) * R(lambda) * S_i(lambda) * d lambda ]

    Parameters
    ----------
    wavelengths : (n,) float64, ascending, nm.
    illuminant : (n,) float64 — spectral power distribution E(lambda).
    reflectance : (n,) float64 — object spectral reflectance R(lambda).
    sensitivity : (n,) float64 — film-layer spectral sensitivity S_i(lambda).
    integrate_trapezoid : bool — trapezoidal rule (else simple sum * step).

    Returns
    -------
    float64 exposure value (arbitrary units; relative).
    """
    wl = np.asarray(wavelengths, dtype=np.float64)
    E = np.asarray(illuminant, dtype=np.float64)
    R = np.asarray(reflectance, dtype=np.float64)
    S = np.asarray(sensitivity, dtype=np.float64)
    product = E * R * S
    if integrate_trapezoid:
        return float(np.trapezoid(product, wl))
    step = np.diff(wl)
    return float(np.sum(product[:-1] * step))


def density_from_transmittance(transmittance):
    """D = -log10(T). T>0; T<=0 -> +inf."""
    t = np.asarray(transmittance, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        return -np.log10(np.maximum(t, 1e-300))


def transmittance_from_density(density):
    """T = 10^(-D)."""
    d = np.asarray(density, dtype=np.float64)
    return np.power(10.0, -d)


def dye_density(concentration, absorption_coefficient, path_length=1.0):
    """Beer-Lambert dye density: D = epsilon * c * l.

    Parameters
    ----------
    concentration : (...,) float64 — dye concentration.
    absorption_coefficient : (...,) float64 — molar absorption coefficient.
    path_length : float — optical path length.

    Returns
    -------
    (...,) float64 density.
    """
    c = np.asarray(concentration, dtype=np.float64)
    eps = np.asarray(absorption_coefficient, dtype=np.float64)
    return eps * c * float(path_length)


def spectral_transmission_curve(wavelengths, dye_concentrations,
                                dye_absorption_spectra, path_length=1.0,
                                base_density=0.0):
    """Per-wavelength transmission from independently-characterised dyes.

    D(lambda) = base_density + sum_i epsilon_i(lambda) * c_i * l
    T(lambda) = 10^(-D(lambda))

    Parameters
    ----------
    wavelengths : (n,) float64 nm.
    dye_concentrations : (k,) float64 per dye.
    dye_absorption_spectra : (k, n) float64 epsilon_i(lambda).
    path_length : float.
    base_density : float — film base + fog density (flat across wavelength).

    Returns
    -------
    (n,) float64 transmission T(lambda).
    """
    wl = np.asarray(wavelengths, dtype=np.float64)
    c = np.asarray(dye_concentrations, dtype=np.float64)
    eps = np.asarray(dye_absorption_spectra, dtype=np.float64)
    if eps.shape[0] != c.shape[0]:
        raise ValueError(
            f"dye_absorption_spectra rows ({eps.shape[0]}) must match "
            f"dye_concentrations ({c.shape[0]})"
        )
    d_lambda = float(base_density) + np.tensordot(c, eps, axes=1) * path_length
    return transmittance_from_density(d_lambda)


def integral_density(spectral_transmission, illuminant, observer_bar_y,
                     wavelengths):
    """Integral (photopic) density from spectral transmission weighted by
    illuminant and the CIE 1931 2° luminance observer.

    D_integral = -log10( sum[T*E*y_bar] / sum[E*y_bar] )

    Parameters
    ----------
    spectral_transmission : (n,) float64.
    illuminant : (n,) float64.
    observer_bar_y : (n,) float64.
    wavelengths : (n,) float64 nm.

    Returns
    -------
    float64 integral density.
    """
    T = np.asarray(spectral_transmission, dtype=np.float64)
    E = np.asarray(illuminant, dtype=np.float64)
    y = np.asarray(observer_bar_y, dtype=np.float64)
    wl = np.asarray(wavelengths, dtype=np.float64)
    weight = E * y
    num = np.trapezoid(T * weight, wl)
    den = np.trapezoid(weight, wl)
    with np.errstate(divide="ignore", invalid="ignore"):
        return float(-np.log10(num / max(den, 1e-300)))


def cross_check_density_transmittance(n=10000, tol=1e-12):
    rng = np.random.default_rng(5)
    d = rng.uniform(0.0, 4.0, n)
    t = transmittance_from_density(d)
    d_back = density_from_transmittance(t)
    err = float(np.max(np.abs(d_back - d)))
    return {"max_abs_error": err, "pass": err < tol, "samples": int(n)}
