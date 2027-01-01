#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
sdk=${AE_SDK:-build/sdk/AfterEffectsSDK/Examples}
frame=build/premiere/reference.rgb48
clang++ -DCHROMA_STUDIO -DCHROMA_CAMERA_REFERENCE -arch arm64 -std=c++17 -O3 -Ibuild -Iofx/src -isystem "$sdk/Headers" -isystem "$sdk/Headers/SP" premiere/test_bundle.cpp -o build/premiere/camera_reference
for movie in "${@:?pass HD DWG Intermediate movies}"; do
    echo "$movie"
    ffmpeg -v error -y -i "$movie" -frames:v 1 -pix_fmt rgb48le -f rawvideo "$frame"
    build/premiere/camera_reference build/premiere/CHROMAStudio.plugin/Contents/MacOS/CHROMAStudio "$frame"
done
