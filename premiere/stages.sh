#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
sdk=${AE_SDK:-build/sdk/AfterEffectsSDK/Examples}
test -f "$sdk/Headers/AE_Effect.h" || { echo "Set AE_SDK to Adobe's Examples directory"; exit 1; }
out=build/stages
mkdir -p "$out"
python3 - "$out" <<'PY'
from pathlib import Path
import sys
s=Path('ofx/src/element_controls.h').read_text()
(Path(sys.argv[1])/'element_recipes.h').write_text('#pragma once\nnamespace chroma_recipes {\n'+s[s.index('struct Recipe'):s.index('inline bool apply(')]+'}\n')
PY
flags=(-arch arm64 -std=c++17 -O2 -Iofx/src -I"$out" -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" -isystem "$sdk/Util")
build_stage(){
    local name="$1" key="$2" exe="CHROMA${1// /}"
    local dir="$out/$exe.plugin/Contents"
    mkdir -p "$dir/MacOS" "$dir/Resources"
    clang++ "${flags[@]}" -DCHROMA_STAGE -D"$key" -fvisibility=hidden -bundle premiere/Grain.cpp -o "$dir/MacOS/$exe"
    sed "s/CHROMA Grain/CHROMA $name/g" premiere/Grain.r >"$out/$exe.r"
    xcrun Rez -useDF -d __MACH__ -d __arm64__ -i "$sdk/Headers" -i "$sdk/Resources" "$out/$exe.r" -o "$dir/Resources/$exe.rsrc"
    python3 - "$dir/Info.plist" "$name" "$exe" <<'PY'
import plistlib,sys
_,path,name,exe=sys.argv
with open(path,'wb') as f:
    plistlib.dump(dict(CFBundleName='CHROMA '+name,CFBundleExecutable=exe,
        CFBundleIdentifier='com.chroma.premiere.'+name.lower().replace(' ',''),
        CFBundleVersion='1.2.5',CFBundleShortVersionString='1.2.5',
        CFBundlePackageType='eFKT',CFBundleSignature='FXTC'),f)
PY
    codesign --force --sign - "$dir/.."
    codesign --verify --strict "$dir/.."
    binaries+=("$dir/MacOS/$exe")
}
binaries=()
build_stage Light LIGHT
build_stage Lab LAB
build_stage Negative NEGATIVE
build_stage Print PRINT
build_stage 'Negative Space' FNWS
build_stage 'Look Development' LOOKDEV
build_stage Lens LENS
build_stage Diffusion DIFFUSION
clang++ "${flags[@]}" premiere/test_stages.cpp -o "$out/test_stages"
"$out/test_stages" "${binaries[@]}"
