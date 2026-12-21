"""Make a texture set with PBrokkR (PBRGenerator) without leaving treegen.

PBrokkR is a separate program. treegen never imports its code: it runs PBrokkR's command line as a child process, in
either of the two forms PBrokkR comes in (the Forge app contract, ``treegen/interop.py``):

- the **installed program**: the folder with ``pbrokkr.exe`` and ``pbrokkr-cli.exe`` (``%LOCALAPPDATA%/Programs/PBrokkR``
  by default, ``/Applications/PBrokkR.app`` on macOS), or ``pbrokkr-cli`` itself;
- a **source checkout**: the folder with the ``pbrgen`` package and its ``.venv``, run as ``<venv python> -m pbrgen``
  (what its ``pbrgen.cmd`` / ``pbrgen.sh`` launchers do).

It binds what PBrokkR wrote exactly like a texture pack (``treegen.texpack.import_pack``: one way to fill a
``pbr_material`` node).

Locating PBrokkR, first hit wins:

1. the explicit *setting* (saved with the editor's other settings, shown in Preferences),
2. the ``TREEGEN_PBRGEN`` environment variable,
3. the Forge apps registry (``%APPDATA%/SIMSDEV Forge/apps/pbrokkr.json``, written by every PBrokkR 1.1.1+ run),
4. ``pbrokkr-cli`` on the PATH,
5. the usual install folders (``%LOCALAPPDATA%/Programs/PBrokkR``, ``%ProgramFiles%/PBrokkR``, ``/Applications``),
6. a sibling checkout of this repository (``../PBRGenerator``, ``../PBrokkR``, ``../pbr-generator``).

An explicit path that is wrong is reported as an error, never silently replaced by the next candidate. The value may be
the program folder, the checkout folder, ``pbrokkr-cli`` itself or one of the checkout's launcher files.

A run executes ``generate PHOTO --kind photo --pack KIND -o WORK --set ...`` in a scratch folder, takes the
``<name>.pbrpack`` it wrote (or builds one from its manifest when the PBrokkR found predates ``--pack``) and imports it
into ``<textures dir>/<name>/``. Format: knowledge/product/textures-and-materials.md ("Make textures with PBrokkR").
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import interop, texpack

ENV = "TREEGEN_PBRGEN"
SLUG = "pbrokkr"
DEFAULT_TIMEOUT = 300.0
LOG_LIMIT = 24000  # characters of log kept in answers (the tail)
PHOTO_EXTS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".tga")
INPUT_KINDS = ("photo", "height", "normal")
# PBrokkR parameters a run may set (``--set key=value``), with their Python type. Their ranges, choices and help are
# read from PBrokkR itself (``params --json``), see ``options_help``; PBrokkR validates values.
OPTIONS = {"resize": int, "seam_mode": str, "tile_size_m": float, "normal_strength": float}
# what a texture kind implies for a photo that does not tile by itself (the user may change it)
KIND_DEFAULTS = {"bark": {"seam_mode": "periodic"}, "ground": {"seam_mode": "periodic"}, "leaf": {}, "generic": {}}
_PRESET_NAME = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
# where the bundled presets sit: a checkout, a PyInstaller folder (Windows, Linux) or a macOS bundle
_PRESET_DIRS = ("presets", "_internal/presets", "Contents/Resources/presets", "Contents/Frameworks/presets",
                "Contents/MacOS/_internal/presets")
# where a choice came from, as status() reports it (``interop`` says "linked" for the saved setting)
_SOURCES = {"linked": "setting"}


class PbrgenError(RuntimeError):
    """A run could not be made. ``log`` is what PBrokkR printed (tail), ``code`` its exit code when it ran."""

    def __init__(self, message: str, log: str = "", code: int | None = None, bad_input: bool = False):
        super().__init__(message)
        self.log = log
        self.code = code
        self.bad_input = bad_input  # the caller's input was wrong (not a failure of PBrokkR)


@dataclass(frozen=True)
class Checkout:
    """PBrokkR as found on this computer: the installed program (``kind`` installed) or a checkout (source)."""

    root: Path
    cli: tuple  # the command that runs its CLI (argv prefix)
    kind: str  # "installed" | "source"
    source: str  # "setting" | "env" | "registry" | "path" | "installed" | "sibling"
    package: str | None = None  # the checkout's Python package (source only)

    @property
    def python(self) -> Path:  # the interpreter of a checkout, the program of an installed PBrokkR
        return Path(self.cli[0])

    def command(self, *args: str) -> list[str]:
        return [*self.cli, *args]

    def launcher(self) -> str:
        """The command a person types for the same thing (documentation, status)."""
        return " ".join(self.cli)

    def app(self) -> interop.App:
        return interop.App(SLUG, "PBrokkR", self.kind, self.root.as_posix(), list(self.cli))


def _from_app(app: interop.App, source: str) -> Checkout:
    package = app.cli[2] if app.kind == "source" and len(app.cli) >= 3 else None
    return Checkout(Path(app.root).resolve(), tuple(app.cli), app.kind, _SOURCES.get(source, source), package)


# ---- locating --------------------------------------------------------------------------------------------------------


def _check(path: str | Path, source: str) -> Checkout:
    """PBrokkR at ``path`` (program folder, checkout, ``pbrokkr-cli`` or a launcher), or ``PbrgenError``."""
    try:
        app = interop.recognise(path)
    except interop.InteropError as e:
        raise PbrgenError(f"{e}") from None
    if app.slug != SLUG:
        raise PbrgenError(f"{Path(str(path)).as_posix()} holds {app.name}, not PBrokkR")
    if app.problem:
        raise PbrgenError(app.problem)
    return _from_app(app, source)


def locate(explicit: str | None = None) -> tuple[Checkout | None, str | None, str | None]:
    """``(checkout, source, error)``: PBrokkR found (or None), where the choice came from, and why it failed."""
    env = os.environ.get(ENV, "").strip()
    for source, value in (("setting", (explicit or "").strip()), ("env", env)):
        if value:
            try:
                return _check(value, source), source, None
            except PbrgenError as e:
                label = f"the {ENV} variable" if source == "env" else "the saved PBrokkR location"
                return None, source, f"{label}: {e}"
    app = interop.search(SLUG)
    if app is None:
        return None, None, None
    source = _SOURCES.get(app.found_by, app.found_by)
    if app.problem:
        return None, source, app.problem
    return _from_app(app, source), source, None


def find(explicit: str | None = None) -> Checkout | None:
    """PBrokkR to use, or ``None`` (``locate`` says why)."""
    return locate(explicit)[0]


_VERSIONS: dict[tuple, str | None] = {}
_HELP: dict[tuple, dict] = {}


def _stamp(checkout: Checkout, *rel: str) -> tuple:
    """A cache key that changes when PBrokkR is updated: the program's (or the package file's) modification time."""
    target = checkout.root / checkout.package / rel[0] if checkout.package and rel else checkout.python
    try:
        return (checkout.cli, target.stat().st_mtime_ns)
    except OSError:
        return (checkout.cli, 0)


def version(checkout: Checkout) -> str | None:
    """PBrokkR's version (``--version``), cached per program; ``None`` when it cannot be read."""
    key = _stamp(checkout, "__init__.py")
    if key not in _VERSIONS:
        try:
            code, out = _exec(checkout, ["--version"], 60.0)
        except PbrgenError:
            code, out = 1, ""
        m = re.search(r"(\d+(?:\.\d+)+[\w.+-]*)", out)
        _VERSIONS[key] = m.group(1) if code == 0 and m else None
    return _VERSIONS[key]


