"""Offline sampled-stock experiments with explicit incident spectra.

Supply reflectance, never reconstructed RGB. The caller supplies developed dye
amounts between stages, so no H&D fit, observer, or scanner is implied here.
Samples use nm on axis zero. Layer order must match the source's recorded
conditions. Relative SPDs must share a scale when comparing absolute exposure.
"""

from dataclasses import dataclass

import numpy as np

from .photochemical import (_grid, layer_exposure, resample_spectrum,
                            spectral_transmission_curve)


# Chemical quantities are distinct even when their sample shapes match.
_UNITS = {
    "sensitivity": "relative",
    "absorption": "D/unit dye",
    "illuminant": "relative/nm",
    "transmission": "fraction",
}


@dataclass(frozen=True)
class Samples:
    """One SPD/filter or three layer curves, with original source encoding.

    Metadata describes the supplied values. It does not certify a licence or
    turn synthetic observations into measured stock data.
    """
    kind: str
    wavelengths_nm: tuple
    values: tuple
    units: str
    source_id: str
    conditions: str
    uncertainty: str
    rights: str
    encoding: str = "linear"

    def __post_init__(self):
        if self.kind not in _UNITS or self.units != _UNITS[self.kind]:
            raise ValueError("incompatible spectral quantity or units")
        if not all(isinstance(v, str) and v.strip() for v in
                   (self.source_id, self.conditions, self.uncertainty, self.rights)):
            raise ValueError("missing spectral provenance")
        wl = _grid(self.wavelengths_nm)
        data = np.asarray(self.values, float)
        shape = (wl.size, 3) if self.kind in ("sensitivity", "absorption") else wl.shape
        if data.shape != shape or not np.isfinite(data).all():
            raise ValueError(f"expected finite {self.kind} samples of shape {shape}")
        if self.encoding == "log10" and self.kind == "sensitivity":
            with np.errstate(over="ignore", under="ignore"):
                linear = np.power(10., data)
            if not np.all(np.isfinite(linear) & (linear > 0)):
                raise ValueError("sensitivity outside float64 range")
        elif self.encoding != "linear" or np.any(data < 0):
            raise ValueError("expected nonnegative linear values or log10 sensitivity")
        if self.kind == "transmission" and np.any(data > 1):
            raise ValueError("filter transmission must not exceed one")
        # Copy nested input so neither array mutations nor list aliases edit a profile.
        object.__setattr__(self, "wavelengths_nm", tuple(wl.tolist()))
        rows = data.tolist()
        object.__setattr__(self, "values", tuple(map(tuple, rows)) if data.ndim == 2 else tuple(rows))

    def sample(self, grid):
        """Decode log sensitivity before interpolation, without renormalizing."""
        data = np.asarray(self.values)
        if self.encoding == "log10":
            data = np.power(10., data)
        return resample_spectrum(self.wavelengths_nm, data, grid, method="pchip")


def _require(curve, kind):
    if not isinstance(curve, Samples) or curve.kind != kind:
        raise ValueError(f"expected sampled {kind}")
    return curve


@dataclass(frozen=True)
class Stock:
    stock_id: str
    sensitivity: Samples
    absorption: Samples

    def __post_init__(self):
        if not isinstance(self.stock_id, str) or not self.stock_id.strip():
            raise ValueError("stock identifier required")
        _require(self.sensitivity, "sensitivity")
        _require(self.absorption, "absorption")

    def transmission(self, grid, dye_amounts):
        return spectral_transmission_curve(grid, dye_amounts, self.absorption.sample(grid).T)


@dataclass(frozen=True)
class SpectralPair:
    negative: Stock
    print_stock: Stock
    reference_light: Samples
    printer_light: Samples
    projector_light: Samples

    def __post_init__(self):
        if not all(isinstance(stock, Stock) for stock in (self.negative, self.print_stock)):
            raise ValueError("negative and print stocks required")
        for light in (self.reference_light, self.printer_light, self.projector_light):
            _require(light, "illuminant")

    def capture(self, grid, reflectance, *, mode, scene_light=None, custom_light=None,
                capture_filter=None):
        """Return raw layer exposure, or correct scene white to reference white.

        Balanced uses the reference light at equal integrated radiant power.
        Gains use unfiltered whites so filtration still changes colour and exposure.
        Stock Native takes the scene SPD directly. Custom Spectral explicitly
        substitutes an experimenter's SPD, e.g. a mixed source.
        """
        if mode not in ("Balanced", "Stock Native", "Custom Spectral"):
            raise ValueError("unsupported capture mode")
        if mode == "Custom Spectral":
            if scene_light is not None:
                raise ValueError("provide only custom_light for Custom Spectral")
            light = custom_light
        else:
            if custom_light is not None:
                raise ValueError("custom_light requires Custom Spectral")
            light = scene_light
        wl = _grid(grid)
        scene = _require(light, "illuminant").sample(wl)
        sensitivity = self.negative.sensitivity.sample(wl)
        subject = np.asarray(reflectance, float)
        if subject.shape != wl.shape or not np.all((subject >= 0) & (subject <= 1)):
            raise ValueError("expected one reflectance fraction per wavelength")
        filt = None if capture_filter is None else _require(capture_filter, "transmission").sample(wl)
        exposure = layer_exposure(wl, scene, subject, sensitivity, filter_transmission=filt)
        if mode != "Balanced":
            return exposure
        reference = self.reference_light.sample(wl)
        white = np.ones_like(wl)
        native_white = layer_exposure(wl, scene, white, sensitivity)
        reference_white = layer_exposure(wl, reference, white, sensitivity)
        if np.any(native_white <= 0) or np.any(reference_white <= 0):
            raise ValueError("cannot balance an unexposed layer")
        power_ratio = (layer_exposure(wl, scene, white, white) /
                       layer_exposure(wl, reference, white, white))
        return exposure * (reference_white / native_white) * power_ratio

    def print_exposure(self, grid, negative_dyes):
        return layer_exposure(grid, self.printer_light.sample(grid),
                              self.negative.transmission(grid, negative_dyes),
                              self.print_stock.sensitivity.sample(grid))

    def projected_spd(self, grid, print_dyes):
        return self.projector_light.sample(grid) * self.print_stock.transmission(grid, print_dyes)
