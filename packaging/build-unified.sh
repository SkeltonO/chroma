#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(python3 -c 'from filmlab import __version__;print(__version__)')
name=CHROMA-v$version
out=$PWD/build/gui-$version
mkdir -p "$out"
tmp=$(mktemp -d "$PWD/build/unified.XXXXXXXX")
app="$tmp/CHROMA Installer.app"
osacompile -o "$app" packaging/Installer.applescript
res="$app/Contents/Resources"
payload=$res/Payload
mkdir -p "$payload"
cp packaging/manage.sh "$res/"
unzip -q "build/releases/$name/$name-macOS-universal.zip" -d "$tmp"
unzip -q "build/private-120/CHROMA-$version-Premiere-arm64.zip" -d "$payload/Premiere"
test "$(find "$payload/Premiere" -name '*.plugin' | wc -l)" -eq 11
lib="$payload/Resolve/Library"
mkdir -p "$lib"
mv "$tmp/$name"/{FilmLab.ofx.bundle,dctl} "$payload/Resolve/"
mv "$tmp/$name"/{Tools,docs,LICENSE,NOTICE,ofx,README.md} "$lib/"
git archive HEAD powergrades | tar -xf - -C "$lib"
(cd "$payload" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 shasum -a 256 > ../payload.sha256)
for key in CFBundleVersion CFBundleShortVersionString; do
    plutil -replace "$key" -string "$version" "$app/Contents/Info.plist"
done
plutil -replace CFBundleIdentifier -string com.chroma.installer "$app/Contents/Info.plist"
codesign --force -s - "$app"
codesign --verify --deep --strict "$app"
ditto -c -k --keepParent --norsrc "$app" "$out/$name-Installer-macOS.zip"
echo "$app"
