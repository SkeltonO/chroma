#!/bin/bash
# Export a committed snapshot into a new directory. No remote or branch writes.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
commit=$(git rev-parse --verify "${1:-HEAD}^{commit}")
dest=${2:?supply source revision and a new destination directory}
python3 - "$commit" <<'CHECK'
import subprocess, sys
def git(*args):
    return subprocess.check_output(['git', *args], text=True).splitlines()
rev = sys.argv[1]
tracked = set(git('ls-tree', '-r', '--name-only', rev))
paths = git('show', rev + ':public-files.txt')
if len(paths) != len(set(paths)) or set(paths) - tracked:
    raise SystemExit('Manifest must contain unique tracked file names')
private = {'tests/test_' + x + '.py' for x in
           ('personal','personal_looks','photo_catalogue','qa7_photo_verify','private_registry')}
tests = {x for x in tracked if x.startswith('tests/test_') and x.endswith('.py')}
if tests - private - set(paths):
    raise SystemExit('Unclassified tests: ' + str(sorted(tests - private - set(paths))))
CHECK
mkdir "$dest"
files=()
while IFS= read -r path; do files+=("$path"); done < <(git show "$commit:public-files.txt")
test "${#files[@]}" -gt 0
git --literal-pathspecs archive --format=tar "$commit" -- "${files[@]}" | tar -xf - -C "$dest"
(cd "$dest" && bash preflight-public.sh)
