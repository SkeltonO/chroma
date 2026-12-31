"""The film chain: negative -> print -> scan, all closed form.

Order matters and follows the physical path:
  linear light -> neg halation -> log exposure -> negative H&D -> dye crosstalk
  -> neg grain -> printer lights -> print H&D -> prt grain
  -> print transmittance -> prt halation -> projector -> display encode

Each side of the film carries its own texture, as real stock does: the negative
and the print both have grain, and both bloom. `texture_sync` keeps the two
groups moving together (the default), which is one texture set applied where the
negative is developed. `texture_sync=False` runs both stages, each with its own
values and seed.

Every stage has a knob. Nothing is a LUT, nothing is a table lookup: the output
of any pixel depends only on its own value plus, for halation and grain, its
neighbours. The print-stage halation is spatial and lives in `finish_display`,
so the per-pixel maths never tries to blur.
"""

import numpy as np

from . import curve as C
from . import spaces as SP
from . import stocks as S

LOG2_10 = 3.321928094887362


# ---------------------------------------------------------------- colour spaces

def srgb_to_linear(v):
    v = np.asarray(v, dtype=np.float64)
    # the base is clamped so np.where does not evaluate a negative power
    return np.where(v <= 0.04045, v / 12.92, np.power(np.maximum(v + 0.055, 0.0) / 1.055, 2.4))


def linear_to_srgb(v):
    v = np.clip(v, 0.0, None)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)


# ---------------------------------------------------------------- output spaces
#
# The counterpart of the input transfers: the finished print can leave in the
# timeline's own encoding instead of sRGB, so no downstream CST is needed.
# These mirror filmlab::encodeTimeline in filmlab_core.h.

OUTPUTS = ("srgb", "linear", "rec709_gamma24", "davinci_intermediate", "acescct")


def decode_output(encoded, output="srgb", *, signed=False):
    """Inverse of `encode_output`: back to linear Rec.709 light.

    The panel renders the look in its chosen output space and uses this to show
    the same colours on screen whatever the output encoding is.
    """
    if output not in OUTPUTS:
        raise ValueError(f"unknown output space {output!r}; expected one of {OUTPUTS}")
    v = np.asarray(encoded, dtype=np.float64)
    if output == "srgb":
        return srgb_to_linear(v)
    if output == "linear":
        return v
    if output == "rec709_gamma24":
        return np.power(np.clip(v, 0.0, None), 2.4)
    if output == "davinci_intermediate":
        dwg = np.where(v > DI_BREAK,
                       np.power(2.0, v / DI_C - DI_B) - DI_A,
                       v / DI_M)
        return SP.to_rec709(dwg if signed else np.maximum(dwg, 0.0), "davinci_wide")
    ap1 = np.where(v <= ACESCCT_BREAK,
                   (v - ACESCCT_B) / ACESCCT_A,
                   np.power(2.0, np.clip(v, -50.0, 50.0) * ACESCCT_C - ACESCCT_D))
    return SP.to_rec709(ap1, "aces_ap1")


def encode_output(linear, output="srgb", *, signed=False):
    """Encode finished print transmittance for the timeline or the next node."""
    if output not in OUTPUTS:
        raise ValueError(f"unknown output space {output!r}; expected one of {OUTPUTS}")
    v = np.asarray(linear, dtype=np.float64)
    if not signed or output in ("srgb", "rec709_gamma24"):
        v = np.maximum(v, 0.0)
    if output == "srgb":
        return linear_to_srgb(v)
    if output == "linear":
        return v
    if output == "rec709_gamma24":
        return np.power(v, 1.0 / 2.4)
    if output == "davinci_intermediate":
        dwg = SP.from_rec709(v, "davinci_wide")
        if not signed:
            dwg = np.maximum(dwg, 0.0)
        return np.where(dwg <= 0.00262409, dwg * DI_M,
                        (np.log2(np.maximum(dwg + DI_A, 1e-30)) + DI_B) * DI_C)
    ap1 = SP.from_rec709(v, "aces_ap1")
    if not signed:
        ap1 = np.maximum(ap1, 0.0)
    return np.where(ap1 <= 0.0078125, ACESCCT_A * ap1 + ACESCCT_B,
                    (np.log2(np.maximum(ap1, 1e-30)) + ACESCCT_D) / ACESCCT_C)


# ---------------------------------------------------------------- input transfers
#
# The chain wants scene light. A host may hand over any of these instead, and
# decoding here saves the user a CST node - the same job Contour's input
# selector does. DaVinci Intermediate constants are Blackmagic's published pair
# (a=0.0075, b=7, c=0.07329248, m=10.44426855); ACEScct is ACES S-2016-001.

ACESCCT_BREAK = 0.155251141552511
ACESCCT_A = 10.5402377416545
ACESCCT_B = 0.0729055341958355
ACESCCT_C = 17.52
ACESCCT_D = 9.72

DI_A = 0.0075
DI_B = 7.0
DI_C = 0.07329248
DI_M = 10.44426855
DI_BREAK = 0.02740668

TRANSFERS = ("srgb", "linear", "acescct", "davinci_intermediate",
             "aces", "davinci_wide", "logc3", "slog3", "redlog3g10")

# The four original keys decode a transfer on Rec.709 primaries. The rest decode
# a whole camera space: log or gamma encoding *and* its primaries, rotated into
# the engine's Rec.709 scene light. A transfer alone is not a colour space, which
# is why the old four could not honestly claim ACES or ARRI.
_SPACE_TRANSFER = {
    "aces": ("acescct", "aces_ap1"),
    "davinci_wide": ("davinci_intermediate", "davinci_wide"),
    "logc3": ("logc3", "arri_wide_gamut_3"),
    "slog3": ("slog3", "s_gamut3_cine"),
    "redlog3g10": ("log3g10", "red_wide_gamut"),
}


def _decode_log(v, transfer, *, signed=False):
    """The log/gamma inverse alone, primaries untouched."""
    x = np.asarray(v, dtype=np.float64)
    if not signed:
        x = np.maximum(x, 0.0)
    if transfer == "acescct":
        with np.errstate(invalid="ignore"):
            log_branch = (x - ACESCCT_B) / ACESCCT_A
            lin_branch = np.power(2.0, x * ACESCCT_C - ACESCCT_D)
        return np.where(x <= ACESCCT_BREAK, log_branch, lin_branch)
    if transfer == "davinci_intermediate":
        with np.errstate(invalid="ignore"):
            log_branch = np.power(2.0, x / DI_C - DI_B) - DI_A
            lin_branch = x / DI_M
        return np.where(x > DI_BREAK, log_branch, lin_branch)
    if transfer == "logc3":
        return SP.logc3_to_linear(x)
    if transfer == "slog3":
        return SP.slog3_to_linear(x)
    if transfer == "log3g10":
        return SP.log3g10_to_linear(x, signed=signed)
    raise ValueError(f"unknown log transfer {transfer!r}")


def decode_transfer(v, transfer="srgb", *, signed=False):
    """Scene linear light from the space the source was encoded with."""
    if transfer == "linear":
        return np.asarray(v, dtype=np.float64)
    if transfer == "srgb":
        return srgb_to_linear(v)
    if transfer == "acescct" or transfer == "davinci_intermediate":
        return _decode_log(v, transfer, signed=signed)
    space = _SPACE_TRANSFER.get(transfer)
    if space is None:
        raise ValueError(f"unknown input transfer {transfer!r}; expected one of {TRANSFERS}")
    # A named camera space is a transfer and a gamut. A flat list of code
    # values is not RGB: matmul would treat the list length as the channel
    # count and fail, or worse, succeed on a length that happens to be 3
    # for the wrong reason. Callers pass RGB on the last axis.
    rgb = np.asarray(v)
    if rgb.shape[-1:] != (3,):
        raise ValueError(
            f"{transfer} decodes a gamut and a transfer, so the last axis must be RGB; "
            f"got shape {rgb.shape}"
        )
    log, primaries = space
    if signed:
        return SP.to_rec709(_decode_log(v, log, signed=True), primaries)
    lin = np.maximum(_decode_log(v, log), 0.0)
    return np.maximum(SP.to_rec709(lin, primaries), 0.0)



