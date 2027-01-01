"""Copy a CHROMA Negative snapshot's calibration into a new Print preset."""

import argparse
import math
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from filmlab import stocks

# Match the stock selector ordering in tools/gen_stocks.py, including late additions.
NEGATIVES = stocks.film_menu()

CALIBRATION = {
    "contrast": (.4, 2), "push": (-3, 3), "devFog": (-.2, .5),
    "developerCompetition": (0, 2), "negToeScale": (.2, 3),
    "negShoulderScale": (.2, 3), "negDminOffset": (-.1, .2),
    **{f"layerSpeed{c}": (-1, 1) for c in "RGB"},
    **{f"layerGamma{c}": (.5, 1.6) for c in "RGB"},
    **{f"layerDmax{c}": (.6, 1.2) for c in "RGB"},
}
TRANSFER = (*CALIBRATION, "negativeStock", "digitalNegativeSpace")
LIMIT = 1024 * 1024

# The native loader requires a complete snapshot. Reject unknown schemas before
# writing a file that the current split effects would reject on import.
NEGATIVE_I = """
digitalNegativeSpace textureUhd referenceChart preset negativeStock printStock linearInput
filmFilter testPattern textureFormat halationOn halationGauge lightWrapOn grainOn grainGauge
seed
""".split()
NEGATIVE_D = """
haloTrim haloReach grainTrim exposure inputRange targetRange conditionPivot saturationAware
contrast push devFog saturation developerCompetition negInteractionR negInteractionG
negInteractionB midtoneExpansion bleach silverTone bleachBiasR bleachBiasG bleachBiasB
layerSpeedR layerSpeedG layerSpeedB layerGammaR layerGammaG layerGammaB layerDmaxR
layerDmaxG layerDmaxB negToeScale negShoulderScale negDminOffset halationAmount
halationRadius halationThreshold negSpreadR negSpreadG negSpreadB antiHalation
halationWeightR halationWeightG halationWeightB lightWrapAmount lightWrapRadius
lightWrapColourR lightWrapColourG lightWrapColourB grainAmount grainSize negMixR negMixG
negMixB grainDensity grainColour mtfAcutance mtfSoftness mtfRadius mtfPressure
""".split()
PRINT_I = """
digitalNegativeSpace textureUhd preset negativeStock printStock gangPrinter textureSync
textureFormat prtHalationOn prtGrainOn prtGrainGauge prtGrainSeed outputEncoding
printLinearOutput
""".split()
PRINT_D = """
haloTrim haloReach grainTrim dyeSeparation printPush mtfPressure printerPower printerPointsR
printerPointsG printerPointsB printerR printerG printerB printerCalR printerCalG printerCalB
lampCeiling ceilingSoftness printDensityTrim prtToeScale prtShoulderScale prtDminOffset
prtBleach printInteractionR printInteractionG printInteractionB screenBase prtHalationAmount
prtHalationRadius prtHalationThreshold printSpreadR printSpreadG printSpreadB antiHalation
prtHalationWeightR prtHalationWeightG prtHalationWeightB prtGrainAmount prtGrainSize
printMixR printMixG printMixB prtGrainDensity prtGrainColour prtMtfAcutance prtMtfSoftness
prtMtfRadius printExposureCompensation printSaturation projectorPower projectorR projectorG
projectorB chromaExpansion outputBlack blueYellow highlightSoftness naturalShoulder
naturalSkinBalance naturalShadowDetail diffusionAmount diffusionRadius contrast push devFog
developerCompetition layerSpeedR layerSpeedG layerSpeedB layerGammaR layerGammaG layerGammaB
layerDmaxR layerDmaxG layerDmaxB negToeScale negShoulderScale negDminOffset
""".split()

