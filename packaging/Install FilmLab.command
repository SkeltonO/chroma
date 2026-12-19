#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! /bin/sh ./install.sh; then
    echo "Installation failed. Review the message above."
    read -r _ || true
    exit 1
fi
open "$HOME/Library/Application Support/FilmLab" || true
