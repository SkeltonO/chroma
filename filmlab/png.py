"""Minimal PNG codec, stdlib only (zlib + struct).

Why hand-rolled: image IO needs to work on a clean machine with no pip install.
Covers the only formats this pipeline needs: 8/16-bit RGB and RGBA, non
interlaced. Anything else is out of scope.
shortcut: 8/16-bit RGB(A) non-interlaced only, upgrade by shelling out to
ImageMagick when someone brings a CMYK or interlaced file.
"""

import struct
import zlib

import numpy as np

SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def write(path, rgb):
    """rgb: HxWx3 or HxWx4, float 0..1 or uint8."""
    a = np.asarray(rgb)
    if a.dtype != np.uint8:
        a = np.clip(a, 0, 1)
    sixteen = a.dtype != np.uint8 and not np.issubdtype(a.dtype, np.integer)
    if a.dtype == np.uint8:
        data = a
        depth = 8
    elif sixteen:
        data = np.round(a * 65535).astype(">u2")
        depth = 16
    else:
        data = a.astype(">u2")
        depth = 16

    h, w, c = data.shape
    colour_type = {3: 2, 4: 6}[c]
    raw = b"".join(b"\x00" + data[y].tobytes() for y in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, depth, colour_type, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b""))


def _unfilter(raw, h, w, bpp):
    stride = w * bpp
    out = np.zeros((h, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.uint8)
    pos = 0
    for y in range(h):
        f = raw[pos]
        line = np.frombuffer(raw[pos + 1 : pos + 1 + stride], dtype=np.uint8).copy()
        pos += 1 + stride
        if f == 0:
            cur = line
        elif f == 1:
            cur = line
            for i in range(bpp, stride):
                cur[i] = (int(cur[i]) + int(cur[i - bpp])) & 0xFF
        elif f == 2:
            cur = (line.astype(np.int32) + prev.astype(np.int32)).astype(np.uint8)
        elif f == 3:
            cur = line
            for i in range(stride):
                left = int(cur[i - bpp]) if i >= bpp else 0
                cur[i] = (int(cur[i]) + ((left + int(prev[i])) >> 1)) & 0xFF
        elif f == 4:
            cur = line
            for i in range(stride):
                a = int(cur[i - bpp]) if i >= bpp else 0
                b = int(prev[i])
                c = int(prev[i - bpp]) if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (int(cur[i]) + pred) & 0xFF
        else:
            raise ValueError(f"bad PNG filter {f}")
        out[y] = cur
        prev = cur
    return out


def read(path):
    """Returns float32 HxWx3 in 0..1 (alpha dropped)."""
    with open(path, "rb") as f:
        blob = f.read()
    if blob[:8] != SIG:
        raise ValueError("not a PNG")
    pos = 8
    idat = []
    w = h = depth = colour_type = None
    while pos < len(blob):
        n = struct.unpack(">I", blob[pos : pos + 4])[0]
        tag = blob[pos + 4 : pos + 8]
        data = blob[pos + 8 : pos + 8 + n]
        pos += 12 + n
        if tag == b"IHDR":
            w, h, depth, colour_type, _, _, interlace = struct.unpack(">IIBBBBB", data)
            if interlace:
                raise ValueError("interlaced PNG unsupported")
        elif tag == b"IDAT":
            idat.append(data)
        elif tag == b"IEND":
            break
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[colour_type]
    bpp = channels * depth // 8
    raw = zlib.decompress(b"".join(idat))
    flat = _unfilter(raw, h, w, bpp)
    if depth == 16:
        arr = flat.view(">u2").reshape(h, w, channels).astype(np.float32) / 65535.0
    else:
        arr = flat.reshape(h, w, channels).astype(np.float32) / 255.0
    if channels == 1:
        arr = np.repeat(arr, 3, axis=2)
    elif channels == 2:
        arr = np.repeat(arr[..., :1], 3, axis=2)
    elif channels == 4:
        arr = arr[..., :3]
    return arr
