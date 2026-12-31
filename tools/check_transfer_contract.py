#!/usr/bin/env python3
"""Contract verification for CHROMA v1.1.1 (P0/P3/P5).

Read-only, offline, stdlib only (numpy optional). Verifies the integration
contracts between:

* the Resolve OFX plug-in (ofx/src/filmlab_ofx.cpp) — unique parameter IDs per
  effect/stage, appended ordering / legacy compatibility, defaults and ranges
  for the transfer and response controls, adaptive-control descriptors;
* the Premiere plug-in sources (premiere/stage.inc, process.inc, studio.inc) —
  unique IDs and positions, append-only layout, ranges and defaults consistent
  with premiere/STATUS.md and OFX where parity is intended;
* the generated Transfer DCTLs (tools/transfer_dctl.py) vs the checked-in
  dctl/Transfer_{III,IV}_{Combined,Negative,Print}.dctl — byte/engine sync and
  parameter names, defaults and ranges;
* presets/, factory/looks.json and powergrades/manifests/workflows.json —
  Process III/IV workflow and look references valid, no broken control names,
  legacy indices preserved, no duplicate names or keys;
* preset round-trip / migration logic exercised offline through filmlab.look
  (no Resolve required).

Run: python3 tools/check_transfer_contract.py [--json]

Exits non-zero when any contract is violated. Notes document intentional
differences (for example the provenance header carried by checked-in DCTLs)
and do not fail the gate.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from filmlab import stocks  # noqa: import out of turn (offline preset validation)

OFX = ROOT / "ofx/src/filmlab_ofx.cpp"
STAGE_INC = ROOT / "premiere/stage.inc"
PROCESS_INC = ROOT / "premiere/process.inc"
STUDIO_INC = ROOT / "premiere/studio.inc"
STAGE_H = ROOT / "premiere/stage.h"
ELEMENT_CONTROLS = ROOT / "ofx/src/element_controls.h"
FACTORY_ROWS = ROOT / "ofx/src/factory_rows.inc"
DCTL_DIR = ROOT / "dctl"
PRESETS_DIR = ROOT / "presets"
LOOKS = ROOT / "factory/looks.json"
WORKFLOWS = ROOT / "powergrades/manifests/workflows.json"
TRANSFER_DCTL = ROOT / "tools/transfer_dctl.py"

NUM = r"-?\d*\.?\d+"
TRANSFER_DCTL_NAMES = [
    f"Transfer_{p}_{s}.dctl" for p in ("III", "IV") for s in ("Combined", "Negative", "Print")
]

# Documented Premiere parameter counts (premiere/STATUS.md, verified by the
# Premiere C++ regression harness). Transfer/response controls shared with OFX.
PREMIERE_COUNTS = {"Light": 48, "Lab": 90, "Negative": 20, "Print": 13, "Studio": 77}
TRANSFER_SPECS = {
    # name: (default, lo, hi) — OFX defineDouble and Premiere TRIM/RECORD agree
    "recordTrimR": (0.0, -2.0, 2.0),
    "recordTrimG": (0.0, -2.0, 2.0),
    "recordTrimB": (0.0, -2.0, 2.0),
    "transferDensity": (0.0, -0.5, 0.5),
    "transferChroma": (1.0, 0.0, 2.0),
}
CONDITION_SPECS = {
    "SceneRange": (0.0, 0.0, 20.0),
    "StockRange": (0.0, 0.0, 14.0),
    "RescalePivot": (0.18, 0.01, 1.0),
    "SatAware": (1.0, 0.0, 1.0),
}

findings = []
notes = []


def fail(msg):
    findings.append(msg)


def note(msg):
    notes.append(msg)


# ------------------------------------------------------------------ OFX


def ofx_source():
    return OFX.read_text(encoding="utf-8")


def check_ofx_ids():
    """Unique parameter ID strings per effect/stage."""
    src = ofx_source()
    ids = {}
    for m in re.finditer(
        r'static\s+(?:constexpr\s+)?const\s+char\s+\*+\s*(P_\w+)\s*=\s*"([^"]*)"\s*;', src
    ):
        cname, sid = m.group(1), m.group(2)
        if sid in ids and ids[sid] != cname:
            fail(f"ofx: duplicate parameter id {sid!r} ({ids[sid]} and {cname})")
        ids[sid] = cname
    # transferIds order: recordTrimR, recordTrimG, recordTrimB, transferDensity, transferChroma
    m = re.search(
        r"static constexpr const char \*transferIds\[\]\=\{recordIds\[0\],recordIds\[1\],recordIds\[2\],P_TRANSFER_DENSITY,P_TRANSFER_CHROMA\};",
        src,
    )
    if not m:
        fail("ofx: transferIds order does not match [recordTrimR, recordTrimG, recordTrimB, transferDensity, transferChroma]")
    return {
        "parameter_ids": len(ids),
        "transfer_ids_declared": bool(m),
    }


def check_ofx_transfer_controls():
    """Defaults and ranges for transfer/response controls match Premiere parity."""
    src = ofx_source()
    specs = {}
    for m in re.finditer(
        rf'defineDouble\(\s*set\s*,\s*(\w+(?:\[\d\])?)\s*,\s*"([^"]*)"\s*,\s*({NUM})\s*,\s*({NUM})\s*,\s*({NUM})\s*,\s*({NUM})\s*\)',
        src,
    ):
        name, label, default, lo, hi, inc = m.groups()
        specs[name] = (float(default), float(lo), float(hi), float(inc))
    # OFX names as written in filmlab_ofx.cpp (recordIds[0..2] are the three records)
    expected = {
        "recordIds[0]": (0.0, -2.0, 2.0),
        "recordIds[1]": (0.0, -2.0, 2.0),
        "recordIds[2]": (0.0, -2.0, 2.0),
        "P_TRANSFER_DENSITY": (0.0, -0.5, 0.5),
        "P_TRANSFER_CHROMA": (1.0, 0.0, 2.0),
    }
    checked = []
    for internal, (default, lo, hi) in expected.items():
        if internal not in specs:
            fail(f"ofx: transfer control {internal} not registered")
            continue
        d, l, h, _ = specs[internal]
        ok = d == default and l == lo and h == hi
        checked.append((internal, d, l, h, ok))
        if not ok:
            fail(f"ofx: {internal} default/range {(d, l, h)} != expected {(default, lo, hi)}")
    return {"transfer_controls": checked}


def check_ofx_adaptive_descriptors():
    """Adaptive-control descriptors: display range focuses while hard range stays."""
    src = ofx_source()
    expected = ["P_EXPOSURE", "P_COMP", "P_PUSH", "P_PRINT_PUSH",
                "P_PRPOWER", "P_PR_R", "P_PR_G", "P_PR_B", "P_BLACK"]
    missing = [e for e in expected if e not in src]
    # the adaptation block focuses drag ranges for exposure/push/printer/black
    block = "displayLo = -2.0" in src and "displayHi = 2.0" in src and "displayLo = -0.1" in src
    if missing:
        fail(f"ofx: adaptive descriptors missing for {missing}")
    if not block:
        fail("ofx: adaptive display-range block not present")
    return {"adaptive_controls": expected, "missing": missing, "block_present": block}


# ---------------------------------------------------------------- Premiere


def strip_comments(text):
    text = re.sub(r'//[^\n]*', '', text)
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def enum_sequences(enum_text, macros):
    """Simulate the #ifdef tree in stage.inc and return {mode: [enumerator names]}."""
    text = strip_comments(enum_text)
    start = text.find("enum Index {")
    if start < 0:
        raise ValueError("enum Index not found")
    depth = 0
    end = None
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i
                break
    body = text[start + len("enum Index {"):end]

    sequences = {}
    for mode in ("Light", "Lab", "Negative", "Print"):
        m = dict(macros)
        m["LIGHT"] = 1 if mode == "Light" else 0
        m["LAB"] = 1 if mode == "Lab" else 0
        m["NEGATIVE"] = 1 if mode == "Negative" else 0
        m["PRINT"] = 1 if mode == "Print" else 0

        active = True
        stack = []  # [parent_active, taken, cond_true]
        names = []
        for raw in body.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                if line.startswith("#ifdef ") or line.startswith("#ifndef ") or line.startswith("#if "):
                    if line.startswith("#ifdef "):
                        cond = m.get(line.split()[1], 0) == 1
                    elif line.startswith("#ifndef "):
                        cond = m.get(line.split()[1], 0) == 0
                    else:
                        cond = _eval_cond(line[3:].strip(), m)
                    stack.append([active, False, cond])
                    active = active and cond
                elif line == "#else":
                    p = stack[-1]
                    active = p[0] and not p[1] and not p[2]
                    p[1] = True
                elif line.startswith("#elif "):
                    p = stack[-1]
                    cond = _eval_cond(line[6:].strip(), m)
                    if p[0] and not p[1] and cond:
                        active = True
                        p[1] = True
                    else:
                        active = False
                    if cond:
                        p[2] = True
                elif line == "#endif":
                    active = stack.pop()[0]
                continue
            if not active:
                continue
            for part in line.split(","):
                part = part.strip()
                if not part:
                    continue
                name = part.split("=")[0].strip()
                if name:
                    names.append(name)
        sequences[mode] = names
    return sequences


