"""Working with the other SIMSDEV Forge apps (PBrokkR, ...): the Forge app contract. Product doc:
``knowledge/product/forge-apps.md``. Adapted from the Forge app boilerplate (``forgeapp/interop.py``, contract 1).

Apps never import each other's code: one app runs the other's **command line** as a child process and reads JSON.
Another app can be used in either of the two forms it comes in:

- an **installed program** (the folder with ``<slug>.exe`` and ``<slug>-cli.exe``, a macOS ``.app``, or the CLI on the
  PATH): the CLI is run directly;
- a **source checkout** (the folder with the Python package and its ``.venv``): ``<venv python> -m <package>``.

Finding an app, first hit wins: the folder the user linked (Preferences), the registry every Forge app writes
(``<registry>/<slug>.json``), ``<slug>-cli`` on the PATH, the usual install folders, then checkouts beside this one.

The contract this app offers (``treegen/cli.py``):

    askrgarden-cli manifest                    -> {"format": "forge-app-manifest", "slug", "name", "features": [...]}
    askrgarden-cli call <feature> --args JSON  -> the feature's JSON result on stdout (exit 0), or {"error"} (exit 1)

The features are the MCP server's tools (``treegen/mcp_server.py``), so the CLI, the MCP server and other apps reach
the same functions.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import __version__

APP_SLUG = "askrgarden"
APP_NAME = "AskrGarden"
APP_PACKAGE = "treegen"
REGISTRY_ENV = "FORGE_APPS_DIR"
MANIFEST_FORMAT = "forge-app-manifest"
REGISTRATION_FORMAT = "forge-app-registration"
VENV_PYTHONS = (".venv/Scripts/python.exe", ".venv/bin/python")
PROBE_TIMEOUT = 30.0
CALL_TIMEOUT = 600.0
OUTPUT_LIMIT = 200_000  # characters of a child's output kept in answers

# Forge apps known by name, so they are found before they ever ran on this computer. ``packages``: the Python package
# of a source checkout (its ``python -m`` name); ``aliases``: other folder names of a checkout.
KNOWN_APPS: dict[str, dict] = {
    "ymirland": {"name": "YmirLand", "packages": ["ymirland"], "aliases": []},
    "askrgarden": {"name": "AskrGarden", "packages": ["treegen"], "aliases": ["TreeGenerator", "tree-generator"]},
    "pbrokkr": {"name": "PBrokkR", "packages": ["pbrgen"], "aliases": ["PBRGenerator", "pbr-generator"]},
}


class InteropError(Exception):
    def __init__(self, message: str, status: int = 400, log: str = ""):
        super().__init__(message)
        self.status = status
        self.log = log


@dataclass
class App:
    """One Forge app found on this computer."""

    slug: str
    name: str
    kind: str  # "installed" (a program) | "source" (a checkout)
    root: str  # the folder
    cli: list[str]  # the command that runs its CLI (argv prefix)
    gui: list[str] | None = None  # the command that opens its window, when known
    found_by: str = ""  # linked | env | registry | path | installed | sibling
    version: str | None = None
    contract: bool | None = None  # offers manifest / call (None: not probed yet)
    features: list[dict] = field(default_factory=list)
    problem: str | None = None

    def public(self) -> dict:
        d = asdict(self)
        d["features"] = [f.get("name") for f in self.features]
        return d


# ---- this app --------------------------------------------------------------------------------------------------------


def registry_dir() -> Path:
    env = os.environ.get(REGISTRY_ENV, "").strip()
    if env:
        return Path(env)
    home = Path.home()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming") / "SIMSDEV Forge" / "apps"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "SIMSDEV Forge" / "apps"
    return Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "simsdev-forge" / "apps"


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def source_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _exe_suffix() -> str:
    return ".exe" if sys.platform == "win32" else ""


def self_commands() -> tuple[str, list[str], list[str] | None, str]:
    """(kind, cli, gui, root) of this running app, as other apps should start it."""
    if frozen():
        folder = Path(sys.executable).resolve().parent
        cli = folder / f"{APP_SLUG}-cli{_exe_suffix()}"
        gui = folder / f"{APP_SLUG}{_exe_suffix()}"
        return ("installed", [str(cli)], [str(gui)] if gui.is_file() else None, folder.as_posix())
    root = source_root()
    py = next((root / v for v in VENV_PYTHONS if (root / v).is_file()), Path(sys.executable))
    return ("source", [str(py), "-m", APP_PACKAGE], [str(py), "-m", f"{APP_PACKAGE}.desktop"], root.as_posix())


def _read_json(p: Path) -> dict:
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def register_self(home: str | os.PathLike | None = None) -> Path | None:
    """Leave ``<registry>/askrgarden.json`` so the other Forge apps find this one. Never fails the caller; set
    ``FORGE_APPS_REGISTER=0`` to skip it (tests)."""
    if os.environ.get("FORGE_APPS_REGISTER", "").strip() == "0":
        return None
    kind, cli, gui, root = self_commands()
    entry = {"format": REGISTRATION_FORMAT, "version": 1, "slug": APP_SLUG, "name": APP_NAME, "app_version": __version__,
             "kind": kind, "root": root, "cli": cli, "gui": gui, "contract": True,
             "home": Path(home).as_posix() if home else None}
    p = registry_dir() / f"{APP_SLUG}.json"
    try:
        old = _read_json(p)
        if {k: v for k, v in old.items() if k != "updated"} == entry:
            return p
        p.parent.mkdir(parents=True, exist_ok=True)
        now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps({**entry, "updated": now}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)
        return p
    except OSError:
        return None


def manifest(features: list[dict]) -> dict:
    """This app's manifest (``askrgarden-cli manifest``)."""
    kind, cli, gui, root = self_commands()
    return {"format": MANIFEST_FORMAT, "version": 1, "slug": APP_SLUG, "name": APP_NAME, "app_version": __version__,
            "kind": kind, "root": root, "features": features}


