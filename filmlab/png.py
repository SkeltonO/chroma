"""Minimal PNG codec, stdlib only (zlib + struct).

Why hand-rolled: image IO needs to work on a clean machine with no pip install.
Covers the only formats this pipeline needs: 8/16-bit RGB and RGBA, non
interlaced. Anything else is refused with a message that names the problem.

shortcut: 8/16-bit gray/RGB/RGBA non-interlaced only; palette and 1/2/4-bit
files are refused rather than guessed at. Upgrade by shelling out to
ImageMagick when someone brings a CMYK or interlaced file.

Filters 1 (Sub) and 2 (Up) decode with numpy. Filters 3 (Average) and 4
(Paeth) are a sequential prediction along each row and stay in Python; that is
the slow path, roughly 4-5 s for a 24 MP frame.
"""

import struct
import zlib

MAX_FILE_BYTES = 512 * 1024 * 1024
MAX_PIXELS = 100_000_000
MAX_DECOMPRESSED = 512 * 1024 * 1024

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
    """Write an RGB or RGBA PNG to disk."""
    payload = encode(rgb)
    with open(path, "wb") as f:
        f.write(payload)


def encode(rgb, compression=6):
    """rgb: HxWx3 or HxWx4. Float 0..1 becomes 16-bit; uint8 is written as 8-bit;
    uint16 and other integers are written at their own depth without rescaling."""
    a = np.asarray(rgb)
    if a.ndim != 3 or a.shape[2] not in (3, 4):
        raise ValueError("expected HxWx3 or HxWx4")

    if a.dtype == np.uint8:
        data, depth = a, 8
    elif a.dtype == np.uint16:
        data, depth = a.astype(">u2"), 16
    elif np.issubdtype(a.dtype, np.integer):
        raise ValueError(
            f"cannot write {a.dtype} without guessing its range; "
            "pass float 0..1, uint8, or uint16"
        )
    else:
        data = np.round(np.clip(a.astype(np.float64), 0.0, 1.0) * 65535).astype(">u2")
        depth = 16

    h, w, c = data.shape
    colour_type = {3: 2, 4: 6}[c]
    raw = b"".join(b"\x00" + data[y].tobytes() for y in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, depth, colour_type, 0, 0, 0)
    return (SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, compression))
            + _chunk(b"IEND", b""))


def _sub(row, stride, bpp):
    a = np.frombuffer(row, dtype=np.uint8, count=stride).reshape(-1, bpp)
    return (np.cumsum(a, axis=0, dtype=np.uint32) & 0xFF).astype(np.uint8).tobytes()


def _up(row, prev, stride):
    a = np.frombuffer(row, dtype=np.uint8, count=stride)
    b = np.frombuffer(prev, dtype=np.uint8)
    return ((a.astype(np.uint16) + b) & 0xFF).astype(np.uint8).tobytes()


def _average(row, prev, stride, bpp):
    cur = bytearray(row[:stride])
    for i in range(stride):
        left = cur[i - bpp] if i >= bpp else 0
        cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
    return bytes(cur)


def _paeth(row, prev, stride, bpp):
    cur = bytearray(row[:stride])
    for i in range(stride):
        if i >= bpp:
            a = cur[i - bpp]
            c = prev[i - bpp]
        else:
            a = c = 0
        b = prev[i]
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        cur[i] = (cur[i] + (a if (pa <= pb and pa <= pc) else (b if pb <= pc else c))) & 0xFF
    return bytes(cur)


def _unfilter(raw, h, w, bpp):
    stride = w * bpp
    need = h * (stride + 1)
    if len(raw) < need:
        raise ValueError(f"PNG data truncated: expected {need} bytes, got {len(raw)}")

    out = bytearray(h * stride)
    prev = bytes(stride)
    for y in range(h):
        pos = y * (stride + 1)
        f = raw[pos]
        row = raw[pos + 1 : pos + 1 + stride]
        if f == 0:
            cur = row
        elif f == 1:
            cur = _sub(row, stride, bpp)
        elif f == 2:
            cur = _up(row, prev, stride)
        elif f == 3:
            cur = _average(row, prev, stride, bpp)
        elif f == 4:
            cur = _paeth(row, prev, stride, bpp)
        else:
            raise ValueError(f"bad PNG filter type {f} on row {y}")
        out[y * stride : (y + 1) * stride] = cur
        prev = cur
    return np.frombuffer(bytes(out), dtype=np.uint8).reshape(h, stride)


def read(path):
    """Returns float32 HxWx3 in 0..1 (alpha dropped)."""
    with open(path, "rb") as f:
        blob = f.read(MAX_FILE_BYTES + 1)
    if len(blob) > MAX_FILE_BYTES:
        raise ValueError("PNG file is too large")
    if blob[:8] != SIG:
        raise ValueError("not a PNG")

    pos = 8
    idat = []
    w = h = depth = colour_type = None
    while pos + 8 <= len(blob):
        n = struct.unpack(">I", blob[pos : pos + 4])[0]
        tag = blob[pos + 4 : pos + 8]
        data = blob[pos + 8 : pos + 8 + n]
        crc_at = pos + 8 + n
        if crc_at + 4 > len(blob):
            raise ValueError(f"PNG truncated inside the {tag!r} chunk")
        stored = struct.unpack(">I", blob[crc_at : crc_at + 4])[0]
        if zlib.crc32(tag + data) & 0xFFFFFFFF != stored:
            raise ValueError(f"PNG chunk {tag!r} is corrupt (CRC mismatch)")
        pos = crc_at + 4
        if tag == b"IHDR":
            if len(data) != 13:
                raise ValueError("PNG IHDR chunk must be 13 bytes")
            w, h, depth, colour_type, _, _, interlace = struct.unpack(">IIBBBBB", data)
            if interlace:
                raise ValueError("interlaced PNG unsupported; re-save without interlacing")
        elif tag == b"IDAT":
            idat.append(data)
        elif tag == b"IEND":
            break

    if colour_type not in (0, 2, 4, 6):
        raise ValueError(
            f"unsupported PNG colour type {colour_type}; "
            "only gray, RGB, gray+alpha and RGBA are supported"
        )
    if depth not in (8, 16):
        raise ValueError(f"unsupported PNG bit depth {depth}; only 8 and 16 are supported")
    if not idat:
        raise ValueError("PNG has no image data")

    channels = {0: 1, 2: 3, 4: 2, 6: 4}[colour_type]
    bpp = channels * depth // 8
    if not (0 < w <= 200_000 and 0 < h <= 200_000) or w * h > MAX_PIXELS:
        raise ValueError(f"implausible PNG dimensions {w}x{h}")

    # decompress with a hard ceiling: a few-KB PNG can otherwise inflate to
    # gigabytes and take the machine down before any pixel is looked at
    need = h * (w * bpp + 1)
    if need > MAX_DECOMPRESSED:
        raise ValueError(f"PNG image is too large to decode safely ({need} bytes)")
    engine = zlib.decompressobj()
    raw = engine.decompress(b"".join(idat), need + 1)
    if len(raw) > need:
        raise ValueError(f"PNG inflates past its declared size ({need} bytes)")
    if not engine.eof:
        raise ValueError("PNG image data is truncated")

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
