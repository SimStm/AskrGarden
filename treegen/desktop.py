"""Entry points of the two programs AskrGarden ships as (``packaging/askrgarden.spec``, roadmap item desktop-app):

    askrgarden       the editor: starts the local server, opens its window, stops when the window is closed. A
                     second start opens a window on the running editor instead of starting another server.
    askrgarden-cli   the command line: exactly ``treegen ...`` (new, validate, export, import, serve, mcp, ...).

From a source checkout the launchers ``askrgarden.cmd`` / ``askrgarden.sh`` and ``askrgarden-cli.cmd`` /
``askrgarden-cli.sh`` call these too; ``treegen.cmd`` / ``treegen.sh`` (old aliases) and ``python -m treegen`` run the same CLI.
Design: ``knowledge/product/desktop-release.md``.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import cli, server

DEFAULT_PORT = 8770
GUI_NAME = "askrgarden"
CLI_NAME = "askrgarden-cli"


def app_root() -> Path:
    """The app folder (``samples/``, ``engine/``, ``web/dist``): the checkout, or the released program's bundle
    folder, which keeps the same layout (``packaging/askrgarden.spec``)."""
    return Path(__file__).resolve().parent.parent


def _quiet_streams():
    """A windowed program has no console: ``sys.stdout`` / ``sys.stderr`` are None, and a print would raise. Send
    them to a log file in the settings folder instead (overwritten at each start)."""
    if sys.stdout is not None and sys.stderr is not None:
        return None
    folder = server.default_config_dir()
    os.makedirs(folder, exist_ok=True)
    log = open(os.path.join(folder, f"{GUI_NAME}.log"), "w", encoding="utf-8", buffering=1)  # noqa: SIM115 - lives as long as the program
    sys.stdout = sys.stdout or log
    sys.stderr = sys.stderr or log
    return log


def gui_main(argv: list[str] | None = None) -> int:
    """askrgarden [project file] [--library DIR] [--port N]: the editor in its own window."""
    import argparse

    _quiet_streams()  # before argparse, which prints --help and errors
    parser = argparse.ArgumentParser(prog=GUI_NAME, description="AskrGarden: plant a graph, grow a tree.")
    parser.add_argument("project", nargs="?", help="project file to open (what a double click on it passes)")
    parser.add_argument("--library", metavar="DIR", help="folder for saved trees and exports, for this session")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"port to try first (default {DEFAULT_PORT})")
    args = parser.parse_args(argv)
    url = server.running_instance(args.port)
    if url:
        server.open_editor(server.project_url(url, args.project), app=True)
        return 0
    root = str(app_root())
    try:
        server.serve(port=args.port, root=root, app=True, library=args.library, exit_when_closed=True,
                     open_project=args.project)
    except OSError:  # the port is taken by something else: any free port will do
        server.serve(port=0, root=root, app=True, library=args.library, exit_when_closed=True,
                     open_project=args.project)
    return 0


def cli_main(argv: list[str] | None = None) -> int:
    """askrgarden-cli ...: the command line under its program name."""
    return cli.main(argv, prog=CLI_NAME)


if __name__ == "__main__":
    sys.exit(gui_main())
