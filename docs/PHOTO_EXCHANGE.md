# CHROMA photo exchange preview

CHROMA is developed and distributed exclusively for DaVinci Resolve. This macOS
command-line workflow is a TIFF interchange preview for photography work outside
the Resolve timeline. Lightroom Classic, Capture One and other non-Resolve hosts
are not supported CHROMA hosts and have no CHROMA integration. No native Develop
module, RAW decoder or plug-in registration is included. XMP cannot reproduce the
full CHROMA pipeline.

## Prepare a copy

Keep the RAW file in its catalogue. Export an upright, flattened, interleaved RGB TIFF with 16 bits per channel, no alpha, no compression and the embedded macOS sRGB Profile.icc. The preview checks the exact profile bytes. It rejects unknown profiles, including other sRGB variants. Convert to the supported profile in a colour-managed editor before export. Never assign it to pixels in another space.

Start with a small export. The renderer processes the full image in memory. The 40 megapixel limit is an input guard and does not guarantee enough RAM. Use a local folder that supports hard links.

## Run from the repository root

Use a Python environment with NumPy and the optional TIFF reader. The tested setup used Python 3.14 with NumPy 2.5.4.

```sh
python3 -m venv --system-site-packages build/photo-env
build/photo-env/bin/python -m pip install tifffile==2026.12.12
build/photo-env/bin/python -m tools.photo_exchange --look presets/portra-400.json "/path/to/plate.tif"
```

Pass more TIFF paths after the first for a sequential batch. The first error stops the batch. Completed derivatives remain available. Both preset endpoints must be sRGB.

Import plate-CHROMA.tif alongside the source and compare at 100% with additional adjustments disabled. Existing outputs are never overwritten. The derivative retains the ICC profile, resolution, artist and copyright where present. EXIF, GPS, XMP, IPTC, layers and catalogue edits do not transfer. Keep the source and preset for revisions.

## Interchange checks (not host support)

These checks document manual TIFF interchange only; they do not establish or claim
Lightroom Classic, Capture One or other host support. In each target editor export a colour chart, portrait, gradient and saturated image. Import the results, verify profile and bit depth, compare against direct rendering, then repeat the batch. Check orientation, catalogue stacking, metadata and original hashes. Record the app version, monitor profile, export settings and any discrepancy. Do not claim support based on the standalone TIFF tests.
