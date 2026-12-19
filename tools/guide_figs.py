"""Figures for docs/FilmLab-Guide.pdf.

Every figure is rendered from a synthetic dusk scene through the same engine the
plugin uses. The lens panel runs a numpy port of the OFX optical maths so the
geometry, glass and scatter pages show what their controls do without a Resolve
host. No external images, no dependencies beyond numpy.
"""

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from filmlab import pipeline, stocks  # noqa: E402

W, H = 360, 220
SEED = 11
STOCK = "vision3_500t@kodak_2383"


def _plate(w=W, h=H):
    """A dusk scene: highlight sources, dark ground, colour patches and a ramp."""
    y, x = np.mgrid[0:h, 0:w]
    u = x / (w - 1)
    v = y / (h - 1)
    sky_top = np.array([0.025, 0.045, 0.13])
    sky_hor = np.array([0.55, 0.28, 0.16])
    t = np.clip(v / 0.64, 0.0, 1.0) ** 1.6
    img = sky_top[None, None, :] * (1 - t[..., None]) + sky_hor[None, None, :] * t[..., None]

    # sun sitting on the horizon
    sx, sy = 0.74 * w, 0.36 * h
    d = np.hypot(x - sx, y - sy)
    sun = np.clip(1.0 - d / (0.045 * w), 0.0, 1.0) ** 2.2
    img += sun[..., None] * np.array([2.4, 1.7, 0.85])[None, None, :]
    # a tower with a few lit windows on the left
    tx0, tx1, ty0, ty1 = int(0.07 * w), int(0.30 * w), int(0.25 * h), int(0.68 * h)
    img[ty0:ty1, tx0:tx1] = np.array([0.025, 0.027, 0.035])
    win_w, win_h = max(3, (tx1 - tx0) // 7), max(4, (ty1 - ty0) // 8)
    for row in range(4):
        for col in range(3):
            wy = ty0 + int((row + 0.6) * (ty1 - ty0) / 4.6)
            wx = tx0 + int((col + 0.45) * (tx1 - tx0) / 3.4)
            lit = (row + col) % 3 != 0
            colour_win = np.array([1.0, 0.82, 0.48]) if lit else np.array([0.05, 0.06, 0.09])
            img[wy : wy + win_h, wx : wx + win_w] = colour_win
    # ridge
    ridge = 0.58 * h + 0.035 * w * np.sin(u * 2.3 * np.pi + 0.5) + 0.015 * w * np.cos(u * 5.1 * np.pi)
    hills = y > ridge
    img[hills] = np.array([0.035, 0.07, 0.045])
    # dark foreground
    img[y > int(0.66 * h)] = np.array([0.035, 0.035, 0.042])

    # colour patches
    patches = [
        (0.78, 0.58, 0.46),  # skin
        (0.16, 0.36, 0.68),  # sky blue
        (0.72, 0.13, 0.10),  # red
        (0.14, 0.55, 0.18),  # green
        (0.10, 0.20, 0.72),  # blue
        (0.82, 0.68, 0.12),  # yellow
        (0.84, 0.86, 0.88),  # white-ish
        (0.10, 0.10, 0.10),  # deep neutral
    ]
    py0, py1 = int(0.72 * h), int(0.86 * h)
    x0, x1 = int(0.06 * w), int(0.94 * w)
    step = (x1 - x0) / len(patches)
    for i, c in enumerate(patches):
        a, b = int(x0 + i * step), int(x0 + (i + 1) * step)
        img[py0:py1, a:b] = c
    # tone ramp
    ry0, ry1 = int(0.88 * h), int(0.96 * h)
    ramp = np.linspace(0.0, 1.0, x1 - x0)
    img[ry0:ry1, x0:x1] = ramp[None, :, None]
    # resolution bars top right
    bx0, bx1, by0, by1 = int(0.62 * w), int(0.94 * w), int(0.05 * h), int(0.18 * h)
    bars = (np.arange(bx0, bx1) // 2) % 2
    bar = np.where(bars[:, None] > 0, 0.9, 0.02)
    img[by0:by1, bx0:bx1] = bar[None, :, :]
    return np.clip(img, 0.0, 1.0)


def _lens_plate(w=W, h=H):
    """A grid, edge colour and point lights for the Lens effect."""
    y, x = np.mgrid[0:h, 0:w]
    img = np.full((h, w, 3), 0.55)
    step = 28
    line = ((x % step) < 2) | ((y % step) < 2)
    img[line] = 0.08
    # saturated corner blocks show lateral colour separation and cast
    b = 24
    img[:b, :b] = (0.78, 0.12, 0.10)
    img[:b, -b:] = (0.10, 0.55, 0.22)
    img[-b:, :b] = (0.12, 0.24, 0.78)
    img[-b:, -b:] = (0.82, 0.68, 0.12)
    # bright points show coma, bokeh, bloom and fringe
    for px, py, r in [(0.74 * w, 0.18 * h, 0.055 * w), (0.86 * w, 0.78 * h, 0.045 * w),
                      (0.30 * w, 0.52 * h, 0.04 * w)]:
        d = np.hypot(x - px, y - py)
        img[d < r] = 1.0
    return np.clip(img, 0.0, 1.0)


def _render(plate, stock=STOCK, **kw):
    return pipeline.render(plate, stock, seed=SEED, **kw)


# ---------------------------------------------------------------- look dev

def _lookdev(lin, **p):
    """Port of ofx/src/filmlab_lookdev.h (linear scene RGB)."""
    exposure = float(p.get("exposure", 0.0))
    contrast = float(p.get("contrast", 1.0))
    pivot = max(float(p.get("pivot", 0.18)), 1e-6)
    saturation = float(p.get("saturation", 1.0))
    density = float(p.get("density", 0.0))
    hue = p.get("hue_density", [0.0] * 6)
    warmth = float(p.get("warmth", 0.0))
    tint = float(p.get("tint", 0.0))
    shadow = np.asarray(p.get("shadow", (0.0, 0.0, 0.0)), dtype=np.float64)
    midtone = np.asarray(p.get("midtone", (0.0, 0.0, 0.0)), dtype=np.float64)
    highlight = np.asarray(p.get("highlight", (0.0, 0.0, 0.0)), dtype=np.float64)

    out = np.asarray(lin, dtype=np.float64).copy()
    luma = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    exp_gain = 2.0 ** exposure
    exposed = luma * exp_gain
    cgain = np.where((exposed > 0) & (contrast != 1.0),
                     np.maximum(exposed / pivot, 1e-6) ** (contrast - 1.0), 1.0)
    tone_gain = exp_gain * cgain
    tone_luma = luma * tone_gain
    val = out * tone_gain[..., None]
    out = val + (saturation - 1.0) * (val - tone_luma[..., None])

    peak = np.maximum(out.max(axis=-1), 0.0)
    floor = out.min(axis=-1)
    span = peak - floor
    chroma = np.where(peak > 0, np.clip(span / np.maximum(peak, 1e-9), 0.0, 1.0), 0.0)
    dens = np.full_like(peak, density)
    if any(v != 0.0 for v in hue):
        # wheel order: red, yellow, green, cyan, blue, magenta (indices 0,5,1,3,2,4)
        wheel = [0, 5, 1, 3, 2, 4]
        r, g, b = out[..., 0], out[..., 1], out[..., 2]
        is_r = (peak == r) & (peak > 0)
        is_g = (peak == g) & (~is_r) & (peak > 0)
        hval = np.where(is_r, (g - b) / np.maximum(span, 1e-9),
                        np.where(is_g, 2.0 + (b - r) / np.maximum(span, 1e-9),
                                 4.0 + (r - g) / np.maximum(span, 1e-9)))
        hval = np.where(hval < 0, hval + 6.0, hval)
        sector = np.clip(np.floor(hval).astype(int), 0, 5)
        blend_t = np.clip(hval - sector, 0.0, 1.0)
        blend = blend_t * blend_t * (3.0 - 2.0 * blend_t)
        htrim = np.asarray(hue, dtype=np.float64)
        a = htrim[np.asarray(wheel)[sector]]
        b2 = htrim[np.asarray(wheel)[(sector + 1) % 6]]
        dens = dens + (a + blend * (b2 - a)) * np.where(chroma > 0, 1.0, 0.0)
    dens_gain = 2.0 ** (-dens * chroma)
    stops = np.log2(np.maximum(tone_luma / pivot, 1e-6))

    def smooth(x):
        z = np.clip(x, 0.0, 1.0)
        return z * z * (3.0 - 2.0 * z)

    shadows = smooth(-stops / 3.0)
    highlights = smooth(stops / 3.0)
    midtones = 1.0 - shadows - highlights
    balance = np.array([warmth + tint * 0.5, -tint, -warmth + tint * 0.5])
    for c in range(3):
        trim = balance[c] + shadow[c] * shadows + midtone[c] * midtones + highlight[c] * highlights
        out[..., c] *= dens_gain * (2.0 ** trim)
    return out


# ---------------------------------------------------------------- lens

def _bilinear(img, sx, sy):
    h, w = img.shape[:2]
    x = np.clip(sx, 0.0, w - 1.0)
    y = np.clip(sy, 0.0, h - 1.0)
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    if img.ndim == 2:
        img = img[..., None]
        squeeze = True
    else:
        squeeze = False
    top = img[y0, x0] * (1 - fx) + img[y0, x1] * fx
    bot = img[y1, x0] * (1 - fx) + img[y1, x1] * fx
    out = top * (1 - fy) + bot * fy
    return out[..., 0] if squeeze else out


def _lens(srgb, **p):
    """Port of ofx/src/filmlab_lens.h on sRGB input/output."""
    lin = pipeline.srgb_to_linear(srgb)
    h, w = lin.shape[:2]
    par = 1.0
    halfW, halfH = 0.5 * (w - 1), 0.5 * (h - 1)
    halfD = max(1.0, np.hypot(halfW * par, halfH))
    cx = halfW * (1.0 + p.get("centre_x", 0.0))
    cy = halfH * (1.0 + p.get("centre_y", 0.0))
    zoom = p.get("zoom", 1.0)
    distortion = p.get("distortion", 0.0)
    outer = p.get("outer_distortion", 0.0)
    aberration = p.get("aberration", 0.0)
    vignette = p.get("vignette", 0.0)
    cast_r = p.get("cast_red", 0.0)
    cast_b = p.get("cast_blue", 0.0)
    coma = p.get("coma", 0.0)
    bokeh = p.get("bokeh", 0.0)
    swirl = p.get("swirl", 0.0)
    fringe = p.get("fringe", 0.0)
    fringe_thr = p.get("fringe_threshold", 0.55)
    fringe_rad = p.get("fringe_radius", 0.25)
    fringe_tint = p.get("fringe_tint", 1.0)
    c_low = p.get("contrast_low", 0.0)
    c_mid = p.get("contrast_mid", 0.0)
    c_high = p.get("contrast_high", 0.0)
    bloom = p.get("bloom", 0.0)
    bloom_thr = p.get("bloom_threshold", 1.0)
    bloom_rad = p.get("bloom_radius", 1.0)
    mix = p.get("mix", 1.0)

    y, x = np.mgrid[0:h, 0:w]
    dx = x - cx
    dy = y - cy
    r2 = (dx * dx * par * par + dy * dy) / (halfD * halfD)
    field = np.minimum(r2, 1.0)
    scale = (1.0 + r2 * (distortion + outer * r2)) / zoom
    sx = cx + dx * scale
    sy = cy + dy * scale
    pixel = min(w * par, h) / 100.0

    def sample_lens(px, py):
        base = _bilinear(lin, px, py)
        off = aberration * pixel * field / halfD
        if aberration != 0.0:
            red = _bilinear(lin, px + dx * off, py + dy * off)
            blue = _bilinear(lin, px - dx * off, py - dy * off)
            base = base.copy()
            base[..., 0] = red[..., 0]
            base[..., 2] = blue[..., 2]
        return base

    pix = sample_lens(sx, sy)
    if bokeh > 0.0:
        radius = pixel * bokeh * field
        angle = np.arctan2(dy, dx * par)
        rx, ry = np.cos(angle), np.sin(angle)
        radial = radius * (1.0 - swirl * 0.65 * field)
        tangent = radius * (1.0 + swirl * 0.65 * field)
        total = pix.copy()
        for tap in range(8):
            theta = tap * 0.7853981634
            u = radial * np.cos(theta)
            v = tangent * np.sin(theta)
            sx_t = sx + (u * rx - v * ry) / par
            sy_t = sy + u * ry + v * rx
            total += sample_lens(sx_t, sy_t)
        pix = total / 9.0
    if coma > 0.0:
        offset = coma * pixel * field / halfD
        for tap in range(1, 4):
            step = offset * tap / 3.0
            light = _bilinear(lin, sx - dx * step, sy - dy * step)
            pix = pix + np.maximum(0.0, light - pix) * (field * 0.18)[..., None]
    edge = vignette * field
    pix[..., 0] *= 2.0 ** (edge + cast_r * field)
    pix[..., 1] *= 2.0 ** edge
    pix[..., 2] *= 2.0 ** (edge + cast_b * field)

    luma = 0.2126 * pix[..., 0] + 0.7152 * pix[..., 1] + 0.0722 * pix[..., 2]
    if c_low or c_mid or c_high:
        scale_px = min(w * par, h) / 1080.0
        corr = c_high * luma
        for gain, sig in ((c_mid - c_high, 0.7), (c_low - c_mid, 2.2), (-c_low, 6.0)):
            if gain == 0.0:
                continue
            sigma = max(0.35, sig * scale_px)
            blurred = pipeline._gauss_blur(luma[..., None], 2.0 * sigma)[..., 0]
            corr = corr + gain * blurred
        ratio = np.maximum(0.0, 1.0 + corr / np.maximum(luma, 1e-6))
        ratio = np.where(luma > 1e-6, ratio, 1.0)
        pix = pix * ratio[..., None]
        luma = 0.2126 * pix[..., 0] + 0.7152 * pix[..., 1] + 0.0722 * pix[..., 2]
    if fringe != 0.0:
        high = np.maximum(0.0, luma - fringe_thr)
        sigma = max(0.35, fringe_rad * pixel / 2.0)
        spill = pipeline._gauss_blur(high[..., None], 2.0 * sigma)[..., 0]
        magenta = 0.5 * (1.0 + fringe_tint)
        green = 1.0 - magenta
        add = fringe * np.maximum(0.0, spill - high)
        pix[..., 0] += add * magenta
        pix[..., 1] += add * green
        pix[..., 2] += add * magenta
    if bloom != 0.0:
        sigma = max(0.1, bloom_rad * pixel / 2.0)
        for c in range(3):
            plane = np.maximum(0.0, pix[..., c] - bloom_thr)
            pix[..., c] += bloom * pipeline._gauss_blur(plane, 2.0 * sigma)
    out = lin * (1.0 - mix) + pix * mix
    return np.clip(pipeline.linear_to_srgb(out), 0.0, 1.0)


# ---------------------------------------------------------------- strips

def _strip(panels, cols=None, gap=3, max_width=500.0):
    panels = [np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0) for p in panels]
    if cols is None:
        cols = len(panels)
    rows = (len(panels) + cols - 1) // cols
    ph, pw = panels[0].shape[:2]
    out = np.ones((rows * ph + (rows - 1) * gap, cols * pw + (cols - 1) * gap, 3))
    for i, p in enumerate(panels):
        rr, cc = divmod(i, cols)
        yy, xx = rr * (ph + gap), cc * (pw + gap)
        out[yy : yy + ph, xx : xx + pw] = p
    u8 = np.round(out * 255.0).astype(np.uint8)
    return {"rgb": u8.tobytes(), "w": out.shape[1], "h": out.shape[0], "max_width": max_width}


def build():
    plate = _plate()
    lin = pipeline.srgb_to_linear(plate)
    lens_plate = _lens_plate()
    figs = {}

    # 1. look amount and stock character
    figs["look"] = _strip([
        plate,
        _render(plate, amount=0.5),
        _render(plate),
    ])
    figs["stocks"] = _strip([
        _render(plate, "vision3_500t@kodak_2383"),
        _render(plate, "portra400"),
        _render(plate, "hp5"),
    ])

    # 2. development and print light
    figs["push"] = _strip([
        _render(plate, push=-1.0),
        _render(plate),
        _render(plate, push=1.0),
    ])
    figs["printer"] = _strip([
        _render(plate, printer_power=-0.7),
        _render(plate),
        _render(plate, printer_power=0.7),
    ])
    figs["bleach"] = _strip([
        _render(plate),
        _render(plate, bleach=0.8),
        _render(plate, bleach=0.8, prt_bleach=0.8, texture_sync=False),
    ])
    figs["colour"] = _strip([
        _render(plate),
        _render(plate, saturation=0.5),
        _render(plate, chroma_expansion=0.6),
    ])

    # 3. negative and print split
    figs["stages"] = _strip([
        plate,
        _render(plate, processing_mode=1),
        _render(plate),
    ])

    # 4. textures
    clean = _render(plate, neg_halation_amount=0.0, light_wrap_amount=0.0,
                    neg_grain_amount=0.0, prt_grain_amount=0.0)
    figs["halation"] = _strip([
        clean,
        _render(plate, neg_halation_amount=0.8, neg_halation_radius=12.0,
                neg_grain_amount=0.0, prt_grain_amount=0.0),
        _render(plate, neg_halation_amount=0.8, neg_halation_radius=12.0,
                light_wrap_amount=0.7, light_wrap_radius=42.0,
                neg_grain_amount=0.0, prt_grain_amount=0.0),
    ])
    figs["texture"] = _strip([
        clean,
        _render(plate, neg_grain_amount=0.55),
        _render(plate, mtf_acutance=0.7, mtf_softness=0.35, mtf_radius=1.2),
        _render(plate, diffusion_amount=0.55, diffusion_radius=35.0),
    ], cols=2)

    # 5. lens presets on the grid
    figs["lens"] = _strip([
        lens_plate,
        _lens(lens_plate, distortion=-0.08, vignette=-0.55, aberration=0.22, coma=0.23, bokeh=0.35),
        _lens(lens_plate, vignette=-0.8, bokeh=1.1, swirl=0.65, contrast_high=-0.15),
        _lens(lens_plate, distortion=0.14, outer_distortion=-0.12, aberration=0.5, fringe=0.16),
    ], cols=2)

    # 6. look development before the negative (same film stock underneath)
    figs["lookdev"] = _strip([
        _render(plate),
        pipeline.chain(pipeline.linear_to_srgb(_lookdev(lin, shadow=(-0.05, 0.0, 0.13),
                                                        highlight=(0.09, 0.0, -0.06))),
                       stocks.get(STOCK), seed=SEED, input_transfer="srgb"),
        pipeline.chain(pipeline.linear_to_srgb(_lookdev(lin, contrast=0.92, saturation=0.88,
                                                        density=0.12)),
                       stocks.get(STOCK), seed=SEED, input_transfer="srgb"),
    ])

    return figs


def write_previews(folder):
    """Write PNG previews for inspection; build/ is gitignored."""
    from filmlab import png
    os.makedirs(folder, exist_ok=True)
    for name, payload in build().items():
        arr = np.frombuffer(payload["rgb"], dtype=np.uint8).reshape(payload["h"], payload["w"], 3)
        png.write(os.path.join(folder, name + ".png"), arr)
    return folder


if __name__ == "__main__":
    import time
    t0 = time.time()
    figs = build()
    print([(k, v["w"], v["h"]) for k, v in figs.items()])
    if len(sys.argv) > 1:
        print(write_previews(sys.argv[1]))
    print(f"{time.time() - t0:.2f}s")
