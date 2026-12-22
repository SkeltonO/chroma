"""Local-only sensitometric experiment, without changing any catalogue entry."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.audit_stocks import analyse
from filmlab import curve, pipeline, stocks

RGB = ("red", "green", "blue")
LUMA = np.array([.2126, .7152, .0722])


def inverse(parameters, target):
    lo, hi = -64., 64.
    if not curve.curve(lo, **parameters) < target < curve.curve(hi, **parameters):
        raise ValueError("Registration density outside fitted range")
    for _ in range(64):
        mid = (lo + hi) / 2
        if curve.curve(mid, **parameters) < target:
            lo = mid
        else:
            hi = mid
    return mid


def fit_layers(folder):
    fits = [analyse(folder / f"sensitometric-{channel}.csv") for channel in RGB]
    origins = np.array([fit["log10_origin"] for fit in fits])
    layers = {key: np.array([fit["parameters"][key] for fit in fits])
              for key in fits[0]["parameters"]}
    layers["speed"] += origins / np.log10(2)
    return layers


def density_response(rgb, negative, positive, offset, mixing, aim):
    mid = curve.curve(np.asarray(offset), **negative)
    exposure = np.log2(rgb / .18) + offset
    density = curve.curve(exposure, **negative)
    positive = {"speed": 0., **positive}
    printer = np.array([inverse({k: np.broadcast_to(v, (3,))[i] for k, v in positive.items()}, aim)
                        for i in range(3)])
    print_stops = printer - ((density - mid) @ mixing.T) / np.log10(2)
    result = curve.curve(print_stops, **positive)
    return .18 * 10**(aim - result)


def peaks(folder):
    values = {}
    for layer in ("cyan", "magenta", "yellow"):
        data = np.loadtxt(folder / f"sensitivity-{layer}-forming.csv", delimiter=",")
        values[layer] = float(data[np.argmax(data[:, 1]), 0])
    return values


def compare(folder):
    legacy = stocks.get("vision3_500t@kodak_2383")
    mixing = pipeline.crosstalk_matrix(legacy)
    negative = fit_layers(folder / "kodak-5219")
    positive = fit_layers(folder / "kodak-2383-v3")
    green = {key: value[1] for key, value in negative.items()}
    net = curve.curve(0., **legacy["neg"]) - legacy["neg"]["dmin"]
    origin = inverse(green, green["dmin"] + net)
    stops = np.arange(-12, 12.01, .125)
    wedge = np.repeat((.18 * np.exp2(stops))[:, None], 3, axis=1)
    patches = np.vstack((np.eye(3), 1 - np.eye(3))) * .8 + .1
    patches = patches * (.18 / (patches @ LUMA))[:, None]
    chart = np.vstack((wedge, patches * .25, patches, patches * 4))
    result = dict(negative_grey_log10_H=float(origin * np.log10(2)),
                  sensitivity_peaks_nm={key: peaks(folder / key)
                                        for key in ("kodak-5219", "kodak-2383")})
    for key, neg, prt, offset in [
        ("legacy", legacy["neg"], legacy["prt"], legacy["speed_balance"]),
        ("fitted_minus_one", negative, positive, origin - 1),
        ("fitted", negative, positive, origin),
        ("fitted_plus_one", negative, positive, origin + 1),
    ]:
        image = density_response(chart, neg, prt, offset, mixing, legacy["print_density"])
        if key == "legacy":
            reference = image
        neutral, colours = image[:len(stops)], image[len(stops):]
        y = neutral @ LUMA
        log_y = np.log2(y / .18)
        ratios = colours / (colours @ LUMA)[:, None]
        ref = reference[len(stops):]
        ref = ref / (ref @ LUMA)[:, None]
        result[key] = dict(
            log2_output_relative_to_grey=log_y[::16].tolist(),
            grey_slope=float(np.gradient(log_y, stops)[len(stops)//2]),
            max_neutral_spread_stops=float(np.ptp(np.log2(neutral), axis=1).max()),
            min_luminance_step=float(np.diff(y).min()),
            colour_rgb_over_y_rms_delta=float(np.mean((ratios - ref)**2)**.5),
            colour_rgb_over_y_peak_delta=float(abs(ratios - ref).max()))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(compare(parser.parse_args().folder), indent=2, allow_nan=False))
