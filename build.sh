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
from pathlib import Path
from filmlab import stocks, dctl, dctl_tools, look

count = 0
# by stage: the node-splittable set
for path in dctl_tools.write_all("build/dctl"):
    count += 1
# by stock: one node, whole look
for name in stocks.STOCKS:
    dctl.write(name, f"build/dctl/{name}.dctl")
    count += 1
for pair in ("vision3_500t@kodak_2383", "vision3_500t@fuji_3510", "vision3_250d@kodak_2393"):
    dctl.write(pair, "build/dctl/" + pair.replace("@", "_") + ".dctl")
    count += 1
presets = sorted(Path("presets").glob("z-ref-*.json"))
for preset in presets:
    target = Path("build/dctl") / (preset.stem.removeprefix("z-ref-") + "-look.dctl")
    target.write_text(dctl.build_preset(look.load(preset)), encoding="utf-8")
print(f"  {count + len(presets)} DCTLs (3 by stage, {count - 3} by stock, {len(presets)} reference looks)")
PY

# keep the committed dctl/ folder current so the repo is downloadable as-is
mkdir -p dctl
rm -f dctl/*.dctl
cp build/dctl/*.dctl dctl/
echo "  mirrored to dctl/"

echo
echo "── guide"
python3 tools/make_guide.py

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

    # stage in a private temp dir; root cannot read ~/Documents under TCC and
    # /Users/Shared is world-writable
    STAGE=$(mktemp -d /private/tmp/filmlab-ofx.XXXXXX)
    ditto build/ofx/FilmLab.ofx.bundle "$STAGE/FilmLab.ofx.bundle"
    echo "  OFX staged at $STAGE/FilmLab.ofx.bundle"
    echo
    echo "  finish the system install (asks for your password):"
    echo "    osascript -e 'do shell script \"rm -rf /Library/OFX/Plugins/FilmLab.ofx.bundle && /usr/bin/ditto $STAGE/FilmLab.ofx.bundle /Library/OFX/Plugins/FilmLab.ofx.bundle && /usr/sbin/chown -R root:wheel /Library/OFX/Plugins/FilmLab.ofx.bundle && rm -rf $STAGE\" with administrator privileges'"
    echo
    echo "  then restart DaVinci Resolve."
fi

echo
echo "done."
