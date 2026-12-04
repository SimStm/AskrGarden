"""PyInstaller entry point of `askrgarden-cli` (the command line): see treegen/desktop.py."""
import sys

from treegen.desktop import cli_main

sys.exit(cli_main())