def _eval_cond(expr, macros):
    expr = re.sub(r"defined\s*\(\s*(\w+)\s*\)", lambda m: str(int(macros.get(m.group(1), 0) == 1)), expr)
    expr = expr.replace("||", " or ").replace("&&", " and ")
    try:
        return bool(eval(expr, {"__builtins__": {}}, {}))
    except Exception:
        return False


def check_premiere_enums():
    """Unique IDs/positions, append-only layout (Count last), documented counts."""
    src = STAGE_INC.read_text(encoding="utf-8")
    macros = {"LENS": 0, "DIFFUSION": 0, "LOOKDEV": 0, "FNWS": 0}
    sequences = enum_sequences(src, macros)
    extra_trims = extra_trims_counts()
    expected_names = {
        "Light": ["Source", "Space", "Associated", "Bypass", "Stock", "Paper", "Contrast", "Push",
                  "Exposure", "Grain", "Seed", "Freeze", "Saturation", "Bleach", "Extra", "Process",
                  "Record1", "Record2", "Record3", "TransferDensity", "TransferChroma",
                  "SceneRange", "StockRange", "RescalePivot", "SatAware", "LookAmount", "Count"],
        "Lab": ["Source", "Space", "Associated", "Bypass", "Stock", "Paper", "Contrast", "Push",
                "Exposure", "Grain", "Seed", "Freeze", "Saturation", "Bleach", "Fog", "Red", "Green",
                "Blue", "RedGamma", "GreenGamma", "BlueGamma", "Halo", "Density", "Extra", "Process",
                "Record1", "Record2", "Record3", "TransferDensity", "TransferChroma",
                "SceneRange", "StockRange", "RescalePivot", "SatAware", "LookAmount", "Count"],
        "Negative": ["Source", "Space", "Associated", "Bypass", "Stock", "Paper", "Contrast", "Push",
                     "Exposure", "Grain", "Seed", "Freeze", "Process", "Record1", "Record2",
                     "Record3", "SceneRange", "StockRange", "RescalePivot", "SatAware", "Count"],
        "Print": ["Source", "Space", "Associated", "Bypass", "Stock", "Paper", "Contrast", "Push",
                  "Saturation", "Bleach", "Process", "TransferDensity", "TransferChroma", "Count"],
    }
    result = {}
    for mode, names in sequences.items():
        result[mode] = {"count_value": None, "unique": True, "count_last": names[-1] == "Count",
                        "names_match": True, "expected_count": PREMIERE_COUNTS[mode]}
        if len(set(names)) != len(names):
            result[mode]["unique"] = False
            fail(f"premiere: {mode} enum has duplicate parameter IDs")
        if names[-1] != "Count":
            result[mode]["count_last"] = False
            fail(f"premiere: {mode} enum does not end with Count (append-only layout broken)")
        if names != expected_names[mode]:
            result[mode]["names_match"] = False
            extra = [n for n in names if n not in expected_names[mode]]
            missing = [n for n in expected_names[mode] if n not in names]
            fail(f"premiere: {mode} enum drifted (extra={extra}, missing={missing})")
        # Count value: Extra-based (Light/Lab) or Process-based (Negative/Print)
        if mode in ("Light", "Lab"):
            ix = names.index("Extra")
            value = ix + 1 + extra_trims[mode] + 9
        else:
            ix = names.index("Process")
            tails = {"Negative": 3 + 4, "Print": 2}  # transfer/condition tails after Process
            value = ix + 1 + tails[mode]
        result[mode]["count_value"] = value
        if value != PREMIERE_COUNTS[mode]:
            fail(f"premiere: {mode} parameter count is {value}, STATUS.md documents {PREMIERE_COUNTS[mode]}")
    return result


