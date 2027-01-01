#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/ofx
python3 tools/gen_metal.py
"${CXX:-clang++}" -std=c++17 -O2 -DFILMLAB_METAL -Iofx/include -Iofx/src -Ibuild/ofx \
    -fobjc-arc ofx/src/test_resolutions.cpp ofx/src/metal_pixel.mm ofx/src/filmlab_metal.mm \
    -framework Foundation -framework Metal -framework OpenGL -o build/ofx/test_resolutions
build/ofx/test_resolutions "$@"
