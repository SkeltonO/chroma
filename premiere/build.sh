#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
sdk=${AE_SDK:-build/sdk/AfterEffectsSDK/Examples}
test -f "$sdk/Headers/AE_Effect.h" || { echo "Set AE_SDK to Adobe's Examples directory"; exit 1; }

# Build CHROMAGrain
bundle=build/premiere/CHROMAGrain.plugin
dir=$bundle/Contents
mkdir -p "$dir/MacOS" "$dir/Resources"
clang++ -arch arm64 -std=c++17 -O3 -fvisibility=hidden -bundle -Iofx/src -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" -isystem "$sdk/Util" premiere/Grain.cpp -o "$dir/MacOS/CHROMAGrain"
xcrun Rez -useDF -d __MACH__ -d __arm64__ -i "$sdk/Headers" -i "$sdk/Resources" premiere/Grain.r -o "$dir/Resources/CHROMAGrain.rsrc"
python3 - "$dir/Info.plist" <<'PY'
import plistlib,sys
with open(sys.argv[1],'wb') as f:
    plistlib.dump(dict(CFBundleName='CHROMA Grain',CFBundleExecutable='CHROMAGrain',
        CFBundleIdentifier='com.chroma.premiere.grain',CFBundleVersion='1.2.0',
        CFBundleShortVersionString='1.2.0',CFBundlePackageType='eFKT',CFBundleSignature='FXTC'),f)
PY
codesign --force --sign - "$bundle"
codesign --verify --strict "$bundle"

# Test CHROMAGrain bundle
clang++ -arch arm64 -std=c++17 -O2 -Iofx/src -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" premiere/test_bundle.cpp -o build/premiere/test_bundle
build/premiere/test_bundle build/premiere/CHROMAGrain.plugin/Contents/MacOS/CHROMAGrain

# Build CHROMACST
bundle=build/premiere/CHROMACST.plugin
dir=$bundle/Contents
mkdir -p "$dir/MacOS" "$dir/Resources"
clang++ -arch arm64 -std=c++17 -O3 -fvisibility=hidden -bundle -Iofx/src -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" -isystem "$sdk/Util" premiere/CST.cpp -o "$dir/MacOS/CHROMACST"
xcrun Rez -useDF -d __MACH__ -d __arm64__ -i "$sdk/Headers" -i "$sdk/Resources" premiere/CST.r -o "$dir/Resources/CHROMACST.rsrc"
python3 - "$dir/Info.plist" <<'PY'
import plistlib,sys
with open(sys.argv[1],'wb') as f:
    plistlib.dump(dict(CFBundleName='CHROMA CST',CFBundleExecutable='CHROMACST',
        CFBundleIdentifier='com.chroma.premiere.cst',CFBundleVersion='1.2.0',
        CFBundleShortVersionString='1.2.0',CFBundlePackageType='eFKT',CFBundleSignature='FXTC'),f)
PY
codesign --force --sign - "$bundle"
codesign --verify --strict "$bundle"

clang++ -arch arm64 -std=c++17 -O2 -Iofx/src -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" premiere/test_cst.cpp -o build/premiere/test_cst
build/premiere/test_cst "$dir/MacOS/CHROMACST"