def extra_trims_counts():
    """sizeof(extraTrims) for Light and Lab, parsed from premiere/stage.h."""
    src = strip_comments(STAGE_H.read_text(encoding="utf-8"))
    m = re.search(r"static constexpr StageTrim extraTrims\[\]\=\{(.*?)\n\};", src, flags=re.S)
    if not m:
        fail("premiere: could not locate extraTrims in stage.h")
        return {"Light": 15, "Lab": 23}
    block = m.group(1)
    # drop the LOOKDEV branch (#ifdef LOOKDEV ... #else)
    block = re.sub(r"\s*#ifdef LOOKDEV.*?#else", "", block, flags=re.S)
    common = block.split("#ifdef LIGHT")[0]
    light_extra = block.split("#ifdef LIGHT")[1].split("#else")[0] if "#ifdef LIGHT" in block else ""
    lab_extra = block.split("#else")[1].split("#endif")[0] if "#else" in block else ""
    count_field = lambda text: len(re.findall(r"\b(?:FIELD|SHARED)\s*\(", text))
    return {
        "Light": count_field(common) + count_field(light_extra),
        "Lab": count_field(common) + count_field(lab_extra),
    }


def check_premiere_transfer_parity():
    """Ranges/defaults consistent with STATUS.md and OFX; Print lacks condition controls."""
    proc = PROCESS_INC.read_text(encoding="utf-8")
    stage = STAGE_INC.read_text(encoding="utf-8")
    studio = STUDIO_INC.read_text(encoding="utf-8")
    specs = {}
    for m in re.finditer(
        rf'(?:TRIM|RECORD)\(\s*(\w+)\s*,\s*"[^"]*"\s*,\s*({NUM})\s*,\s*({NUM})\s*,\s*({NUM})\s*\)',
        proc + stage + studio,
    ):
        name, lo, hi, value = m.groups()
        specs[name] = (float(value), float(lo), float(hi))
    checked = []
    for internal, (default, lo, hi) in TRANSFER_SPECS.items():
        premiere_name = {"recordTrimR": "Record1", "recordTrimG": "Record2",
                         "recordTrimB": "Record3", "transferDensity": "TransferDensity",
                         "transferChroma": "TransferChroma"}[internal]
        if premiere_name not in specs:
            fail(f"premiere: {premiere_name} not defined in stage/process.inc")
            continue
        d, l, h = specs[premiere_name]
        ok = d == default and l == lo and h == hi
        checked.append((premiere_name, d, l, h, ok))
        if not ok:
            fail(f"premiere: {premiere_name} default/range {(d, l, h)} != expected {(default, lo, hi)}")
    for internal, (default, lo, hi) in CONDITION_SPECS.items():
        if internal not in specs:
            fail(f"premiere: condition control {internal} not defined")
            continue
        d, l, h = specs[internal]
        ok = d == default and l == lo and h == hi
        checked.append((internal, d, l, h, ok))
        if not ok:
            fail(f"premiere: {internal} default/range {(d, l, h)} != expected {(default, lo, hi)}")
    # STATUS.md: Print does not receive the four condition controls.
    print_block = re.search(r"#elif\s+defined\(PRINT\).*?#endif", stage, flags=re.S)
    print_names = re.findall(r"\b([A-Za-z_]+)\b", print_block.group(0)) if print_block else []
    for c in CONDITION_SPECS:
        if c in print_names:
            fail(f"premiere: Print must not receive {c} (STATUS.md: Print does not receive them)")
    # the condition block is appended after Transfer chroma / Record 3 (guarded by #ifndef PRINT)
    if "#ifndef PRINT" not in proc or "RECORD(SceneRange" not in proc:
        fail("premiere: condition controls not appended after Transfer chroma behind #ifndef PRINT")
    return {"transfer_and_condition_controls": checked}


