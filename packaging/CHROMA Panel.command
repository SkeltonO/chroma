#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import numpy' 2>/dev/null; then
    echo "The optional panel requires Python 3 with NumPy. The OFX plugin works independently."
    exit 1
fi
exec python3 -m filmlab panel
