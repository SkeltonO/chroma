#!/bin/zsh
set -eu
cd "$(dirname "$0")"
open -a "DaVinci Resolve"
export PATH="/Library/Frameworks/Python.framework/Versions/Current/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
python3 start_project.py
