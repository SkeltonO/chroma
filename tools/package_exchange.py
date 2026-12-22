"""Build portable photo exchange and colour-only LUT previews from public sources."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import numpy as np

from filmlab import __version__, export_lut, lut, stocks, pipeline


def package(out):
    out.mkdir(parents=True, exist_ok=True)
    base = f"FilmLab-v{__version__}"
    with ZipFile(out / f"{base}-Photo-Exchange-macOS.zip", "w", ZIP_DEFLATED) as z:
        for path in [Path("LICENSE"), Path("NOTICE"), Path("ofx/LICENSE.md"),
                     Path("tools/photo_exchange.py"), *Path("filmlab").glob("*.py"),
                     *Path("filmlab/_defusedxml").glob("*.py"), Path("filmlab/_defusedxml/LICENSE"),
                     *Path("presets").glob("*.json")]:
            z.write(path, "FilmLab-Photo/" + str(path))
        z.write("docs/PHOTO_EXCHANGE.md", "FilmLab-Photo/README.md")
    with TemporaryDirectory() as tmp, ZipFile(out / f"{base}-Premiere-LUTs.zip", "w", ZIP_DEFLATED) as z:
        z.write("LICENSE")
        z.write("NOTICE")
        z.writestr("README.txt", "Experimental colour-only LUTs for Premiere testing. Use normalized sRGB input and output. Apply once after camera conversion. No grain, halation, spatial effects or native controls. No Premiere host certification. These are approximate simulations.\n")
        grid = np.random.default_rng(2383).integers(0, 33, (1, 256, 3)) / 32.
        for name in ("vision3_500t@kodak_2383", "vision3_250d@kodak_2393", "portra400", "ektar100", "hp5"):
            path = Path(tmp) / (name.replace("@", "-") + "-sRGB.cube")
            export_lut.to_cube(name, path, 33)
            cube = lut.read_cube(path)
            assert cube["size"] == 33 and np.isfinite(cube["data"]).all()
            expected = pipeline.chain(grid, stocks.get(name), grain_amount=0., halation_amount=0.,
                                      neg_grain_amount=0., prt_grain_amount=0., neg_halation_amount=0.,
                                      prt_halation_amount=0., mtf_pressure=0.)
            error = float(np.max(np.abs(lut.apply(cube, grid) - np.clip(expected, 0., 1.))))
            print(name, error)
            if error > 1e-6:
                raise ValueError("LUT mismatch")
            z.write(path, path.name)


if __name__ == "__main__":
    package(Path("build/exchange"))
