"""Join the supplied historical discovery package to the private stock registry."""
import csv
import hashlib
import json
from pathlib import Path

from .registry import SNAPSHOT, read_table, reconcile
from filmlab import stocks


def read(path, key):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row[key]: row for row in rows}
    if '' in indexed or len(rows) != len(indexed):
        raise ValueError(f'Blank or duplicate identifier in {path}')
    return indexed


def catalog(root):
    root = Path(root)
    manifest = root / 'MANIFEST.sha256'
    verified = set()
    for line in manifest.read_text().splitlines():
        digest, name = line.split()
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Invalid source {name}')
        verified.add(name)
        if name.startswith('research/') and path.read_bytes() != (SNAPSHOT / path.name).read_bytes():
            raise ValueError(f'Reconcile changed snapshot before use: {name}')
    def table(name, key='candidate_id'):
        path = f'technicolor/{name}.csv'
        if path not in verified:
            raise ValueError(f'Missing digest for {path}')
        return read(root / path, key)
    if 'research/stock_registry.csv' not in verified or 'research/source_registry.csv' not in verified:
        raise ValueError('Incomplete research manifest')
    sources = read_table('source_registry', 'source_id')
    processes = table('process_registry')
    materials = table('material_registry')
    requests = table('evidence_requests', 'source_id')
    if table('measurement_intake', 'sample_id'):
        raise ValueError('New measurements require review before ingestion')
    if requests.keys() - sources.keys():
        raise ValueError('Unknown evidence request')
    for key, route in processes.items():
        refs = route['source_ids'].split(';')
        if set(refs) - sources.keys():
            raise ValueError(key)
        route.update(materials=[], leads=refs, evidence='research pending',
                     runtime='estimated three-strip' if key == 'tc_iv' else None)
    for key, material in materials.items():
        processes[material['process_id']]['materials'].append(key)
        for field in ('manufacturer', 'stock_code', 'generation'):
            material[field] = material[field] or None
        material.update(selectable=False, evidence='research pending')
    result = reconcile()
    for stage, key in result['added']:
        result['stocks'].append(dict(key=key, stage=stage, live=True, calibration='unverified',
                                     promotion=False, next_action='Check exact generation against archive'))
    for row in result['stocks']:
        key = row['key']
        model = {'still': stocks.STILLS, 'negative': stocks.NEGATIVE, 'print': stocks.PRINT}[row['stage']].get(key)
        if model is None:
            continue
        label = model.get('label', key)
        row.update(label=label, aliases=[label] if label != key else [],
                   evidence='manufacturer documented' if row.get('identity') else 'research pending',
                   render_evidence='estimated' if key=='eastman_5294_400t' else 'unverified',
                   compatible_prints=list(stocks.PRINT) if row['stage']=='negative' else [])
    result.update(version=2, processes=processes, materials=materials, evidence_requests=requests,
                  dataset=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                  references={k:sources[k]['url'] for k in requests})
    return result


if __name__ == '__main__':
    import sys
    print(json.dumps(catalog(sys.argv[1]), indent=2))
