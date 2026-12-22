#!/bin/sh
set -eu
root=${1:-.}
if [ "$#" -gt 0 ]; then shift; fi
mkdir -p build/natural
clang++ -std=c++17 -O2 -fobjc-arc -I"$root/ofx/src" -I"$root/build/ofx" "$@" \
    tools/bench_natural.cpp "$root/ofx/src/metal_pixel.mm" -framework Foundation -framework Metal -o build/natural/bench
build/natural/bench