# ---------------------------------------------------------------- halation

def _gauss_blur(img, radius, mode="edge"):
    """Separable Gaussian via FFT. radius in pixels, sigma = radius / 2.

    Padded before the transform: an FFT convolution is circular, so an
    unpadded bright window at one edge would bloom onto the opposite edge.
    """
    if radius <= 0:
        return img
    h, w = img.shape[:2]
    sigma = max(radius / 2.0, 1e-3)
    pad = int(np.ceil(3.0 * sigma))
    # clamp on a small frame: 3 sigma of a large radius around a thumbnail would
    # allocate a buffer far larger than the image
    pad = min(pad, max(h, w))
    hp, wp = h + 2 * pad, w + 2 * pad
    padding = ((pad, pad), (pad, pad)) + ((0, 0),) * (img.ndim - 2)
    p = np.pad(img, padding, mode=mode)
    fy = np.fft.fftfreq(hp)
    fx = np.fft.rfftfreq(wp)
    ky = np.exp(-2.0 * (np.pi * fy * sigma) ** 2)[:, None, None]
    kx = np.exp(-2.0 * (np.pi * fx * sigma) ** 2)[None, :, None]
    f = np.fft.rfft2(p, axes=(0, 1))
    out = np.fft.irfft2(f * ky * kx, s=(hp, wp), axes=(0, 1))
    return out[pad:pad + h, pad:pad + w]


def halation(img_linear, amount, threshold=0.55, radius=9.0, weights=(1.0, 0.55, 0.25)):
    """Light scattered in the base, re-exposed onto the emulsion.

    red bleeds furthest because it penetrates the base deepest.
    """
    if amount <= 0:
        return img_linear
    excess = np.clip(img_linear - threshold, 0.0, None)
    bloom = _gauss_blur(excess, radius, mode="edge")
    return img_linear + amount * bloom * np.asarray(weights, dtype=np.float64)


# ---------------------------------------------------------------- grain

def _gauss_blur_xy(img, rx, ry, mode="edge"):
    """Anisotropic separable Gaussian (FFT), radii in pixels."""
    if rx <= 0 and ry <= 0:
        return img
    h, w = img.shape[:2]
    sx = max(rx / 2.0, 1e-3)
    sy = max(ry / 2.0, 1e-3)
    pad = int(np.ceil(3.0 * max(sx, sy)))
    pad = min(pad, max(h, w))
    hp, wp = h + 2 * pad, w + 2 * pad
    padding = ((pad, pad), (pad, pad)) + ((0, 0),) * (img.ndim - 2)
    p = np.pad(img, padding, mode=mode)
    fy = np.fft.fftfreq(hp)
    fx = np.fft.rfftfreq(wp)
    ky = np.exp(-2.0 * (np.pi * fy * sy) ** 2)[:, None, None]
    kx = np.exp(-2.0 * (np.pi * fx * sx) ** 2)[None, :, None]
    f = np.fft.rfft2(p, axes=(0, 1))
    out = np.fft.irfft2(f * ky * kx, s=(hp, wp), axes=(0, 1))
    return out[pad:pad + h, pad:pad + w]


def _grain(h, w, amount, size, cols, rng, colour=0.35, iso=400.0,
           shadow_lift=0.0, shadow_reach=0.2, size_variance=0.0,
           speed_bias=(1.0, 1.0, 1.0), shape=0.0):
    """Density noise with the knobs a real grain model needs.

    amount    strength at mid density
    size      clump size in pixels
    colour    0 is one shared field (perfectly correlated layers), 1 is three
              independent ones; PhotoChemist calls the inverse layer correlation
    iso       film speed: a faster stock is grainier, by sqrt(ISO/100)/2
    shadow_lift / shadow_reach
              extra grain in the shadows, because the smallest exposure is the
              most starved of photons. Reach sets how far up the range it fades
    size_variance
              a second, larger clump size mixed in, so clumps are not one size
    speed_bias per-channel strength, R/G/B
    shape     anisotropic clumps: 0 round, 1 horizontally stretched
    """
    if amount <= 0:
        return np.zeros((h, w, cols))
    common = rng.standard_normal((h, w))
    per = rng.standard_normal((h, w, cols))
    c = float(np.clip(colour, 0.0, 1.0))
    n = (1.0 - c) * common[..., None] + c * per
    if size > 0:
        if size_variance > 0.0:
            # two clump populations, mixed: the variance is in the *size*, which
            # is what stops a grain field reading as Gaussian noise
            big = size * (1.0 + 2.0 * float(np.clip(size_variance, 0.0, 1.0)))
            a = _gauss_blur_xy(n, size * (1.0 + shape), size * (1.0 - 0.5 * shape), mode="wrap")
            b = _gauss_blur_xy(n, big * (1.0 + shape), big * (1.0 - 0.5 * shape), mode="wrap")
            n = 0.65 * a + 0.35 * b
        else:
            n = _gauss_blur_xy(n, size * (1.0 + shape), size * (1.0 - 0.5 * shape), mode="wrap")
    n = n / max(float(n.std()), 1e-6)
    amp = amount * np.sqrt(max(float(iso), 1.0) / 100.0) / 2.0
    n = n * amp * np.asarray(speed_bias, dtype=np.float64)
    if shadow_lift > 0.0:
        # a shadow-weighted copy, blended in: the same field, different envelope
        n = n * (1.0 + float(shadow_lift))
    return n


def grain_envelope(t, density=1.0, shadow_lift=0.0, shadow_reach=0.2):
    """How strongly grain rides this density: a mid-tone hump plus a shadow toe."""
    hump = 4.0 * t * (1.0 - t)
    env = (1.0 - density) + density * hump
    if shadow_lift > 0.0:
        reach = max(float(shadow_reach), 1e-3)
        toe = np.clip((reach - t) / reach, 0.0, 1.0) ** 2
        env = env + float(shadow_lift) * toe
    return env


# ---------------------------------------------------------------- calibration

def _bcast(v):
    """A scalar or a 3-tuple, as an array of three layer values."""
    a = np.asarray(v, dtype=np.float64)
    return np.full(3, float(a)) if a.ndim == 0 else a


def neg_vectors(stock):
    """The negative curve with every parameter spread over the three layers.

    Real film layers do not share a curve: the blue layer reaches a higher
    density than the red one and each has its own base density. Allowing a
    per-layer value is what lets the model match a measured datasheet instead
    of averaging three curves into a compromise.
    """
    neg = stock["neg"]
    out = {k: _bcast(neg[k]) for k in ("gamma", "dmin", "dmax", "toe", "shoulder")}
    speed = np.asarray(neg["speed"], dtype=np.float64).ravel()
    out["speed"] = float(speed[0])
    return out


def interimage(m, competition):
    """Developer competition: shared developer makes the layers talk more.

    Real development depletes the chemistry where one layer is active, so
    neighbouring layers develop slightly less. That shows up as stronger
    off-diagonal coupling, which is what this scales.
    """
    if competition <= 0.0:
        return m
    m = np.asarray(m, dtype=np.float64)
    eye = np.eye(3)
    boosted = eye + (m - eye) * (1.0 + float(competition))
    return boosted / boosted.sum(axis=1, keepdims=True)


def crosstalk_matrix(stock, saturation=1.0):
    """Row-normalised dye crosstalk.

    Rows must sum to one. A matrix that sums above one invents density out of
    nothing, so mid-grey can never be calibrated and the error changes with
    every stock. Normalising makes the matrix redistribute density, which is
    what a mixed dye set does.
    """
    m = np.asarray(stock["crosstalk"], dtype=np.float64)
    m = m / m.sum(axis=1, keepdims=True)
    if saturation != 1.0:
        m = np.eye(3) + (m - np.eye(3)) * saturation
    return m