def status(explicit: str | None = None) -> dict:
    """What the editor shows: ``{found, path, source, kind, version, command, error}``."""
    checkout, source, error = locate(explicit)
    out = {"found": checkout is not None, "path": None, "source": source, "kind": None, "version": None,
           "command": None, "error": error, "env": ENV, "kinds": list(texpack.KINDS), "input_kinds": list(INPUT_KINDS),
           "kind_defaults": KIND_DEFAULTS}
    if checkout is not None:
        out["path"] = checkout.root.as_posix()
        out["kind"] = checkout.kind
        out["command"] = checkout.launcher()
        out["version"] = version(checkout)
        if out["version"] is None:
            out["found"] = False
            out["error"] = (f"PBrokkR at {checkout.root.as_posix()} did not answer `--version`: "
                            + ("its venv may be broken" if checkout.kind == "source" else "reinstall it"))
    return out


# ---- running ---------------------------------------------------------------------------------------------------------


def _env(checkout: Checkout) -> dict:
    env = interop.child_env(checkout.app())
    env["PYTHONUNBUFFERED"] = "1"  # the log (and the progress text) arrives line by line
    return env


def _kill_tree(proc: subprocess.Popen) -> None:
    if sys.platform == "win32":  # a venv's python.exe may start the real interpreter as a child
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False)
    try:
        proc.kill()
    except OSError:
        pass


