"""Generate opt-in linear Rec.709 transfer DCTLs outside the stock catalogue."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "build/transfer-dctl"


def body(source, name):
    match = re.search(r"^inline \w+ " + name + r"\([^\n]*\) (\{.*?^\})", source, re.M | re.S)
    if not match:
        raise ValueError(f"Review shared engine signature for {name}")
    return match[1]


def device(code):
    def literal(match):
        value = match[1]
        return "(" + value + (".0f" if value.isdigit() else "f") + ")"

    code = re.sub(r"T\(([-.0-9e]+)\)", literal, code)
    code = re.sub(r"\bT\b", "float", code.replace("constexpr", "const"))
    code = code.replace("[3]{};", "[3]={0,0,0};")
    for native, target in (("std::max", "_fmaxf"), ("std::exp", "_expf"),
                           ("std::log", "_logf"), ("std::clamp", "flClamp"),
                           ("log2f", "_log2f"), ("exp2f", "_exp2f"), ("fmaxf", "_fmaxf")):
        code = re.sub(r"\b" + native + r"\(", target + "(", code)
    return code


def slider(name, label, default, low, high):
    return (f"DEFINE_UI_PARAMS({name}, {label}, DCTLUI_SLIDER_FLOAT, "
            f"{default:.1f}f, {low:.2f}f, {high:.1f}f, 0.01f)")


def sources():
    dye = (ROOT / "ofx/src/dye_transfer.h").read_text()
    core = (ROOT / "ofx/src/filmlab_core.h").read_text()
    timing = body(core, "timeTransfer")
    guard = "if (p.transferDensity==0.f && p.transferChroma==1.f) return;"
    if guard not in timing:
        raise ValueError("Review timeTransfer early return")
    timing = timing.replace(guard, "if (FL_DENSITY!=0.f || FL_CHROMA!=1.f) {") + "\n}"
    timing = timing.replace("p.transferDensity", "FL_DENSITY").replace("p.transferChroma", "FL_CHROMA")
    constant = re.search(r"constexpr float kLog2_10 = (.*?);", core)[1]
    timing = timing.replace("kLog2_10", constant)
    for process in ("III", "IV"):
        two = process == "III"
        for stage in ("Combined", "Negative", "Print"):
            ui = ["// Estimated Process " + process + " model. Linear Rec.709 in and out.",
                  "// Use Combined or matching Negative then Print. Preserve unclipped densities between nodes."]
            helpers = []
            steps = ["__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B) {",
                     "float v[3]={p_R,p_G,p_B};", f"const int two={int(two)};"]
            if stage != "Print":
                helpers = ["__DEVICE__ float flClamp(float x,float a,float b){return _fminf(_fmaxf(x,a),b);}",
                           "__DEVICE__ float relief(float logExposure,float slope,float capacity) " + body(dye, "relief")]
                ui.append(slider("FL_CONTRAST", "Contrast", 1, .05, 8))
                steps.append("const float contrast=FL_CONTRAST;")
                for i, colour in enumerate(("red", "green", "blue")):
                    if two and i == 2:
                        steps.append("const float blue=1.f;")
                        continue
                    key = "FL_" + colour.upper()
                    ui.append(slider(key, f"Record {i+1} stops", 0, -2, 2))
                    steps.append(f"const float {colour}=exp2f({key});")
                steps.append(body(dye, "developRecords"))
            if stage != "Negative":
                ui.extend([slider("FL_DENSITY", "Transfer density log10", 0, -.5, .5),
                           slider("FL_CHROMA", "Transfer chroma", 1, 0, 2)])
                steps.extend([body(dye, "printRecords"), timing])
            steps.append("return make_float3(v[0],v[1],v[2]);\n}\n")
            yield f"Transfer_{process}_{stage}.dctl", device("\n".join(ui + helpers + steps))


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for filename, source in sources():
        (OUTPUT / filename).write_text(source)