def developed_print(prt, push=0.0):
    """The print after push or pull development, in stops.

    A print is developed to completion, so it moves less than a camera negative
    does: a stop of print push firms the curve by about a tenth, not a sixth,
    and lifts the base far less. Values may be per-layer arrays, so the same
    arithmetic works on the fit.
    """
    if push == 0.0:
        return prt
    return {
        **prt,
        "gamma": np.asarray(prt["gamma"], dtype=np.float64) * (1.0 + 0.10 * push),
        "dmax": np.asarray(prt["dmax"], dtype=np.float64) * (1.0 + 0.04 * push),
        "dmin": np.asarray(prt["dmin"], dtype=np.float64) + 0.015 * push,
    }


def couple_density(d, m, competition=0.0, inhibition=0.0,
                   weak_protection=0.0, dmin=None, dmax=None):
    """Dye coupling with per-pixel inhibition and weak-channel protection.

    `inhibition` is the real effect PhotoChemist exposes: as one layer develops
    densely it starves its neighbours, so the off-diagonal coupling is strongest
    in the shadows and fades in the highlights. `weak_protection` keeps the
    least-exposed channel from being lifted by the others, which is what holds
    a neutral shadow neutral instead of drifting magenta.

    `m` is already row-normalised. `dmin`/`dmax` set the normalising window; the
    caller passes the stage's own.
    """
    m = interimage(np.asarray(m, dtype=np.float64), competition)
    d = np.asarray(d, dtype=np.float64)
    if inhibition > 0.0 and dmin is not None and dmax is not None:
        span = np.maximum(np.asarray(dmax, np.float64) - np.asarray(dmin, np.float64), 1e-6)
        t = np.clip((d - np.asarray(dmin, np.float64)) / span, 0.0, 1.0).mean(axis=-1)
        k = np.clip(float(inhibition), 0.0, 1.0) * t[..., None, None]
        eye = np.eye(3)
        mp = eye + (m - eye) * (1.0 - k)
        out = np.einsum("...ij,...j->...i", mp, d)
    else:
        out = d @ m.T
    if weak_protection > 0.0:
        # the coupled lift added to the weakest layer is given back to it
        added = out - d
        idx = np.argmin(d, axis=-1)[..., None]
        mask = np.zeros_like(d)
        np.put_along_axis(mask, idx, 1.0, axis=-1)
        out = out - np.clip(float(weak_protection), 0.0, 1.0) * added * mask
    return out


def spectral_sharpening(lin, m, amount):
    """Partially invert the dye set's own mixing before exposure.

    Spectral sharpening is not a saturation slider: it is the correction that
    undoes the overlap of the three emulsions' sensitivities, so what the layers
    see is closer to the three primaries the scene actually had. Applying the
    inverse of the crosstalk matrix a fraction of the way does exactly that, and
    it cannot invent colour the frame does not contain.
    """
    a = float(np.clip(amount, 0.0, 1.0))
    if a <= 0.0:
        return lin
    inv = np.linalg.inv(np.asarray(m, dtype=np.float64))
    mix = np.eye(3) + (inv - np.eye(3)) * a
    out = np.asarray(lin, dtype=np.float64) @ mix.T
    return np.maximum(out, 0.0)


def neutralise(d_print, stock, amount, prt):
    """Per-stock neutralisation curve, in print density.

    The stock carries three per-channel offsets measured at shadow, mid and
    highlight. They are the curve that takes the stock's own cast out without
    moving mid-grey, which is what Genesis calls Neutralize Curves. The offsets
    are baked by tools/make_neutralize.py from the stock's own render.
    """
    a = float(np.clip(amount, 0.0, 1.0))
    curve = stock.get("neutralize")
    if a <= 0.0 or not curve:
        return d_print
    lo = np.asarray(prt["dmin"], dtype=np.float64)
    hi = np.asarray(prt["dmax"], dtype=np.float64)
    t = np.clip((d_print - lo) / np.maximum(hi - lo, 1e-6), 0.0, 1.0)
    pts = np.asarray(curve, dtype=np.float64)          # 3 levels x 3 channels
    lo_w = np.clip((0.5 - t) / 0.5, 0.0, 1.0)
    hi_w = np.clip((t - 0.5) / 0.5, 0.0, 1.0)
    off = pts[0] * lo_w + pts[2] * hi_w + pts[1] * (1.0 - lo_w - hi_w)
    return d_print + a * off



def _x_for_density(prt, target, speed):
    """Print exposure x such that the print curve returns target density."""
    lo, hi = -24.0, 24.0
    d_lo = C.curve(lo, **{**prt, "speed": speed})
    d_hi = C.curve(hi, **{**prt, "speed": speed})
    if not (d_lo < target < d_hi):
        raise ValueError(
            f"print_density {target:.3f} unreachable with this print curve "
            f"(range {d_lo:.3f}..{d_hi:.3f}); adjust prt.dmin / prt.dmax"
        )
    for _ in range(80):
        mid = (lo + hi) / 2
        if C.curve(mid, **{**prt, "speed": speed}) > target:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def developed_negative(neg, push=0.0):
    """The negative after push or pull development, in stops.

    Pushing exposes less and develops longer: the straight line steepens, the
    ceiling rises a little and the base fog lifts. Pulling does the opposite.
    This is a first-order model of that, not a measurement — the datasheets do
    not publish per-push curves.
    """
    if push == 0.0:
        return neg
    return {
        **neg,
        "gamma": neg["gamma"] * (1.0 + 0.15 * push),
        "dmax": neg["dmax"] * (1.0 + 0.05 * push),
        "dmin": neg["dmin"] + 0.02 * push,
    }


def printer_stops(points):
    """Lab printer points -> stops. 25 is neutral and one point is 1/12 stop.

    The direction feels backwards until you remember what the printer does:
    more light means more print exposure, so a *higher* number prints *darker*.
    """
    return np.asarray([(float(p) - 25.0) / 12.0 for p in points], dtype=np.float64)


def condition_exposure(lin, input_range, target_range, pivot=0.18, saturation_aware=1.0, *, signed=False):
    """Map the scene's stops into the stock's usable window.

    A 16-stop HDR capture throws away most of a negative's shoulder. Compressing
    it into the stock's range before exposure is what a Technicolor-style
    contrast control did in the lab, and it keeps highlights on the curve.
    """
    if not input_range or not target_range or input_range <= 0:
        return lin
    scale = float(target_range) / float(input_range)
    magnitude = np.abs(lin) if signed else lin
    x = np.log2(np.maximum(magnitude, 1e-8) / pivot) * scale
    per_channel = pivot * np.power(2.0, x)
    if signed:
        per_channel *= np.sign(lin)

    # Per-channel rescaling stretches each layer by its own factor, which
    # exaggerates colour as the range compresses. At full awareness the scene's
    # luminance is what gets rescaled and every channel keeps its ratio to it.
    a = float(np.clip(saturation_aware, 0.0, 1.0))
    if a <= 0.0:
        return per_channel
    y = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    if signed:
        y = np.abs(y)
    y_scaled = pivot * np.power(2.0, np.log2(np.maximum(y, 1e-8) / pivot) * scale)
    ratio = (y_scaled / np.maximum(y, 1e-8))[..., None]
    if signed:
        ratio = np.where(y[..., None] <= 1e-8, 1., ratio)
    return per_channel * (1.0 - a) + lin * ratio * a


def apply_mtf(lin, acutance, softness, radius):
    """Film's modulation transfer: a soft roll-off plus an edge overshoot.

    Real film MTF rises above 100% in the mid frequencies (the adjacency
    effect) before it falls off at the top. Softness is the fall-off; acutance
    is the overshoot. Both act on luminance so they cannot invent colour.
    """
    if acutance <= 0.0 and softness <= 0.0:
        return lin
    y = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    low = _gauss_blur(y[..., None], radius, mode="edge")[..., 0]
    detail = y - low
    shaped = y + acutance * detail - softness * detail
    gain = shaped / np.maximum(y, 1e-6)
    return lin * np.clip(gain, 0.0, 4.0)[..., None]


