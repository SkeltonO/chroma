#!/usr/bin/env python3
"""Read-only consistency check for the factory, PowerGrade and photo catalogues.

Run from anywhere: python3 tools/check_factory_catalogue.py
Prints a JSON summary and exits non-zero when any catalogue has drifted.
This script writes no files, installs nothing and makes no host claims.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from filmlab import __version__, stocks  # noqa: E402
from tools import factory_consistency as factory_check  # noqa: E402
from tools import powergrade_collections as collections  # noqa: E402
from tools import powergrade_workflows as workflows  # noqa: E402

PHOTO_METADATA = Path("docs/final-evaluation/photography.json")
GRAIN_KIND = "Capture One Grain Presets"


def check_factory(root, findings):
    data = factory_check.load(root)
    summary = factory_check.check(root)
    if data.get("engine") != __version__:
        findings.append(
            f"factory: engine {data.get('engine')!r} does not match package {__version__!r}"
        )
    if data.get("validation") != "Host review pending":
        findings.append("factory: validation claim must stay at host review pending")
    looks = data["looks"]
    for look in looks:
        stock = look["dependencies"]["stock"]
        if "still" in stock:
            valid = stock["still"] in stocks.STILLS
        else:
            valid = (stock.get("negative") in stocks.NEGATIVE
                     and stock.get("print") in stocks.PRINT)
        if not valid:
            findings.append(
                f"factory: {look['id']} references unknown stock {stock!r}"
            )
    return {
        "schema": summary["schema"],
        "engine": summary["engine"],
        "looks": summary["looks"],
        "presets": summary["presets"],
        "families": summary["families"],
        "film_elements_recipes": len(summary["film_elements_recipes"]),
        "status": summary["status"],
    }


def check_powergrades(root, findings):
    base = root / "powergrades"
    mapping = collections.read(base / "manifests/collections.json")
    workflow_data = collections.read(base / "manifests/workflows.json")
    manifest = collections.read(base / "manifests/manifest.json")
    resolved = collections.resolve(mapping, root)
    validated = workflows.validate(workflow_data, root)

    productions = sorted((base / "production").glob("*.json"))
    architectures = sorted((base / "architectures").glob("*.json"))
    if manifest.get("total") != len(productions) + len(architectures):
        findings.append("powergrades: manifest total does not match recipe files")
    if manifest.get("version") != resolved.get("manifest_version"):
        findings.append("powergrades: manifest version mismatch")

    source = workflow_data.get("source", {})
    for name, relative in source.items():
        if not (root / relative).is_file():
            findings.append(f"powergrades: workflow source {name} missing at {relative}")

    verified_path = base / "masters/verified.json"
    verified = collections.read(verified_path)
    expected_indexes = {str(int(path.name[:2])) for path in productions}
    if set(verified) != expected_indexes:
        findings.append(
            "powergrades: masters/verified.json keys do not match production recipes"
        )
    for key, entry in verified.items():
        graph = entry.get("graph")
        if (not entry.get("name") or not isinstance(graph, list) or len(graph) != 4
                or not re.fullmatch(r"[0-9a-f]{64}", entry.get("sha256", ""))
                or not entry.get("frame")):
            findings.append(f"powergrades: malformed verified master entry {key}")

    split = collections.read(base / "split/looks.json")
    split_files = {path.name for path in (base / "split").glob("*.flpreset")}
    expected_split = set()
    for key, entry in split.items():
        if entry.get("negative") not in stocks.NEGATIVE:
            findings.append(f"powergrades: split {key} has unknown negative")
        if entry.get("print") not in stocks.PRINT:
            findings.append(f"powergrades: split {key} has unknown print")
        for role in ("Negative", "Print"):
            expected_split.add(f"{key}-{role}.flpreset")
    if split_files != expected_split:
        findings.append("powergrades: split presets do not match split/looks.json")

    return {
        "manifest_version": resolved["manifest_version"],
        "architectures": len(architectures),
        "production": len(productions),
        "collections": len(resolved["collections"]),
        "definitions": len(resolved["definitions"]),
        "workflows": len(validated["workflows"]),
        "masters_verified": len(verified),
        "split_pairs": len(split),
        "previews_present": sum(
            1 for item in resolved["definitions"].values() if item["preview_present"]
        ),
        "native_status": resolved["native_status"],
    }


def check_photo(root, factory_data, factory_raw, findings):
    from tools import photo_private as photo
    PHOTO_KINDS = (
        ("Lightroom Presets", "xmp", photo.adobe, False),
        ("Lightroom Profiles", "xmp", photo.adobe, True),
        ("Capture One Styles", "costyle", photo.capture, False),
        ("Capture One Grain Presets", "copreset", photo.capture, True),
    )
    path = root / PHOTO_METADATA
    if not path.is_file():
        findings.append(f"photo: missing {PHOTO_METADATA}")
        return None
    metadata = json.loads(path.read_text(encoding="utf-8"))
    looks = factory_data["looks"]
    rows = metadata.get("catalogue", {})

    expected_meta = {
        "engine": factory_data["engine"],
        "factory_schema": factory_data["schema"],
        "source_process_modes": {
            look["id"]: look["dependencies"]["processingMode"]
            for look in looks if "processingMode" in look["dependencies"]
        },
        "factory_sha256": sha256(factory_raw).hexdigest(),
        "looks": len(looks),
        "host_import": "pending",
        "raw_validation": "pending",
    }
    for key, expected in expected_meta.items():
        if metadata.get(key) != expected:
            findings.append(
                f"photo: {key} is {metadata.get(key)!r}, expected {expected!r}"
            )

    ids = {look["id"] for look in looks}
    if set(rows) != ids:
        findings.append(
            "photo: catalogue look IDs drifted "
            f"(missing={sorted(ids - set(rows))}, extra={sorted(set(rows) - ids)})"
        )

    groups = sorted({photo.group(look) for look in looks})
    if metadata.get("groups") != groups:
        findings.append("photo: group list drifted from factory looks")

    grain_assets = {}
    seen_uuids = {}
    seen_paths = {kind: set() for kind, *_ in PHOTO_KINDS}
    unique = 0
    for look in looks:
        row = rows.get(look["id"])
        if row is None:
            continue
        expected_row = {
            "name": look["name"],
            "group": photo.group(look),
            "stock": look["dependencies"]["stock"],
            "adjustments": photo.translate(look["parameters"]),
        }
        for key, expected in expected_row.items():
            if row.get(key) != expected:
                findings.append(f"photo: {look['id']} {key} drifted")
        assets = row.get("assets", {})
        if set(assets) != {kind for kind, *_ in PHOTO_KINDS}:
            findings.append(f"photo: {look['id']} asset kinds incomplete")
            continue
        adjustments = expected_row["adjustments"]
        for kind, ext, writer, flag in PHOTO_KINDS:
            uid = uuid5(NAMESPACE_URL, "chroma/photo/" + kind + "/" + look["id"])
            if kind == GRAIN_KIND and adjustments["grain"] in grain_assets:
                expected = grain_assets[adjustments["grain"]]
                if assets[kind] != expected:
                    findings.append(
                        f"photo: {look['id']} grain alias does not match its owner"
                    )
                continue
            blob = writer(look, adjustments, uid, flag)
            try:
                photo.verify(blob, uid, kind)
            except ValueError as error:
                findings.append(f"photo: {look['id']} {kind} failed verification: {error}")
            safe_name = re.sub(r"[^A-Za-z0-9 _-]", "_", look["name"])
            asset_path = f"{expected_row['group']}/CHROMA {safe_name}.{ext}"
            expected = {
                "path": asset_path,
                "uuid": str(uid),
                "sha256": sha256(blob).hexdigest(),
            }
            if assets[kind] != expected:
                findings.append(f"photo: {look['id']} {kind} asset drifted")
            if kind == GRAIN_KIND:
                grain_assets[adjustments["grain"]] = expected
            if uid in seen_uuids:
                findings.append(f"photo: duplicate UUID {uid}")
            seen_uuids[uid] = (look["id"], kind)
            if asset_path in seen_paths[kind]:
                findings.append(f"photo: duplicate {kind} path {asset_path}")
            seen_paths[kind].add(asset_path)
            unique += 1

    if metadata.get("xml_verified") != unique:
        findings.append(
            f"photo: xml_verified is {metadata.get('xml_verified')!r}, expected {unique}"
        )
    return {
        "catalogue": str(PHOTO_METADATA),
        "looks": len(rows),
        "groups": metadata.get("groups", []),
        "unique_assets": unique,
        "xml_verified": metadata.get("xml_verified"),
        "host_import": metadata.get("host_import"),
        "raw_validation": metadata.get("raw_validation"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", action="store_true", help="Validate the public factory and PowerGrade catalogues only")
    args = parser.parse_args()
    findings = []
    factory_raw = (ROOT / "factory/looks.json").read_bytes()
    factory_data = json.loads(factory_raw)
    checks = {}
    for name, run in (
        ("factory", lambda: check_factory(ROOT, findings)),
        ("powergrades", lambda: check_powergrades(ROOT, findings)),
        ("photo", lambda: check_photo(ROOT, factory_data, factory_raw, findings)),
    ):
        if args.public and name == "photo":
            continue
        try:
            checks[name] = run()
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            findings.append(f"{name}: {error}")
    report = {
        "status": "ok" if not findings else "failed",
        "root": str(ROOT),
        "checks": checks,
        "findings": findings,
    }
    print(json.dumps(report, indent=2))
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
