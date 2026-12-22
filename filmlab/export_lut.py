"""Export a look as a .cube for hosts that cannot run our maths.

Premiere Pro has no way to run a pixel plugin without Adobe's SDK, so the only
transform it can apply is a LUT. This renders the engine's colour transform into
one, which means the look is still *derived from the maths* — it is a delivery
format, not a shortcut in the engine.

What a LUT cannot carry: halation, grain, MTF. They are spatial, and a LUT is a
single-pixel map. They must be applied as separate passes downstream.
"""

import numpy as np

from . import look as look_mod
from . import pipeline, stocks


def _lattice(size):
    g = np.linspace(0.0, 1.0, size)
    r, gg, b = np.meshgrid(g, g, g, indexing="ij")
    return np.stack([r, gg, b], axis=-1).reshape(-1, 3)


def to_cube(stock_name, path, size=33, look=None, *, resolve=False):
    """Write a 3D LUT of the colour transform, spatial stages disabled."""
    stock = stocks.get(stock_name)
    # Both Resolve and the Iridas cube reader advance red first. Keep the
    # resolve keyword for existing callers.
    grid = _lattice(size)[:, ::-1]

    if look is not None:
        kwargs = look_mod.chain_kwargs(look)
    else:
        kwargs = {}
    kwargs.pop("input_is_linear", None)
    kwargs["halation_amount"] = 0.0
    kwargs["grain_amount"] = 0.0
    # A packed lattice has no spatial neighbours, regardless of traversal order.
    kwargs.update(neg_halation_amount=0., neg_grain_amount=0., prt_halation_amount=0.,
                  prt_grain_amount=0., mtf_acutance=0., mtf_softness=0.,
                  prt_mtf_acutance=0., prt_mtf_softness=0., light_wrap_amount=0.,
                  diffusion_amount=0., mtf_pressure=0., test_pattern=0)

    # chain wants HxWx3; pack the lattice into a rectangular image
    packed = grid.reshape(size * size, size, 3)
    out = pipeline.chain(packed, stock, input_is_linear=False, **kwargs).reshape(-1, 3)
    out = np.clip(out, 0.0, 1.0)

    with open(path, "w") as f:
        f.write(f'TITLE "FilmLab {stock["label"]}"\n')
        f.write(f"LUT_3D_SIZE {size}\n")
        f.write("DOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n")
        for r, gg, b in out:
            f.write(f"{r:.6f} {gg:.6f} {b:.6f}\n")
    return path


def main(argv=None):
    import argparse

    p = argparse.ArgumentParser(prog="filmlab export-lut")
    p.add_argument("stock")
    p.add_argument("dst")
    p.add_argument("--size", type=int, default=33, choices=(17, 33, 65))
    p.add_argument("--look")
    a = p.parse_args(argv)
    look = look_mod.load(a.look) if a.look else None
    print(to_cube(a.stock, a.dst, a.size, look))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