# Approximate colour-temperature shifts for the filters a set actually uses.
# These are white-balance gains, not spectral curves: honest enough to shoot a
# tungsten stock in daylight, not a substitute for the real filter's curve.
FILTERS = {
    "none": (1.0, 1.0, 1.0),
    "85": (1.000, 0.880, 0.700),       # daylight stock in tungsten light
    "85B": (1.000, 0.840, 0.630),
    "80A": (0.620, 0.800, 1.000),      # tungsten stock in daylight
    "81EF": (1.000, 0.960, 0.900),
    "CTO 1/4": (1.000, 0.940, 0.820),
    "CTB 1/4": (0.860, 0.940, 1.000),
}


def camera_filter(lin, name):
    """A filter in front of the film. Applied before exposure, like a real one."""
    gain = FILTERS.get(name)
    if not gain or gain == (1.0, 1.0, 1.0):
        return lin
    return lin * np.asarray(gain, dtype=np.float64)


def digital_contrast_curve(rgb, contrast=1.0, pivot=0.18, *, signed=False):
    """An S-free contrast about a pivot, in log light.

    The digital path has no negative curve to lean on, so it gets its own
    contrast: the pivot is the value that does not move, and everything else
    expands or compresses around it in stops. Clip and roll-off happen later,
    with the same black point and highlight softness the film path uses.
    """
    c = float(contrast)
    if c == 1.0:
        return rgb
    p = max(float(pivot), 1e-6)
    if signed:
        return np.sign(rgb) * p * np.power(np.abs(rgb) / p, c)
    x = np.log2(np.maximum(np.asarray(rgb, dtype=np.float64), 1e-8) / p) * c
    return p * np.power(2.0, x)


def diffusion(rgb, amount, radius, *, bounded=True):
    """Veiling diffusion: a wide, neutral blur mixed back over the frame.

    This is not halation. Halation is light scattered in the film base, weighted
    toward red and driven by bright areas; diffusion is optics - a mist filter or
    a soft lens - so it mixes the whole frame evenly, lifts the blacks and drops
    local contrast without inventing colour.
    """
    a = float(np.clip(amount, 0.0, 1.0))
    if a <= 0.0 or radius <= 0:
        return rgb
    mixed = rgb * (1.0 - a) + _gauss_blur(rgb, float(radius), mode="edge") * a
    return np.clip(mixed, 0.0, 1.0) if bounded else mixed


def projector(rgb, power, light):
    """The lamp through the print. Power is overall, light is per channel tint."""
    p = float(power)
    if p == 1.0 and tuple(light) == (1.0, 1.0, 1.0):
        return rgb
    return rgb * (p * np.asarray(light, dtype=np.float64))


def black_point(rgb, amount, *, bounded=True):
    """Lift or crush the floor. The control colourists reach for first."""
    if amount == 0.0:
        return rgb
    a = float(amount)
    if a > 0:                      # lift: add a floor, like a faded print
        return rgb * (1.0 - a) + a
    crushed = (rgb + a) / max(1.0 + a, 1e-6)
    return np.clip(crushed, 0.0, 1.0) if bounded else crushed


def blue_yellow(rgb, amount):
    """One axis, blue against yellow. Positive cools, negative warms."""
    if amount == 0.0:
        return rgb
    k = float(amount)
    gain = np.array([1.0 - 0.6 * k, 1.0, 1.0 + 0.6 * k])
    return rgb * gain


def soft_highlight(rgb, softness=0.35):
    """Roll saturated highlights toward luminance instead of clipping them.

    A hard clip at 1.0 does not just lose detail, it shifts hue: the channel
    that is already highest stays there while the others are cut, so a red
    highlight drifts orange and a skin highlight goes pink. Blending toward the
    pixel's own luminance as it approaches white keeps the hue and keeps the
    photo looking like a photo.
    """
    if softness <= 0.0:
        return np.clip(rgb, 0.0, 1.0)

    a = np.asarray(rgb, dtype=np.float64)
    y = (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])[..., None]

    start = 1.0 - 0.5 * float(softness)
    over = np.clip((a.max(axis=-1, keepdims=True) - start) / max(1.0 - start, 1e-6), 0.0, 1.0)
    blended = a + (y - a) * (over * float(softness))
    return np.clip(blended, 0.0, 1.0)


def bleach_bypass(d_neg, amount, bias=(1.0, 1.0, 1.0)):
    """Retained silver replaces dye, so the image goes neutral and contrasty.

    Modelled as a pull toward the mean density: at 1.0 the three dyes are
    identical and the frame is a silver image. The extra contrast that real
    bleach bypass brings falls out of the print curve, because the silver
    density is denser than the dye it replaces.
    """
    if amount <= 0.0:
        return d_neg
    luma = d_neg.mean(axis=-1, keepdims=True)
    # each layer can retain a different amount of silver, which tints the
    # neutral crossover instead of just greying the image
    per_layer = np.clip(float(amount) * np.asarray(bias, dtype=np.float64), 0.0, 1.0)
    return luma + (d_neg - luma) * (1.0 - per_layer)


def _calibrate(stock, contrast, push=0.0, dev_fog=0.0, density_trim=0.0,
               layer_gamma=(1.0, 1.0, 1.0), layer_dmax=(1.0, 1.0, 1.0),
               layer_speed=(0.0, 0.0, 0.0),
               neg_toe_scale=1.0, neg_shoulder_scale=1.0, neg_dmin_offset=0.0,
               prt_toe_scale=1.0, prt_shoulder_scale=1.0, prt_dmin_offset=0.0):
    """Solve the print so mid-grey lands on the stock's print density.

    Returns (neg, prt, speed, gain, balance). `balance` is the per-channel
    printer offset that nulls the dye crosstalk: without it the three channels
    land at three different densities and a neutral goes coloured. Creative
    `print_balance` is applied by the caller on top.
    """
    base = developed_negative(neg_vectors(stock), push)
    # The Stock Lab trims the fitted curve's shape: toe and shoulder softness
    # scale, and the base density moves, per stage. Scales of 1 and offsets of 0
    # are the datasheet fit, untouched.
    neg = {
        **base,
        "gamma": base["gamma"] * contrast * np.asarray(layer_gamma, dtype=np.float64),
        "dmax": base["dmax"] * np.asarray(layer_dmax, dtype=np.float64),
        "toe": base["toe"] * float(neg_toe_scale),
        "shoulder": base["shoulder"] * float(neg_shoulder_scale),
        "dmin": base["dmin"] + dev_fog + float(neg_dmin_offset),
    }
    prt = {
        **stock["prt"],
        "toe": np.asarray(stock["prt"]["toe"], dtype=np.float64) * float(prt_toe_scale),
        "shoulder": np.asarray(stock["prt"]["shoulder"], dtype=np.float64) * float(prt_shoulder_scale),
        "dmin": np.asarray(stock["prt"]["dmin"], dtype=np.float64) + float(prt_dmin_offset),
    }
    target = float(stock["print_density"]) + density_trim

    # the printer nulls the film's own layer imbalance as well as the dye
    # crosstalk, so both are measured at mid-grey and cancelled by `balance`
    x_mid = (np.asarray(stock["speed_balance"], dtype=np.float64)
             + np.asarray(layer_speed, dtype=np.float64))
    d_mid = C.curve(x_mid, **neg) @ crosstalk_matrix(stock).T
    speed = C.calibrate_speed(float(d_mid[1]), prt, target)
    x_target = _x_for_density(prt, target, speed)
    balance = x_target + LOG2_10 * d_mid

    gain = 0.18 / (10.0 ** -target)
    return neg, prt, speed, gain, balance


# ---------------------------------------------------------------- the chain

def _pick(new, old, default):
    """New parameter name, then the pre-3.0 alias, then the built-in default."""
    if new is not None:
        return new
    if old is not None:
        return old
    return default


