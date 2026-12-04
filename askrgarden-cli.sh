#!/usr/bin/env sh
# AskrGarden command line from a source checkout (macOS, Linux, Git Bash): the same program as the released
# askrgarden-cli.
ROOT="$(cd "$(dirname "$0")" && pwd)"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY="$ROOT/.venv/Scripts/python.exe"
[ -x "$PY" ] || PY=python3
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" exec "$PY" -c "import sys; from treegen.desktop import cli_main; sys.exit(cli_main())" "$@"
