#!/usr/bin/env sh
# AskrGarden editor from a source checkout (macOS, Linux, Git Bash): its own window; the server stops when the
# window is closed.
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY="$ROOT/.venv/Scripts/python.exe"
[ -x "$PY" ] || PY=python3
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" exec "$PY" -m treegen.desktop "$@"
