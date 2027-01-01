#!/bin/sh
# Run after ./build.sh with Zig 0.13 on PATH or ZIG set to its executable.
set -eu
cd "$(dirname "$0")/.."
export ZIG_GLOBAL_CACHE_DIR="$PWD/build/zig-cache"
export ZIG_LOCAL_CACHE_DIR="$PWD/build/zig-local"
for target in x86_64-linux-gnu.2.17 x86_64-windows-gnu; do
    case "$target" in
        *linux*) arch=Linux-x86-64 ;;
        *windows*) arch=Win64 ;;
    esac
    out="build/cross/$arch/FilmLab.ofx.bundle/Contents/$arch"
    mkdir -p "$out"
    "${ZIG:-zig}" c++ -target "$target" -std=c++17 -O2 -shared -s -fPIC \
        -Iofx/include -Iofx/src ofx/src/filmlab_ofx.cpp -o "$out/FilmLab.ofx"
    file "$out/FilmLab.ofx"
done
