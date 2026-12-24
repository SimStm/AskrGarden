# PyInstaller build of AskrGarden: two programs in one folder (dist/askrgarden/), sharing one copy of Python and
# numpy.
#   askrgarden      the editor: local server + its window, no console (treegen/desktop.py gui_main)
#   askrgarden-cli  the command line, `treegen` under its release name (treegen/desktop.py cli_main)
# The built editor (web/dist), the examples (samples/), the engine packages (engine/) and the core's data files
# travel with the same layout as in the repository, so treegen finds them the way it does from a checkout.
# On macOS the same folder is also wrapped as dist/AskrGarden.app. Installers (packaging/askrgarden.iss for Windows,
# a .dmg of the .app for macOS) are made from this output by the release workflow.
# web/dist must be built first (cd web; npm ci; npm run build).
#
#   python -m PyInstaller --noconfirm --clean packaging/askrgarden.spec
# Used by .github/workflows/release.yml; see knowledge/product/desktop-release.md.
import os
from PyInstaller.utils.hooks import copy_metadata
import sys

ROOT = os.path.dirname(SPECPATH)  # noqa: F821 - defined by PyInstaller
if not os.path.isfile(os.path.join(ROOT, "web", "dist", "index.html")):
    raise SystemExit("web/dist is missing: build the editor first (cd web; npm ci; npm run build)")

EXCLUDES = ["bpy", "tkinter", "pytest", "_pytest", "pydoc_data", "lib2to3", "IPython", "matplotlib", "scipy", "PIL"]
DATAS = [
    (os.path.join(ROOT, "THIRD_PARTY_NOTICES.txt"), "."),
    (os.path.join(ROOT, "LICENSE"), "."),
    (os.path.join(ROOT, "SOURCE.md"), "."),
    (os.path.join(ROOT, "web", "dist"), os.path.join("web", "dist")),
    (os.path.join(ROOT, "samples"), "samples"),
    (os.path.join(ROOT, "engine"), "engine"),
    (os.path.join(ROOT, "treegen", "layouts.json"), "treegen"),
    (os.path.join(ROOT, "treegen", "spm_seeds.bin"), "treegen"),
    (os.path.join(ROOT, "treegen", "schema"), os.path.join("treegen", "schema")),
]
DATAS += copy_metadata("numpy")

with open(os.path.join(ROOT, "treegen", "__init__.py"), encoding="utf-8") as f:
    VERSION = next(line.split('"')[1] for line in f if line.startswith("__version__"))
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
folder = COLLECT(  # noqa: F821
    gui_exe, cli_exe, gui.binaries, gui.datas, cli.binaries, cli.datas, name="askrgarden", upx=False)

if sys.platform == "darwin":
    # macOS also gets dist/AskrGarden.app (the .dmg installer is made from it): the same folder as an app bundle.
    # LSUIElement keeps it out of the Dock: the program is a local server, and its window is the browser's.
    BUNDLE(  # noqa: F821
        folder, name="AskrGarden.app", icon=ICON, bundle_identifier="br.dev.sims.askrgarden", version=VERSION,
        info_plist={"CFBundleName": "AskrGarden", "CFBundleDisplayName": "AskrGarden",
                    "CFBundleShortVersionString": VERSION, "LSUIElement": True, "NSHighResolutionCapable": True})
