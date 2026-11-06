"""The film chain: negative -> print -> scan, all closed form.

Order matters and follows the physical path:
  linear light -> halation -> log exposure -> negative H&D -> dye crosstalk
  -> grain -> printer lights -> print H&D -> transmittance -> display encode

Every stage has a knob. Nothing is a LUT, nothing is a table lookup: the output
of any pixel depends only on its own value plus, for halation and grain, its
neighbours.
"""

import numpy as np

from . import curve as C
from . import stocks as S

LOG2_10 = 3.321928094887362


# ---------------------------------------------------------------- colour spaces

def srgb_to_linear(v):
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(v):
    v = np.clip(v, 0.0, None)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)


# ---------------------------------------------------------------- halation

def _gauss_blur(img, radius):
    """Separable Gaussian via FFT. radius in pixels, sigma = radius / 2."""
    if radius <= 0:
        return img
    h, w = img.shape[:2]
    sigma = max(radius / 2.0, 1e-3)
    fy = np.fft.fftfreq(h)
    fx = np.fft.rfftfreq(w)
    ky = np.exp(-2.0 * (np.pi * fy * sigma) ** 2)[:, None, None]
    kx = np.exp(-2.0 * (np.pi * fx * sigma) ** 2)[None, :, None]
    f = np.fft.rfft2(img, axes=(0, 1))
    return np.fft.irfft2(f * ky * kx, s=(h, w), axes=(0, 1))


def halation(img_linear, amount, threshold=0.55, radius=9.0, weights=(1.0, 0.55, 0.25)):
    """Light scattered in the base, re-exposed onto the emulsion.

    red bleeds furthest because it penetrates the base deepest.
    """
    if amount <= 0:
        return img_linear
    excess = np.clip(img_linear - threshold, 0.0, None)
    bloom = _gauss_blur(excess, radius)
    return img_linear + amount * bloom * np.asarray(weights, dtype=np.float64)


# ---------------------------------------------------------------- grain

def _grain(h, w, amount, size, cols, rng):
    if amount <= 0:
        return np.zeros((h, w, cols))
    common = rng.standard_normal((h, w))
    per = rng.standard_normal((h, w, cols))
    n = 0.65 * common[..., None] + 0.35 * per
    if size > 0:
        n = _gauss_blur(n, size)
        n /= max(n.std(), 1e-6)
    return n * amount


# ---------------------------------------------------------------- calibration

def _calibrate(stock, contrast):
    """Print speed and linear gain so mid-grey sits on the stock's print density."""
    neg = {**stock["neg"], "gamma": stock["neg"]["gamma"] * contrast}
    prt = stock["prt"]
    speed = C.calibrate_speed(neg, prt, stock["print_density"])
    transmittance = 10.0 ** -stock["print_density"]
    gain = 0.18 / transmittance
    return neg, prt, speed, gain


# ---------------------------------------------------------------- the chain

def chain(
    rgb,
    stock,
    *,
    exposure=0.0,
    wb=(1.0, 1.0, 1.0),
    printer=(0.0, 0.0, 0.0),
    contrast=1.0,
    saturation=None,
    halation_amount=None,
    halation_radius=9.0,
    grain_amount=None,
    grain_size=0.8,
    seed=0,
    input_is_linear=False,
    display=True,
):
    """Render RGB through the film chain.

    rgb            HxWx3, 0..1, sRGB-encoded unless input_is_linear
    stock          entry from stocks.STOCKS
    exposure       stops of scene exposure, the box-speed dial
    wb             per-channel gain applied in scene linear (white balance)
    printer        printer lights, per-channel stops of print exposure
    contrast       scales the negative's straight-line slope
    saturation     1.0 = stock as modelled; <1 pulls dye crosstalk apart
    halation_amount, grain_amount override the stock defaults; 0 disables
    display        True encodes to sRGB, False returns linear light
    """
    rgb = np.asarray(rgb, dtype=np.float64)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("expected HxWx3 RGB")

    lin = rgb if input_is_linear else srgb_to_linear(rgb)

    if stock.get("monochrome"):
        y = lin @ np.array([0.2126, 0.7152, 0.0722])
        lin = np.repeat(y[..., None], 3, axis=2)

    lin = lin * np.asarray(wb, dtype=np.float64) * (2.0 ** exposure)

    if halation_amount is None:
        halation_amount = stock["halation"]
    weights = (1.0, 1.0, 1.0) if stock.get("monochrome") else (1.0, 0.55, 0.25)
    lin = halation(lin, halation_amount, radius=halation_radius, weights=weights)
    lin = np.clip(lin, 1e-8, None)

    neg, prt, speed, gain = _calibrate(stock, contrast)

    speed_balance = stock["speed_balance"]
    x = np.log2(lin / 0.18) + np.asarray(speed_balance)
    d_neg = C.curve(x, **neg)

    if saturation is not None and saturation != 1.0:
        m = np.asarray(stock["crosstalk"])
        m = np.eye(3) + (m - np.eye(3)) * saturation
    else:
        m = np.asarray(stock["crosstalk"])
    d_neg = d_neg @ m.T

    if grain_amount is None:
        grain_amount = stock["grain"]
    h, w = d_neg.shape[:2]
    rng = np.random.default_rng(seed)
    n = _grain(h, w, grain_amount, grain_size, 3, rng)
    t = np.clip((d_neg - neg["dmin"]) / max(neg["dmax"] - neg["dmin"], 1e-6), 0, 1)
    d_neg = d_neg + n * (0.06 * 4.0 * t * (1.0 - t))

    x_print = -LOG2_10 * d_neg + np.asarray(printer)
    d_print = C.curve(x_print, **{**prt, "speed": speed})

    out = C.density_to_linear(d_print) * gain
    out = np.clip(out, 0.0, None)

    return linear_to_srgb(out) if display else out


def render(rgb, stock_name, **kw):
    return chain(rgb, S.get(stock_name), **kw)
