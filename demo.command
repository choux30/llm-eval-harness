#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 -c 'import sys; assert sys.version_info >= (3,11), "Use Python 3.11 or newer"'
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest -q
mkdir -p build
folder=$(mktemp -d build/run-XXXXXXXX)
.venv/bin/python demo/seed_demo.py --out "$folder"
if [ "$(uname)" = Darwin ]; then open "$folder/index.html"; fi
