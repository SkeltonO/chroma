"""Resolve collection references and emit a private, local construction index.

Run python3 tools/powergrade_collections.py > build/resume/powergrades.json.
The package builder ships only the generic collection mapping. No DRX is written.
"""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = {"Rapid", "Essential", "Cinematic", "Film Lab", "Commercial",
            "Editorial", "Documentary", "Monochrome", "Restoration", "Experimental"}
# This selection stays outside the package builder's public manifests directory.
STUDIO = {
    "Fast turnaround": ["chroma-natural-001", "chroma-flash-001"],
    "Music video": ["chroma-live-001", "chroma-experimental-001"],
    "Editorial": ["chroma-editorial-001", "chroma-flash-001"],
    "Narrative": ["chroma-cinema-001", "chroma-nocturne-001"],
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def index(directory, files, field):
    require(len(set(files)) == len(files) and
            set(files) == {p.name for p in directory.glob("*.json")},
            f"{directory.name} manifest drift")
    result = {}
    for name in files:
        item = read(directory / name)
        key = item[field]
        require(key and key not in result, f"duplicate or empty {field} in {name}")
        result[key] = item
    return result


def resolve(mapping, root=ROOT):
    base = root / "powergrades"
    require(mapping["schema"] == 1 and mapping["source"] == "manifest.json" and
            mapping["native_status"] == "pending", "unsupported schema or unverified native status")
    manifest = read(base / "manifests" / mapping["source"])
    arch = index(base / "architectures", manifest["architectures"], "architecture_id")
    grades = index(base / "production", manifest["production"], "grade_id")
    require(manifest["total"] == len(arch) + len(grades), "manifest count mismatch")
    groups = mapping["collections"]
    require(set(groups) == FAMILIES, "expected the ten collection names")
    require(mapping["diagnostics"] == ["chroma-calibration-001"], "missing calibration control")
    creative = set(grades) - set(mapping["diagnostics"])
    used = set()
    for name, group in groups.items():
        ids = group["grades"]
        require(ids and len(ids) == len(set(ids)) and set(ids) <= creative
                and group["recipe"].strip(), f"invalid collection {name}")
        used.update(ids)
    require(used == creative, f"unmapped grades {creative-used}")
    require(all(set(ids) <= creative for ids in STUDIO.values()), "invalid private selection")
    extras = mapping["additional_plugins"]
    require(set(extras) <= creative, "unknown dependency override")
    source = (root / "ofx/src/filmlab_ofx.cpp").read_text(encoding="utf-8")
    registered_ids = set(re.findall(r'kOfxImageEffectPluginApi,\s*1,\s*"([^"]+)"', source))
    resolved = {}
    for key, grade in grades.items():
        aid = grade["master_architecture"]
        require(aid in arch, f"unknown architecture for {key}")
        nodes = grade["node_order"]
        plugins = grade.get("plugins", [grade.get("plugin")]) + extras.get(key, [])
        require(plugins and len(plugins) == len(set(plugins)) and set(plugins) <= registered_ids,
                f"invalid OFX dependency for {key}")
        if arch[aid].get("fnws_required"):
            require(set(arch[aid]["plugins"]) <= set(plugins), f"incomplete modular chain for {key}")
            # Silver's production list omits the scene-input stage required by
            # its modular architecture. Insert it upstream of Negative only.
            if "Film Negative Space" not in nodes:
                nodes = nodes.copy()
                nodes.insert(next(i for i, n in enumerate(nodes) if n.startswith("CHROMA Negative")),
                             "Film Negative Space")
        require(nodes and grade["color_space_requirements"] and grade["output_management"],
                f"missing signal contract for {key}")
        resolved[key] = {
            "architecture": aid, "nodes": nodes, "required_plugins": plugins,
            "input": grade["color_space_requirements"], "output": grade["output_management"],
            "stock": grade["film_stock"], "texture": grade["texture_stages"],
            "preview_present": (root / grade["preview_reference"]).is_file(),
        }
    return {"manifest_version": manifest["version"], "native_status": mapping["native_status"],
            "profiles": read(base / "pipeline-profiles/profiles.json"),
            "collections": groups, "private_studio": STUDIO, "diagnostics": mapping["diagnostics"],
            "definitions": resolved}


if __name__ == "__main__":
    print(json.dumps(resolve(read(ROOT / "powergrades/manifests/collections.json")), indent=2))
