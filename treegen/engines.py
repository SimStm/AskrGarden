"""Install the engine support folders of ``engine/`` (Unity package, Godot addon, Unreal scripts) into a project.

``engine/<unity|godot|unreal>/`` hold the shaders, wind components and importers that make an exported tree work in
an engine. This module copies one of them where the user wants it: into an engine project (the folder is recognised
and the package lands where that engine looks for it), into any other folder, or into a deterministic zip.
Stdlib only; the CLI, the editor server and the MCP server all call :func:`install_engine_package` through
``treegen.api`` (knowledge/product/engine-packages.md).
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__

# Where the engine folders live. One place, so a packaged desktop build can point it elsewhere (same idea as
# ``treegen.server.WEB_DIST``).
ENGINE_ROOT = Path(__file__).resolve().parent.parent / "engine"

# The Unity package up to 1.7.0. Unity refuses both in one project (same file GUIDs), so an install takes its place.
OLD_UNITY = "com.askrgarden.unity"

_SKIP_DIRS = {"__pycache__", ".git"}
_SKIP_FILES = {".DS_Store", "Thumbs.db"}
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)


class EngineError(Exception):
    """A request that cannot be done. ``kind``: ``engine`` (unknown id), ``unavailable`` (source folder missing),
    ``dest`` (bad destination) or ``conflict`` (would overwrite with ``overwrite=False``)."""

    def __init__(self, message: str, kind: str = "dest"):
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class Engine:
    id: str
    title: str
    source: str  # path under ENGINE_ROOT
    folder: str  # the folder name it installs as
    project_dir: str  # where a recognised project of that engine receives it, relative to the project
    detect: Callable[[Path], bool]
    detect_text: str  # how a project is recognised, for help texts


def _has_dirs(p: Path, *names: str) -> bool:
    return all((p / n).is_dir() for n in names)


def _unity(p: Path) -> bool:
    return _has_dirs(p, "Assets") and (_has_dirs(p, "Packages") or _has_dirs(p, "ProjectSettings"))


def _godot(p: Path) -> bool:
    return (p / "project.godot").is_file()


def _unreal(p: Path) -> bool:
    try:
        return any(c.is_file() and c.suffix.lower() == ".uproject" for c in p.iterdir())
    except OSError:
        return False


ENGINES: dict[str, Engine] = {
    "unity": Engine("unity", "Unity", "unity", "br.dev.sims.askrgarden.forest", "Packages/br.dev.sims.askrgarden.forest", _unity,
                    "a folder with Assets and Packages (or ProjectSettings)"),
    "godot": Engine("godot", "Godot", "godot/addons/askrgarden", "askrgarden", "addons/askrgarden", _godot,
                    "a folder with project.godot"),
    "unreal": Engine("unreal", "Unreal", "unreal", "AskrGarden", "Plugins/AskrGarden", _unreal,
                     "a folder with a .uproject file"),
}


def engine_root() -> Path:
    """The ``engine/`` folder of this build (``ENGINE_ROOT``)."""
    return Path(ENGINE_ROOT)


def _get(engine: str) -> Engine:
    key = str(engine or "").strip().lower()
    if key not in ENGINES:
        raise EngineError(f"unknown engine {engine!r}: use one of {', '.join(ENGINES)}", "engine")
    return ENGINES[key]


def source_dir(engine: str) -> Path:
    return engine_root() / _get(engine).source


def list_engines() -> list[dict]:
    """Every engine with whether its support folder is present in this build."""
    out = []
    for e in ENGINES.values():
        src = engine_root() / e.source
        ok = src.is_dir() and any(_files(src))
        out.append({"id": e.id, "title": e.title, "available": ok, "folder": e.folder, "project_path": e.project_dir,
                    "detects": e.detect_text, "files": sum(1 for _ in _files(src)) if ok else 0,
                    "reason": None if ok else f"engine support for {e.title} is not present in this build"})
    return out


def _files(src: Path) -> list[Path]:
    """Files of a package folder as relative paths, sorted (so copies and zips are deterministic)."""
    out: list[Path] = []
    if not src.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = sorted(d for d in dirnames if d not in _SKIP_DIRS)
        for f in sorted(filenames):
            if f in _SKIP_FILES or f.endswith(".pyc"):
                continue
            out.append((Path(dirpath) / f).relative_to(src))
    return sorted(out, key=lambda p: p.as_posix())


def _inside(p: Path, folder: Path) -> bool:
    a, b = os.path.normcase(str(p)), os.path.normcase(str(folder))
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:  # another drive
        return False


def _sync(src: Path, files: list[Path], target: Path) -> None:
    """Make ``target`` hold exactly ``files`` of ``src``: copy them, remove what is no longer in the source, prune
    emptied folders. Nothing outside ``target`` is touched."""
    wanted = {f.as_posix() for f in files}
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise EngineError(f"{target} exists and is not a plain folder; remove it first", "dest")
    if target.is_dir():
        for dirpath, dirnames, filenames in os.walk(target, topdown=False):
            for f in filenames:
                p = Path(dirpath) / f
                if p.relative_to(target).as_posix() not in wanted:
                    p.unlink()
            for d in dirnames:
                p = Path(dirpath) / d
                if p.is_symlink():
                    p.unlink()  # a link is removed, never followed
                elif not any(p.iterdir()):
                    p.rmdir()
    target.mkdir(parents=True, exist_ok=True)
    for rel in files:
        dst = target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / rel, dst)


def _old_unity(project: Path) -> Path | None:
    """The package installed in ``project`` under its old name, when that folder really is it."""
    old = project / "Packages" / OLD_UNITY
    try:
        if not old.is_symlink() and json.loads((old / "package.json").read_text(encoding="utf-8-sig")).get("name") == OLD_UNITY:
            return old
    except (OSError, ValueError, AttributeError):
        pass
    return None


def zip_name(engine: str) -> str:
    return f"AskrGarden-{_get(engine).title}-{__version__}.zip"


def _write_zip(src: Path, files: list[Path], folder: str, path: Path) -> None:
    fd, tmp = tempfile.mkstemp(suffix=".zip.part", dir=str(path.parent))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for rel in files:
                zi = zipfile.ZipInfo(f"{folder}/{rel.as_posix()}", _ZIP_TIME)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o644 << 16
                zi.create_system = 3
                z.writestr(zi, (src / rel).read_bytes(), compresslevel=9)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _hint(e: Engine, mode: str, detected: bool, path: Path) -> str:
    if e.id == "unity":
        if mode == "project":
            return ("Unity imports the package the next time the project gets focus; exported trees are then set up "
                    "by themselves.")
        where = "unzip it" if mode == "zip" else "copy the folder"
        return (f"In Unity, {where} into the project's Packages folder (or use Package Manager > Add package from "
                "disk and pick package.json); exported trees are then set up by themselves.")
    if e.id == "godot":
        if mode == "project":
            return "Open the project and enable AskrGarden in Project > Project Settings > Plugins."
        where = "unzip it" if mode == "zip" else "copy the folder"
        return f"In Godot, {where} into the project's addons folder, then enable AskrGarden under Plugins."
    if mode == "project":
        return ("In the Unreal editor enable the Python Editor Script Plugin, then run "
                "Plugins/AskrGarden/askr_build_materials.py (see README.md in that folder).")
    where = "unzip it" if mode == "zip" else "copy the folder"
    return (f"For Unreal, {where} into the project (for example Plugins/AskrGarden), enable the Python Editor "
            "Script Plugin and run askr_build_materials.py (see README.md in that folder).")


def install_engine_package(engine: str, dest: str | os.PathLike, as_zip: bool = False,
                           overwrite: bool = True) -> dict:
    """Install the support package of ``engine`` at ``dest``.

    ``dest`` is an existing folder. With ``as_zip`` the package is written as ``AskrGarden-<Engine>-<version>.zip``
    inside it (or at ``dest`` itself when that is a path ending in ``.zip`` whose folder exists); the zip is
    deterministic (sorted entries, fixed timestamps). Otherwise: a recognised project of that engine receives the
    package where the engine looks for it (mode ``project``), any other folder gets the package folder inside it
    (mode ``folder``). An older install is replaced cleanly. Returns ``{engine, mode, path, files, detected_project,
    hint}``."""
    e = _get(engine)
    src = engine_root() / e.source
    files = _files(src)
    if not files:
        raise EngineError(f"engine support for {e.title} is not present in this build ({src} is missing or empty)",
                          "unavailable")
    if dest is None or not str(dest).strip():
        raise EngineError("missing destination folder", "dest")
    d = Path(os.path.expanduser(str(dest)))
    d = (d if d.is_absolute() else Path.cwd() / d).resolve()
    zip_file = as_zip and d.suffix.lower() == ".zip"
    folder = d.parent if zip_file else d
    if not folder.is_dir():
        raise EngineError(f"destination folder does not exist: {folder}", "dest")
    src_r = src.resolve()
    if _inside(d, src_r):
        raise EngineError(f"the destination is inside the source folder ({src_r}); choose another folder", "dest")

    if as_zip:
        path = d if zip_file else d / zip_name(e.id)
        if path.exists() and not overwrite:
            raise EngineError(f"{path} already exists", "conflict")
        if path.is_dir():
            raise EngineError(f"{path} is a folder", "dest")
        _write_zip(src, files, e.folder, path)
        return {"engine": e.id, "mode": "zip", "path": path.as_posix(), "files": len(files),
                "detected_project": False, "hint": _hint(e, "zip", False, path)}

    detected = e.detect(d)
    target = d / e.project_dir if detected else d / e.folder
    if _inside(src_r, target.resolve()) or _inside(target.resolve(), src_r):
        raise EngineError(f"the destination overlaps the source folder ({src_r}); choose another folder", "dest")
    old = _old_unity(d) if detected and e.id == "unity" else None
    for there in (target, old):
        if there and there.exists() and not overwrite:
            raise EngineError(f"{there} already exists", "conflict")
    _sync(src, files, target)
    if old:
        shutil.rmtree(old)
    mode = "project" if detected else "folder"
    return {"engine": e.id, "mode": mode, "path": target.as_posix(), "files": len(files),
            "detected_project": detected, "hint": _hint(e, mode, detected, target)}
