"""PyInstaller entry point of `askrgarden` (the editor window): see treegen/desktop.py."""
import sys

from treegen.desktop import gui_main

sys.exit(gui_main())