def check_premiere_studio():
    """Studio append-only layout and count (77 = 28 + sizeof(controls) + 9)."""
    src = STUDIO_INC.read_text(encoding="utf-8")
    text = strip_comments(src)
    m = re.search(r"enum\s+Index\s*\{(.*?)\};", text, flags=re.S)
    if not m:
        fail("premiere: could not locate studio.inc enum Index")
        return {"studio_controls": 0, "studio_count": None}
    all_names = [p.split("=")[0].strip() for p in m.group(1).split(",") if p.strip()]
    elem_text = ELEMENT_CONTROLS.read_text(encoding="utf-8")
    ncontrols = len(re.findall(r"\{\d+,\"fe[A-Za-z0-9]+\"", elem_text))
    first_element = None
    for i, n in enumerate(all_names):
        if n == "FirstElement":
            first_element = i
    if first_element is None:
        fail("premiere: studio.inc FirstElement not found")
    else:
        count_value = first_element + ncontrols + 9
        if count_value != PREMIERE_COUNTS["Studio"]:
            fail(f"premiere: Studio parameter count is {count_value}, STATUS.md documents {PREMIERE_COUNTS['Studio']}")
    if len(set(all_names)) != len(all_names):
        fail("premiere: studio.inc has duplicate parameter IDs")
    if all_names and all_names[-1] != "Count":
        fail("premiere: studio.inc enum does not end with Count")
    return {"studio_controls": ncontrols,
            "studio_count": (first_element + ncontrols + 9) if first_element is not None else None}


# ------------------------------------------------------------------ DCTL


def dctl_ui_params(text):
    """Parse DEFINE_UI_PARAMS lines -> list of (name, label, default, lo, hi)."""
    out = []
    for m in re.finditer(
        r'DEFINE_UI_PARAMS\(\s*([A-Za-z0-9_]+)\s*,\s*"([^"]*)"\s*,\s*[^,]+,\s*'
        rf'({NUM})f\s*,\s*({NUM})f\s*,\s*({NUM})f\s*,\s*({NUM})f\s*\)',
        text,
    ):
        name, label, default, lo, hi, step = m.groups()
        out.append((name, label, float(default), float(lo), float(hi), float(step)))
    return out


