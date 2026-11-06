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
    # the base is clamped so np.where does not evaluate a negative power
    return np.where(v <= 0.04045, v / 12.92, np.power(np.maximum(v + 0.055, 0.0) / 1.055, 2.4))


def linear_to_srgb(v):
    v = np.clip(v, 0.0, None)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055)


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

def _grain(h, w, amount, size, cols, rng, colour=0.35):
    if amount <= 0:
        return np.zeros((h, w, cols))
    common = rng.standard_normal((h, w))
    per = rng.standard_normal((h, w, cols))
    c = float(np.clip(colour, 0.0, 1.0))
    n = (1.0 - c) * common[..., None] + c * per
    if size > 0:
        n = _gauss_blur(n, size, mode="wrap")
    # normalise whatever came out, including the unblurred case
    n = n / max(float(n.std()), 1e-6)
    return n * amount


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
    return np.asarray([(25.0 - float(p)) / 12.0 for p in points], dtype=np.float64)


def condition_exposure(lin, input_range, target_range, pivot=0.18):
    """Map the scene's stops into the stock's usable window.

    A 16-stop HDR capture throws away most of a negative's shoulder. Compressing
    it into the stock's range before exposure is what a Technicolor-style
    contrast control did in the lab, and it keeps highlights on the curve.
    """
    if not input_range or not target_range or input_range <= 0:
        return lin
    scale = float(target_range) / float(input_range)
    x = np.log2(np.maximum(lin, 1e-8) / pivot) * scale
    return pivot * np.power(2.0, x)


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


def projector(rgb, power, light):
    """The lamp through the print. Power is overall, light is per channel tint."""
    p = float(power)
    if p == 1.0 and tuple(light) == (1.0, 1.0, 1.0):
        return rgb
    return rgb * (p * np.asarray(light, dtype=np.float64))


def black_point(rgb, amount):
    """Lift or crush the floor. The control colourists reach for first."""
    if amount == 0.0:
        return rgb
    a = float(amount)
    if a > 0:                      # lift: add a floor, like a faded print
        return rgb * (1.0 - a) + a
    return np.clip((rgb + a) / max(1.0 + a, 1e-6), 0.0, 1.0)   # crush: scale from 0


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
               layer_speed=(0.0, 0.0, 0.0)):
    """Solve the print so mid-grey lands on the stock's print density.

    Returns (neg, prt, speed, gain, balance). `balance` is the per-channel
    printer offset that nulls the dye crosstalk: without it the three channels
    land at three different densities and a neutral goes coloured. Creative
    `print_balance` is applied by the caller on top.
    """
    base = developed_negative(neg_vectors(stock), push)
    neg = {
        **base,
        "gamma": base["gamma"] * contrast * np.asarray(layer_gamma, dtype=np.float64),
        "dmax": base["dmax"] * np.asarray(layer_dmax, dtype=np.float64),
    }
    if dev_fog:
        neg = {**neg, "dmin": neg["dmin"] + dev_fog}
    prt = stock["prt"]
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

