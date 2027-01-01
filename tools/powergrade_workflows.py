"""Resolve and validate CHROMA PowerGrade workflow definitions.

Run python3 -m tools.powergrade_workflows > build/resume/workflows.json for a
private construction index. No DRX is written and nothing is installed.
"""
import json
import re
from pathlib import Path

from tools.powergrade_collections import ROOT, read, resolve

CREATIVE = "prepared-unverified"
PLUGIN_RE = re.compile(r'kOfxImageEffectPluginApi,\s*1,\s*"([^"]+)"')
CONST_RE = re.compile(r'\b(P_[A-Z0-9_]+)\s*=\s*"([^"]+)"')
DEFINE_RE = re.compile(r'define(?:Bool|Double|Int|Choice|String|Gauge)\s*\(\s*set\s*,\s*"([^"]+)"')
PAGE_RE = re.compile(r'addPage\s*\(\s*set\s*,\s*"([^"]+)"')
ELEMENT_RE = re.compile(r'\{\s*"(Film Elements / [^"]+)"\s*,')


def source_ids():
    ofx = (ROOT / "ofx/src/filmlab_ofx.cpp").read_text(encoding="utf-8")
    elements = (ROOT / "ofx/src/element_controls.h").read_text(encoding="utf-8")
    factory = (ROOT / "ofx/src/factory.h").read_text(encoding="utf-8")
    ids = {value for _, value in CONST_RE.findall(ofx)}
    ids.update(DEFINE_RE.findall(ofx))
    ids.update(re.findall(r'"(?:fe[A-Za-z]+|factory[A-Za-z]+|page[A-Za-z]+)"', elements + factory + ofx))
    return {item.strip('"') for item in ids}


def registered_plugins():
    ofx = (ROOT / "ofx/src/filmlab_ofx.cpp").read_text(encoding="utf-8")
    plugins = set(PLUGIN_RE.findall(ofx))
    if not plugins:
        raise ValueError("no registered OFX plugin identifiers found")
    return plugins


def element_recipes():
    text = (ROOT / "ofx/src/element_controls.h").read_text(encoding="utf-8")
    return ELEMENT_RE.findall(text)


def film_stocks(base):
    groups = {}
    for path in sorted((base / "production").glob("*.json")):
        grade = read(path)
        # "(default pair)" is a recipe note, not a separate film stock.
        stock = re.sub(r"\s*\([^)]*\)$", "", grade["film_stock"]).strip()
        groups.setdefault(stock, []).append(grade["grade_id"])
    return {stock: sorted(ids) for stock, ids in sorted(groups.items())}


def validate(data, root=ROOT):
    if data.get("schema") != "chroma.workflows/1":
        raise ValueError("unsupported workflow schema")
    if data.get("native_status") != "pending":
        raise ValueError("native workflow status must stay pending until host validation")
    collections = resolve(read(root / "powergrades/manifests/collections.json"), root)
    definitions = collections["definitions"]
    grades = set(definitions)
    creative = grades - set(collections["diagnostics"])
    base = root / "powergrades"

    # Collections requested for the native library reuse existing recipes only.
    requested = data.get("collections", {})
    if set(requested) != {"Foundation", "Film Stock", "Utility"}:
        raise ValueError("expected Foundation, Film Stock and Utility collections")
    foundation = requested["Foundation"]
    if not foundation["grades"] or not set(foundation["grades"]) <= creative:
        raise ValueError("invalid Foundation membership")
    if not set(foundation["families"]) <= set(collections["collections"]):
        raise ValueError("unknown Foundation family")
    utility = requested["Utility"]
    if not utility["grades"] or not set(utility["grades"]) <= grades:
        raise ValueError("invalid Utility membership")
    if not set(utility["families"]) <= set(collections["collections"]):
        raise ValueError("unknown Utility family")
    # Film Stock holds creative recipes only; calibration is a Utility diagnostic.
    stocks = {stock: sorted(set(ids) - set(collections["diagnostics"]))
              for stock, ids in film_stocks(base).items()}
    stocks = {stock: ids for stock, ids in stocks.items() if ids}
    mapped = {gid for ids in stocks.values() for gid in ids}
    if mapped != creative:
        raise ValueError("Film Stock grouping does not cover every creative recipe")

    plugins = registered_plugins()
    ids = source_ids()
    seen = set()
    for workflow in data["workflows"]:
        key = workflow["id"]
        if not key or key in seen:
            raise ValueError(f"duplicate or empty workflow id {key!r}")
        seen.add(key)
        if workflow["status"] != CREATIVE:
            raise ValueError(f"unsupported workflow status for {key}")
        if not workflow["grades"] or not set(workflow["grades"]) <= grades:
            raise ValueError(f"unknown grade in workflow {key}")
        if not workflow["steps"] or not workflow["checks"] or not workflow["nodes"]:
            raise ValueError(f"incomplete workflow {key}")
        if not workflow.get("signal", "").strip():
            raise ValueError(f"missing colour-management contract in workflow {key}")
        if not set(workflow["plugins"]) <= plugins:
            raise ValueError(f"unregistered OFX dependency in workflow {key}")
        missing = [control for control in workflow["controls"] if control not in ids]
        if missing:
            raise ValueError(f"unknown control identifier in workflow {key}: {missing}")
        if key == "film-elements-starts":
            elements = workflow["elements"]
            if elements["recipes"] != element_recipes():
                raise ValueError("Film Elements recipe list drifted from element_controls.h")
            for control, default in elements["defaults"].items():
                if control not in ids:
                    raise ValueError(f"unknown Film Elements control {control}")
            if elements["defaults"]["feEnabled"] != 0:
                raise ValueError("Film Elements must stay opt-in")

    index = {
        "schema": data["schema"],
        "native_status": data["native_status"],
        "collections": {
            "Foundation": foundation,
            "Film Stock": {"groups": stocks},
            "Utility": utility,
        },
        "film_elements": {
            "recipes": element_recipes(),
            "status": "source-registered; installed 1.0.0 bundle lacks registration",
        },
        "workflows": {
            w["id"]: {
                "name": w["name"], "scope": w["scope"], "target": w["target"],
                "grades": w["grades"], "nodes": w["nodes"],
                "resolved_nodes": {
                    gid: definitions[gid]["nodes"] for gid in w["grades"]
                },
                "plugins": w["plugins"], "signal": w["signal"],
                "steps": w["steps"], "checks": w["checks"], "status": w["status"],
            }
            for w in data["workflows"]
        },
    }
    return index


if __name__ == "__main__":
    print(json.dumps(validate(read(ROOT / "powergrades/manifests/workflows.json")), indent=2))
