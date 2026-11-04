#!/bin/sh
# CodexProjectRuntime: standard-library offline demonstration.
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec /opt/homebrew/bin/python3.12 examples/01_pure_python_agent/main.py