def chain(
    rgb,
    stock,
    *,
    exposure=0.0,
    wb=(1.0, 1.0, 1.0),
    printer=(0.0, 0.0, 0.0),
    contrast=1.0,
    push=0.0,
    dev_fog=0.0,
    bleach=0.0,
    silver_tone=0.0,
    amount=1.0,
    layer_speed=(0.0, 0.0, 0.0),
    layer_gamma=(1.0, 1.0, 1.0),
    layer_dmax=(1.0, 1.0, 1.0),
    print_density_trim=0.0,
    halation_threshold=0.55,
    halation_weights=None,
    grain_density=1.0,
    printer_points=None,
    printer_cal=None,
    screen_base=None,
    input_range=None,
    target_range=None,
    condition_pivot=0.18,
    processing_mode=0,
    test_pattern=False,
    anti_halation=0.0,
    grain_colour=0.35,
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
    push           development in stops: +2 pushes two stops, -1 pulls one
    dev_fog        extra base density from over-activity or heat
    bleach         bleach bypass, 0..1; 1 leaves a pure silver image
    silver_tone    warms (+) or cools (-) the retained silver
    amount         0..1 blend of the developed look over the source
    layer_speed    per-layer exposure trim in stops, R/G/B
    layer_gamma    per-layer contrast multiplier
    layer_dmax     per-layer density ceiling multiplier
    print_density_trim  shifts the aim print density, exposing the print up/down
    halation_threshold  scene-linear level where bleed starts
    halation_weights    R/G/B bloom weights; defaults to the stock's dye bleed
    grain_density  how much grain follows density; 0 is uniform, 1 is film-like
    printer_points lab printer points per channel, 25 = neutral, 1 point = 1/12 stop
    printer_cal    calibration offsets riding on top, same units and convention
    screen_base    print base density floor; raises the black point
    input_range, target_range, condition_pivot
                   compress the scene's stops into the stock's window
    mtf_acutance, mtf_softness, mtf_radius
                   film MTF: edge overshoot and high-frequency roll-off
    processing_mode 0 neg->print, 1 scanned negative, 2 print only
    test_pattern   replace the frame with -1 / 0 / +1 stop patches for calibration
    anti_halation  0..1 anti-halation backing; 1 suppresses the bleed
    grain_colour   0 is shared monochrome grain, 1 is independent per channel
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
    halation_amount, grain_amount override the stock defaults; 0 disables
    display        True encodes to sRGB, False returns linear light
    """
    rgb = np.asarray(rgb, dtype=np.float64)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        raise ValueError("expected HxWx3 RGB")
    if not np.all(np.isfinite(rgb)):
        raise ValueError("input contains NaN or infinity")

    lin = rgb if input_is_linear else srgb_to_linear(rgb)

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
        lin = condition_exposure(lin, input_range, target_range, condition_pivot)

    lin = lin * np.asarray(wb, dtype=np.float64) * (2.0 ** exposure)

    if halation_amount is None:
        halation_amount = stock["halation"]
    if halation_weights is not None:
        weights = tuple(halation_weights)
    elif stock.get("monochrome"):
        weights = (1.0, 1.0, 1.0)
    else:
        weights = (1.0, 0.55, 0.25)
    lin = halation(lin, halation_amount * (1.0 - float(np.clip(anti_halation, 0.0, 1.0))),
                   threshold=halation_threshold, radius=halation_radius, weights=weights)
    lin = apply_mtf(lin, mtf_acutance, mtf_softness, mtf_radius)
    lin = np.clip(lin, 1e-8, None)

    neg, prt, speed, gain, balance = _calibrate(
        stock, contrast, push, dev_fog, print_density_trim,
        layer_gamma, layer_dmax, layer_speed,
    )

    if processing_mode == 2:
        # input is an already-scanned negative, encoded as density / 4
        d_neg = np.clip(lin, 0.0, 1.0) * 4.0
    else:
        speed_balance = (np.asarray(stock["speed_balance"], dtype=np.float64)
                         + np.asarray(layer_speed, dtype=np.float64))
        x = np.log2(lin / 0.18) + speed_balance
        d_neg = C.curve(x, **neg)
        _m = crosstalk_matrix(stock, 1.0 if saturation is None else saturation)
    _m = interimage(_m, developer_competition)
    d_neg = d_neg @ _m.T
    d_neg = bleach_bypass(d_neg, bleach, bleach_bias)
    if bleach and silver_tone:
        d_neg = d_neg + (np.asarray(silver_tone, dtype=np.float64) * bleach
                         * np.array([0.05, 0.0, -0.05]))

    if grain_amount is None:
        grain_amount = stock["grain"]
    h, w = d_neg.shape[:2]
    rng = np.random.default_rng(seed)
    n = _grain(h, w, grain_amount, grain_size, 3, rng, colour=grain_colour)
    span = np.maximum(neg["dmax"] - neg["dmin"], 1e-6)
    t = np.clip((d_neg - neg["dmin"]) / span, 0, 1)
    envelope = (1.0 - grain_density) + grain_density * 4.0 * t * (1.0 - t)
    d_neg = d_neg + n * (0.06 * envelope)

    if midtone_expansion:
        # move density in the middle of the range only, so toe and shoulder
        # stay where the stock put them
        d_neg = d_neg + float(midtone_expansion) * 0.25 * envelope

    lights = np.asarray(printer, dtype=np.float64)
    if printer_points is not None:
        lights = lights + printer_stops(printer_points)
    if printer_cal is not None:
        lights = lights + printer_stops(printer_cal)

    prt_eff = prt
    if screen_base:
        prt_eff = {**prt, "dmin": np.asarray(prt["dmin"]) + float(screen_base)}

    x_print = (
        -LOG2_10 * d_neg
        + lights
        + balance
        + np.asarray(stock.get("print_balance", (0.0, 0.0, 0.0)), dtype=np.float64)
    )
    d_print = C.curve(x_print, **{**prt_eff, "speed": speed})

    out = projector(C.density_to_linear(d_print) * gain, projector_power, projector_light)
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
        out = np.clip(y + offset * scale, 0.0, 1.0)

    out = blue_yellow(out, blue_yellow_amount)
    out = black_point(out, output_black)
    out = soft_highlight(out, highlight_softness)

    if processing_mode == 1:
        # show the developed negative: its transmittance, not the print
        neg_view = soft_highlight(C.density_to_linear(d_neg), highlight_softness)
        return linear_to_srgb(neg_view) if display else neg_view

    if amount != 1.0:
        # blend in linear light against the source as it entered the chain
        base = np.clip(lin, 0.0, 1.0)
        out = np.clip(base * (1.0 - amount) + out * amount, 0.0, 1.0)

    return linear_to_srgb(out) if display else out


def render(rgb, stock_name, **kw):
    return chain(rgb, S.get(stock_name), **kw)