# ---- recognising an app from a folder or a program -------------------------------------------------------------------


def _is_program(p: Path) -> bool:
    if not p.is_file():
        return False
    return p.suffix.lower() == ".exe" if sys.platform == "win32" else os.access(p, os.X_OK)


def name_for(slug: str) -> str:
    return KNOWN_APPS.get(slug, {}).get("name") or slug


def from_program_folder(folder: Path) -> App | None:
    """An installed program: ``<slug>-cli[.exe]`` in the folder (or in a macOS bundle's ``Contents/MacOS``)."""
    places = [folder]
    if folder.suffix == ".app":
        places.append(folder / "Contents" / "MacOS")
    places += [d / "Contents" / "MacOS" for d in folder.glob("*.app")] if folder.is_dir() else []
    for place in places:
        if not place.is_dir():
            continue
        for cli in sorted(place.glob(f"*-cli{_exe_suffix()}")):
            if not _is_program(cli):
                continue
            slug = cli.name[: -len(f"-cli{_exe_suffix()}")].lower()
            gui = place / f"{slug}{_exe_suffix()}"
            return App(slug, name_for(slug), "installed", folder.as_posix(), [str(cli)],
                       [str(gui)] if _is_program(gui) else None)
    return None


def from_source_folder(folder: Path) -> App | None:
    """A source checkout: a Python package with ``__main__.py`` and the checkout's own ``.venv``."""
    if not folder.is_dir():
        return None
    pkgs = [d.name for d in sorted(folder.iterdir()) if d.is_dir() and (d / "__main__.py").is_file()
            and (d / "__init__.py").is_file()]
    if not pkgs:
        return None
    py = next((folder / v for v in VENV_PYTHONS if (folder / v).is_file()), None)
    slug = None
    pkg = pkgs[0]
    for s, info in KNOWN_APPS.items():
        hit = next((p for p in pkgs if p in info["packages"]), None)
        if hit:
            slug, pkg = s, hit
            break
    if slug is None:
        for launcher in sorted(folder.glob("*-cli.cmd")) + sorted(folder.glob("*-cli.sh")):
            slug = launcher.name.rsplit("-cli.", 1)[0].lower()
            break
    slug = slug or pkg
    app = App(slug, name_for(slug), "source", folder.as_posix(), [str(py), "-m", pkg] if py else [],
              [str(py), "-m", f"{pkg}.desktop"] if py and (folder / pkg / "desktop.py").is_file() else None)
    if py is None:
        app.problem = (f"{name_for(slug)} at {folder.as_posix()} has no .venv: create it as its README says "
                       "(python -m venv .venv, then pip install -r requirements.txt)")
    return app


