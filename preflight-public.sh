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
required.update(f'powergrades/split/F01-{stage}.flpreset' for stage in ('Negative', 'Print'))
actual = {p for p in Path('.').rglob('*') if '.git' not in p.parts and (p.is_symlink() or p.is_file())}
bad = (expected ^ {str(p) for p in actual}) | (required - expected)
secret = re.compile(rb'gh[pousr]_[a-zA-Z0-9]{36,}|github_pat_[\w]{60,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----')
for p in actual:
    if (p.is_symlink() or p.suffix.lower() in {'.bak','.patch','.log','.zip','.pkg','.exe','.so','.dylib','.a','.pyc','.tmp'}
        or {'build','release-staging','personal-looks','research','premiere-archive','__pycache__'} & set(p.parts)
        or p.name.startswith(('debug_', 'fix_', 'handoff')) or p.stat().st_size > 10*1024**2
        or secret.search(p.read_bytes())):
        bad.add(str(p))
if bad:
    raise SystemExit('Rejected paths: ' + ', '.join(sorted(bad)[:20]))
print(f'Public preflight passed for {len(actual)} files')
PY
