#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
from pathlib import Path
import re
expected = set(Path('public-files.txt').read_text().splitlines())
required = {'LICENSE','NOTICE','README.md','tests/test_math.py','premiere/CST.cpp',
            'tools/gen_production_pg_dctls.py','tools/check_dctl_sync.py','build.sh'}
required.update(f'powergrades/{kind.lower()}-strip/{kind}-strip-{stage}.flpreset'
                for kind in ('Two', 'Three') for stage in ('Studio', 'Lab'))
required.update(f'powergrades/split/{prefix}{i:02d}-{stage}.flpreset'
                for prefix, count in [('F', 8), ('PG', 6)] for i in range(1, count + 1)
                for stage in ('Negative', 'Print'))
required.update("""
CHANGELOG.md .github/workflows/ci.yml .github/workflows/release.yml
public-files.txt preflight-public.sh sync-public-allowlist.sh
ofx/build.sh ofx/src/filmlab_ofx.cpp ofx/src/filmlab_core.h premiere/build.sh
factory/looks.json packaging/manage.sh packaging/build-unified.sh
tools/run_tests.py tools/gen_metal.py tools/split_grade_host.h tools/factory.py
tools/factory_consistency.py tools/check_factory_catalogue.py tools/transfer_dctl.py tools/package_release.py
tests/test_fnws.py tests/test_dctl_inventory.py tests/test_look.py
tests/test_provenance.py tests/test_preset_order.py
""".split())
if len(expected) < 929 or not any(x.startswith('dctl/') for x in expected):
    raise SystemExit('Incomplete public inventory')
private = {'tests/test_' + x + '.py' for x in
           ('personal','personal_looks','photo_catalogue','qa7_photo_verify','private_registry')}
actual = {p for p in Path('.').rglob('*') if '.git' not in p.parts and (p.is_symlink() or p.is_file())}
bad = (expected & private) | (expected ^ {str(p) for p in actual}) | (required - expected)
secret = re.compile(rb'gh[pousr]_[a-zA-Z0-9]{36,}|github_pat_[\w]{60,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----')
for p in actual:
    if (p.is_symlink() or p.suffix.lower() in {'.bak','.patch','.log','.zip','.pkg','.exe','.so','.dylib','.a','.pyc','.tmp'}
        or {'build','release-staging','personal-looks','research','premiere-archive','__pycache__'} & set(p.parts)
        or p.name.startswith(('debug_', 'fix_', 'handoff')) or p.stat().st_size > 10*1024**2
        or re.search(rb"/[U]sers/[^/\s]+/|/[h]ome/[^/\s]+/|github[.]com/SkeltonO/chroma[-]dev", p.read_bytes(), re.I)
        or secret.search(p.read_bytes())):
        bad.add(str(p))
if bad:
    raise SystemExit('Rejected paths: ' + ', '.join(sorted(bad)[:20]))
print(f'Public preflight passed for {len(actual)} files')
PY
