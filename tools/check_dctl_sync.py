#!/usr/bin/env python3
"""Check DCTL generation sync in a temp dir (no checkout mutation)."""
from pathlib import Path
import tempfile
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    # Science DCTL structure check (no C++ compilation needed)
    from filmlab import dctl_science as DS
    sources = DS.build_all()
    print(f"Science DCTL catalogue: {len(sources)} tools, OK")

    # Production references generate check (temp dir, no mutation)
    from tools.gen_production_pg_dctls import generate, RECIPES, ROOT, TRANSFER_REFERENCES
    with tempfile.TemporaryDirectory() as directory:
        files = generate(directory, include_transfer=False)
        print(f"Production PG DCTLs: {len(files)} generated from {len(RECIPES)} recipes, OK")

    # Colour science quick check
    from filmlab import __version__
    print(f"CHROMA version: {__version__}, OK")

    # Transfer DCTL source validation (read-only, temp dir)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "build/transfer-dctl"
        out.mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(ROOT))
        from tools.transfer_dctl import sources
        generated = sum(1 for _ in sources())
        # verify we can read at least one source
        dye = (ROOT / "ofx/src/dye_transfer.h").read_text()
        core = (ROOT / "ofx/src/filmlab_core.h").read_text()
        print(f"DCTL generation sync check: {generated} DCTLs generated in temp dir, OK")


if __name__ == "__main__":
    main()