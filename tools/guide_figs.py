"""Refresh the photographic plates with Pillow and NumPy.

Download the four credited Pexels photos to build/stock/ID.jpg at 1200px
wide. Run python3 tools/guide_figs.py. Normal PDF builds use cached JPEGs.
Lens and Look Development use NumPy approximations of the OFX controls.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from filmlab import pipeline, stocks  # noqa: E402

SEED = 11
STOCK = "vision3_500t@kodak_2383"


def photo(number, size=(520, 316), center=0.5):
    from PIL import Image, ImageOps
    with Image.open(f"build/stock/{number}.jpg") as img:
        crop = ImageOps.fit(img.convert("RGB"), size, centering=(0.5, center))
        return np.asarray(crop, dtype=np.float64) / 255.0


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

def _strip(panels, cols=None, gap=9, max_width=500.0):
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
    plate = photo(1681010, center=0.60)
    lin = pipeline.srgb_to_linear(plate)
    lens_plate = photo(1486222)
    figs = {"cover": _strip([_render(photo(33003462, (1120, 980), 0.35))])}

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
    portrait = plate
    plate = photo(2506923)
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

    # 5. lens presets on a street
    figs["lens"] = _strip([
        lens_plate,
        _lens(lens_plate, distortion=-0.08, vignette=-0.55, aberration=0.22, coma=0.23, bokeh=0.35),
        _lens(lens_plate, vignette=-0.8, bokeh=1.1, swirl=0.65, contrast_high=-0.15),
        _lens(lens_plate, distortion=0.14, outer_distortion=-0.12, aberration=0.5, fringe=0.16),
    ], cols=2)

    # 6. look development before the negative (same film stock underneath)
    plate = portrait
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


if __name__ == "__main__":
    from PIL import Image
    from pathlib import Path
    folder = Path("docs/plates")
    folder.mkdir(exist_ok=True)
    for name, data in build().items():
        image = Image.frombytes("RGB", (data["w"], data["h"]), data["rgb"])
        image.save(folder / f"{name}-{image.width}-{image.height}.jpg", quality=94, subsampling=0)
