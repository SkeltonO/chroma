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
    # Convert C++ std:: functions to DCTL-standard names (no underscores)
    for native, target in (("std::max", "fmaxf"), ("std::exp", "expf"),
                           ("std::log", "logf"), ("std::clamp", "flClamp"),
                           ("std::pow", "powf"), ("std::min", "fminf")):
        code = re.sub(r"\b" + native + r"\(", target + "(", code)
    # Also handle bare log2f/exp2f/fmaxf/fminf that might appear in source
    for native, target in (("log2f", "log2f"), ("exp2f", "exp2f"),
                           ("fmaxf", "fmaxf"), ("fminf", "fminf")):
        code = re.sub(r"\b" + native + r"\(", target + "(", code)
    # Replace dye_detail namespace constants with their values for standalone DCTL
    # (kMaxLogExp is a local constexpr in relief(), not a namespace constant)
    constants = {
        "kGreyDensity": "0.7447274948966939f",
        "kMidGreyLog": "-1.7147984280919266f",
        "kContrastMin": "0.05f",
        "kContrastMax": "8.0f",
        "kDyeClampMax": "2.75f",
        "kReliefNeutralSlope": "0.91f",
        "kReliefNeutralCap": "2.65f",
    }
    for name, value in constants.items():
        code = re.sub(r"\b" + name + r"\b", value, code)
    return code


# Simplified developRecords body (estimated model, no TransferControls)
DEVELOP_RECORDS = """{
    const float r=v[0], g=v[1], b=v[2];
    float record[3]={0,0,0};
    if(two){
        record[0]=(.80f)*r+(.19f)*g+(.01f)*b;
        record[1]=(.02f)*r+(.62f)*g+(.36f)*b;
    }else{
        record[0]=(.945f)*r+(.05f)*g+(.005f)*b;
        record[1]=(.035f)*r+(.935f)*g+(.03f)*b;
        record[2]=(.01f)*r+(.065f)*g+(.925f)*b;
    }
    if(fabsf(r-g)<1e-6f && fabsf(g-b)<1e-6f){
        const float gainNeutral=two?sqrtf(red*green):powf(red*green*blue,1.f/3.f);
        for(int i=0;i<3;++i)record[i]*=gainNeutral;
    }else{
        record[0]*=red; record[1]*=green; record[2]*=blue;
    }
    // The timing reference uses only the captured records. In particular,
    // the two-record process must not leak a third colour through luminance.
    const float mean=two ? (.30f)*record[0]+(.70f)*record[1] :
                       (.21f)*record[0]+(.72f)*record[1]+(.07f)*record[2];
    const float gain=flClamp(contrast,(.05f),(8.0f));
    const float reference=gain*(logf(fmaxf(mean,(1e-10f)))-(-1.7147984280919266f));
    const float neutral=relief(reference,(.91f),(2.65f));
    float dye[3]={0,0,0};
    // Match each record to the neutral aim at the same exposure. Subtract
    // before adding the aim to retain neutral tracking through toe/shoulder.
    const float slopes[]={(.89f),two?(.95f):(.93f),(.86f)};
    const float caps[]={(2.62f),(2.72f),(2.52f)};
    for(int i=0;i<(two?2:3);++i){
        const float capacity=caps[i];
        const float d=relief(gain*(logf(fmaxf(record[i],(1e-10f)))-(-1.7147984280919266f)),slopes[i],capacity);
        const float balance=relief(reference,slopes[i],capacity);
        dye[i]=flClamp(neutral+(d-balance),(0.0f),(2.75f));
    }
    for(int c=0;c<3;++c)v[c]=dye[c];
}"""

# Unified printRecords body using absorptions[2][6][3] indexed by 'two'
PRINT_RECORDS = """{
    const float dye[]={v[0],v[1],two?(0.0f):v[2]};
    // Two effective bands per output channel, equal white-normalised weights.
    // Sum optical densities first, then integrate transmitted light. This is
    // a six-band surrogate, not a CIE observer or recovered spectral negative.
    const float absorptions[2][6][3]={
        {{(.91f),(.071f),(.019f)},{(.984f),(.011f),(.005f)},
         {(.078f),(.896f),(.026f)},{(.016f),(.936f),(.048f)},
         {(.028f),(.091f),(.881f)},{(.008f),(.033f),(.959f)}},
        {{(.90f),(.10f),0},{(.98f),(.02f),0},
         {(.39f),(.61f),0},{(.21f),(.79f),0},
         {(.16f),(.84f),0},{(.08f),(.92f),0}}
    };
    float band[6];
    for(int k=0;k<6;++k){
        const float d=absorptions[two][k][0]*dye[0]+absorptions[two][k][1]*dye[1]+absorptions[two][k][2]*dye[2];
        band[k]=expf((-2.302585092994045684f)*d);
    }
    for(int c=0;c<3;++c)v[c]=(band[2*c]+band[2*c+1])*(.5f);
}"""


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
    # Replace kLogFloor constant for math parity with current OFX source
    logfloor_match = re.search(r"constexpr float kLogFloor = (.*?);", core)
    if logfloor_match:
        timing = timing.replace("kLogFloor", logfloor_match[1])
    for process in ("III", "IV"):
        two = process == "III"
        for stage in ("Combined", "Negative", "Print"):
            ui = []
            # PowerGrade reference headers for Combined shaders
            if stage == "Combined":
                ui.append(f"// PowerGrade Transfer Reference: Technicolor Process {process} — "
                          f"{'two-record' if two else 'three-record'} estimated dye transfer")
                ui.append("// Model: tools/transfer_dctl.py Combined shader (estimated dyes; not a production recipe)")
                ui.append("// Single-node scene-linear Rec.709 DCTL starting point.")
                ui.append(f"// Negative/Print is a split density pair; use Transfer_{process}_Negative then Transfer_{process}_Print.")
            ui.append("// Estimated Process " + process + " model. Linear Rec.709 in and out.")
            ui.append("// Use Combined or matching Negative then Print. Preserve unclipped densities between nodes.")
            helpers = []
            steps = ["__DEVICE__ float3 transform(int p_Width, int p_Height, int p_X, int p_Y, float p_R, float p_G, float p_B) {",
                     "float v[3]={p_R,p_G,p_B};", f"const int two={int(two)};"]
            if stage != "Print":
                helpers = ["__DEVICE__ float flClamp(float x,float a,float b){return fminf(fmaxf(x,a),b);}",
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
                steps.append(DEVELOP_RECORDS)
            if stage != "Negative":
                ui.extend([slider("FL_DENSITY", "Transfer density log10", 0, -.5, .5),
                           slider("FL_CHROMA", "Transfer chroma", 1, 0, 2)])
                steps.append(PRINT_RECORDS)
                steps.append(timing)
            steps.append("return make_float3(v[0],v[1],v[2]);\n}\n")
            yield f"Transfer_{process}_{stage}.dctl", device("\n".join(ui + helpers + steps))


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for filename, source in sources():
        (OUTPUT / filename).write_text(source)