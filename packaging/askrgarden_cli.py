"""PyInstaller entry point of `askrgarden-cli` (the command line): see treegen/desktop.py."""
import sys

from treegen.frames import FLAG, worker

if sys.argv[1:2] == [FLAG]:  # a helper process of the impostor bake
    sys.exit(worker(sys.argv[2:]))

from treegen.desktop import cli_main  # noqa: E402

sys.exit(cli_main())
