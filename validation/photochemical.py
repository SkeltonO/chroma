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


def _grid(wavelengths, minimum=2):
    wl = np.asarray(wavelengths, float)
    if (wl.ndim != 1 or wl.size < minimum or not np.all(np.isfinite(wl) & (wl > 0))
            or np.any(np.diff(wl) <= 0)):
        raise ValueError("expected strictly increasing positive wavelengths in nm")
    return wl


def _spectra(wl, *arrays):
    data = [np.asarray(v, float) for v in arrays]
    rank = max(v.ndim for v in data)
    for v in data:
        if v.shape[:1] != wl.shape or not np.all(np.isfinite(v) & (v >= 0)):
            raise ValueError("expected finite nonnegative spectra with wavelength on axis zero")
    return [v.reshape((len(wl),) + (1,)*(rank-v.ndim) + v.shape[1:]) for v in data]


def _integrate(values, wl):
    return np.tensordot(np.diff(wl), (values[1:] + values[:-1])/2, axes=1)


def _pchip_spectrum(wl, values, target):
    """Shape-preserving Hermite interpolation for a single measured channel."""
    h = np.diff(wl)
    secant = np.diff(values) / h
    slopes = np.zeros_like(values)
    # Weighted harmonic means on monotone runs, zero at peaks and plateaus.
    left, right = secant[:-1], secant[1:]
    same = (left != 0) & (np.sign(left) == np.sign(right))
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    slopes[1:-1][same] = ((w1 + w2)[same] /
                          (w1[same] / left[same] + w2[same] / right[same]))

    def endpoint(a, b, first, second):
        estimate = ((2 * a + b) * first - a * second) / (a + b)
        if np.sign(estimate) != np.sign(first):
            return 0.0
        return np.sign(first) * min(abs(estimate), 3 * abs(first))

    slopes[0] = endpoint(h[0], h[1], secant[0], secant[1])
    slopes[-1] = endpoint(h[-1], h[-2], secant[-1], secant[-2])
    i = np.minimum(np.searchsorted(wl, target, side="right") - 1, len(h) - 1)
    t = (target - wl[i]) / h[i]
    u = 1 - t
    # Bound roundoff to the local sample range, including flat plateaus.
    lo, hi = values[i], values[i+1]
    result = (u*u * ((1 + 2*t) * lo + t * h[i] * slopes[i])
              + t*t * ((1 + 2*u) * hi - u * h[i] * slopes[i+1]))
    return np.clip(result, np.minimum(lo, hi), np.maximum(lo, hi))


def resample_spectrum(wavelengths, values, new_wavelengths, *, method="linear"):
    """Resample linear spectral values within their measured wavelength range.

    Parameters
    ----------
    wavelengths : (m,) float64, ascending.
    values : (m,) or (m, k) float64.
    new_wavelengths : (p,) float64.
    method : "linear" (default) or "pchip" for shape-preserving piecewise
        cubic interpolation. With two samples both methods are linear.
        Channels retain their measured amplitudes, without normalization.

    Returns
    -------
    (p,) or (p, k) float64.
    """
    wl = _grid(wavelengths)
    target = _grid(new_wavelengths, 1)
    if target[0] < wl[0] or target[-1] > wl[-1]:
        raise ValueError("extrapolation outside measured spectrum")
    data, = _spectra(wl, values)
    if method not in ("linear", "pchip"):
        raise ValueError("expected linear or pchip spectral interpolation")
    if method == "pchip" and wl.size > 2:
        return np.apply_along_axis(lambda v: _pchip_spectrum(wl, v, target), 0, data)
    return np.apply_along_axis(lambda v: np.interp(target, wl, v), 0, data)


def layer_exposure(wavelengths, illuminant, reflectance, sensitivity,
                   integrate_trapezoid=True, *, filter_transmission=None):
    """Compute film-layer exposure by spectral integration.

    H_i = sum[ E(lambda) * T(lambda) * R(lambda) * S_i(lambda) * d lambda ]

    Parameters
    ----------
    wavelengths : (n,) float64, ascending, nm.
    illuminant : (n,) float64 — spectral power distribution E(lambda).
    reflectance : (n,) float64 — object spectral reflectance R(lambda).
    sensitivity : (n,) float64 — film-layer spectral sensitivity S_i(lambda).
    integrate_trapezoid : bool — trapezoidal rule (else simple sum * step).
    filter_transmission : optional (n,) passive transmission fractions in [0, 1].
        Applied to incident light before integration. No gain compensation or
        automatic white balance is applied, so filter exposure loss survives.

    Returns
    -------
    float64 exposure value (arbitrary units; relative).
    """
    wl = _grid(wavelengths)
    E, R, S = _spectra(wl, illuminant, reflectance, sensitivity)
    if filter_transmission is not None:
        transmission, = _spectra(wl, filter_transmission)
        if transmission.ndim != 1 or np.any(transmission > 1):
            raise ValueError("expected one passive transmission fraction per wavelength")
        E = E * transmission.reshape((wl.size,) + (1,) * (E.ndim - 1))
    product = E * R * S
    if integrate_trapezoid:
        return _integrate(product, wl)
    return np.tensordot(np.diff(wl), product[:-1], axes=1)


from .cineon import (transmittance_to_density as density_from_transmittance,
                     density_to_transmittance as transmittance_from_density)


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
    wl = _grid(wavelengths)
    c = np.asarray(dye_concentrations, dtype=np.float64)
    eps = np.asarray(dye_absorption_spectra, dtype=np.float64)
    if c.ndim != 1 or eps.shape != (c.size, wl.size):
        raise ValueError("expected one absorption spectrum per dye")
    if any(not np.all(np.isfinite(v) & (v >= 0)) for v in (eps, c, np.asarray(base_density), np.asarray(path_length))):
        raise ValueError("invalid dye parameters")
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
    wl = _grid(wavelengths)
    T, E, y = _spectra(wl, spectral_transmission, illuminant, observer_bar_y)
    weight = E*y
    den = _integrate(weight, wl)
    if np.any(den <= 0):
        raise ValueError("zero observer weight")
    return density_from_transmittance(_integrate(T*weight, wl)/den)


def cross_check_density_transmittance(n=10000, tol=1e-12):
    rng = np.random.default_rng(5)
    d = rng.uniform(0.0, 4.0, n)
    t = transmittance_from_density(d)
    d_back = density_from_transmittance(t)
    err = float(np.max(np.abs(d_back - d)))
    return {"max_abs_error": err, "pass": err < tol, "samples": int(n)}
