#!/bin/sh
set -eu
mkdir -p build
/usr/bin/clang -fobjc-arc -O2 -arch x86_64 -arch arm64 -mmacosx-version-min=12.0 \
    -framework AppKit -framework WebKit packaging/mac-panel.m -o build/FilmLabWindow
/usr/bin/codesign --force --sign - build/FilmLabWindow