def check_dctl_sync():
    """Generated transfer_dctl.py output vs checked-in DCTLs: body sync."""
    sys.path.insert(0, str(ROOT / "tools"))
    import transfer_dctl  # noqa: import out of turn
    generated = dict(transfer_dctl.sources())
    result = {}
    for name in TRANSFER_DCTL_NAMES:
        checked_in = (DCTL_DIR / name).read_text(encoding="utf-8")
        gen = generated[name]
        # body = everything after an optional leading header comment block
        def body(text):
            lines = text.splitlines()
            i = 0
            while i < len(lines) and lines[i].lstrip().startswith("//"):
                i += 1
            return "\n".join(lines[i:])
        cb, gb = body(checked_in), body(gen)
        in_sync = cb == gb
        ci_head = [l for l in checked_in.splitlines() if l.lstrip().startswith("//")]
        gen_head = [l for l in gen.splitlines() if l.lstrip().startswith("//")]
        result[name] = {"in_sync": in_sync,
                        "header_lines_checked_in": len(ci_head),
                        "header_lines_generated": len(gen_head)}
        if not in_sync:
            fail(f"dctl: {name} engine body does not match tools/transfer_dctl.py output")
        # Recorded difference: checked-in DCTLs carry a provenance header ("PowerGrade
        # Transfer Reference" + model provenance) that the generator does not emit; the
        # generator emits its own two-line model header instead. Engine bodies are
        # byte-identical, so this is documented as a note rather than a failure.
        if len(ci_head) != len(gen_head):
            note(f"dctl: {name} checked-in header has {len(ci_head)} comment lines, "
                 f"generator emits {len(gen_head)}; engine body identical")
    return result


def check_dctl_params():
    """Parameter names, defaults and ranges agree between generator and checked-in."""
    sys.path.insert(0, str(ROOT / "tools"))
    import transfer_dctl
    generated = dict(transfer_dctl.sources())
    result = {}
    for name in TRANSFER_DCTL_NAMES:
        gen_params = dctl_ui_params(generated[name])
        ci_params = dctl_ui_params((DCTL_DIR / name).read_text(encoding="utf-8"))
        if len(gen_params) != len(ci_params):
            fail(f"dctl: {name} parameter count {len(ci_params)} != generated {len(gen_params)}")
        result[name] = {"generated": len(gen_params), "checked_in": len(ci_params),
                        "match": gen_params == ci_params}
        if gen_params != ci_params:
            fail(f"dctl: {name} parameter names/defaults/ranges drifted")
    return result


# ------------------------------------------------------------------ presets / looks / workflows