# std::quoted allows embedded whitespace, including line breaks. Keep the
# original token so master curves and 17-digit doubles survive the round trip.
ROW = re.compile(r'([A-Za-z0-9_]+) ([ids]) ("(?:[^"\\]|\\[\s\S])*"|[^"\s]+)(?:\r?\n|\Z)')
NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def read_preset(path, effect):
    with path.open("rb") as source:
        data = source.read(LIMIT + 1)
    if len(data) > LIMIT or b"\0" in data:
        raise ValueError(f"{path}: invalid size or NUL in preset")
    text = data.decode("utf-8")
    header = re.match(rf"CHROMAPreset([12]) {effect}\r?\n", text)
    if not header:
        raise ValueError(f"{path}: expected split preset version 1 or 2 for effect {effect}")
    ints, doubles = (NEGATIVE_I, NEGATIVE_D) if effect == 5 else (PRINT_I, PRINT_D)
    types = {**dict.fromkeys(ints, "i"), **dict.fromkeys(doubles, "d"), "masterCurves": "s"}
    if header[1] == "2":
        types["naturalV1"] = "i"
    types["freezeGrain"] = "i"
    # Native saves omit the entire transfer block when all values are neutral.
    trims = (dict.fromkeys(("recordTrimR", "recordTrimG", "recordTrimB"), (-2, 2))
             if effect == 5 else {"transferDensity": (-.5, .5), "transferChroma": (0, 2)})
    types.update(dict.fromkeys(trims, "d"))
    types["splitTransferMode"] = "i"
    trims["splitTransferMode"] = (0, 2)
    types["splitProcess"] = "i"
    trims["splitProcess"] = (0, 2)
    rows = {}
    position = header.end()
    while position < len(text):
        row = ROW.match(text, position)
        if not row:
            raise ValueError(f"{path}: malformed record at offset {position}")
        key, kind, raw = row.groups()
        position = row.end()
        if types.pop(key, None) != kind:
            raise ValueError(f"{path}: unknown, duplicate or mistyped field {key}")
        if kind == "s":
            if not raw.startswith('"'):
                raise ValueError(f"{path}: expected quoted {key}")
        else:
            if not NUMBER.fullmatch(raw) or not math.isfinite(value := float(raw)):
                raise ValueError(f"{path}: invalid number for {key}")
            if kind == "i" and not value.is_integer():
                raise ValueError(f"{path}: expected integer for {key}")
            bounds = trims.get(key, CALIBRATION.get(key))
            if key in ("naturalV1", "digitalNegativeSpace", "freezeGrain"):
                bounds = (0, 1)
            elif key == "negativeStock":
                bounds = (0, len(NEGATIVES)-1)
            elif key == "printStock":
                bounds = (0, len(stocks.PRINT)-1)
            if bounds and not bounds[0] <= value <= bounds[1]:
                raise ValueError(f"{path}: out of range {key}")
        rows[key] = (kind, raw)
    types.pop("freezeGrain", None)  # Older presets default to evolving grain.
    if rows.keys().isdisjoint(trims):
        for key in trims:
            types.pop(key)
    elif "splitTransferMode" in rows:
        if "splitProcess" in rows:
            raise ValueError(f"{path}: duplicate split process")
        types.pop("splitProcess")
    elif "splitProcess" in rows:
        # The host ID and portable mode name refer to the same choice.
        types.pop("splitTransferMode")
        if float(rows["splitProcess"][1]):
            rows["splitTransferMode"] = rows.pop("splitProcess")
    if types:
        raise ValueError(f"{path}: missing {', '.join(types)}")
    return rows


def sync(negative, print_preset, output):
    """Write only to a new path. The Negative side owns the response switches."""
    if output.suffix != ".flpreset":
        raise ValueError("output must end in .flpreset")
    neg = read_preset(negative, 5)
    prt = read_preset(print_preset, 6)
    stock = NEGATIVES[int(float(neg["negativeStock"][1]))]
    if stock not in stocks.NEGATIVE:
        raise ValueError(f"{stock} has a fixed finish and cannot use an independent print")
    for key in TRANSFER:
        prt[key] = neg[key]
    mode = neg.get("splitTransferMode", ("i", "0"))
    if float(mode[1]) or "splitTransferMode" in prt:
        prt.pop("splitProcess", None)
        prt["splitTransferMode"] = mode
        prt.setdefault("transferDensity", ("d", "0"))
        prt.setdefault("transferChroma", ("d", "1"))
    if "naturalV1" in neg:
        prt["naturalV1"] = neg["naturalV1"]
    else:
        prt.pop("naturalV1", None)
    version = 2 if "naturalV1" in prt else 1
    body = "".join(f"{key} {kind} {value}\n" for key, (kind, value) in prt.items())
    data = f"CHROMAPreset{version} 6\n{body}".encode("utf-8")
    if len(data) > LIMIT:
        raise ValueError("merged preset exceeds the native 1 MiB limit")
    with output.open("xb") as target:
        target.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("negative", type=Path, help="Negative preset supplying stock, calibration, DNS and Natural v1")
    parser.add_argument("print_preset", type=Path, help="Print preset supplying print-side settings")
    parser.add_argument("output", type=Path, help="new .flpreset path")
    args = parser.parse_args()
    try:
        sync(args.negative, args.print_preset, args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Created {args.output} with Negative stock, calibration, DNS and Natural v1 from {args.negative}")


if __name__ == "__main__":
    main()
