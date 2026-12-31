#!/bin/sh
# GPU parity tests require a Metal-capable Apple Silicon Mac.
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/ofx
python3 tools/gen_metal.py
python3 postprocess_shader.py build/ofx/film_shader.inc
for pair in "test_pixel metal_pixel" "test_metal filmlab_metal"; do
    set -- $pair
    "${CXX:-clang++}" -std=c++17 -O2 -fobjc-arc -Ibuild/ofx "ofx/src/$1.mm" \
        "ofx/src/$2.mm" -framework Metal -framework Foundation -o "build/$1"
    "build/$1"
done
