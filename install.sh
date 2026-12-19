#!/bin/sh
# FilmLab installer.
#
#   ./install.sh          OpenFX bundle (system wide, needs sudo) + DCTLs
#   ./install.sh --user   DCTLs only, no sudo
#
# Expects to sit next to FilmLab.ofx.bundle, dctl/ and docs/.

set -e
ROOT=$(cd "$(dirname "$0")" && pwd)
USER_ONLY=0
[ "$1" = "--user" ] && USER_ONLY=1

LUT="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"
if [ ! -d "$LUT" ]; then
    echo "ERROR: no Resolve LUT folder at:" >&2
    echo "  $LUT" >&2
    echo "Launch DaVinci Resolve once so it creates its folders, then retry." >&2
    exit 1
fi

count=$(ls "$ROOT"/dctl/*.dctl 2>/dev/null | wc -l | tr -d ' ')
cp "$ROOT"/dctl/*.dctl "$LUT/"
echo "DCTLs      -> $LUT  ($count files)"

if [ "$USER_ONLY" -eq 0 ]; then
    if [ ! -d "$ROOT/FilmLab.ofx.bundle" ]; then
        echo "ERROR: FilmLab.ofx.bundle not found next to this script." >&2
        exit 1
    fi
    echo "installing OpenFX bundle (your password, please):"
    sudo rm -rf /Library/OFX/Plugins/FilmLab.ofx.bundle
    sudo cp -R "$ROOT/FilmLab.ofx.bundle" /Library/OFX/Plugins/
    sudo chown -R root:wheel /Library/OFX/Plugins/FilmLab.ofx.bundle
    echo "OpenFX     -> /Library/OFX/Plugins/FilmLab.ofx.bundle"
fi

echo
echo "Done."
echo "  DCTLs appear after: Project Settings > Colour Management > Refresh LUTs"
echo "  OpenFX plugins need DaVinci Resolve to restart."
echo "  Guide: $ROOT/docs/FilmLab-Guide.pdf"
