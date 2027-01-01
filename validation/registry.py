"""Offline reconciliation. Discovery records never change render parameters."""
import csv
import hashlib
import json
from collections import Counter

from .acquire import ROOT, SNAPSHOT


def read_table(name, key):
    with (SNAPSHOT / (name + ".csv")).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    result = {r[key]: r for r in rows}
    if len(result) != len(rows) or "" in result:
        raise ValueError("missing or duplicate key in " + name)
    return result


def reconcile():
    from filmlab import provenance, stocks
    for line in (SNAPSHOT / "MANIFEST.sha256").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((SNAPSHOT / name).read_bytes()).hexdigest() != digest:
            raise ValueError("snapshot changed: " + name)
    catalog = read_table("stock_registry", "stock_key")
    sources = read_table("source_registry", "source_id")
    films = read_table("production_registry", "production_id")
    candidates = read_table("expansion_candidates", "candidate_id")
    holds = json.loads((ROOT / "holds.json").read_text())
    identities = json.loads((ROOT / "identities.json").read_text())
    receipts = {r["source_id"]: r for r in map(json.loads, (ROOT / "receipts.jsonl").read_text().splitlines())
                if r.get("sha256")}
    live = {("still", k) for k in stocks.STILLS} | {("negative", k) for k in stocks.NEGATIVE}
    live.update(("print", k) for k in stocks.PRINT)
    if (holds.keys() & identities.keys()) or (holds.keys() | identities.keys()) - catalog.keys():
        raise ValueError("conflicting or unknown identity decisions")
    history = list(map(json.loads, (ROOT / "receipts.jsonl").read_text().splitlines()))
    latest = {r["source_id"]: r for r in history}
    rows = []
    for key, row in catalog.items():
        stage = row["stage"]
        refs = row["evidence_source_ids"].split(";")
        visual = list(filter(None, row["production_reference_ids"].split(";")))
        if set(refs)-sources.keys() or set(visual)-films.keys():
            raise ValueError("unresolved reference: " + key)
        matched = (stage, key) in live
        live.discard((stage, key))
        identity = identities.get(key)
        if identity and identity[2] not in receipts:
            raise ValueError("missing identity receipt: " + key)
        if row["priority"] == "P0" and not (identity or key in holds):
            raise ValueError("critical identity has no disposition: "+key)
        rows.append(dict(key=key, stage=stage, priority=row["priority"], live=matched,
                         legacy=provenance.source_for(stage,key) if matched else None,
                         identity=identity, identity_hold=holds.get(key),
                         source_hash=receipts[identity[2]]["sha256"] if identity else None,
                         retrieved_leads=[s for s in refs if s in receipts],
                         unavailable=[s for s in refs if s in latest and latest[s]["status"] != 200],
                         identity_grade="E1" if identity else "E0",
                         evidence_leads=refs, visual_only=visual, next_action=row["next_calibration_action"],
                         calibration="unverified", promotion=False))
    rows.sort(key=lambda r: (r["priority"], r["key"]))
    return dict(version=1, stocks=rows, added=sorted(live), retired=[r["key"] for r in rows if not r["live"]],
                identity_grades=dict(Counter(r["identity_grade"] for r in rows)),
                priorities=dict(Counter(r["priority"] for r in rows)),
                sources=len(sources), visual_only=len(films), candidates=len(candidates),
                retrieved=len(receipts), unique_payloads=len({r["sha256"] for r in receipts.values()}),
                critical_identity_holds=len(holds), publication_allowlist=[])


if __name__ == "__main__":
    print(json.dumps(reconcile(), indent=2))
