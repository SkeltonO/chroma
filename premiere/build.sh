#!/bin/sh
# Build the FilmLab plugin for Premiere Pro / After Effects.
#
# This script cannot run on a machine without the Adobe Effect SDK and a full
# Xcode install. It fails loudly rather than pretending.
#
#   ADOBE_SDK   path to the extracted Adobe Effect SDK
#               (contains Examples/Headers: AE_Effect.h, AE_Macros.h, ...)
#
# Premiere Pro has no OFX support, so unlike the Resolve build there is no
# alternative path: a native PF_Effect plugin is the only way to get a
# parametric UI into the host.

set -e
cd "$(dirname "$0")/.."

ROOT="$(pwd)"
CC="${CXX:-clang++}"

if [ -z "$ADOBE_SDK" ] || [ ! -d "$ADOBE_SDK" ]; then
    cat >&2 <<'MSG'
ERROR: ADOBE_SDK is not set or does not point to a directory.

The Adobe Effect SDK headers are licensed by Adobe and are not vendored in this
repository. Download the SDK, extract it, then:

    ADOBE_SDK=/path/to/Adobe\ Effect\ SDK ./premiere/build.sh

You also need a full Xcode install (xcode-select --install only provides the
Command Line Tools, which cannot link a .plugin bundle against the frameworks).
MSG
    exit 1
fi

SDK_ROOT="$ADOBE_SDK"

if [ ! -f "$SDK_ROOT/Examples/Headers/AE_Effect.h" ] && [ ! -f "$SDK_ROOT/Headers/AE_Effect.h" ]; then
    echo "ERROR: no AE_Effect.h under $SDK_ROOT (looked in Examples/Headers and Headers)" >&2
    exit 1
fi

if [ -f "$SDK_ROOT/Examples/Headers/AE_Effect.h" ]; then
    INC="$SDK_ROOT/Examples/Headers"
    UTIL="$SDK_ROOT/Examples/Util"
else
    INC="$SDK_ROOT/Headers"
    UTIL="$SDK_ROOT/Util"
fi

# the stock and preset tables come from the same generator as the OFX build
python3 tools/gen_stocks.py

OUT="build/premiere/FilmLab.plugin"
rm -rf "$OUT"
mkdir -p "$OUT/Contents/MacOS"

echo "compiling $OUT/Contents/MacOS/FilmLab"
$CC -std=c++17 -O2 -fPIC -bundle -bundle_loader "$ADOBE_SDK/Examples/Resources/Premiere Plugin.bundle/Contents/MacOS/Premiere Plugin" \
    -I "$INC" -I "$UTIL" -I ofx/src \
    -DFILMLAB_OFX_CORE_ONLY \
    -o "$OUT/Contents/MacOS/FilmLab" \
    premiere/src/FilmLab.cpp \
    -framework CoreFoundation -framework CoreServices

cat > "$OUT/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>            <string>FilmLab</string>
    <key>CFBundleIdentifier</key>            <string>com.filmlab.premiere</string>
    <key>CFBundleInfoDictionaryVersion</key> <string>6.0</string>
    <key>CFBundleName</key>                  <string>FilmLab</string>
    <key>CFBundlePackageType</key>           <string>BNDL</string>
    <key>CFBundleShortVersionString</key>    <string>1.0</string>
    <key>CFBundleVersion</key>               <string>1.0</string>
    <key>CFBundleSignature</key>             <string>????</string>
</dict>
</plist>
PLIST

echo
echo "built $OUT"
echo "install: cp -R $OUT ~/Library/Application\\ Support/Adobe/Common/Plug-ins/7.0/MediaCore/"
