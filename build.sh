#!/bin/sh
# Rebuild everything from source, then verify it.
#
#   ./build.sh            build only
#   ./build.sh --install  build, then install the plugins for this user and
#                         stage the OFX bundle for the system-wide copy
#
# Nothing here downloads anything. If a step fails the script stops, because a
# half-built plugin is worse than an old one.

set -e
cd "$(dirname "$0")"

echo "── presets"
python3 tools/make_presets.py

echo
echo "── plugin tables (stocks + presets)"
python3 tools/gen_stocks.py

echo
echo "── DCTLs"
rm -rf build/dctl
mkdir -p build/dctl
python3 - <<'PY'
import os
from filmlab import stocks, dctl

count = 0
for name in stocks.STOCKS:
    dctl.write(name, f"build/dctl/{name}.dctl")
    count += 1
# a couple of explicit pairings so the technique is visible in the folder
for pair in ("vision3_500t@kodak_2383", "vision3_500t@fuji_3510", "vision3_250d@kodak_2393"):
    dctl.write(pair, "build/dctl/" + pair.replace("@", "_") + ".dctl")
    count += 1
print(f"  {count} DCTLs")
PY

echo
echo "── OFX bundle"
./ofx/build.sh

echo
echo "── tests"
python3 -m unittest discover -s tests

if [ "$1" = "--install" ]; then
    echo
    echo "── install"
    LUT="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"
    if [ -d "$LUT" ]; then
        mkdir -p "$LUT"
        cp build/dctl/*.dctl "$LUT/"
        echo "  DCTLs -> $LUT"
    else
        echo "  LUT dir not found, skipping DCTLs"
    fi

    # stage somewhere root can read; root cannot read ~/Documents under TCC
    rm -rf /Users/Shared/FilmLab.ofx.bundle
    ditto build/ofx/FilmLab.ofx.bundle /Users/Shared/FilmLab.ofx.bundle
    echo "  OFX staged at /Users/Shared/FilmLab.ofx.bundle"
    echo
    echo "  finish the system install (asks for your password):"
    echo "    osascript -e 'do shell script \"rm -rf /Library/OFX/Plugins/FilmLab.ofx.bundle && /usr/bin/ditto /Users/Shared/FilmLab.ofx.bundle /Library/OFX/Plugins/FilmLab.ofx.bundle && /usr/sbin/chown -R root:wheel /Library/OFX/Plugins/FilmLab.ofx.bundle\" with administrator privileges'"
    echo
    echo "  then restart DaVinci Resolve."
fi

echo
echo "done."