def natural_display(rgb):
    """Natural v1 SDR shoulder and constant-luminance chroma fit in linear 709."""
    rgb = np.asarray(rgb, dtype=np.float64)
    y = rgb @ np.array([.2126, .7152, .0722])
    y = np.maximum(y[..., None], 0.)
    t = np.maximum(y - .18, 0.)
    mapped = np.minimum(y, .18) + .82 * t / (.82 + t)
    scaled = rgb * np.divide(mapped, y, out=np.zeros_like(y), where=y > 0)
    delta = scaled - mapped
    fit = np.ones_like(delta)
    np.divide(-mapped, delta, out=fit, where=scaled < 0)
    np.divide(1 - mapped, delta, out=fit, where=scaled > 1)
    return np.clip(mapped + delta * fit.min(axis=-1, keepdims=True), 0., 1.)


def finish_display(
    rgb_print,
    *,
    natural_v1=False,
    prt_halation_amount=0.0,
    prt_halation_radius=9.0,
    prt_halation_threshold=0.55,
    prt_halation_weights=None,
    prt_mtf_acutance=0.0,
    prt_mtf_softness=0.0,
    prt_mtf_radius=1.2,
    digital_contrast=1.0,
    digital_pivot=0.18,
    diffusion_amount=0.0,
    diffusion_radius=40.0,
    projector_power=1.0,
    projector_light=(1.0, 1.0, 1.0),
    chroma_expansion=0.0,
    blue_yellow_amount=0.0,
    output_black=0.0,
    highlight_softness=0.35,
    amount=1.0,
    source=None,
    display=True,
    output=None,
):
    """Everything after the print density: the second, spatial texture pass.

    `rgb_print` is print transmittance in linear light, before the lamp. The
    print's own halation happens here because it is the one stage that needs
    neighbours: scattering in the print base cannot be written per pixel, so
    `chain()` hands the whole frame over instead of pretending otherwise. The
    print's MTF is here for the same reason — it is a spatial response, and it
    comes after the bleed in the negative's order too.

    The rest is the display path that used to sit inline in `chain()`:
    projector, chroma expansion, blue-vs-yellow, black point, the soft
    highlight roll-off, the blend over the source, and the encode.
    """
    extended = natural_v1 and output in ("linear", "acescct", "davinci_intermediate")
    out = digital_contrast_curve(rgb_print, digital_contrast, digital_pivot, signed=natural_v1)
    if diffusion_amount > 0:
        out = diffusion(out, diffusion_amount, diffusion_radius, bounded=not natural_v1)

    if prt_halation_amount > 0:
        out = halation(out, prt_halation_amount, threshold=prt_halation_threshold,
                       radius=prt_halation_radius, weights=prt_halation_weights)
    out = apply_mtf(out, prt_mtf_acutance, prt_mtf_softness, prt_mtf_radius)

    out = projector(out, projector_power, projector_light)

    if chroma_expansion:
        y = (0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2])[..., None]
        offset = out - y
        # a flat gain drives dark saturated pixels negative, so cap the scale per
        # pixel at the point where any channel would cross zero. Luminance and
        # hue survive; only the amount of expansion is limited.
        with np.errstate(divide="ignore", invalid="ignore"):
            limit = np.where(offset < 0, -y / np.minimum(offset, -1e-9), 4.0)
            room = limit.min(axis=-1, keepdims=True)
            # expand by a fraction of the available headroom, so 1.0 means "as
            # far as this pixel can go without clipping" and 0.5 half of that
            scale = 1.0 + float(chroma_expansion) * np.clip(room - 1.0, 0.0, 3.0)
        out = y + offset * scale
        if not natural_v1:
            out = np.clip(out, 0.0, 1.0)

    out = blue_yellow(out, blue_yellow_amount)
    out = black_point(out, output_black, bounded=not natural_v1)
    if not extended:
        out = natural_display(out) if natural_v1 else soft_highlight(out, highlight_softness)

    if amount != 1.0:
        # the source is the scene light the chain started from; without it the
        # blend cannot be done, and silently returning the full look would be a
        # different picture than the caller asked for
        if source is None:
            raise ValueError("finish_display needs source when amount != 1.0")
        out = source * (1.0 - amount) + out * amount
        if not extended:
            out = np.clip(out, 0.0, 1.0)

    if output is None:
        return linear_to_srgb(out) if display else out
    return encode_output(out, output, signed=extended)


