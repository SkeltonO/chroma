#!/bin/sh
# Exercise the shared renderer without redistributing or simulating Adobe SDK headers.
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
"${CXX:-c++}" -std=c++17 -O1 -Iofx/src "$@" premiere/src/test_float_frame.cpp -o build/adobe-float
build/adobe-float