def _exec(checkout: Checkout, args: list[str], timeout: float, cwd: str | None = None,
          on_line: Callable[[str], None] | None = None) -> tuple[int, str]:
    """Run ``python -m pbrgen ARGS``; stdout and stderr are merged into one log. Raises ``PbrgenError`` when it cannot
    start or runs past ``timeout`` seconds (the process tree is killed, the log so far is attached)."""
    try:
        proc = subprocess.Popen(
            checkout.command(*args), cwd=cwd or str(checkout.root), env=_env(checkout), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as e:
        raise PbrgenError(f"cannot start PBrokkR ({checkout.python}): {e.strerror or e}")
    lines: list[str] = []

    def pump() -> None:
        for line in proc.stdout:
            line = line.rstrip("\r\n")
            lines.append(line)
            if on_line:
                on_line(line)

    reader = threading.Thread(target=pump, daemon=True)
    reader.start()
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        reader.join(5)
        raise PbrgenError(f"PBrokkR did not finish within {timeout:g} s and was stopped", _tail(lines))
    reader.join(10)
    return code, "\n".join(lines)


def _tail(lines: list[str]) -> str:
    text = "\n".join(lines)
    return text if len(text) <= LOG_LIMIT else "…" + text[-LOG_LIMIT:]


def options_help(explicit: str | None = None) -> dict:
    """The run options with the help PBrokkR itself prints (``params --json``), plus its presets:
    ``{options: [{key, type, default, choices, range, help_en, help_pt, tip_en, tip_pt}], presets: [...]}``.
    Empty lists when PBrokkR is not found or does not answer."""
    checkout = find(explicit)
    if checkout is None:
        return {"options": [], "presets": []}
    key = _stamp(checkout, "params.py")
    if key not in _HELP:
        try:
            code, out = _exec(checkout, ["params", "--json"], 60.0)
            data = json.loads(out) if code == 0 else {}
        except (PbrgenError, ValueError):
            data = {}
        options = []
        for k, typ in OPTIONS.items():
            e = data.get(k)
            if isinstance(e, dict):
                options.append({"key": k, "type": typ.__name__, "default": e.get("default"),
                                "choices": e.get("choices"), "range": e.get("range"),
                                **{f: e.get(f, "") for f in ("help_en", "help_pt", "tip_en", "tip_pt")}})
        presets = _presets(checkout)
        if options:  # an empty answer (PBrokkR broken) is not cached
            _HELP[key] = {"options": options, "presets": presets}
        else:
            return {"options": [], "presets": presets}
    return _HELP[key]


def _presets(checkout: Checkout) -> list[str]:
    """The bundled preset names, from the checkout or from the installed program's data folder."""
    for rel in _PRESET_DIRS:
        folder = checkout.root / rel
        if folder.is_dir():
            return sorted(p.stem for p in folder.glob("*.json"))
    return []


def _clean_options(options: dict | None) -> dict:
    out: dict = {}
    for k, v in (options or {}).items():
        typ = OPTIONS.get(k)
        if typ is None:
            raise PbrgenError(f"unknown option {k!r} (known: {', '.join(OPTIONS)})", bad_input=True)
        if v is None or v == "":
            continue
        try:
            if typ is str:
                if not isinstance(v, str) or not re.fullmatch(r"[A-Za-z0-9_]{1,40}", v):
                    raise ValueError("a short word")
                out[k] = v
            else:
                if isinstance(v, bool):
                    raise ValueError("a number")
                n = typ(float(v)) if typ is int else float(v)
                if not math.isfinite(n):
                    raise ValueError("a finite number")
                out[k] = n
        except (TypeError, ValueError) as e:
            raise PbrgenError(f"option {k}: expected {e}, got {v!r}", bad_input=True)
    return out


def _set_arg(key: str, value) -> str:
    return f"{key}={str(value).lower() if isinstance(value, bool) else value}"


def run(source: str, textures_dir: str, base_dir: str, *, kind: str = "generic", name: str | None = None,
        input_kind: str = "photo", preset: str | None = None, options: dict | None = None,
        explicit: str | None = None, timeout: float = DEFAULT_TIMEOUT,
        on_line: Callable[[str], None] | None = None) -> dict:
    """Make a texture set from the image ``source`` and unpack it into ``<textures_dir>/<name>/``.

    ``kind`` is the texture kind (``bark``, ``leaf``, ``ground``, ``generic``: it chooses the material defaults the
    importer applies), ``input_kind`` what the image is (``photo``, ``height``, ``normal``), ``preset`` a PBrokkR
    preset name, ``options`` the keys of ``OPTIONS``. ``base_dir`` is the project folder the answer's paths are
    relative to. Returns what ``texpack.import_pack`` answers plus ``log``, ``seconds`` and ``pbrgen``
    (``{version, path}``); the manifest and params are bound the same way as an imported pack.
    Raises ``PbrgenError`` (``bad_input`` for the caller's mistakes, ``log`` and ``code`` for a failed run)."""
    if kind not in texpack.KINDS:
        raise PbrgenError(f"kind must be one of {', '.join(texpack.KINDS)}", bad_input=True)
    if input_kind not in INPUT_KINDS:
        raise PbrgenError(f"input_kind must be one of {', '.join(INPUT_KINDS)}", bad_input=True)
    src = Path(source)
    if src.suffix.lower() not in PHOTO_EXTS:
        raise PbrgenError(f"the source must be an image ({', '.join(PHOTO_EXTS)})", bad_input=True)
    if not src.is_file():
        raise PbrgenError(f"image not found: {source}", bad_input=True)
    if preset and not _PRESET_NAME.match(preset):
        raise PbrgenError(f"bad preset name {preset!r}", bad_input=True)
    opts = {**(KIND_DEFAULTS.get(kind, {}) if input_kind == "photo" else {}), **_clean_options(options)}
    stem = texpack._safe_stem(name or src.stem, "material")
    checkout, _, error = locate(explicit)
    if checkout is None:
        raise PbrgenError(error or "PBrokkR was not found: install it, or set its program or source folder in "
                          f"Preferences or in the {ENV} environment variable")
    work = tempfile.mkdtemp(prefix="treegen-pbrgen-")
    started = time.monotonic()
    try:
        base_args = ["generate", str(src.resolve()), "--kind", input_kind, "-o", work,
                     "--set", f"output_prefix={stem}"]
        if preset:
            base_args += ["-p", preset]
        if input_kind == "photo":
            base_args += ["--set", "albedo_enabled=true"]  # the seamless photo is the albedo of the set
        for k, v in opts.items():
            base_args += ["--set", _set_arg(k, v)]
        code, log = _exec(checkout, base_args + ["--pack", kind, "--set", f"texpack_name={stem}"], timeout, work,
                          on_line)
        if code == 2 and "--pack" in log and "unrecognized" in log:  # PBrokkR older than texture packs
            code, log = _exec(checkout, base_args, timeout, work, on_line)
            legacy = True
        else:
            legacy = False
        if code != 0:
            raise PbrgenError(f"PBrokkR failed (exit code {code}): {_last_message(log)}", _tail(log.splitlines()),
                              code)
        pack_file = _find_pack(Path(work), stem, kind, opts, legacy, checkout)
        try:
            out = texpack.import_pack(pack_file.read_bytes(), textures_dir, base_dir, stem)
        except texpack.PackError as e:
            raise PbrgenError(f"PBrokkR wrote a set that cannot be imported: {e}", _tail(log.splitlines()), code)
        out.update(log=_tail(log.splitlines()), seconds=round(time.monotonic() - started, 2),
                   pbrgen={"version": version(checkout), "path": checkout.root.as_posix()})
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _last_message(log: str) -> str:
    """The last meaningful line of a failed run (``error: ...``), for the one-line error."""
    lines = [ln.strip() for ln in log.splitlines() if ln.strip()]
    for ln in reversed(lines):
        if ln.lower().startswith("error") or re.match(r"^\w*(Error|Exception)", ln):
            return ln[:300]
    return lines[-1][:300] if lines else "no output"


def _find_pack(work: Path, stem: str, kind: str, opts: dict, legacy: bool, checkout: Checkout) -> Path:
    packs = sorted(work.glob("*.pbrpack"))
    if packs and not legacy:
        return next((p for p in packs if p.stem == stem), packs[0])
    manifests = sorted(work.glob("*_manifest.json"))
    if not manifests:
        raise PbrgenError("PBrokkR finished but wrote no manifest and no .pbrpack", "")
    material = {"tile_size_m": opts["tile_size_m"]} if 0.01 <= opts.get("tile_size_m", 0) <= 100 else None
    try:
        return Path(texpack.write_pack(str(manifests[0]), str(work / f"{stem}.pbrpack"), kind=kind, name=stem,
                                       material=material, generator=f"pbrgen {version(checkout) or ''}".strip()))
    except (texpack.PackError, OSError) as e:
        raise PbrgenError(f"cannot pack what PBrokkR wrote: {e}")
