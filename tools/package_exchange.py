"""Build the photo exchange preview archive from public sources."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from filmlab import __version__


def package(out):
    out.mkdir(parents=True, exist_ok=True)
    base = f"CHROMA-v{__version__}"
    with ZipFile(out / f"{base}-Photo-Exchange-macOS.zip", "w", ZIP_DEFLATED) as z:
        for path in [Path("LICENSE"), Path("NOTICE"), Path("ofx/LICENSE.md"),
                     Path("tools/photo_exchange.py"), *Path("filmlab").glob("*.py"),
                     *Path("filmlab/_defusedxml").glob("*.py"), Path("filmlab/_defusedxml/LICENSE"),
                     *Path("presets").glob("*.json")]:
            z.write(path, "CHROMA-Photo/" + str(path))
        z.write("docs/PHOTO_EXCHANGE.md", "CHROMA-Photo/README.md")


if __name__ == "__main__":
    package(Path("build/exchange"))
