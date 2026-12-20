#!/bin/sh
# Build the FilmLab OFX bundle.
#
# Output: build/ofx/FilmLab.ofx.bundle
# Install: copy it into /Library/OFX/Plugins/ (or ~/Library/OFX/Plugins/) and
# restart Resolve.
#
# Needs only the C++ compiler that ships with the Xcode command line tools.
# Nothing here downloads anything at build time.

set -e
cd "$(dirname "$0")/.."

CC="${CXX:-clang++}"
OUT="build/ofx"
BUNDLE="$OUT/FilmLab.ofx.bundle"
BIN="$BUNDLE/Contents/MacOS/FilmLab.ofx"

# the stock table is generated from filmlab/stocks.py so the two plugins can
# never disagree about what a stock is
python3 tools/gen_stocks.py

rm -rf "$BUNDLE"
mkdir -p "$BUNDLE/Contents/MacOS"

python3 tools/gen_metal.py
echo "compiling $BIN"
$CC -std=c++17 -O2 -fPIC -bundle -arch arm64 -arch x86_64 \
    -I ofx/include -I ofx/src \
    -DFILMLAB_METAL -fobjc-arc -I "$OUT" -framework Metal -framework Foundation \
    ofx/src/metal_pixel.mm ofx/src/filmlab_metal.mm -o "$BIN" \
    ofx/src/filmlab_ofx.cpp

cat > "$BUNDLE/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>            <string>FilmLab.ofx</string>
    <key>CFBundleIdentifier</key>            <string>com.filmlab.ofx</string>
    <key>CFBundleInfoDictionaryVersion</key> <string>6.0</string>
    <key>CFBundleName</key>                  <string>FilmLab</string>
    <key>CFBundlePackageType</key>           <string>BNDL</string>
    <key>CFBundleShortVersionString</key>    <string>1.1.0</string>
    <key>CFBundleVersion</key>               <string>1.1.0</string>
    <key>CFBundleSignature</key>             <string>????</string>
    <key>NSPrincipalClass</key>              <string></string>
</dict>
</plist>
PLIST

# smoke test: does the bundle export the OFX entry points and describe itself
$CC -std=c++17 -O2 -I ofx/include -o "$OUT/test_load" ofx/src/test_load.cpp -ldl
"$OUT/test_load" "$BIN"

# bit depth: byte and short must agree with float to within their quantisation
$CC -std=c++17 -O2 -I ofx/src -o "$OUT/test_depth" ofx/src/test_depth.cpp
"$OUT/test_depth"

# Parameter timing, printer point linking and grain scale.
$CC -std=c++17 -O2 -I ofx/include -I ofx/src -o "$OUT/test_controls" ofx/src/test_controls.cpp
"$OUT/test_controls"

# Lens frequency and fringing checks on synthetic images.
$CC -std=c++17 -O2 -I ofx/include -I ofx/src -o "$OUT/test_lens" ofx/src/test_lens.cpp
"$OUT/test_lens"

# Virtual glass: preset validity, refraction, aberration, focus and reflection.
$CC -std=c++17 -O2 -I ofx/include -I ofx/src -o "$OUT/test_glass" ofx/src/test_glass.cpp
"$OUT/test_glass"

# Diffusion: preset validity, emphasis, falloff, veil, tint and saturation.
$CC -std=c++17 -O2 -I ofx/include -I ofx/src -o "$OUT/test_diffusion" ofx/src/test_diffusion.cpp
"$OUT/test_diffusion"

echo
echo "built $BUNDLE"
echo
echo "install:"
echo "  sudo cp -R $BUNDLE /Library/OFX/Plugins/"
echo "then restart DaVinci Resolve."
