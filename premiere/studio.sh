#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/ofx
python3 tools/gen_metal.py
python3 - <<'PY'
from pathlib import Path
s=Path('ofx/src/element_controls.h').read_text()
Path('build/element_recipes.h').write_text('#pragma once\nnamespace chroma_recipes {\n'+s[s.index('struct Section'):s.index('inline void define(')]+s[s.index('struct Recipe'):s.index('inline bool apply(')]+'}\n')
PY
sed 's/CHROMA Grain/CHROMA Studio/g' premiere/Grain.r >build/Studio.r
sed -e '/^clang++ .*test_bundle/,$d' -e 's/CHROMAGrain/CHROMAStudio/g;s/CHROMA Grain/CHROMA Studio/g;s/premiere.grain/premiere.studio/g;s|premiere/Grain.r|build/Studio.r|;s|premiere/Grain.cpp| -DCHROMA_STUDIO -DCHROMA_PREMIERE_METAL -Ibuild -Ibuild/ofx premiere/Grain.cpp -fobjc-arc ofx/src/metal_pixel.mm -framework Metal -framework Foundation|' premiere/build.sh >build/compile-studio.sh
# The generated script resolves paths from build/ just like premiere/.
bash build/compile-studio.sh
sdk=${AE_SDK:-build/sdk/AfterEffectsSDK/Examples}
clang++ -DCHROMA_STUDIO -arch arm64 -std=c++17 -O2 -Iofx/src -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" premiere/test_bundle.cpp -o build/premiere/test_studio
build/premiere/test_studio build/premiere/CHROMAStudio.plugin/Contents/MacOS/CHROMAStudio