def recognise(path: str | os.PathLike) -> App:
    """The Forge app at ``path``: a program folder, a source folder, a CLI program or a launcher file."""
    p = Path(path).expanduser()
    if p.is_file():
        if _is_program(p) and p.stem.lower().endswith("-cli"):
            slug = p.stem[:-4].lower()
            gui = p.with_name(f"{slug}{p.suffix}")
            return App(slug, name_for(slug), "installed", p.parent.as_posix(), [str(p)],
                       [str(gui)] if _is_program(gui) else None)
        p = p.parent  # a launcher or the window program names its folder
    if not p.is_dir():
        raise InteropError(f"{p.as_posix()} is not a folder or a program", 404)
    app = from_program_folder(p) or from_source_folder(p)
    if app is None:
        raise InteropError(f"{p.as_posix()} holds no Forge app: expected the program folder (<app>.exe and "
                           "<app>-cli.exe) or the source folder (the Python package and its .venv)")
    return app


# ---- running another app ---------------------------------------------------------------------------------------------


def child_env(app: App) -> dict:
    """The environment a child app runs with: UTF-8 output, and for a checkout its folder on ``PYTHONPATH``."""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    env.pop("PYTHONHOME", None)
    if frozen():  # a frozen app must not hand its own bundled libraries to another program
        env.pop("PYTHONPATH", None)
    if app.kind == "source":  # ``python -m <package>`` must find the checkout's package
        env["PYTHONPATH"] = os.pathsep.join([app.root, *filter(None, [env.get("PYTHONPATH")])])
    return env


def _run(app: App, args: list[str], timeout: float, cwd: str | None = None) -> subprocess.CompletedProcess:
    cmd = [*app.cli, *args]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                              cwd=cwd, env=child_env(app), stdin=subprocess.DEVNULL, creationflags=flags)
    except subprocess.TimeoutExpired as e:
        raise InteropError(f"{Path(cmd[0]).name} did not answer within {timeout:.0f} s", 504) from e
    except OSError as e:
        raise InteropError(f"cannot run {cmd[0]}: {e.strerror or e}", 500) from e


def probe(app: App) -> App:
    """Ask the app who it is: ``manifest`` (the contract), else ``--version``."""
    if not app.cli or app.problem:
        return app
    r = _run(app, ["manifest"], PROBE_TIMEOUT)
    data = None
    if r.returncode == 0:
        try:
            data = json.loads(r.stdout)
        except ValueError:
            data = None
    if isinstance(data, dict) and data.get("format") == MANIFEST_FORMAT:
        app.contract = True
        app.slug = data.get("slug") or app.slug
        app.name = data.get("name") or app.name
        app.version = data.get("app_version")
        app.features = [f for f in data.get("features", []) if isinstance(f, dict)]
        return app
    app.contract = False
    r = _run(app, ["--version"], PROBE_TIMEOUT)
    m = re.search(r"(\d+\.\d+\.\d+[\w.+-]*)", (r.stdout or "") + (r.stderr or ""))
    if r.returncode == 0 and m:
        app.version = m.group(1)
    elif r.returncode != 0:
        app.problem = f"{' '.join(app.cli)} --version failed: {(r.stderr or r.stdout).strip()[-400:]}"
    return app


def call(app: App, feature: str, arguments: dict | None = None, timeout: float = CALL_TIMEOUT,
         cwd: str | None = None) -> dict:
    """Run a feature of another app through its contract (``<cli> call <feature> --args JSON``)."""
    if app.problem:
        raise InteropError(app.problem, 409)
    if not app.cli:
        raise InteropError(f"{app.name} has no command line to run", 409)
    if app.contract is None:
        probe(app)
    if not app.contract:
        raise InteropError(f"{app.name} {app.version or ''} does not offer the Forge app contract (manifest / call) "
                           "yet: update it".replace("  ", " "), 409)
    r = _run(app, ["call", feature, "--args", json.dumps(arguments or {}, ensure_ascii=False)], timeout, cwd)
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise InteropError(f"{app.name} answered something that is not JSON (exit {r.returncode})", 502,
                           ((r.stderr or "") + (r.stdout or ""))[-4000:])
    if r.returncode != 0:
        msg = data.get("error") if isinstance(data, dict) else None
        raise InteropError(f"{app.name}: {msg or 'failed'}", int(data.get("status", 400)) if isinstance(data, dict)
                           else 400, (r.stderr or "")[-4000:])
    return data


