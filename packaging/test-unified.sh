#!/bin/bash
# Exercise the packaged backend with throwaway host trees, never live editors.
set -euo pipefail
cd "$(dirname "$0")/.."
export CHROMA_TEST_ROOT=$(mktemp -d "$PWD/build/installer-test.XXXXXXXX")
root=$CHROMA_TEST_ROOT
ditto -x -k build/gui-1.2.1/CHROMA-v1.2.1-Installer-macOS.zip "$root"
app="$root/CHROMA Installer.app"
codesign --verify --deep --strict "$app"
run(){ /bin/bash "$app/Contents/Resources/manage.sh" "$@"; }
fake(){
    mkdir -p "$1/Contents"
    /usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $2" "$1/Contents/Info.plist" >/dev/null
}
ofx="$root/Library/OFX/Plugins/FilmLab.ofx.bundle"
support="$root/user/Library/Application Support"
media="$support/Adobe/Common/Plug-ins/7.0/MediaCore"
if run Install Both; then exit 1; fi
fake "$root/Applications/DaVinci Resolve/DaVinci Resolve.app" 21.1
fake "$root/Applications/Adobe Premiere Pro 2026/Adobe Premiere Pro 2026.app" 26.5
run Install Premiere
test ! -e "$ofx"
test "$(find "$media" -name '*.plugin' | wc -l)" -eq 11
run Uninstall Premiere
test ! -e "$media/CHROMAGrain.plugin"
run Install Resolve
test -d "$ofx"
test ! -e "$media/CHROMACST.plugin"
run Uninstall Resolve
fake "$ofx" 1.1.1
fake "$media/CHROMAGrain.plugin" 1.1.1
echo original >"$ofx/legacy"
echo previous >"$media/CHROMAGrain.plugin/legacy"
run status
run Update Both
test "$(find "$support/CHROMA/Backups" -name legacy | wc -l)" -eq 2
test "$(find "$media" -name '*.plugin' | wc -l)" -eq 11
test "$(find "$support/Blackmagic Design" -name '*.dctl' | wc -l)" -eq 257
echo damaged >"$media/CHROMACST.plugin/Contents/MacOS/CHROMACST"
run Repair Both
codesign --verify --strict "$media/CHROMACST.plugin"
codesign --verify --strict "$ofx"
echo custom >"$media/custom.txt"
run Uninstall Both
test ! -e "$ofx"
test -f "$media/custom.txt"
test "$(find "$media" -name '*.plugin' | wc -l)" -eq 0
echo "Installer actions and host selection passed"

# A late system-folder error must undo the already installed Premiere and LUT files.
fake "$media/CHROMAGrain.plugin" 1.1.1
echo original >"$media/CHROMAGrain.plugin/marker"
mv "$root/Library/OFX/Plugins" "$root/Library/OFX/Plugins.saved"
touch "$root/Library/OFX/Plugins"
if run Update Both; then exit 1; fi
test "$(cat "$media/CHROMAGrain.plugin/marker")" = original
test "$(find "$media" -name '*.plugin' | wc -l)" -eq 1
test "$(find "$support/Blackmagic Design" -name '*.dctl' | wc -l)" -eq 0
test ! -e "$support/CHROMA/Library-1.2.1"
echo "Failed update rolled back both hosts"
