#!/bin/sh
# GPU parity test for the transfer/colour pipeline (Process III/IV).
# Requires an Apple Silicon Mac with Metal support.
set -eu
cd "$(dirname "$0")/.."
mkdir -p build/ofx

# Generate the Metal shader kernel
python3 tools/gen_metal.py

# Compile the Metal parity test
# Use same flags as ofx/test_metal.sh but for our test file
# Include metal_pixel.mm which implements metalPixels()
# -Ibuild/ofx so film_shader.inc can be found
"${CXX:-clang++}" -std=c++17 -O2 -fobjc-arc -Ibuild/ofx -Iofx/src \
    ofx/src/test_transfer_metal.mm \
    ofx/src/filmlab_metal.mm \
    ofx/src/metal_pixel.mm \
    -framework Metal -framework Foundation \
    -o build/test_transfer_metal

# Run the test
build/test_transfer_metal