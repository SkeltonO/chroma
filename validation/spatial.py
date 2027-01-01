"""Measurements on isolated linear-light targets, with frequency in cycles/pixel."""
import numpy as np


def analyze(path, mode):
    a = np.load(path, allow_pickle=False).astype(float)
    if a.ndim != 2 or min(a.shape) < 16 or not np.isfinite(a).all():
        raise ValueError("expected a finite 2D linear plane at least 16x16")
    if mode == "grain":
        # Flat field only. Hann window suppresses discontinuities at tile edges.
        h, w = a.shape
        window = np.outer(np.hanning(h), np.hanning(w))
        residual = a - a.mean()
        power = abs(np.fft.fft2(residual*window))**2 / np.sum(window**2)
        freq = np.hypot(np.fft.fftfreq(h)[:, None], np.fft.fftfreq(w))
        bands = np.linspace(0, .5, 9)
        return dict(mean=float(a.mean()), rms=float(a.std()), edges=bands.tolist(),
                    mean_power=[float(power[(freq >= l) & (freq < r)].mean())
                                for l, r in zip(bands, bands[1:])])
    if mode == "mtf":
        # Straight vertical step, no slant correction or pixel aperture compensation.
        line = np.diff(a.mean(axis=0))
        spectrum = abs(np.fft.rfft(line))
        if spectrum[0] < 1e-12:
            raise ValueError("no edge contrast")
        return dict(cycles_per_pixel=np.fft.rfftfreq(len(line)).tolist(),
                    mtf=(spectrum/spectrum[0]).tolist())
    if mode != "halation":
        raise ValueError("unknown target")
    # Isolated positive impulse after subtraction of the dark background.
    if a.min() < 0 or a.sum() <= 0:
        raise ValueError("expected nonnegative impulse with positive energy")
    y, x = np.unravel_index(a.argmax(), a.shape)
    yy, xx = np.ogrid[:a.shape[0], :a.shape[1]]
    radius = np.hypot(yy-y, xx-x)
    return dict(center=[int(y), int(x)], energy_outside={
        str(r): float(a[radius > r].sum()/a.sum()) for r in (1, 2, 4, 8, 16)})
