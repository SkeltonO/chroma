"""Generate a deterministic 16-bit full-range diagnostic plate for Resolve."""
import hashlib
import json
from pathlib import Path

import numpy as np


def generate(folder):
    from filmlab import png
    folder.mkdir(exist_ok=True, parents=True)
    plate = np.zeros((1080,1920,3), dtype=np.uint16)
    ramp = np.round(np.linspace(0,65535,1920)).astype(np.uint16)
    plate[:180] = ramp[:,None]
    for i in range(3):
        plate[180+i*120:300+i*120,:,i] = ramp
    plate[540:810] = np.repeat(np.arange(16,dtype=np.uint16)*4369,120)[:,None]
    plate[810:,480:960] = 65535
    plate[945,1440] = 65535
    path = folder / "CHROMA-technical.png"
    png.write(path,plate)
    decoded = png.read(path)
    if not np.allclose(decoded, plate/65535, atol=1e-7, rtol=0):
        raise ValueError("plate readback mismatch")
    return dict(filename=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                dimensions=[1920,1080], bits=16, range="full", encoding="numeric RGB, no transform")


if __name__ == "__main__":
    print(json.dumps(generate(Path("build/resolve-omega")), indent=2))