def check_presets():
    """Preset stock references valid, no duplicate names, legacy indices preserved."""
    result = {"presets": 0, "names_unique": True, "stock_refs_valid": True}
    names = []
    for p in sorted(PRESETS_DIR.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        result["presets"] += 1
        names.append(data.get("name"))
        st = data.get("stock", {})
        if "still" in st:
            if st["still"] not in stocks.STILLS:
                result["stock_refs_valid"] = False
                fail(f"preset {p.stem}: unknown still stock {st['still']!r}")
        else:
            if st.get("negative") not in stocks.NEGATIVE or st.get("print") not in stocks.PRINT:
                result["stock_refs_valid"] = False
                fail(f"preset {p.stem}: unknown stock pair {st.get('negative')}@{st.get('print')}")
    if len(set(names)) != len(names):
        result["names_unique"] = False
        fail("presets: duplicate internal names")
    return result


def check_looks():
    """factory/looks.json references, Process III/IV modes, no duplicates."""
    data = json.loads(LOOKS.read_text(encoding="utf-8"))
    looks = data["looks"]
    result = {"looks": len(looks), "ids_unique": True, "names_unique": True,
              "refs_valid": True, "process_iii_iv": []}
    ids = [l.get("id") for l in looks]
    names = [l.get("name") for l in looks]
    if len(set(ids)) != len(ids):
        result["ids_unique"] = False
        fail("looks: duplicate look ids")
    if len(set(names)) != len(names):
        result["names_unique"] = False
        fail("looks: duplicate look names")
    preset_files = {p.stem for p in PRESETS_DIR.glob("*.json")}
    for l in looks:
        deps = l.get("dependencies", {})
        pre = deps.get("preset")
        if pre and pre not in preset_files:
            result["refs_valid"] = False
            fail(f"looks: {l['id']} references unknown preset {pre!r}")
        st = deps.get("stock", {})
        if "still" in st:
            if st["still"] not in stocks.STILLS:
                result["refs_valid"] = False
                fail(f"looks: {l['id']} references unknown still stock {st['still']!r}")
        else:
            if st.get("negative") not in stocks.NEGATIVE or st.get("print") not in stocks.PRINT:
                result["refs_valid"] = False
                fail(f"looks: {l['id']} references unknown stock pair {st.get('negative')}@{st.get('print')}")
        pm = deps.get("processingMode")
        if pm in (8, 9):
            result["process_iii_iv"].append({"id": l["id"], "preset": pre, "processingMode": pm})
            if pre not in preset_files:
                fail(f"looks: Process {pm} look {l['id']} references unknown preset {pre!r}")
    return result


def check_workflows():
    """workflows.json sources exist and controls name real OFX/Premiere parameters."""
    data = json.loads(WORKFLOWS.read_text(encoding="utf-8"))
    result = {"workflows": len(data["workflows"]), "sources_exist": True, "ids_unique": True,
              "controls_valid": True}
    ids = [w.get("id") for w in data["workflows"]]
    if len(set(ids)) != len(ids):
        result["ids_unique"] = False
        fail("workflows: duplicate workflow ids")
    src = data.get("source", {})
    for key, rel in src.items():
        if not (ROOT / rel).is_file():
            result["sources_exist"] = False
            fail(f"workflows: source {key} missing at {rel}")
    # known control names from OFX registration + a few literals
    ofx_src = ofx_source()
    p_names = set(re.findall(r'static\s+(?:constexpr\s+)?const\s+char\s+\*+\s*(P_\w+)\s*=\s*"([^"]*)"\s*;', ofx_src))
    p_names |= set(re.findall(r'extern\s+const\s+char\s+\*+\s*(P_\w+)\s*=\s*"([^"]*)"\s*;', ofx_src))
    p_names = {sid for _, sid in p_names}
    p_names |= {"lightResponseV2", "stock", "factoryLook", "factoryMode", "factoryIntensity",
                "factoryStockLock", "factoryPrintLock", "factoryTrimLock", "factoryTextureLock",
                "factoryReset", "factoryModified", "masterCurves", "open_film_stock_editor",
                "open_textures_editor", "feEnabled"}
    # Film Elements toggle/control ids from ofx/src/element_controls.h
    p_names |= set(re.findall(r'"(fe[A-Za-z0-9]+)"', ELEMENT_CONTROLS.read_text(encoding="utf-8")))
    premiere_names = set()
    for f in (STAGE_INC, PROCESS_INC, STUDIO_INC):
        premiere_names |= set(re.findall(r"\b(Record[123]|TransferDensity|TransferChroma|SceneRange|StockRange|RescalePivot|SatAware|Exposure|Contrast|Saturation|Push|Grain|Seed|Bleach|Fog|Density|Separation|GrainSize|GrainDensity|GrainColour|Halo|Softness|Radius|Process|Stock|Paper)\b", f.read_text(encoding="utf-8")))
    broken = []
    for w in data["workflows"]:
        for c in w.get("controls", []):
            if c not in p_names and c not in premiere_names:
                broken.append((w["id"], c))
    if broken:
        result["controls_valid"] = False
        for wid, c in broken:
            fail(f"workflows: {wid} references unknown control {c!r}")
    return result


def _braced_block(text, start_marker):
    """Extract the { ... } block following start_marker, balancing braces."""
    start = text.find(start_marker)
    if start < 0:
        return ""
    pos = text.find("{", start)
    depth = 0
    end = pos
    for i in range(pos, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                end = i
                break
    return text[pos:end + 1]


def check_legacy_indices():
    """Factory rows append-only: legacy slots preserved, Process III/IV appended."""
    rows = FACTORY_ROWS.read_text(encoding="utf-8").splitlines()
    entries = [l for l in rows if l.strip().startswith("{")]
    ofx_src = ofx_source()
    kpresets_path = ROOT / "ofx/src/stocks_generated.h"
    kpresets_block = _braced_block(kpresets_path.read_text(encoding="utf-8"),
                                   "static const FilmPreset kPresets[] = {")
    # Custom (slot 0) + 29 preserved workflow slots = 30; kPresetCount == originalWorkflows + 1
    kpreset_count = len(re.findall(r'^\s*\{"', kpresets_block, flags=re.M))
    result = {"factory_looks": len(entries), "legacy_preserved": True,
              "process_iii_iv_appended": True, "kpreset_count_consistent": True,
              "kpreset_count": kpreset_count}
    if kpreset_count != 30:
        result["kpreset_count_consistent"] = False
        fail(f"ofx: kPresetCount is {kpreset_count}, legacy contract expects 30 (Custom + 29 workflows)")
    if len(entries) < 34:
        result["legacy_preserved"] = False
        fail("ofx: fewer than 34 factory rows (legacy indices not preserved)")
    modes = []
    for e in entries[-2:]:
        mm = re.search(r",\s*([89])\s*\}", e)
        modes.append(int(mm.group(1)) if mm else None)
    if modes != [8, 9]:
        result["process_iii_iv_appended"] = False
        fail(f"ofx: last two factory rows are not Process III/IV (modes {modes})")
    return result


# ------------------------------------------------------------------ preset round trip / migration


def check_preset_round_trip():
    """filmlab.look load / save / validate / migration, offline (no Resolve)."""
    import tempfile
    from filmlab import look
    result = {"presets_loaded": 0, "round_trips": 0, "migration_ok": False}
    n = 0
    for p in sorted(PRESETS_DIR.glob("*.json")):
        l = look.load(str(p))
        n += 1
        tmp = Path(tempfile.mktemp(suffix=".json"))
        try:
            look.save(l, tmp)
            l2 = look.load(tmp)
            if l2["name"] == l["name"] and l2["format"] == look.FORMAT:
                result["round_trips"] += 1
        finally:
            tmp.unlink(missing_ok=True)
    result["presets_loaded"] = n
    # migration: filmlab.look/1 -> /2 moves halation/grain into textures, print seed + 1
    base = look.from_stock("portra400", name="mig")
    v1 = {
        "format": "filmlab.look/1", "name": "mig", "stock": base["stock"],
        "stages": {
            "negative": dict(base["stages"]["negative"]),
            "print": dict(base["stages"]["print"]),
            "halation": {"enabled": True, "amount": 0.3, "radius": 9.0, "threshold": 0.55},
            "grain": {"enabled": True, "amount": 0.2, "size": 0.8, "seed": 5},
        },
        "bleach": base["bleach"], "diffusion": base["diffusion"], "condition": base["condition"],
        "digital": base["digital"], "projector": base["projector"], "lamp": base["lamp"],
        "anti_halation": base["anti_halation"], "highlight_softness": base["highlight_softness"],
        "mid_expansion": base["mid_expansion"], "chroma_expansion": base["chroma_expansion"],
        "blue_yellow": base["blue_yellow"], "output_black": base["output_black"],
        "developer_competition": base["developer_competition"], "mode": base["mode"],
        "filter": base["filter"], "test_pattern": base["test_pattern"], "output": base["output"],
        "saturation": base["saturation"], "amount": base["amount"], "input": base["input"],
        "preserve_negatives": base["preserve_negatives"],
    }
    u = look.validate(v1)
    result["migration_ok"] = (u["format"] == look.FORMAT
                              and u["textures"]["negative"]["halation"]["amount"] == 0.3
                              and u["textures"]["print"]["grain"]["seed"] == 6
                              and u["textures"]["sync"] is True)
    if not result["migration_ok"]:
        fail("preset: filmlab.look/1 -> /2 migration did not apply as documented")
    if result["round_trips"] != n:
        fail(f"preset: {result['round_trips']} of {n} presets round-tripped")
    return result


# ------------------------------------------------------------------ main


def run_all():
    report = {}
    report["ofx"] = {}
    try:
        report["ofx"]["ids"] = check_ofx_ids()
    except Exception as e:
        fail(f"ofx: ids check raised {e!r}")
    try:
        report["ofx"]["transfer_controls"] = check_ofx_transfer_controls()
    except Exception as e:
        fail(f"ofx: transfer controls check raised {e!r}")
    try:
        report["ofx"]["adaptive"] = check_ofx_adaptive_descriptors()
    except Exception as e:
        fail(f"ofx: adaptive descriptors check raised {e!r}")

    report["premiere"] = {}
    try:
        report["premiere"]["enums"] = check_premiere_enums()
    except Exception as e:
        fail(f"premiere: enums check raised {e!r}")
    try:
        report["premiere"]["transfer_parity"] = check_premiere_transfer_parity()
    except Exception as e:
        fail(f"premiere: transfer parity check raised {e!r}")
    try:
        report["premiere"]["studio"] = check_premiere_studio()
    except Exception as e:
        fail(f"premiere: studio check raised {e!r}")

    report["dctl"] = {}
    try:
        report["dctl"]["sync"] = check_dctl_sync()
    except Exception as e:
        fail(f"dctl: sync check raised {e!r}")
    try:
        report["dctl"]["params"] = check_dctl_params()
    except Exception as e:
        fail(f"dctl: params check raised {e!r}")

    report["presets"] = {}
    try:
        report["presets"]["files"] = check_presets()
    except Exception as e:
        fail(f"presets: check raised {e!r}")
    try:
        report["looks"] = check_looks()
    except Exception as e:
        fail(f"looks: check raised {e!r}")
    try:
        report["workflows"] = check_workflows()
    except Exception as e:
        fail(f"workflows: check raised {e!r}")
    try:
        report["legacy"] = check_legacy_indices()
    except Exception as e:
        fail(f"legacy: check raised {e!r}")
    try:
        report["preset_round_trip"] = check_preset_round_trip()
    except Exception as e:
        fail(f"preset round trip: check raised {e!r}")

    status = "ok" if not findings else "failed"
    return {"status": status, "root": str(ROOT), "checks": report,
            "findings": findings, "notes": notes}


def print_concise(report):
    print("CHROMA v1.1.1 parameter/preset contract check")
    print("=" * 58)
    checks = report["checks"]
    n_pass = n_fail = 0

    def line(section, name, ok, detail=""):
        nonlocal n_pass, n_fail
        tag = "PASS" if ok else "FAIL"
        if ok:
            n_pass += 1
        else:
            n_fail += 1
        print(f"[{tag:4}] {section}: {name}{' — ' + detail if detail else ''}")

    ofx = checks.get("ofx", {})
    ids = ofx.get("ids", {})
    line("ofx", "unique parameter IDs", bool(ids), f"{ids.get('parameter_ids', '?')} ids")
    line("ofx", "transferIds ordering", ids.get("transfer_ids_declared", False))
    tc = ofx.get("transfer_controls", {})
    all_ok = all(c[4] for c in tc.get("transfer_controls", []))
    line("ofx", "transfer/response defaults & ranges", all_ok,
         "; ".join(f"{c[0]}={c[1]}/{c[2]}/{c[3]}" for c in tc.get("transfer_controls", [])))
    ad = ofx.get("adaptive", {})
    line("ofx", "adaptive-control descriptors", not ad.get("missing") and ad.get("block_present"),
         f"missing={ad.get('missing')}")

    pre = checks.get("premiere", {})
    enums = pre.get("enums", {})
    for mode in ("Light", "Lab", "Negative", "Print"):
        e = enums.get(mode, {})
        ok = e.get("unique") and e.get("count_last") and e.get("names_match") and e.get("count_value") == PREMIERE_COUNTS[mode]
        line("premiere", f"{mode} enum ({PREMIERE_COUNTS[mode]} params)", ok,
             f"count={e.get('count_value')}")
    tp = pre.get("transfer_parity", {})
    all_ok = all(c[4] for c in tp.get("transfer_and_condition_controls", []))
    line("premiere", "transfer/condition parity with OFX & STATUS.md", all_ok)
    st = pre.get("studio", {})
    line("premiere", "studio append-only & count", st.get("studio_count") == PREMIERE_COUNTS["Studio"],
         f"controls={st.get('studio_controls')} count={st.get('studio_count')}")

    dctl = checks.get("dctl", {})
    sync = dctl.get("sync", {})
    for name in TRANSFER_DCTL_NAMES:
        s = sync.get(name, {})
        line("dctl", f"{name} engine body in sync", s.get("in_sync", False))
    params = dctl.get("params", {})
    all_ok = all(p.get("match") for p in params.values())
    line("dctl", "parameter names/defaults/ranges", all_ok)

    ps = checks.get("presets", {}).get("files", {})
    line("presets", "stock references valid & names unique", ps.get("stock_refs_valid") and ps.get("names_unique"),
         f"{ps.get('presets')} presets")
    looks = checks.get("looks", {})
    line("looks", "references valid, no duplicate ids/names",
         looks.get("refs_valid") and looks.get("ids_unique") and looks.get("names_unique"),
         f"{looks.get('looks')} looks")
    wf = checks.get("workflows", {})
    line("workflows", "sources & controls valid, ids unique",
         wf.get("sources_exist") and wf.get("controls_valid") and wf.get("ids_unique"),
         f"{wf.get('workflows')} workflows")
    legacy = checks.get("legacy", {})
    line("legacy", "factory append-only & kPresetCount=30",
         legacy.get("legacy_preserved") and legacy.get("process_iii_iv_appended") and legacy.get("kpreset_count_consistent"),
         f"{legacy.get('factory_looks')} factory rows")
    prt = checks.get("preset_round_trip", {})
    line("preset round trip", "load / save / validate / migration offline",
         prt.get("round_trips") == prt.get("presets_loaded") and prt.get("migration_ok"),
         f"{prt.get('round_trips')}/{prt.get('presets_loaded')} presets, migration={prt.get('migration_ok')}")

    print("-" * 58)
    print(f"TOTAL: {n_pass + n_fail} checks, {n_fail} failures, {len(report['notes'])} notes")
    for n in report["notes"]:
        print(f"  NOTE: {n}")
    for f in report["findings"]:
        print(f"  FAIL: {f}")
    return n_fail == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    args = parser.parse_args()
    report = run_all()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        ok = print_concise(report)
    return 0 if report["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