# ---- discovery -------------------------------------------------------------------------------------------------------


def _install_candidates(slug: str, name: str) -> list[Path]:
    home = Path.home()
    if sys.platform == "win32":
        bases = [os.environ.get("LOCALAPPDATA") and Path(os.environ["LOCALAPPDATA"]) / "Programs",
                 os.environ.get("ProgramFiles") and Path(os.environ["ProgramFiles"]),
                 os.environ.get("ProgramFiles(x86)") and Path(os.environ["ProgramFiles(x86)"])]
        return [b / name for b in bases if b]
    if sys.platform == "darwin":
        return [Path("/Applications") / f"{name}.app", home / "Applications" / f"{name}.app"]
    return [home / ".local" / "share" / slug, Path("/opt") / slug, Path("/opt") / name]


def _sibling_candidates(slug: str, name: str) -> list[Path]:
    if frozen():
        return []
    parent = source_root().parent
    names = [name, slug, *KNOWN_APPS.get(slug, {}).get("aliases", [])]
    return [parent / n for n in dict.fromkeys(names)]


def _from_registry(slug: str) -> App | None:
    data = _read_json(registry_dir() / f"{slug}.json")
    cli = data.get("cli")
    if data.get("format") != REGISTRATION_FORMAT or not isinstance(cli, list) or not cli:
        return None
    if not Path(str(cli[0])).is_file():  # moved or uninstalled since it last ran
        return None
    return App(str(data.get("slug") or slug), str(data.get("name") or name_for(slug)), str(data.get("kind") or ""),
               str(data.get("root") or ""), [str(c) for c in cli], data.get("gui"),
               version=data.get("app_version"), contract=bool(data.get("contract")) or None)


def search(slug: str) -> App | None:
    """``slug`` found without a user choice: registry, PATH, install folders, then sibling checkouts."""
    info = KNOWN_APPS.get(slug, {"name": slug, "packages": [], "aliases": []})
    app = _from_registry(slug)
    if app is not None:
        app.found_by = "registry"
        return app
    exe = shutil.which(f"{slug}-cli")
    if exe:
        try:
            app = recognise(exe)
            if app.slug == slug:
                app.found_by = "path"
                return app
        except InteropError:
            pass
    for cand in _install_candidates(slug, info["name"]):
        app = from_program_folder(cand) if cand.exists() else None
        if app and app.slug == slug:
            app.found_by = "installed"
            return app
    for cand in _sibling_candidates(slug, info["name"]):
        app = from_source_folder(cand) if cand.is_dir() else None
        if app and app.slug == slug:
            app.found_by = "sibling"
            return app
    return None


def locate(slug: str, linked: str | None = None, env_var: str | None = None) -> tuple[App | None, str | None, str | None]:
    """``(app, found_by, error)`` for one app. A path the user chose (``linked``, then the ``env_var`` environment
    variable) that is wrong is reported, never silently replaced by another candidate."""
    env = os.environ.get(env_var, "").strip() if env_var else ""
    for by, value in (("linked", (linked or "").strip()), ("env", env)):
        if not value:
            continue
        label = f"the {env_var} variable" if by == "env" else f"the saved {name_for(slug)} location"
        try:
            app = recognise(value)
        except InteropError as e:
            return None, by, f"{label}: {e}"
        if app.slug != slug:
            return None, by, f"{label}: {value} holds {app.name}, not {name_for(slug)}"
        app.found_by = by
        if app.problem:
            return None, by, f"{label}: {app.problem}"
        return app, by, None
    app = search(slug)
    if app is None:
        return None, None, None
    if app.problem:
        return None, app.found_by, app.problem
    return app, app.found_by, None
