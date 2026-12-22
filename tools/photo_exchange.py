"""Render sRGB TIFF derivatives from external editors without replacing originals."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

import numpy as np
import tifffile

from filmlab import look

# Tested macOS system sRGB profile. Never infer a colour space from the filename.
SRGB = "2b3aa1645779a9e634744faf9b01e9102b0c9b88fd6deced7934df86b949af7e"


def render(source, preset):
    source = Path(source)
    if source.suffix.lower() not in (".tif", ".tiff"):
        raise ValueError("Export an RGB TIFF first")
    if preset["input"] != "srgb" or preset.get("output", "srgb") != "srgb":
        raise ValueError("Use an sRGB input and output preset")
    target = source.with_name(source.stem + "-FilmLab.tif")
    if target.exists():
        raise FileExistsError(target)
    with tifffile.TiffFile(source) as file:
        page = file.pages[0]
        tags = page.tags
        if (len(file.pages) != 1 or page.subifds or page.photometric != 2 or
                page.samplesperpixel != 3 or page.planarconfig != 1 or
                page.dtype != np.uint16 or tags.valueof(274, 1) != 1):
            raise ValueError("Use a flattened, upright, interleaved 16-bit RGB TIFF")
        if page.imagewidth * page.imagelength > 40_000_000:
            raise ValueError("Exchange preview supports up to 40 megapixels")
        profile = tags.valueof(34675, b"")
        if hashlib.sha256(profile).hexdigest() != SRGB:
            raise ValueError("Embed the tested macOS sRGB profile before export")
        extra = [(code, 's', 0, tags[code].value, False)
                 for code in (315, 33432) if code in tags]
        resolution = {}
        if 282 in tags and 283 in tags:
            resolution = dict(resolution=(tags[282].value, tags[283].value),
                              resolutionunit=tags.valueof(296, 2))
        pixels = page.asarray()
    result = look.apply(pixels.astype(np.float64) / 65535, preset)
    if result.shape != pixels.shape or not np.isfinite(result).all():
        raise ValueError("Invalid FilmLab output")
    encoded = np.rint(np.clip(result, 0, 1) * 65535).astype(np.uint16)
    with tempfile.TemporaryDirectory(dir=source.parent) as folder:
        temp = Path(folder) / "render.tif"
        tifffile.imwrite(temp, encoded, photometric="rgb", metadata=None,
                         iccprofile=profile, extratags=extra, **resolution)
        os.link(temp, target)  # Atomic creation fails if a concurrent render won.
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--look", type=Path, required=True)
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    preset = look.load(args.look)
    for path in args.files:
        print(render(path, preset))
