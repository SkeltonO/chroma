#!/bin/sh
# From the project root on Apple Silicon. Requires the public 6a50976 checkout history.
set -eu
out=$(mktemp -d "${TMPDIR:-/tmp}/chroma-perf.XXXXXX")
echo "$out"
git -C "${CHROMA_PUBLIC:-build/chroma-release-sync}" show 6a50976:ofx/src/metal_pixel.mm > "$out/old.mm"
cp ofx/src/metal_pixel.mm "$out/current.mm"
python3 tools/gen_metal.py
for k in old current; do
 clang++ -std=c++17 -O2 -DNATURAL_V1 -fobjc-arc -Ibuild/ofx -Iofx/src docs/final-evaluation/bench.cpp "$out/$k.mm" -framework Metal -framework Foundation -o "$out/$k"
 "$out/$k" > "$out/$k.log"
done
if [ "${1:-}" = --stress ]; then
 clang++ -std=c++17 -O2 -fobjc-arc -Ibuild/ofx -Iofx/src docs/final-evaluation/stress.cpp ofx/src/metal_pixel.mm -framework Metal -framework Foundation -o "$out/stress"
 caffeinate -i "$out/stress" > "$out/stress.csv"
fi
