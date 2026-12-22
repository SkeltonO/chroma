"""Generate the optional DNS v1 grading pair outside the stock DCTL catalogue."""
import argparse
from pathlib import Path


def generate(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for stage, expression in (
        ("Enter", "0.5f + {c} * 0.125f"),
        ("Exit", "({c} - 0.5f) * 8.0f"),
    ):
        channels = ", ".join(expression.format(c=c) for c in ("p_R", "p_G", "p_B"))
        path = directory / f"FilmLab_DNS_v1_{stage}.dctl"
        path.write_text(f"""// FilmLab DNS v1 {stage}. Floating-point coordinates only.
// DNS Negative -> Enter -> grade -> Exit -> DNS Print.
// Zero relative density maps to 0.5. Preserve excursions outside [0,1].
__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y,
                           float p_R, float p_G, float p_B)
{{
    return make_float3({channels});
}}
""", encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("build/natural/bridge"))
    generate(parser.parse_args().out)