def chain(
    rgb,
    stock,
    *,
    natural_v1=False,
    exposure=0.0,
    wb=(1.0, 1.0, 1.0),
    printer=(0.0, 0.0, 0.0),
    printer_power=0.0,
    contrast=1.0,
    push=0.0,
    dev_fog=0.0,
    bleach=0.0,
    silver_tone=0.0,
    amount=1.0,
    layer_speed=(0.0, 0.0, 0.0),
    layer_gamma=(1.0, 1.0, 1.0),
    layer_dmax=(1.0, 1.0, 1.0),
    neg_toe_scale=1.0,
    neg_shoulder_scale=1.0,
    neg_dmin_offset=0.0,
    prt_toe_scale=1.0,
    prt_shoulder_scale=1.0,
    prt_dmin_offset=0.0,
    print_density_trim=0.0,
    printer_points=None,
    printer_cal=None,
    prt_bleach=0.0,
    lamp_ceiling=50.0,
    ceiling_softness=0.5,
    screen_base=None,
    input_range=None,
    target_range=None,
    condition_pivot=0.18,
    saturation_aware=1.0,
    processing_mode=0,
    test_pattern=False,
    anti_halation=0.0,
    highlight_softness=0.35,
    film_filter="none",
    projector_power=1.0,
    projector_light=(1.0, 1.0, 1.0),
    developer_competition=0.0,
    bleach_bias=(1.0, 1.0, 1.0),
    midtone_expansion=0.0,
    chroma_expansion=0.0,
    output_black=0.0,
    blue_yellow_amount=0.0,
    mtf_acutance=0.0,
    mtf_softness=0.0,
    mtf_radius=1.2,
    mtf_pressure=1.0,
    digital_contrast=1.0,
    digital_pivot=0.18,
    diffusion_amount=0.0,
    diffusion_radius=40.0,
    saturation=None,
    # ---- advanced photochemical controls
    neg_response=(1.0, 1.0, 1.0),         # per-layer negative sensitivity gain
    prt_response=(1.0, 1.0, 1.0),         # per-layer print sensitivity gain
    colour_compression=0.0,               # highlight color compression in print density
    exp_dep_saturation=0.0,               # exposure-dependent saturation
    highlight_crossover=(0.0, 0.0, 0.0),  # RGB density offsets in highlights
    shadow_crossover=(0.0, 0.0, 0.0),     # RGB density offsets in shadows
    highlight_response=0.0,               # additional highlight roll-off
    shadow_response=0.0,                  # additional shadow lift
    tonal_pivot=0.0,                      # log2 exposure pivot for tonal contrast
    tonal_contrast=1.0,                   # contrast scale around pivot
    # When True, negative RGB values produced by wide-gamut input decoding or
    # exposure/white-balance adjustments are preserved into the film chain
    # instead of being clamped to 1e-8 before the negative curve. Default False
    # keeps Legacy mode bit-identical to pre-1.3.0 behaviour. natural_v1 implies
    # True (signed decode is already used there).
    preserve_negatives=False,
    # ---- negative texture group
    neg_halation_amount=None,
    neg_halation_radius=None,
    neg_halation_threshold=None,
    neg_halation_weights=None,
    neg_grain_amount=None,
    neg_grain_size=None,
    neg_grain_density=None,
    neg_grain_colour=None,
    neg_grain_seed=None,
    # ---- light wrap: a second, wider, tinted glow. Genesis calls it Light Wrap
    # Halation; it is diffusion around an edge rather than bleed through the base
    light_wrap_amount=0.0,
    light_wrap_radius=28.0,
    light_wrap_threshold=None,
    light_wrap_colour=(1.0, 0.85, 0.65),
    # ---- print texture group
    prt_halation_amount=None,
    prt_halation_radius=None,
    prt_halation_threshold=None,
    prt_halation_weights=None,
    prt_grain_amount=None,
    prt_grain_size=None,
    prt_grain_density=None,
    prt_grain_colour=None,
    prt_grain_seed=None,
    prt_mtf_acutance=None,
    prt_mtf_softness=None,
    prt_mtf_radius=None,
    texture_sync=True,
    # ---- pre-3.0 names, aliases for the negative group
    halation_amount=None,
    halation_radius=None,
    halation_threshold=None,
    halation_weights=None,
    grain_amount=None,
    grain_size=None,
    grain_density=None,
    grain_colour=None,
    seed=None,
    input_transfer=None,
    input_is_linear=False,
    display=True,
    curves=None,
    output=None,
    stop_after=None,
):
    """Render RGB through the film chain.

    rgb            HxWx3, 0..1, in the transfer named by input_transfer
    input_transfer see TRANSFERS for legacy encodings and camera gamut pairs;
                   input_is_linear=True is the old spelling of "linear"
    stock          entry from stocks.STOCKS
    exposure       stops of scene exposure, the box-speed dial
    wb             per-channel gain applied in scene linear (white balance)
    printer        printer lights, per-channel stops of print exposure
    printer_power  the whole print light, added to all three channels: PhotoChemist's
                   Printer Power, the neutral offset the per-channel lights trim
    contrast       scales the negative's straight-line slope
    push           development in stops: +2 pushes two stops, -1 pulls one
    dev_fog        extra base density from over-activity or heat
    bleach         bleach bypass, 0..1; 1 leaves a pure silver image
    silver_tone    warms (+) or cools (-) the retained silver
    amount         0..1 blend of the developed look over the source
    layer_speed    per-layer exposure trim in stops, R/G/B
    layer_gamma    per-layer contrast multiplier
    layer_dmax     per-layer density ceiling multiplier
    neg_toe_scale, neg_shoulder_scale, neg_dmin_offset
                   Stock Lab: how soft the negative's toe and shoulder roll, and
                   where its base density sits, against the fitted datasheet
    prt_toe_scale, prt_shoulder_scale, prt_dmin_offset
                   the same three for the print stock
    print_density_trim  shifts the aim print density, exposing the print up/down
    printer_points lab printer points per channel, 25 = neutral, 1 point = 1/12 stop
    printer_cal    calibration offsets riding on top, same units and convention
    prt_bleach     bleach bypass on the print: retained silver in the print stock,
                   which greys it and firms it the way the negative's does
    lamp_ceiling   how far one printer valve can open before the light rolls back
                   toward white, in printer points (50 = full open, 25 = pinned at
                   neutral). One lamp split three ways, as a real printer is
    ceiling_softness  how gently the light rolls into that ceiling; 0 is a hard clip
    screen_base    print base density floor; raises the black point
    input_range, target_range, condition_pivot, saturation_aware
                   compress the scene's stops into the stock's window;
                   saturation_aware 0 rescales each layer, 1 rescales luminance
                   and keeps every channel's ratio to it
    mtf_pressure   master strength of the MTF module: 1 is as drawn, 0 is off,
                   and it scales acutance and roll-off without moving the shape
    mtf_acutance, mtf_softness, mtf_radius
                   film MTF: edge overshoot and high-frequency roll-off
    processing_mode 0 neg->print, 1 scanned negative, 2 print only,
                   3 digital: skip the film and grade the light directly
    digital_contrast, digital_pivot
                   the digital path's own contrast about a pivot; inert at 1.0
    diffusion_amount, diffusion_radius
                   optical diffusion (mist): a wide neutral blur mixed back in.
                   Lifts blacks and softens local contrast; 0 disables
    test_pattern   replace the frame with -1 / 0 / +1 stop patches for calibration
    anti_halation  0..1 anti-halation backing; 1 suppresses the bleed
    highlight_softness  roll saturated highlights toward white instead of clipping
    film_filter    a filter in front of the film (85, 80A, ...), applied pre-exposure
    projector_power, projector_light
                   the lamp through the print: overall gain and per-channel tint
    developer_competition  shared-developer coupling; makes the layers talk more
    bleach_bias    per-layer retained-silver weight, R/G/B; tints the crossover
    midtone_expansion  lifts the middle of the density range without moving toe or shoulder
    chroma_expansion   opponent-space colour boost that leaves luminance alone
    output_black   lift (+) or crush (-) the floor
    blue_yellow_amount  one axis, blue against yellow; positive cools
    saturation     1.0 = stock as modelled; <1 pulls dye crosstalk apart
    # ---- advanced photochemical controls
    neg_response       per-layer negative sensitivity gain around stock curve (1.0 = stock)
    prt_response       per-layer print sensitivity gain around print curve (1.0 = stock)
    colour_compression highlight color compression in print density (0..1)
    exp_dep_saturation exposure-dependent saturation: reduces saturation in shadows/highlights (0..1)
    highlight_crossover RGB density offsets in highlights for characteristic hue shifts
    shadow_crossover   RGB density offsets in shadows for characteristic hue shifts
    highlight_response additional highlight roll-off beyond natural shoulder (0..1)
    shadow_response    additional shadow lift in the toe (0..1)
    tonal_pivot        log2 exposure pivot for tonal contrast (0 = mid-grey)
    tonal_contrast     contrast scale around pivot (1.0 = neutral)
    preserve_negatives
                   When True, negative RGB values produced by wide-gamut input
                   decoding or exposure/white-balance adjustments are preserved
                   into the film chain instead of being clamped to 1e-8 before
                   the negative curve. Default False keeps Legacy mode
                   bit-identical to pre-1.3.0 behaviour. natural_v1 implies True.
    neg_halation_amount/radius/threshold/weights
                   the negative's bleed, on scene light; amount 0 disables
    light_wrap_amount/radius/threshold/colour
                   a second, wider, tinted glow around highlights (Genesis's
                   Light Wrap Halation); amount 0 disables
    neg_grain_amount/size/density/colour/seed
                   the negative's grain, in negative density
    prt_halation_amount/radius/threshold/weights
                   the print's bleed, on print transmittance, in finish_display()
    prt_grain_amount/size/density/colour/seed
                   the print's grain, in print density, own seed
    texture_sync   True (default) runs one texture set, the negative's, which is
                   the pre-3.0 behaviour; False runs both stages independently
    stop_after     "print_linear" returns print transmittance before the second
                   texture pass, the projector and the encode
    display        True encodes to sRGB, False returns linear light

    The pre-3.0 names (halation_amount, halation_radius, halation_threshold,
    halation_weights, grain_amount, grain_size, grain_density, grain_colour,
    seed) still work and are aliases for the negative group.
    """
    rgb = np.asarray(rgb, dtype=np.float64)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("expected HxWx3 RGB")
    if not np.all(np.isfinite(rgb)):
        raise ValueError("input contains NaN or infinity")

    if input_transfer is None:
        input_transfer = "linear" if input_is_linear else "srgb"
    out_enc = output if output is not None else ("srgb" if display else "linear")
    signed = natural_v1 or preserve_negatives
    lin = decode_transfer(rgb, input_transfer, signed=signed)

    if test_pattern:
        # three vertical bands: -1 stop, 18% grey, +1 stop
        h, w = lin.shape[:2]
        band = np.zeros((h, w, 3), dtype=np.float64)
        third = max(1, w // 3)
        band[:, :third] = 0.18 * 0.5
        band[:, third:2 * third] = 0.18
        band[:, 2 * third:] = 0.18 * 2.0
        lin = band

    if stock.get("monochrome"):
        y = lin @ np.array([0.2126, 0.7152, 0.0722])
        lin = np.repeat(y[..., None], 3, axis=2)

    lin = camera_filter(lin, film_filter)

    if input_range and target_range:
        lin = condition_exposure(lin, input_range, target_range, condition_pivot,
                                 saturation_aware, signed=signed)

    lin = lin * np.asarray(wb, dtype=np.float64) * (2.0 ** exposure)

    blend_source = lin if natural_v1 else None
    if processing_mode == 3:
        # Fully digital: no negative, no print, no textures. The graded result is
        # the scene light after exposure, white balance, filter and conditioning,
        # shaped by the finishing controls - a look-dev surface that does not
        # pretend to be film.
        look = lin if natural_v1 else np.clip(lin, 0.0, 1.0)
        return finish_display(
            look, natural_v1=natural_v1,
            digital_contrast=digital_contrast,
            digital_pivot=digital_pivot,
            diffusion_amount=diffusion_amount,
            diffusion_radius=diffusion_radius,
            projector_power=projector_power,
            projector_light=projector_light,
            chroma_expansion=chroma_expansion,
            blue_yellow_amount=blue_yellow_amount,
            output_black=output_black,
            highlight_softness=highlight_softness,
            amount=amount,
            source=look,
            output=out_enc,
        )

    # ---- two texture groups. A group value wins over its pre-3.0 alias, and a
    # print value that was never set follows the negative's.
    neg_hal = {
        "amount": _pick(neg_halation_amount, halation_amount, stock["halation"]),
        "radius": _pick(neg_halation_radius, halation_radius, 9.0),
        "threshold": _pick(neg_halation_threshold, halation_threshold, 0.55),
        "weights": _pick(neg_halation_weights, halation_weights, None),
    }
    neg_gr = {
        "amount": _pick(neg_grain_amount, grain_amount, stock["grain"]),
        "size": _pick(neg_grain_size, grain_size, 0.8),
        "density": _pick(neg_grain_density, grain_density, 1.0),
        "colour": _pick(neg_grain_colour, grain_colour, 0.35),
        "seed": _pick(neg_grain_seed, seed, 0),
    }
    prt_hal = {
        "amount": neg_hal["amount"] if prt_halation_amount is None else prt_halation_amount,
        "radius": neg_hal["radius"] if prt_halation_radius is None else prt_halation_radius,
        "threshold": (neg_hal["threshold"] if prt_halation_threshold is None
                      else prt_halation_threshold),
        "weights": prt_halation_weights,
    }
    prt_gr = {
        "amount": neg_gr["amount"] if prt_grain_amount is None else prt_grain_amount,
        "size": neg_gr["size"] if prt_grain_size is None else prt_grain_size,
        "density": neg_gr["density"] if prt_grain_density is None else prt_grain_density,
        "colour": neg_gr["colour"] if prt_grain_colour is None else prt_grain_colour,
        # the print is a different emulsion, so its grain never repeats the
        # negative's pattern unless the caller asks for it
        "seed": (neg_gr["seed"] + 1) if prt_grain_seed is None else prt_grain_seed,
    }
    prt_mtf = {
        "acutance": mtf_acutance if prt_mtf_acutance is None else prt_mtf_acutance,
        "softness": mtf_softness if prt_mtf_softness is None else prt_mtf_softness,
        "radius": mtf_radius if prt_mtf_radius is None else prt_mtf_radius,
    }

    default_weights = ((1.0, 1.0, 1.0) if stock.get("monochrome")
                       else (1.0, 0.55, 0.25))
    neg_weights = (tuple(neg_hal["weights"]) if neg_hal["weights"] is not None
                   else default_weights)
    prt_weights = (tuple(prt_hal["weights"]) if prt_hal["weights"] is not None
                   else neg_weights)

    lin = halation(lin, neg_hal["amount"] * (1.0 - float(np.clip(anti_halation, 0.0, 1.0))),
                   threshold=neg_hal["threshold"], radius=neg_hal["radius"],
                   weights=neg_weights)
    if light_wrap_amount > 0:
        # the same bloom maths, a wider radius and a tint instead of per-channel
        # weights: light wrapping around an edge, which is a lens and gate
        # effect rather than scattering in the base
        lin = halation(
            lin, float(light_wrap_amount),
            threshold=neg_hal["threshold"] if light_wrap_threshold is None
            else float(light_wrap_threshold),
            radius=float(light_wrap_radius),
            weights=tuple(light_wrap_colour),
        )
    p_mtf = float(mtf_pressure)
    lin = apply_mtf(lin, mtf_acutance * p_mtf, mtf_softness * p_mtf, mtf_radius)
    if not natural_v1 and not preserve_negatives:
        lin = np.clip(lin, 1e-8, None)

    neg, prt, speed, gain, balance = _calibrate(
        stock, contrast, push, dev_fog, print_density_trim,
        layer_gamma, layer_dmax, layer_speed,
        neg_toe_scale, neg_shoulder_scale, neg_dmin_offset,
        prt_toe_scale, prt_shoulder_scale, prt_dmin_offset,
    )

    if processing_mode == 2:
        # input is an already-scanned negative, encoded as density / 4
        d_neg = np.clip(lin, 0.0, 1.0) * 4.0
    else:
        speed_balance = (np.asarray(stock["speed_balance"], dtype=np.float64)
                         + np.asarray(layer_speed, dtype=np.float64))
        lin = C.apply_response(lin, curves, "negative", "sensitivity")
        x = np.log2(np.maximum(lin, 1e-8) / 0.18) + speed_balance

        # Tonal shaping: contrast around a pivot in log exposure
        if tonal_contrast != 1.0:
            pivot = tonal_pivot if tonal_pivot != 0.0 else speed_balance
            x = pivot + (x - pivot) * tonal_contrast

        d_neg = C.adjust_density(x, C.curve(x, **neg), curves, "negative")

        # Negative response: per-layer sensitivity gain around the stock curve
        neg_response = np.asarray(neg_response, dtype=np.float64)
        if np.any(neg_response != 1.0):
            span = np.maximum(neg["dmax"] - neg["dmin"], 1e-6)
            t = np.clip((d_neg - neg["dmin"]) / span, 0, 1)
            gain = neg_response
            d_neg = d_neg + (gain - 1.0) * span * 0.3 * (1.0 - t * t)

        # Shadow crossover: characteristic hue shifts in the toe
        shadow_crossover = np.asarray(shadow_crossover, dtype=np.float64)
        if np.any(shadow_crossover != 0.0):
            span = np.maximum(neg["dmax"] - neg["dmin"], 1e-6)
            t = np.clip((d_neg - neg["dmin"]) / span, 0, 1)
            weight = (1.0 - t) ** 2
            d_neg = d_neg + shadow_crossover * weight
    # the dye set is the film's, not the input's: a scanned negative has already
    # been through it, and the C++ core applies it in every mode
    # Exposure-dependent saturation: saturation varies with exposure level
    # This is applied as a post-process on the dye-coupled densities
    exp_dep_sat = float(exp_dep_saturation)
    if exp_dep_sat > 0.0:
        # Compute average exposure level from negative density
        avg_density = np.mean(d_neg, axis=-1)
        span = np.maximum(neg["dmax"][1] - neg["dmin"][1], 1e-6)
        t = np.clip((avg_density - neg["dmin"][1]) / span, 0, 1)
        # Reduce saturation in deep shadows and bright highlights, peak in midtones
        exp_weight = 4.0 * t * (1.0 - t)
        # Store for later application after crosstalk
        sat_modulation = 1.0 - exp_dep_sat * (1.0 - exp_weight)
    else:
        sat_modulation = 1.0

    _m = crosstalk_matrix(stock, 1.0 if saturation is None else saturation)
    _m = interimage(_m, developer_competition)
    d_neg = C.apply_response(d_neg, curves, "negative", "dye")
    d_neg = d_neg @ _m.T

    # Apply exposure-dependent saturation modulation
    if exp_dep_sat > 0.0:
        mean_neg = np.mean(d_neg, axis=-1, keepdims=True)
        d_neg = mean_neg + (d_neg - mean_neg) * sat_modulation[..., None]

    # Highlight crossover: characteristic hue shifts in the shoulder
    highlight_crossover = np.asarray(highlight_crossover, dtype=np.float64)
    if np.any(highlight_crossover != 0.0):
        span = np.maximum(neg["dmax"] - neg["dmin"], 1e-6)
        t = np.clip((d_neg - neg["dmin"]) / span, 0, 1)
        weight = t ** 2
        d_neg = d_neg + highlight_crossover * weight
    d_neg = bleach_bypass(d_neg, bleach, bleach_bias)
    if bleach and silver_tone:
        d_neg = d_neg + (np.asarray(silver_tone, dtype=np.float64) * bleach
                         * np.array([0.05, 0.0, -0.05]))

    h, w = d_neg.shape[:2]
    rng = np.random.default_rng(neg_gr["seed"])
    n = _grain(h, w, neg_gr["amount"], neg_gr["size"], 3, rng, colour=neg_gr["colour"])
    span = np.maximum(neg["dmax"] - neg["dmin"], 1e-6)
    t = np.clip((d_neg - neg["dmin"]) / span, 0, 1)
    envelope = (1.0 - neg_gr["density"]) + neg_gr["density"] * 4.0 * t * (1.0 - t)
    d_neg = d_neg + n * (0.06 * envelope)

    if midtone_expansion:
        # move density in the middle of the range only, so toe and shoulder
        # stay where the stock put them. Its own window, not the grain
        # envelope: midtone expansion must not change with grain density.
        d_neg = d_neg + float(midtone_expansion) * 0.25 * 4.0 * t * (1.0 - t)

    if processing_mode == 1:
        # show the developed negative: its transmittance, not the print
        neg_view = C.density_to_linear(d_neg)
        if not natural_v1:
            neg_view = soft_highlight(neg_view, highlight_softness)
        elif out_enc in ("srgb", "rec709_gamma24"):
            neg_view = natural_display(neg_view)
        return encode_output(neg_view, out_enc)

    # printer power is the master print light; the per-channel lights are trims
    # on it, so the two add in the same log-exposure space
    lights = np.asarray(printer, dtype=np.float64) + float(printer_power)
    if printer_points is not None:
        lights = lights + printer_stops(printer_points)
    if printer_cal is not None:
        lights = lights + printer_stops(printer_cal)

    # One white lamp split into three valves: a channel that runs past the lamp
    # ceiling spills its excess into the other two, which is why a pinched light
    # rolls toward white instead of clipping to a colour. Total light is
    # conserved, so this is an exposure *shape*, not a brightness change.
    ceiling_stops = (float(lamp_ceiling) - 25.0) / 12.0
    softness = float(np.clip(ceiling_softness, 0.0, 0.9))
    if softness <= 0.0:
        clipped = np.minimum(lights, ceiling_stops)
    else:
        clipped = -softness * np.log(np.exp(-lights / softness)
                                     + np.exp(-ceiling_stops / softness))
    lights = clipped + (lights - clipped).sum(axis=-1, keepdims=True) / 3.0

    prt_eff = prt
    if screen_base:
        prt_eff = {**prt, "dmin": np.asarray(prt["dmin"]) + float(screen_base)}

    x_print = (
        -LOG2_10 * d_neg
        + lights
        + balance
        + np.asarray(stock.get("print_balance", (0.0, 0.0, 0.0)), dtype=np.float64)
    )
    if curves and np.any(curves.get("print_sensitivity", 0)):
        x_print = np.log2(C.apply_response(np.exp2(x_print), curves, "print", "sensitivity"))
    d_print = C.curve(x_print, **{**prt_eff, "speed": speed})
    d_print = C.adjust_density(x_print, d_print, curves, "print")
    d_print = C.apply_response(d_print, curves, "print", "dye")

    # Print response: per-layer sensitivity gain around the print curve
    prt_response = np.asarray(prt_response, dtype=np.float64)
    if np.any(prt_response != 1.0):
        dmin_p = _bcast(prt_eff["dmin"])
        span_p = np.maximum(_bcast(prt_eff["dmax"]) - dmin_p, 1e-6)
        t_p = np.clip((d_print - dmin_p) / span_p, 0, 1)
        gain = prt_response
        d_print = d_print + (gain - 1.0) * span_p * 0.3 * (1.0 - t_p * t_p)

    # Photochemical shadow response: additional toe lift
    if shadow_response > 0.0:
        dmin_p = _bcast(prt_eff["dmin"])
        span_p = np.maximum(_bcast(prt_eff["dmax"]) - dmin_p, 1e-6)
        t_p = np.clip((d_print - dmin_p) / span_p, 0, 1)
        weight = (1.0 - t_p) ** 2
        d_print = d_print + float(shadow_response) * 0.15 * weight

    # Photochemical highlight response: additional shoulder roll-off
    if highlight_response > 0.0:
        dmin_p = _bcast(prt_eff["dmin"])
        span_p = np.maximum(_bcast(prt_eff["dmax"]) - dmin_p, 1e-6)
        t_p = np.clip((d_print - dmin_p) / span_p, 0, 1)
        weight = t_p ** 2
        d_print = d_print + float(highlight_response) * 0.15 * weight

    # Colour compression: roll saturated highlights toward luminance in print density
    if colour_compression > 0.0:
        dmin_p = _bcast(prt_eff["dmin"])
        span_p = np.maximum(_bcast(prt_eff["dmax"]) - dmin_p, 1e-6)
        t_p = np.clip((d_print - dmin_p) / span_p, 0, 1)
        weight = t_p ** 3
        mean_p = np.mean(d_print, axis=-1, keepdims=True)
        d_print = mean_p + (d_print - mean_p) * (1.0 - float(colour_compression) * weight)

    # retained silver in the print: the same mechanism as the negative's bypass,
    # applied to print density, so the print greys and firms rather than the neg
    d_print = bleach_bypass(d_print, prt_bleach)

    # print grain, in the print's own density. Sync on means one texture set:
    # the negative's, which is what this engine did before 3.0.
    if not texture_sync and prt_gr["amount"] > 0:
        dmin_p = _bcast(prt_eff["dmin"])
        span_p = np.maximum(_bcast(prt_eff["dmax"]) - dmin_p, 1e-6)
        t_p = np.clip((d_print - dmin_p) / span_p, 0, 1)
        env_p = (1.0 - prt_gr["density"]) + prt_gr["density"] * 4.0 * t_p * (1.0 - t_p)
        rng_p = np.random.default_rng(prt_gr["seed"])
        n_p = _grain(h, w, prt_gr["amount"], prt_gr["size"], 3, rng_p,
                     colour=prt_gr["colour"])
        d_print = d_print + n_p * (0.06 * env_p)

    # print transmittance, pre-display: the handover point between the per-pixel
    # maths and the spatial second pass
    out = C.density_to_linear(d_print) * gain
    if stop_after == "print_linear":
        return out

    return finish_display(
        out, natural_v1=natural_v1,
        prt_halation_amount=0.0 if texture_sync else prt_hal["amount"],
        prt_halation_radius=prt_hal["radius"],
        prt_halation_threshold=prt_hal["threshold"],
        prt_halation_weights=prt_weights,
        prt_mtf_acutance=0.0 if texture_sync else prt_mtf["acutance"],
        prt_mtf_softness=0.0 if texture_sync else prt_mtf["softness"],
        prt_mtf_radius=prt_mtf["radius"],
        diffusion_amount=diffusion_amount,
        diffusion_radius=diffusion_radius,
        projector_power=projector_power,
        projector_light=projector_light,
        chroma_expansion=chroma_expansion,
        blue_yellow_amount=blue_yellow_amount,
        output_black=output_black,
        highlight_softness=highlight_softness,
        amount=amount,
        # blend in linear light against the source as it entered the chain
        source=blend_source if natural_v1 else np.clip(lin, 0.0, 1.0),
        output=out_enc,
    )


def render(rgb, stock_name, **kw):
    return chain(rgb, S.get(stock_name), **kw)
