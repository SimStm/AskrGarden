# PyInstaller build of AskrGarden: two programs in one folder (dist/askrgarden/), sharing one copy of Python and
# numpy.
#   askrgarden      the editor: local server + its window, no console (treegen/desktop.py gui_main)
#   askrgarden-cli  the command line, `treegen` under its release name (treegen/desktop.py cli_main)
# The built editor (web/dist), the examples (samples/), the engine packages (engine/) and the core's data files
# travel with the same layout as in the repository, so treegen finds them the way it does from a checkout.
# web/dist must be built first (cd web; npm ci; npm run build).
#
#   python -m PyInstaller --noconfirm --clean packaging/askrgarden.spec
# Used by .github/workflows/release.yml; see knowledge/product/desktop-release.md.
import os
import sys

ROOT = os.path.dirname(SPECPATH)  # noqa: F821 - defined by PyInstaller
if not os.path.isfile(os.path.join(ROOT, "web", "dist", "index.html")):
    raise SystemExit("web/dist is missing: build the editor first (cd web; npm ci; npm run build)")

EXCLUDES = ["bpy", "tkinter", "pytest", "_pytest", "pydoc_data", "lib2to3", "IPython", "matplotlib", "scipy", "PIL"]
DATAS = [
    (os.path.join(ROOT, "web", "dist"), os.path.join("web", "dist")),
    (os.path.join(ROOT, "samples"), "samples"),
    (os.path.join(ROOT, "engine"), "engine"),
    (os.path.join(ROOT, "treegen", "layouts.json"), "treegen"),
    (os.path.join(ROOT, "treegen", "schema"), os.path.join("treegen", "schema")),
]
ICON = {"win32": os.path.join(SPECPATH, "askrgarden.ico"),  # noqa: F821
        "darwin": os.path.join(SPECPATH, "askrgarden.icns")}.get(sys.platform)  # noqa: F821


def analysis(script):
    return Analysis(  # noqa: F821
        [os.path.join(SPECPATH, script)], pathex=[ROOT], datas=DATAS, excludes=EXCLUDES,  # noqa: F821
        noarchive=False)


gui = analysis("askrgarden_gui.py")
cli = analysis("askrgarden_cli.py")
gui_exe = EXE(  # noqa: F821
    PYZ(gui.pure), gui.scripts, [], exclude_binaries=True, name="askrgarden", console=False,  # noqa: F821
    icon=ICON, upx=False, contents_directory="_internal")
cli_exe = EXE(  # noqa: F821
    PYZ(cli.pure), cli.scripts, [], exclude_binaries=True, name="askrgarden-cli", console=True,  # noqa: F821
    icon=ICON, upx=False, contents_directory="_internal")
COLLECT(  # noqa: F821
    gui_exe, cli_exe, gui.binaries, gui.datas, cli.binaries, cli.datas, name="askrgarden", upx=False)
