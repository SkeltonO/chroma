#!/bin/sh
# Rebuild everything from source, then verify it.
#
#   ./build.sh            build and run the full test suite
#   ./build.sh --no-tests build only (fast iteration)
#   ./build.sh --install  build, then install the plugins for this user and
#                         stage the OFX bundle for the system-wide copy
#
# Nothing here downloads anything. If a step fails the script stops, because a
# half-built plugin is worse than an old one.

set -e
cd "$(dirname "$0")"

INSTALL=0
RUN_TESTS=1
for arg in "$@"; do
    case "$arg" in
        --install) INSTALL=1 ;;
        --no-tests) RUN_TESTS=0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

echo "── presets"
python3 tools/make_presets.py
python3 tools/factory.py

echo
echo "── plugin tables (stocks + presets)"
python3 tools/gen_stocks.py

echo
echo "── DCTLs"
rm -rf build/dctl
mkdir -p build/dctl
python3 - <<'PY'
from pathlib import Path
from filmlab import stocks, dctl, dctl_tools, look, dctl_companions, dctl_science, dctl_precision, dctl_tetra, dctl_two_strip
import tools.gen_production_pg_dctls as pg_dctls

count = 0
# by stage: the node-splittable set
for path in dctl_tools.write_all("build/dctl"):
    count += 1
# by stock: one node, whole look
stock_dir = Path("dctl/Stocks")
stock_dir.mkdir(parents=True, exist_ok=True)
for name in stocks.STOCKS:
    dctl.write(name, f"build/dctl/{name}.dctl")
    mirror = stock_dir / f"{name}.dctl"
    if not mirror.exists() and not mirror.is_symlink():
        mirror.write_bytes(Path(f"build/dctl/{name}.dctl").read_bytes())
    count += 1
for pair in ("vision3_500t@kodak_2383", "vision3_500t@fuji_3510", "vision3_250d@kodak_2393"):
    dctl.write(pair, "build/dctl/" + pair.replace("@", "_") + ".dctl")
    count += 1
presets = sorted(Path("presets").glob("z-look-*.json"))
for preset in presets:
    target = Path("build/dctl") / (preset.stem.split("-", 3)[3] + "-look.dctl")
    target.write_text(dctl.build_preset(look.load(preset)), encoding="utf-8")
extra = len(dctl_companions.generate("build/dctl"))
extra += len(dctl_science.write_all("build/dctl"))
extra += len(dctl_precision.write_all("build/dctl"))
dctl_tetra.write_native(Path("ofx/src"))
Path("build/dctl/FL_Tetra.dctl").write_text(dctl_tetra.build())
extra += 1
Path("build/dctl/FL_Technicolor_2Strip.dctl").write_text(dctl_two_strip.build(), encoding="utf-8")
extra += 1
from tools.transfer_dctl import sources
for filename, source in sources():
    if filename.endswith("_Combined.dctl"):
        continue  # Single-node PowerGrade references below use the same shader.
    (Path("build/dctl") / filename).write_text(source, encoding="utf-8")
    extra += 1
extra += len(pg_dctls.generate("build/dctl"))
print(f"  {count + len(presets) + extra} DCTLs (3 by stage, {count - 3} by stock, {len(presets)} film looks, {extra} companion)")
PY

# keep the committed dctl/ folder current so the repo is downloadable as-is
mkdir -p dctl
rm -f dctl/*.dctl
cp build/dctl/*.dctl dctl/
# Keep the existing category mirrors consistent with the installed flat set.
for mirror in dctl/Core/*.dctl dctl/FL_Tools/*.dctl dctl/Looks/*.dctl dctl/Stocks/*.dctl; do
    [ -f "$mirror" ] && [ ! -L "$mirror" ] || continue
    src="build/dctl/${mirror##*/}"
    if [ -f "$src" ]; then cp "$src" "$mirror"; fi
done
echo "  mirrored to dctl/"

echo
echo "── guide"
python3 tools/make_guide.py

echo
echo "── OFX bundle"
./ofx/build.sh

if [ "$RUN_TESTS" = 1 ]; then
    echo
    echo "── tests"
    python3 tools/run_tests.py
fi

if [ "$INSTALL" = 1 ]; then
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
