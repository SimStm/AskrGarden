"""Local editor server (standard library only). Binds to 127.0.0.1; single user, no accounts.

Every route goes through ``treegen.api`` (knowledge/rules/one-pipeline.md). Contract: knowledge/product/web-editor.md.

Two folders: the *app folder* (``root``: examples, bundled textures, the base of unsaved documents) and the user's
*library* (default ``<Documents>/AskrGarden``, kept in the settings file), where trees are saved and exported.
A path in a request is relative to the app folder (and confined to it) or absolute (anywhere on this computer, as a
desktop application would allow). Requests whose Host or Origin is not local are refused (protection against DNS
rebinding and against other web pages calling the server).

Besides the routes in ``ROUTES``: ``POST /api/feedback`` relays Help > Leave your feedback to the author's API
(``treegen/feedback.py``); ``POST /api/heartbeat`` and ``POST /api/bye`` say the page is open or closing, so the
desktop program (``serve(exit_when_closed=True)``, ``treegen/desktop.py``) stops once its window is gone.
"""

from __future__ import annotations

import hashlib
import io
import json
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
import zipfile
import zlib
from collections import OrderedDict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__, api, draft as drafts, feedback, frames, gpu, graph, interop, pbrgen, project, texpack
from .nodes.output import IMPOSTOR_QUALITY, WIND_PROFILE

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
SKIP_DIRS = {".git", ".venv", ".cache", "node_modules", "__pycache__", "dist"}
GALLERY_SKIP = SKIP_DIRS | {".trash", "out"}
MAX_BODY = 64 * 1024 * 1024
PROJECT_EXT = project.EXT
THUMB_EXT = ".treegen.png"  # a thumbnail older versions kept beside a project
# Library layout (folders are created on demand): <kind>/<category>/<name>.askrgarden, plus the folders below
LIBRARY_KINDS = ("trees", "bushes", "grass")
LIBRARY_RESERVED = ("textures", "exports", "layouts", "thumbnails")  # never hold trees: the gallery skips them
THUMB_DIR = "thumbnails"  # older versions: <library>/thumbnails/<relative path without the extension>.png
CATEGORY_SUGGESTIONS = {
    "trees": ["broadleaf", "conifer", "palm", "exotic", "fruit", "tropical", "swamp", "dead", "stylized"],
    "bushes": ["shrub", "hedge", "topiary", "flowering", "fruit", "tropical"],
    "grass": ["lawn", "meadow", "reeds", "ferns", "flowers", "tropical"],
}
FILE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".glb", ".gltf", ".bin", ".obj", ".mtl", ".fbx")  # GET /api/file
MESH_EXTS = (".glb", ".gltf", ".obj", ".fbx")
APP_NAME = "AskrGarden"
UPLOAD_EXTS = {"texture": (".png",), "mesh": (".glb", ".gltf", ".obj", ".fbx"), "manifest": (".json",),
               "photo": pbrgen.PHOTO_EXTS}  # a photo for PBRGenerator: kept in <project>/textures/source/
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _png_chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


EMPTY_PNG = (PNG_SIGNATURE + _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
             + _png_chunk(b"IDAT", zlib.compress(b"\x00" * 5)) + _png_chunk(b"IEND", b""))  # 1x1 clear


class ApiError(Exception):
    def __init__(self, status: int, message: str, extra: dict | None = None):
        super().__init__(message)
        self.status = status
        self.extra = extra or {}


def _is_abs(rel: str) -> bool:
    return os.path.isabs(rel) or rel.startswith(("/", "\\")) or (len(rel) > 1 and rel[1] == ":")


def _inside(p: Path, folder: Path) -> bool:
    return p == folder or folder in p.parents


def documents_dir() -> Path:
    """The user's Documents folder on this system (the home folder when there is none)."""
    home = Path.home()
    if sys.platform == "win32":
        try:  # the real location (it may be redirected, for example to OneDrive)
            import winreg

            key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
                p = Path(os.path.expandvars(str(winreg.QueryValueEx(k, "Personal")[0])))
            if p.is_dir():
                return p
        except (OSError, ImportError):
            pass
    elif sys.platform != "darwin":
        cfg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "user-dirs.dirs"
        try:
            for line in cfg.read_text(encoding="utf-8").splitlines():
                if line.startswith("XDG_DOCUMENTS_DIR="):
                    p = Path(line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(home)))
                    if p.is_dir():
                        return p
        except OSError:
            pass
    d = home / "Documents"
    return d if d.is_dir() else home


def default_config_dir() -> Path:
    """Where the settings file lives: ``ASKRGARDEN_CONFIG_DIR`` or the system's per-user configuration folder."""
    env = os.environ.get("ASKRGARDEN_CONFIG_DIR")
    if env:
        return Path(env)
    home = Path.home()
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming") / APP_NAME
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / APP_NAME
    return Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / APP_NAME.lower()


class Presence:
    """When the page last said it was open (``POST /api/heartbeat``) and whether it said it was closing (``/api/bye``)."""

    def __init__(self):
        self.started = time.monotonic()
        self.last_beat: float | None = None
        self.bye_at: float | None = None

    def beat(self) -> None:
        self.last_beat, self.bye_at = time.monotonic(), None

    def bye(self) -> None:
        self.bye_at = time.monotonic()

    def gone(self, now: float | None = None, idle_s: float = 150.0, bye_grace_s: float = 10.0,
             first_s: float = 180.0) -> bool:
        """True when no page is left: a goodbye not followed by a heartbeat within ``bye_grace_s`` (a reload sends a
        heartbeat at once), no heartbeat for ``idle_s`` (background windows throttle timers to about one a minute),
        or no page at all ``first_s`` after the start."""
        now = time.monotonic() if now is None else now
        if self.bye_at is not None and now - self.bye_at > bye_grace_s:
            return True
        if self.last_beat is None:
            return now - self.started > first_s
        return now - self.last_beat > idle_s


class PreviewJob:
    """One preview build queued on :class:`PreviewBuilds`."""

    def __init__(self, client: str, fn):
        self.client = client
        self.fn = fn
        self.cancel = threading.Event()
        self.done = threading.Event()
        self.result = None
        self.error: BaseException | None = None
        self.cancelled = False

    def wait(self):
        """Block until the job is settled and return its result (None when cancelled or failed)."""
        self.done.wait()
        return None if (self.cancelled or self.error is not None) else self.result


class PreviewBuilds:
    """Latest-wins preview build worker (standard library only).

    One daemon thread runs one build at a time. A newer request from the same non-empty client cancels the
    client's pending build and asks its running build to stop at the next checkpoint (``graph.BuildCancelled``),
    so the viewport only waits for the newest tree. Empty/None clients are plain FIFO and cancel nothing.
    """

    def __init__(self):
        self._cond = threading.Condition()
        self._pending: deque[PreviewJob] = deque()
        self._running: PreviewJob | None = None
        self._started = False

    def submit(self, client: str | None, fn) -> PreviewJob:
        job = PreviewJob(str(client or ""), fn)
        with self._cond:
            if job.client:
                kept: deque[PreviewJob] = deque()
                for old in self._pending:
                    if old.client == job.client:
                        old.cancelled = True
                        old.cancel.set()
                        old.done.set()
                    else:
                        kept.append(old)
                self._pending = kept
                if self._running is not None and self._running.client == job.client:
                    self._running.cancel.set()
            self._pending.append(job)
            if not self._started:
                self._started = True
                threading.Thread(target=self._work, name="preview-builds", daemon=True).start()
            self._cond.notify()
        return job

    def _work(self) -> None:
        while True:
            try:
                self._loop()
            except Exception:  # noqa: BLE001 - the worker thread must never die
                traceback.print_exc()

    def _loop(self) -> None:
        with self._cond:
            while not self._pending:
                self._cond.wait()
            job = self._pending.popleft()
            if job.cancel.is_set():
                job.cancelled = True
                job.done.set()
                return
            self._running = job
        try:
            result = job.fn(job.cancel.is_set)
            if job.cancel.is_set():
                job.cancelled = True
            else:
                job.result = result
        except graph.BuildCancelled:
            job.cancelled = True
        except Exception as e:  # noqa: BLE001 - reported to the waiting request handler
            job.error = e
        finally:
            with self._cond:
                self._running = None
                job.done.set()


class State:
    def __init__(self, root: str, library: str | None = None, config_dir: str | None = None):
        self.root = Path(root).resolve()
        self.config_dir = Path(config_dir).resolve() if config_dir else default_config_dir()
        self.fixed_library = Path(library).resolve() if library else None  # --library / tests: not a setting
        self.settings: dict = {}
        try:
            data = json.loads((self.config_dir / "settings.json").read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self.settings = data
        except (OSError, ValueError):
            pass
        self.use_cores()
        gpu.chosen = self.settings.get("gpu") is not False  # on unless the person or a failure turned it off
        gpu.on_give_up = self.gpu_gave_up
        self.gpu_notice: dict | None = None  # why impostors left the graphics card, until the page says it was read
        self.thumb_jobs: dict[str, int] = {}  # project path -> latest save number (older jobs give up)
        self.lock = threading.Lock()  # the graph cache is not thread-safe: one build at a time
        self.thumb_slots = threading.Semaphore(2)  # thumbnails use a private cache; cap parallel renders
        self.blobs: OrderedDict[str, tuple[bytes, str]] = OrderedDict()  # preview GLBs and impostor atlases
        self.pbrgen_lock = threading.Lock()  # one PBRGenerator run at a time
        self.pbrgen_job: dict | None = None  # the run in progress: {name, started, lines}
        self.presence = Presence()  # the page's heartbeats (the desktop program stops when its window is gone)
        self.preview = PreviewBuilds()  # preview builds: one worker, latest request per client wins
        self.preview_cache = graph.Cache()  # private to the preview worker: no lock, no race with exports

    # ---- paths ---------------------------------------------------------------------------------------------------

    @property
    def library(self) -> Path:
        """The user's folder for saved trees and exports."""
        if self.fixed_library is not None:
            return self.fixed_library
        saved = self.settings.get("library")
        if isinstance(saved, str) and saved and _is_abs(saved):
            return Path(saved)
        return documents_dir() / APP_NAME

    def set_library(self, path: str) -> Path:
        if not isinstance(path, str) or not _is_abs(path):
            raise ApiError(400, "the default folder must be a full path")
        p = Path(path).resolve()
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ApiError(400, f"cannot create the folder: {e.strerror or e}")
        self.fixed_library = None
        self.settings["library"] = p.as_posix()
        self.save_settings()
        return p

    def set_pbrgen(self, path: str) -> None:
        """Remember where PBRGenerator is ("" = auto-detect again). The folder is checked when it is used."""
        if not isinstance(path, str):
            raise ApiError(400, "the PBRGenerator location must be a path")
        path = path.strip()
        if path:
            self.settings["pbrgen"] = Path(path).expanduser().as_posix()
        else:
            self.settings.pop("pbrgen", None)
        self.save_settings()

    def set_cores(self, count) -> None:
        """How many processes may draw impostors at once (0 = the app decides)."""
        if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= 256:
            raise ApiError(400, "cores must be a whole number, 0 to let the app decide")
        if count:
            self.settings["cores"] = count
        else:
            self.settings.pop("cores", None)
        self.use_cores()
        self.save_settings()

    def use_cores(self) -> None:
        saved = self.settings.get("cores")
        frames.chosen = saved if isinstance(saved, int) and not isinstance(saved, bool) and saved > 0 else None

    def set_gpu(self, on) -> None:
        """Whether the graphics card draws impostors; refused, with the reason, when there is none to use."""
        if not isinstance(on, bool):
            raise ApiError(400, "gpu must be true or false")
        if on:
            device, name = gpu.find()
            if device is None:
                raise ApiError(400, f"impostors cannot be drawn by the graphics card: {name}")
        self.settings["gpu"] = gpu.chosen = on
        self.gpu_notice = None
        self.save_settings()

    def gpu_gave_up(self, kind: str, reason: str) -> None:
        """The card could not draw an impostor: remember to use the cores from now on, and tell the person."""
        self.settings["gpu"] = gpu.chosen = False
        self.gpu_notice = {"kind": kind, "reason": reason}
        try:
            self.save_settings()
        except ApiError:
            pass  # a folder that cannot be written must not lose the impostor being drawn

    @property
    def pbrgen_path(self) -> str | None:
        saved = self.settings.get("pbrgen")
        return saved if isinstance(saved, str) and saved else None

    @property
    def linked_apps(self) -> dict[str, str]:
        """The other Forge apps the user pointed to: ``{slug: path}``. PBrokkR keeps its own setting (``pbrgen``)."""
        saved = self.settings.get("apps")
        apps = {str(k): v for k, v in saved.items() if isinstance(v, str) and v} if isinstance(saved, dict) else {}
        if self.pbrgen_path:
            apps[pbrgen.SLUG] = self.pbrgen_path
        return apps

    def link_app(self, slug: str, path: str) -> None:
        """Remember where a Forge app is ("" = find it by itself again)."""
        if slug == pbrgen.SLUG:
            return self.set_pbrgen(path)
        apps = {k: v for k, v in self.linked_apps.items() if k not in (slug, pbrgen.SLUG)}
        if path.strip():
            apps[slug] = Path(path.strip()).expanduser().as_posix()
        self.settings["apps"] = apps
        self.save_settings()

    def save_settings(self) -> None:
        try:
            self.config_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.config_dir / f"settings.{os.getpid()}.tmp"
            tmp.write_text(json.dumps(self.settings, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, self.config_dir / "settings.json")
        except OSError as e:
            raise ApiError(500, f"cannot write the settings file: {e.strerror or e}")

    @property
    def examples(self) -> Path | None:
        """The app folder's examples, when they are not part of the library itself."""
        d = self.root / "samples"
        return d if d.is_dir() and not _inside(d, self.library) else None

    def is_example(self, p: Path) -> bool:
        ex = self.examples
        return ex is not None and _inside(p, ex)

    def resolve(self, rel: str | None, must_exist: bool = True) -> Path:
        if not rel:
            raise ApiError(400, "missing path")
        if _is_abs(rel):
            p = Path(rel).resolve()
        else:
            p = (self.root / rel).resolve()
            if p != self.root and self.root not in p.parents:
                raise ApiError(403, f"path outside the working folder: {rel}")
        if must_exist and not p.exists():
            raise ApiError(404, f"not found: {rel}")
        return p

    def rel(self, p: Path | str) -> str:
        """Relative to the app folder when inside it, else the full path (forward slashes)."""
        p = Path(p).resolve()
        if _inside(p, self.root):
            return os.path.relpath(p, self.root).replace("\\", "/")
        return p.as_posix()

    def base_dir(self, project_path: str | None) -> str:
        """Folder that relative texture paths of a project are resolved from."""
        if project_path:
            return str(self.resolve(project_path, must_exist=False).parent)
        return str(self.root)

    def project_dir(self, project_path: str | None) -> Path:
        """The folder of a project file (``root`` when no project is given); confined to the root."""
        return Path(self.base_dir(project_path))

    def keep(self, data: bytes, ctype: str = "model/gltf-binary") -> str:
        """Keep a preview result in memory (the last 12) and return its id for ``GET /api/blob/<id>``."""
        key = hashlib.sha256(data).hexdigest()[:16]
        self.blobs[key] = (data, ctype)
        self.blobs.move_to_end(key)
        while len(self.blobs) > 12:
            self.blobs.popitem(last=False)
        return key


# ---- route handlers (pure: state + request data -> JSON-able result) -------------------------------------------


def r_nodes(st, q, body):
    return api.describe_nodes()


def r_presets(st, q, body):
    return {"presets": api.presets(), "version": api.version(), "root": str(st.root),
            "library": st.library.as_posix(), "categories": api.preset_categories()}


def _places(st) -> list[dict]:
    """Shortcuts for the file dialogs: the library, the usual user folders, the examples and the drives."""
    home = Path.home()
    out = [{"id": "library", "path": st.library.as_posix()}]
    docs = documents_dir()
    for pid, p in (("documents", docs), ("desktop", home / "Desktop"), ("downloads", home / "Downloads"),
                   ("home", home)):
        if p.is_dir() and all(x["path"] != p.as_posix() for x in out):
            out.append({"id": pid, "path": p.as_posix()})
    if st.examples is not None:
        out.append({"id": "examples", "path": st.examples.as_posix()})
    if sys.platform == "win32":
        for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if os.path.exists(f"{c}:\\"):
                out.append({"id": "drive", "path": f"{c}:/", "label": f"{c}:"})
    else:
        out.append({"id": "drive", "path": "/", "label": "/"})
    return out


def r_settings_get(st, q, body):
    return {"name": APP_NAME, "version": __version__, "library": st.library.as_posix(), "library_default": (documents_dir() / APP_NAME).as_posix(),
            "library_exists": st.library.is_dir(), "library_fixed": st.fixed_library is not None,
            "root": st.root.as_posix(), "examples": st.examples.as_posix() if st.examples else None,
            "settings_file": (st.config_dir / "settings.json").as_posix(),
            "cores": frames.chosen or 0, "cores_used": frames.limit(), "cores_all": os.cpu_count() or 1,
            "gpu": gpu.chosen,
            "pbrgen": st.pbrgen_path or "", "pbrgen_status": pbrgen.status(st.pbrgen_path)}


def r_settings_set(st, q, body):
    if "library" in body:
        st.set_library(body["library"] or (documents_dir() / APP_NAME).as_posix())
    if "pbrgen" in body:
        st.set_pbrgen(body["pbrgen"] or "")
    if "cores" in body:
        st.set_cores(body["cores"])
    if "gpu" in body:
        st.set_gpu(body["gpu"])
    if body.get("gpu_notice_read"):
        st.gpu_notice = None
    return r_settings_get(st, q, body)


def with_gpu_notice(route):
    """The answer of a route that may draw impostors, with ``gpu_notice`` while the person has not read it."""
    def answer(st, q, body):
        gpu.on_give_up = st.gpu_gave_up  # a process may hold two servers: the one that draws is told
        out = route(st, q, body)
        return {**out, "gpu_notice": st.gpu_notice} if st.gpu_notice and isinstance(out, dict) else out
    return answer


def r_apps(st, q, body):
    """The other Forge apps of this computer and how each was found; ``probe=1`` also asks each one its version."""
    linked = st.linked_apps
    apps = []
    for slug in dict.fromkeys([*interop.KNOWN_APPS, *linked]):
        if slug == interop.APP_SLUG:
            continue
        app, by, error = interop.locate(slug, linked.get(slug), pbrgen.ENV if slug == pbrgen.SLUG else None)
        if app is None:
            if error:  # a wrong choice is shown, not hidden
                apps.append({"slug": slug, "name": interop.name_for(slug), "kind": "unknown", "root": linked.get(slug, ""),
                             "found_by": by, "version": None, "contract": None, "features": [], "problem": error})
            continue
        if q.get("probe"):
            try:
                interop.probe(app)
            except interop.InteropError as e:
                app.problem = str(e)
        apps.append(app.public())
    return {"registry": interop.registry_dir().as_posix(), "linked": linked, "apps": apps}


def r_apps_set(st, q, body):
    """``{link: path}`` uses the app at that folder or program; ``{unlink: slug}`` goes back to finding it."""
    if body.get("unlink"):
        st.link_app(str(body["unlink"]).strip().lower(), "")
        return r_apps(st, q, body)
    path = str(body.get("link") or "").strip()
    if not path:
        raise ApiError(400, "give the app's folder (link) or its id (unlink)")
    try:
        app = interop.probe(interop.recognise(path))
    except interop.InteropError as e:
        raise ApiError(e.status, str(e))
    if app.problem:
        raise ApiError(409, app.problem)
    if app.slug == interop.APP_SLUG:
        raise ApiError(400, f"{path} is {APP_NAME} itself")
    st.link_app(app.slug, path)
    return {**r_apps(st, q, body), "added": app.public()}


def r_draft_get(st, q, body):
    return drafts.info(st.config_dir, with_doc=bool(q.get("doc")))


def r_draft_set(st, q, body):
    try:
        if body.get("clear"):
            return drafts.clear(st.config_dir)
        return drafts.write(st.config_dir, body.get("doc"), body.get("path"), bool(body.get("example")))
    except ValueError as e:
        raise ApiError(400, str(e))
    except OSError as e:
        raise ApiError(500, f"cannot write the draft: {e.strerror or e}")


def r_browse(st, q, body):
    """One folder of this computer for the open / save / choose-folder dialogs (folders, and files of ``ext``)."""
    raw = q.get("dir") or ""
    if raw and not _is_abs(raw):
        raise ApiError(400, "dir must be a full path")
    want = Path(raw).resolve() if raw else st.library
    d = next((c for c in (want, *want.parents) if c.is_dir()), Path.home())  # the library may not exist yet
    exts = tuple(e.strip().lower() for e in (q.get("ext") or "").split(",") if e.strip())
    dirs, files = [], []
    try:
        with os.scandir(d) as it:
            for e in it:
                if e.name.startswith((".", "$")):
                    continue
                try:
                    if e.is_dir():
                        dirs.append(e.name)
                    elif exts and e.name.lower().endswith(exts):
                        info = e.stat()
                        files.append({"name": e.name, "modified": info.st_mtime, "bytes": info.st_size})
                except OSError:
                    continue
    except OSError as e:
        raise ApiError(403, f"cannot read this folder: {e.strerror or e}")
    return {"dir": d.as_posix(), "parent": d.parent.as_posix() if d.parent != d else None,
            "missing": want.as_posix() if d != want else None,
            "dirs": sorted(dirs, key=str.lower), "files": sorted(files, key=lambda f: f["name"].lower()),
            "places": _places(st)}


def r_pick(st, q, body):
    """``POST /api/pick``: the operating system's own open / save / choose-folder dialog. Body
    ``{mode: "open"|"save"|"folder", title, dir?, name?, ext?}``; answers ``{path}`` (null = cancelled) or 501 when
    this computer has no native dialog (the editor then falls back to its own dialog)."""
    from . import nativepick

    mode = body.get("mode")
    if mode not in ("open", "save", "folder"):
        raise ApiError(400, "mode must be open, save or folder")
    title = body.get("title")
    directory = body.get("dir")
    name = body.get("name")
    ext = body.get("ext")
    for key, value in (("title", title), ("dir", directory), ("name", name), ("ext", ext)):
        if value is not None and not isinstance(value, str):
            raise ApiError(400, f"{key} must be a string")
    try:
        picked = nativepick.pick(mode, title=title or "", dir=directory, name=name, ext=ext or "")
    except nativepick.NativePickUnavailable as e:
        raise ApiError(501, str(e)) from None
    except ValueError as e:
        raise ApiError(400, str(e)) from None
    except Exception as e:  # noqa: BLE001 - a failed dialog is an error to show, not a crash
        raise ApiError(500, f"{type(e).__name__}: {e}") from None
    if picked is not None and not isinstance(picked, str):
        raise ApiError(500, "the file dialog returned an unexpected result")
    return {"path": picked or None}


def r_reveal(st, q, body):
    """Show a folder (or the folder of a file) in the system's file manager."""
    p = st.resolve(body.get("path"))
    folder = p if p.is_dir() else p.parent
    try:
        if sys.platform == "win32":
            os.startfile(str(folder))  # noqa: S606 - a folder, opened by the user's own file manager
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(folder)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        raise ApiError(500, f"cannot open the folder: {e.strerror or e}")
    return {"ok": True, "path": folder.as_posix()}


def r_new(st, q, body):
    return {"doc": api.new_project(body.get("preset", "broadleaf"), body.get("name"))}


def r_projects(st, q, body):
    found = []
    for dirpath, dirnames, filenames in os.walk(st.root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for f in sorted(filenames):
            if project.is_project_file(f):
                found.append(st.rel(os.path.join(dirpath, f)))
        if len(found) > 500:
            break
    return {"projects": found}


def _project_card(st, path: Path, base: Path | None = None) -> dict:
    """``folder`` is relative to ``base`` (the library or the examples folder); ``path`` is what the API takes."""
    folder = os.path.relpath(path.parent, base or st.root).replace("\\", "/")
    stat = path.stat()
    card = {"path": st.rel(path), "name": project.stem(path.name), "file": path.name,
            "folder": "" if folder == "." else folder, "species": "", "modified": stat.st_mtime,
            "bytes": stat.st_size, "nodes": 0}
    try:
        doc = project.load(path)
    except (OSError, UnicodeDecodeError, project.ProjectError) as e:
        card["error"] = str(e)
        return card
    nodes = doc.get("graph", {}).get("nodes", []) if isinstance(doc.get("graph"), dict) else []
    card["name"] = str(doc.get("name") or card["name"])
    card["nodes"] = len(nodes) if isinstance(nodes, list) else 0
    out = next((n for n in nodes if isinstance(n, dict) and n.get("type") == "tree_output"), None)
    if out is not None:
        card["species"] = str((out.get("params") or {}).get("species") or "")
    return card


def r_gallery(st, q, body):
    """Projects with their details, and the folders that hold them.

    An empty folder is listed too when it sits at the root or beside projects (one made with mkdir), but not the
    empty folders of unrelated trees (a docs or knowledge folder).
    """
    projects, folders, empty = [], set(), []
    lib = st.library
    for dirpath, dirnames, filenames in os.walk(lib):
        here = os.path.relpath(dirpath, lib).replace("\\", "/")
        here = "" if here == "." else here
        # dot folders (.trash, .cache) never; the library's own support folders (textures, exports, layouts,
        # thumbnails) only at its root, so a tree that sits in some other folder keeps being listed
        dirnames[:] = sorted(d for d in dirnames if d not in GALLERY_SKIP and not d.startswith(".")
                             and not (not here and d in LIBRARY_RESERVED))
        found = [f for f in sorted(filenames) if project.is_project_file(f)]
        for f in found:
            projects.append(_project_card(st, Path(dirpath) / f, lib))
        if here and found:
            parts = here.split("/")
            folders.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
        elif here and not dirnames and not filenames:
            empty.append(here)
        if len(projects) > 2000:
            break
    for e in empty:
        parent = e.rsplit("/", 1)[0] if "/" in e else ""
        if not parent or parent in folders:
            folders.add(e)
    examples = []
    if st.examples is not None:
        for dirpath, dirnames, filenames in os.walk(st.examples):
            dirnames[:] = sorted(d for d in dirnames if d not in GALLERY_SKIP)
            for f in sorted(filenames):
                if project.is_project_file(f):
                    examples.append({**_project_card(st, Path(dirpath) / f, st.examples), "example": True})
    return {"root": lib.as_posix(), "folders": sorted(folders), "projects": projects, "examples": examples,
            "exists": lib.is_dir()}


def _thumb_size(q) -> int:
    try:
        size = int(q.get("size") or 256)
    except ValueError:
        raise ApiError(400, "size must be an integer (64-512)")
    return min(512, max(64, size))


def sidecar_file(project_path: Path) -> Path:
    """Where older versions kept the thumbnail of a project outside the library."""
    return project_path.with_name(project.stem(project_path.name) + THUMB_EXT)


def thumb_file(st, project_path: Path) -> Path:
    """Where older versions kept a saved project's thumbnail: ``<library>/thumbnails/<relative path>.png`` inside the
    library, else the sidecar beside the file."""
    lib = st.library
    if _inside(project_path, lib):
        parts = project_path.relative_to(lib).parts
        if parts and parts[0] != THUMB_DIR and not parts[0].startswith("."):
            return lib / THUMB_DIR / Path(*parts[:-1]) / (project.stem(parts[-1]) + ".png")
    return sidecar_file(project_path)


def _keeps_thumb(st, path: Path) -> bool:
    """Whether the app may add the picture to this file: the app folder's own files (examples) are left as they are."""
    return project.is_project_file(path.name) and (_inside(path, st.library) or not _inside(path, st.root))


def _old_thumbs(st, path: Path) -> list[Path]:
    """Pictures older versions kept beside a project; now they live in the project file."""
    return [c for c in dict.fromkeys((thumb_file(st, path), sidecar_file(path))) if c.is_file()]


def _drop_old_thumbs(st, path: Path) -> None:
    for c in _old_thumbs(st, path):
        try:
            c.unlink()
        except OSError:
            pass


def draw_picture(st, path: Path, doc: dict) -> tuple[bytes, bool]:
    """The PNG of a saved project, and whether it is now in the file (not when the folder is read-only)."""
    data = None
    for old in _old_thumbs(st, path):  # drawn by an older version after the last save: still right
        if old.stat().st_mtime >= path.stat().st_mtime:
            data = old.read_bytes()
            break
    if data is None or not data.startswith(b"\x89PNG"):
        data = api.render_thumbnail(doc, base_dir=str(path.parent), size=256)
    try:
        kept = project.set_picture(path, doc, data)
    except OSError:
        return data, False
    if kept:
        _drop_old_thumbs(st, path)
    return data, kept


def thumbnail_after_save(st, path: Path) -> None:
    """Draw the picture into the file in the background, a moment after its last save."""
    key = str(path)
    st.thumb_jobs[key] = n = st.thumb_jobs.get(key, 0) + 1

    def job():
        time.sleep(1.0)
        if st.thumb_jobs.get(key) != n or not path.is_file():
            return  # saved again meanwhile: the later job renders
        with st.thumb_slots:
            try:
                doc = project.load(path)
                if project.picture(path, doc) is None:
                    draw_picture(st, path, doc)
            except Exception:  # noqa: BLE001 - a thumbnail never breaks a save
                pass
        if st.thumb_jobs.get(key) == n:
            st.thumb_jobs.pop(key, None)

    if _keeps_thumb(st, path):
        threading.Thread(target=job, daemon=True).start()


def thumbnail(st, q) -> bytes:
    """PNG bytes of a project's or a preset's thumbnail. A project carries its picture (drawn and added when missing or
    out of date); the app ships the presets' ones; an unknown preset picture, and files the app may not write, use the disk cache, keyed by their content."""
    size = _thumb_size(q)
    path = None
    if q.get("preset"):
        name = q["preset"]
        if name not in api.presets():
            raise ApiError(404, f"unknown preset {name!r}")
        doc = api.new_project(name)
        base_dir = str(st.root)
        ready = st.root / "samples" / "pictures" / f"{name}-{project.content_key(doc)}.png"
        if ready.is_file():  # drawn by scripts/sample_pictures.py: the template list must not hold the browser's connections
            return ready.read_bytes()
    else:
        path = st.resolve(q.get("path"))
        if not path.is_file():
            raise ApiError(404, "not a file")
        try:
            doc = project.load(path)
        except UnicodeDecodeError as e:
            raise project.ProjectError(f"not UTF-8 text: {e}")
        kept = project.picture(path, doc)
        if kept is not None:
            return kept
        base_dir = str(path.parent)
    source = json.dumps(doc, sort_keys=True)
    key = hashlib.sha256(f"{source}\n{base_dir}\n{size}\n{api.version()}".encode("utf-8")).hexdigest()
    cached = st.root / ".cache" / "thumbs" / f"{key}.png"
    if cached.is_file():
        return cached.read_bytes()
    if path is not None and _keeps_thumb(st, path):
        data, kept = draw_picture(st, path, doc)
        if kept:
            return data
    else:
        data = api.render_thumbnail(doc, base_dir=base_dir, size=size)
    cached.parent.mkdir(parents=True, exist_ok=True)
    tmp = cached.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, cached)
    return data


def safe_name(name: str, limit: int = 100) -> str:
    """Keep ``[A-Za-z0-9._-]`` (others become ``_``), no leading dots, at most ``limit`` characters."""
    name = re.sub(r"[^A-Za-z0-9._-]", "_", (name or "").replace("\\", "/").rsplit("/", 1)[-1]).lstrip(".")
    if len(name) > limit:
        stem, ext = os.path.splitext(name)
        ext = ext if len(ext) < 16 else ""
        name = stem[: limit - len(ext)] + ext
    return name


def r_upload(st, q, data: bytes):
    kind = q.get("kind") or ""
    if kind not in UPLOAD_EXTS:
        raise ApiError(400, "kind must be texture, mesh, manifest or photo")
    name = safe_name(q.get("name") or "")
    if not name or not name.lower().endswith(UPLOAD_EXTS[kind]):
        raise ApiError(400, f"a {kind} upload must be a {' / '.join(UPLOAD_EXTS[kind])} file name")
    if kind == "texture" and not data.startswith(PNG_SIGNATURE):
        raise ApiError(400, "not a PNG file (textures are uploaded as PNG)")
    if not data:
        raise ApiError(400, "empty upload")
    base = st.project_dir(q.get("project")) if q.get("project") else st.root  # "path" is relative to this
    folder = (base if q.get("project") else base / "uploads") / ("meshes" if kind == "mesh" else "textures")
    if kind == "photo":
        folder = folder / "source"
    st.resolve(str(folder), must_exist=False)  # confinement check
    stem, ext = os.path.splitext(name)
    n, reused = 1, False
    while True:
        dest = folder / (name if n == 1 else f"{stem}_{n}{ext}")
        if not dest.exists():
            break
        if dest.is_file() and dest.stat().st_size == len(data) and dest.read_bytes() == data:
            reused = True
            break
        n += 1
    if not reused:
        folder.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return {"path": os.path.relpath(dest, base).replace("\\", "/"), "root_path": st.rel(dest), "bytes": len(data),
            "reused": reused}


def r_texpack(st, q, data: bytes):
    """``POST /api/texpack?name=&project=``: the body is a texture pack (a ``.pbrpack`` or a ``.zip`` of a PBRGenerator
    manifest and its maps). It is unpacked into ``<project folder>/textures/<pack name>/`` (``<root>/uploads/textures``
    for a document that is not saved yet, like ``/api/upload``) and the answer says how to bind it:
    ``{manifest, params, files, name, kind, folder, reused, notes, skipped}``. ``manifest`` is the value of the
    material's ``pbrgen_manifest`` and ``params`` the other ``pbr_material`` params the pack sets (paths relative to
    the project folder). Format: knowledge/product/textures-and-materials.md."""
    if not data:
        raise ApiError(400, "empty upload")
    base = st.project_dir(q.get("project")) if q.get("project") else st.root
    folder = (base if q.get("project") else base / "uploads") / "textures"
    st.resolve(str(folder), must_exist=False)  # confinement check
    name = os.path.splitext(safe_name(q.get("name") or ""))[0] or None
    try:
        out = texpack.import_pack(data, str(folder), str(base), name)
    except texpack.PackError as e:
        raise ApiError(400, str(e))
    out["root_path"] = st.rel(base / out["manifest"])
    return out


def r_pbrgen_status(st, q, body):
    """``GET /api/pbrgen``: is PBRGenerator found (path, where the choice came from, version, why not) and is a run in
    progress (``busy``; ``job``: its name, elapsed seconds and the last lines it printed, for a progress text)."""
    out = pbrgen.status(st.pbrgen_path)
    job = st.pbrgen_job
    out["busy"] = job is not None
    out["job"] = ({"name": job["name"], "elapsed": round(time.monotonic() - job["started"], 1),
                   "tail": "\n".join(job["lines"][-12:])} if job else None)
    return out


def r_pbrgen_options(st, q, body):
    """``GET /api/pbrgen/options``: the run options with the help PBRGenerator itself prints, and its presets."""
    return pbrgen.options_help(st.pbrgen_path)


def r_pbrgen_run(st, q, body):
    """``POST /api/pbrgen/run``: make a texture set from an image with PBRGenerator and unpack it into
    ``<project folder>/textures/<name>/`` (``<root>/uploads/textures`` for a document that is not saved yet, like
    ``/api/texpack``). Body: ``{project, source, kind, input_kind, name, preset, options}``; ``source`` is a path
    relative to the project folder or a full path. The request stays open until PBRGenerator finishes (progress:
    ``GET /api/pbrgen``). Answers ``{manifest, params, files, name, kind, folder, reused, notes, skipped, log,
    seconds, pbrgen}``: ``manifest`` and ``params`` fill a ``pbr_material`` exactly like ``/api/texpack``."""
    source = body.get("source")
    if not isinstance(source, str) or not source:
        raise ApiError(400, "missing source image")
    project_path = body.get("project") or None
    base = st.project_dir(project_path) if project_path else st.root
    folder = (base if project_path else base / "uploads") / "textures"
    st.resolve(str(folder), must_exist=False)  # confinement check
    src = source if _is_abs(source) else os.path.normpath(os.path.join(str(base), source))
    checkout, _, error = pbrgen.locate(st.pbrgen_path)
    if checkout is None:
        raise ApiError(404, error or "PBRGenerator was not found: set its folder in Preferences")
    if not st.pbrgen_lock.acquire(blocking=False):
        raise ApiError(409, "a PBRGenerator run is already in progress")
    job = {"name": str(body.get("name") or Path(source).stem), "started": time.monotonic(), "lines": []}
    st.pbrgen_job = job
    try:
        return pbrgen.run(src, str(folder), str(base), kind=body.get("kind") or "generic",
                          name=body.get("name") or None, input_kind=body.get("input_kind") or "photo",
                          preset=body.get("preset") or None, options=body.get("options"), explicit=st.pbrgen_path,
                          on_line=lambda line: (job["lines"].append(line), job["lines"].__delitem__(slice(0, -200))))
    except pbrgen.PbrgenError as e:
        raise ApiError(400 if e.bad_input else 502, str(e), {"log": e.log} if e.log else None)
    finally:
        st.pbrgen_job = None
        st.pbrgen_lock.release()


def r_engines(st, q, body):
    """``GET /api/engines``: the engine support packages (``id``, ``title``, ``available``, ``reason``, where each
    installs and how its projects are recognised)."""
    return {"engines": api.list_engines()}


def r_engine_package(st, q, body):
    """``POST /api/engine-package``: install an engine support package. Body: ``{engine, dest, zip}``; ``dest`` is a
    full path of this computer (the editor runs on it, like the export folder). Answers ``{engine, mode, path, files,
    detected_project, hint}``."""
    from . import engines

    dest = body.get("dest")
    if not isinstance(dest, str) or not dest.strip():
        raise ApiError(400, "missing destination folder")
    try:
        return api.install_engine_package(str(body.get("engine") or ""), st.resolve(dest, must_exist=False).as_posix(),
                                          as_zip=bool(body.get("zip")))
    except engines.EngineError as e:
        raise ApiError(404 if e.kind == "unavailable" else 409 if e.kind == "conflict" else 400, str(e))
    except OSError as e:
        raise ApiError(500, f"cannot write there: {e.strerror or e}")


def _check_project_path(rel: str, field: str) -> None:
    if not isinstance(rel, str) or not project.is_project_file(rel):
        raise ApiError(400, f"{field} must be a {PROJECT_EXT} file")


def _place_project(st, src: Path, dst: Path, keep_source: bool) -> int:
    """Write ``src`` at ``dst`` (copy or move), rewriting relative file references when the folder changes."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    rewritten = 0
    doc = png = None
    if src.parent != dst.parent:
        try:
            was = project.load(src)
            png = project.picture(src, was)
            doc, rewritten = api.rebase_paths(was, str(src.parent), str(dst.parent))
        except (OSError, UnicodeDecodeError, project.ProjectError):
            doc = None  # unreadable: moved as is
    if doc is not None and rewritten:
        project.save(doc, dst, png)  # only the paths changed: same tree, same picture
        if not keep_source:
            src.unlink()
    elif keep_source:
        shutil.copyfile(src, dst)
    else:
        os.replace(src, dst)
    return rewritten


def r_fs(st, q, body):
    op = body.get("op")
    rel = body.get("path") or ""
    if op == "mkdir":
        p = st.resolve(rel, must_exist=False)
        if p in (st.root, st.library):
            raise ApiError(400, "missing folder name")
        base = next((b for b in (st.library, st.root) if _inside(p, b)), p.parent)
        for part in p.relative_to(base).parts:
            if part in SKIP_DIRS or part.startswith("."):
                raise ApiError(400, f"folder name not allowed: {part}")
        if p.exists() and not p.is_dir():
            raise ApiError(409, f"a file exists there: {st.rel(p)}")
        created = not p.exists()
        p.mkdir(parents=True, exist_ok=True)
        return {"ok": True, "path": st.rel(p), "created": created}
    if op not in ("rename", "move", "duplicate", "delete"):
        raise ApiError(400, "op must be rename, move, duplicate, delete or mkdir")
    _check_project_path(rel, "path")
    src = st.resolve(rel)
    if not src.is_file():
        raise ApiError(404, f"not a file: {rel}")
    if op == "delete":
        home = next((b for b in (st.library, st.root) if _inside(src, b)), src.parent)
        trash = home / ".trash"
        trash.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest = trash / f"{stamp}_{src.name}"
        n = 2
        while dest.exists():
            dest = trash / f"{stamp}_{n}_{src.name}"
            n += 1
        os.replace(src, dest)
        _drop_old_thumbs(st, src)
        return {"ok": True, "path": st.rel(dest), "trashed": st.rel(dest), "from": st.rel(src)}
    to = body.get("to") or ""
    _check_project_path(to, "to")
    dst = st.resolve(to, must_exist=False)
    if dst.exists():
        raise ApiError(409, f"already exists: {st.rel(dst)}")
    rewritten = _place_project(st, src, dst, keep_source=(op == "duplicate"))
    if op != "duplicate":
        _drop_old_thumbs(st, src)
    return {"ok": True, "path": st.rel(dst), "from": st.rel(src), "rewritten_paths": rewritten}


def r_files(st, q, body):
    """Files for the pickers (textures, manifests, meshes), relative to the project folder when one is given."""
    exts = tuple(e.strip().lower() for e in (q.get("ext") or ".png,.jpg,.jpeg").split(","))
    base = Path(st.base_dir(q.get("project")))
    lib = st.library
    in_app = _inside(base, st.root)
    # three sources, in this order, each file listed once: the project's own folder (uploads, textures copied on
    # save), the library's shared textures, and the app's bundled textures (a project in the app folder sees the
    # whole app folder, as it always did). ``path`` is what a document may store (relative to the project folder)
    # or None when the file is out of reach (another library, the app folder from a saved tree): such a pick is
    # copied into the project by ``POST /api/adopt``.
    app_tops = [st.root] if in_app else [d for d in (st.root / "samples", st.root / "textures") if d.is_dir()]
    sources = [("project", [base] if base != st.root else []),
               ("library", [lib / "textures"] if (lib / "textures").is_dir() else []),
               ("app", app_tops)]
    support = {lib / n for n in LIBRARY_RESERVED}  # exports, layouts, thumbnails and textures are not project files
    support.add(st.root / "samples" / "pictures")  # the template pictures are not textures
    seen, groups, flat = set(), [], []
    for gid, tops in sources:
        entries = []
        for top in tops:
            for dirpath, dirnames, filenames in os.walk(top):
                dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")
                                     and not (Path(dirpath) / d in support and gid != "library"))
                for f in sorted(filenames):
                    p = Path(dirpath) / f
                    if f.lower().endswith(exts) and not f.endswith(THUMB_EXT) and p not in seen:
                        seen.add(p)
                        rel = _reach(st, p, base)
                        entries.append({"path": rel, "abs": p.as_posix()})
                if len(entries) > 2000:
                    break
        if entries:
            groups.append({"id": gid, "files": entries})
            flat += [e["path"] for e in entries if e["path"] is not None]
    return {"files": flat, "groups": groups, "base": st.rel(base) or "."}


def _reach(st, target: Path, base: Path) -> str | None:
    """``target`` as a path a document in ``base`` may keep (relative, forward slashes), or None when the project
    cannot reach it: it is neither inside the project's folder, nor shares the library or the app folder with it."""
    lib = st.library
    if (_inside(target, base) or (_inside(target, lib) and _inside(base, lib))
            or (_inside(target, st.root) and _inside(base, st.root))):
        try:
            return os.path.relpath(target, base).replace("\\", "/")
        except ValueError:  # another drive
            return None
    return None


def r_adopt(st, q, body):
    """Copy a file the project cannot reach by a relative path into the project's folder and answer the relative
    path to store. ``source`` is a full path inside the library or the app folder; a manifest brings the maps it
    lists. An unsaved document (no ``project``) gets ``<root>/uploads/…``, as uploads do."""
    src = st.resolve(body.get("source"))
    if not src.is_file() or not src.name.lower().endswith(FILE_EXTS + (".json",)):
        raise ApiError(400, "only textures, manifests and meshes can be copied into a project")
    if not (_inside(src, st.library) or _inside(src, st.root)):
        raise ApiError(403, "only files of the library or the app folder can be copied")
    project_path = body.get("project")
    base = st.project_dir(project_path)
    into = base if project_path else base / "uploads"
    already = _reach(st, src, base)
    if already is not None:
        return {"path": already, "copied": False}
    if src.name.lower().endswith("_manifest.json"):
        dest = _copy_manifest(src, into / "textures")
    elif src.suffix.lower() == ".json":
        raise ApiError(400, "only PBRGenerator manifests (*_manifest.json) can be copied")
    else:
        dest = _copy_into(src, into / ("meshes" if src.suffix.lower() in MESH_EXTS else "textures"))
    return {"path": os.path.relpath(dest, base).replace("\\", "/"), "copied": True}


def r_library(st, q, body):
    """The library's kinds (trees, bushes, grass) with their category folders and the files in each, for the Save
    dialog: ``{root, exists, kinds: {kind: {categories: [{name, files}], files, suggestions}}}`` (``files`` are the
    project names without the extension)."""
    lib = st.library

    def stems(d: Path) -> list[str]:
        try:
            return sorted((project.stem(n) for n in os.listdir(d) if project.is_project_file(n)), key=str.lower)
        except OSError:
            return []

    kinds = {}
    for kind in LIBRARY_KINDS:
        cats = []
        try:
            names = sorted((e.name for e in os.scandir(lib / kind) if e.is_dir() and not e.name.startswith(".")),
                           key=str.lower)
        except OSError:
            names = []
        for name in names:
            cats.append({"name": name, "files": stems(lib / kind / name)})
        kinds[kind] = {"categories": cats, "files": stems(lib / kind), "suggestions": CATEGORY_SUGGESTIONS[kind]}
    return {"root": lib.as_posix(), "exists": lib.is_dir(), "kinds": kinds}


def safe_slug(text: str, fallback: str = "tree", limit: int = 80) -> str:
    """A safe lowercase file / folder name: ``[a-z0-9_-]`` only, no leading or trailing ``_-``, at most ``limit``."""
    slug = re.sub(r"[^a-z0-9_-]+", "_", str(text or "").lower()).strip("_-")
    if len(slug) > limit:
        slug = slug[:limit].rstrip("_-")
    return slug or fallback


def _stage_speedtree(st, path: Path) -> dict:
    """Convert a SpeedTree file into a staged project ``<library>/Imported/<slug>/`` with its textures and meshes."""
    slug = safe_slug(path.stem)
    stage_dir = st.library / "Imported" / slug
    try:
        if stage_dir.exists():
            shutil.rmtree(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise ApiError(400, f"cannot write the imported project into the library folder "
                            f"{st.library.as_posix()}: {e.strerror or e}") from None
    try:
        res = api.import_speedtree(str(path), out_dir=str(stage_dir))
        stage_file = stage_dir / (slug + PROJECT_EXT)
        project.save(res["doc"], stage_file)
    except (ValueError, OSError, project.ProjectError) as e:
        raise ApiError(400, str(e)) from None
    return {"path": st.rel(stage_file), "doc": res["doc"], "example": False,
            "imported": {"kind": "speedtree", "source": path.name, "report": res["report"]}}


def r_project_get(st, q, body):
    path = st.resolve(q.get("path"))
    if path.suffix.lower() in (".spm", ".stt"):
        return _stage_speedtree(st, path)
    try:
        doc = project.load(path)
    except project.ProjectError as e:
        raise ApiError(400, str(e))
    return {"path": st.rel(path), "doc": doc, "example": st.is_example(path)}


def _same_bytes(a: Path, b: Path) -> bool:
    try:
        return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()
    except OSError:
        return False


def _copy_into(src: Path, folder: Path) -> Path:
    """Copy ``src`` into ``folder`` (reusing an identical file, numbering a different one of the same name)."""
    n = 1
    while True:
        dest = folder / (src.name if n == 1 else f"{src.stem}_{n}{src.suffix}")
        if not dest.exists():
            folder.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            return dest
        if dest.is_file() and _same_bytes(src, dest):
            return dest
        n += 1


def _copy_manifest(manifest: Path, into: Path) -> Path:
    """Copy a PBRGenerator manifest and the maps it lists into a folder named after its own folder."""
    name, n = manifest.parent.name or "set", 1
    while True:
        folder = into / (name if n == 1 else f"{name}_{n}")
        dest = folder / manifest.name
        if not dest.exists() or _same_bytes(manifest, dest):
            break
        n += 1
    folder.mkdir(parents=True, exist_ok=True)
    try:
        rows = json.loads(manifest.read_text(encoding="utf-8")).get("files", [])
    except (OSError, ValueError, AttributeError):
        rows = []
    for row in rows:
        f = row.get("file") if isinstance(row, dict) else None
        src = (manifest.parent / f).resolve() if isinstance(f, str) else None
        if src is not None and _inside(src, manifest.parent.resolve()) and src.is_file():
            out = folder / os.path.relpath(src, manifest.parent)
            if not out.is_file() or not _same_bytes(src, out):
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, out)
    if not dest.exists():
        shutil.copyfile(manifest, dest)
    return dest


def localize(st, doc: dict, old_dir: Path, new_dir: Path) -> tuple[dict, int, list[str]]:
    """The document as saved in ``new_dir``: relative file references still point to the same files.

    A file inside the new folder, or one that shares the library with it, is referenced where it is. Any other
    (a texture of the app folder, a file on another drive) is copied to ``<new_dir>/textures`` or ``/meshes``, so
    a tree saved on the computer carries what it needs. Returns ``(doc, changed references, copied files)``.
    """
    import copy

    from .bundle import _refs

    doc = copy.deepcopy(doc)
    changed, copied = 0, []
    lib = st.library
    for params, key, kind in _refs(doc):
        rel = params[key] if kind == "path" else params[key]["path"]
        if _is_abs(rel):
            continue
        target = Path(os.path.normpath(os.path.join(old_dir, rel)))
        new = None
        if _inside(target, new_dir) or (_inside(target, lib) and _inside(new_dir, lib)):
            try:
                new = os.path.relpath(target, new_dir).replace("\\", "/")
            except ValueError:
                new = None
        if new is None:
            if not target.is_file():
                continue  # missing: left as it is, the build reports it
            if target.name.lower().endswith("_manifest.json"):
                dest = _copy_manifest(target, new_dir / "textures")
            else:
                dest = _copy_into(target, new_dir / ("meshes" if target.suffix.lower() in MESH_EXTS else "textures"))
            new = os.path.relpath(dest, new_dir).replace("\\", "/")
            copied.append(new)
        if new == rel:
            continue
        changed += 1
        if kind == "path":
            params[key] = new
        else:
            params[key] = {**params[key], "path": new}
    return doc, changed, copied


def r_project_save(st, q, body):
    rel = body.get("path") or ""
    if not project.is_project_file(rel):
        raise ApiError(400, f"a project file name ends with {PROJECT_EXT}")
    path = st.resolve(rel, must_exist=False)
    check = api.validate(body.get("doc"))
    if not check["ok"]:
        raise ApiError(400, "the document has errors", {"errors": check["errors"]})
    doc = project.migrate(body["doc"])
    # "Save as" into another folder: relative file references keep pointing to the same files. ``from`` is the
    # project file the document was opened from (absent or null: never saved, references are relative to the root).
    old_dir = st.project_dir(body["from"]) if body.get("from") else st.root
    rewritten, copied = 0, []
    try:
        if "from" in body and old_dir != path.parent:
            doc, rewritten, copied = localize(st, doc, old_dir, path.parent)
        project.save(doc, path)
    except project.ProjectError as e:
        raise ApiError(400, str(e))
    except OSError as e:
        raise ApiError(400, f"cannot save there: {e.strerror or e}")
    thumbnail_after_save(st, path)
    out = {"path": st.rel(path), "saved": True, "rewritten": rewritten, "copied": copied}
    if rewritten:
        out["doc"] = doc
    return out


def r_validate(st, q, body):
    return api.validate(body.get("doc"))


def r_build(st, q, body):
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        return {"ok": False, "errors": check["errors"]}
    t0 = time.perf_counter()
    lod = int(body.get("lod", 0))
    draft = bool(body.get("draft"))
    scale = min(1.0, max(0.02, float(body.get("detail_scale", 0.25 if draft else 1.0))))
    client = str(body.get("client") or "")
    job = st.preview.submit(client, lambda cancel: api.build_preview_glb(
        project.migrate(doc), base_dir=st.base_dir(body.get("path")), lod=lod, cache=st.preview_cache,
        detail_scale=scale, cancel=cancel))
    job.wait()
    if job.cancelled:
        return {"ok": False, "cancelled": True}
    if job.error is not None:
        raise job.error
    data, info = job.result
    with st.lock:
        info["glb"] = st.keep(data)
    info["bytes"] = len(data)
    info["ok"] = True
    info["server_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return info


def r_stems(st, q, body):
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        return {"ok": False, "errors": check["errors"]}
    return {"ok": True, **api.tree_stems(doc, st.base_dir(body.get("path")), cache=st.preview_cache)}


def r_cutout(st, q, body):
    """The leaf cutout of one atlas region as the editor draws it: its triangles and how much of them the picture fills.
    ``trace``: find the outline again with that many corners; ``middle``: that many points on the midrib."""
    from . import cutout
    from .nodes import materials
    from .nodes.base import EvalContext

    node = next((n for n in ((body.get("doc") or {}).get("graph") or {}).get("nodes") or []
                 if n.get("id") == body.get("node") and n.get("type") == "pbr_material"), None)
    if node is None:
        raise ApiError(404, f"no material {body.get('node')}")
    ctx = EvalContext(node_id=node["id"], seed=0, base_dir=st.base_dir(body.get("path")), warnings=[], options={})
    mat = materials.eval_pbr_material(ctx, {}, {**materials.DEFAULTS, **(node.get("params") or {}), "cutouts": []})["material"]
    region = int(body.get("region") or 0)
    if not 0 <= region < len(mat.atlas):
        raise ApiError(400, f"no region {region}")
    mask = cutout.shape_of(mat, mat.atlas[region])
    row = dict(body.get("row") or {})
    if body.get("trace"):
        if mask is None:
            return {"ok": False, "reason": "opaque"}
        row["outline"] = cutout.trace(mask, int(body["trace"])).tolist()
    base, tip = row.get("base") or cutout.BASE, row.get("tip") or cutout.TIP
    if body.get("middle") is not None:
        row["inner"] = cutout.midrib(min(max(int(body["middle"]), 0), 12), row["outline"], base, tip).tolist()
    cut = cutout.read(row)
    if cut is None:
        return {"ok": False, "reason": "crossed" if row.get("outline") else "none", "row": row, "picture": mask is not None}
    if len(cut.points) < len(row["outline"]) + len(row.get("inner") or []):
        row["inner"] = cut.points[cut.edge:].tolist()  # points left outside go
    return {"ok": True, "row": row, "points": cut.points.tolist(), "triangles": cut.triangles.tolist(),
            "cover": cutout.cover(mask, cut.points[:cut.edge]), "picture": mask is not None}


IMPOSTOR_KEEP = 24  # baked impostors kept on disk
IMPOSTOR_BAKE = 1  # raise when the bake itself changes, so old cached bakes are not reused


def _used_files(value, base: Path, seen: set, depth: int = 0):
    """(path, mtime, size) of every existing file a document names, following manifests one level down."""
    if isinstance(value, dict):
        for v in value.values():
            yield from _used_files(v, base, seen, depth)
    elif isinstance(value, list):
        for v in value:
            yield from _used_files(v, base, seen, depth)
    elif isinstance(value, str) and "." in value and len(value) < 400 and "\n" not in value:
        try:
            f = (base / value).resolve()
            if f in seen or not f.is_file():
                return
            seen.add(f)
            stat = f.stat()
        except OSError:
            return
        yield f"{f.as_posix()}|{stat.st_mtime_ns}|{stat.st_size}"
        if f.suffix.lower() == ".json" and depth == 0 and stat.st_size < 1_000_000:
            try:
                yield from _used_files(json.loads(f.read_text(encoding="utf-8")), f.parent, seen, 1)
            except (OSError, ValueError):
                pass


def impostor_key(doc: dict, base_dir: str) -> str:
    """What a bake depends on: the document without editor positions, the files it uses, the treegen version."""
    core = {k: v for k, v in doc.items() if k != "editor"}
    # how the tree answers the wind changes no picture of it
    core["graph"] = {**core.get("graph", {}), "nodes": [
        {**n, "params": {k: v for k, v in n.get("params", {}).items() if k not in WIND_PROFILE.values()}}
        for n in core.get("graph", {}).get("nodes", [])]}
    h = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    for line in sorted(_used_files(core, Path(base_dir), set())):
        h.update(line.encode("utf-8"))
    h.update(f"{api.version()}|bake{IMPOSTOR_BAKE}".encode())
    return h.hexdigest()[:32]


def _impostor_load(folder: Path):
    try:
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        return meta, (folder / "base_color.png").read_bytes(), (folder / "normal_depth.png").read_bytes()
    except (OSError, ValueError):
        return None


def r_impostor(st, q, body):
    """The impostor of a document for the preview, from the bake cache when it can.

    ``bake: false`` (default) never re-bakes a tree that already has a bake: an exact match is returned as is, and
    after an edit the previous bake of the same project comes back with ``stale: true``. A tree with no bake at all
    is baked once. ``bake: true`` bakes now. Cache: ``<library>/.cache/impostors/<key>/``.
    """
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        return {"ok": False, "errors": check["errors"]}
    t0 = time.perf_counter()
    doc = project.migrate(doc)
    base_dir = st.base_dir(body.get("path"))
    key = impostor_key(doc, base_dir)
    cache = st.library / ".cache" / "impostors"
    who = hashlib.sha256(str(body.get("path") or "new:" + str(doc.get("name"))).encode("utf-8")).hexdigest()[:16]
    last = cache / f"last_{who}.txt"
    stale, baked = False, False
    found = _impostor_load(cache / key)
    if found is None and not body.get("bake"):
        try:
            found = _impostor_load(cache / last.read_text(encoding="utf-8").strip())
            stale = found is not None
        except OSError:
            found = None
    if found is None:
        with st.lock:
            files, meta = api.build_impostor_preview(doc, base_dir=base_dir)
        found = (meta, files[meta["base_color"]], files[meta["normal_depth"]])
        baked = True
        try:
            folder = cache / key
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "base_color.png").write_bytes(found[1])
            (folder / "normal_depth.png").write_bytes(found[2])
            (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
            old = sorted((d for d in cache.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
            for d in old[IMPOSTOR_KEEP:]:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass  # a read-only library only loses the cache
    if not stale:
        try:
            last.parent.mkdir(parents=True, exist_ok=True)
            last.write_text(key, encoding="utf-8")
        except OSError:
            pass
    meta, color, nd = found
    return {"ok": True, "metadata": meta, "base_color": st.keep(color, "image/png"),
            "normal_depth": st.keep(nd, "image/png"), "stale": stale, "baked": baked, "key": key,
            "server_ms": round((time.perf_counter() - t0) * 1000, 1)}


def zip_bytes(entries: dict[str, bytes]) -> bytes:
    """Deterministic zip: sorted entries, fixed 1980-01-01 timestamps, deflate."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            info.create_system = 0
            zf.writestr(info, entries[name])
    return buf.getvalue()


def _spm_slug_name(doc: dict, project_path: str | None) -> str:
    raw = doc.get("name")
    if isinstance(raw, str) and raw.strip():
        return safe_slug(raw)
    if project_path:
        base = os.path.basename(str(project_path).replace("\\", "/").rstrip("/"))
        stem = project.stem(base)
        return safe_slug(stem)
    return "tree"


def _tree_result_name(doc: dict) -> str:
    """The name ``api.build`` gives the result (tree_output's name, else 'tree'), for exported file names."""
    try:
        from .nodes.base import REGISTRY

        node = next(n for n in doc.get("graph", {}).get("nodes", []) if n.get("type") == "tree_output")
        params = REGISTRY["tree_output"].full_params(node.get("params"))
        return str(params.get("name") or "tree")
    except Exception:  # noqa: BLE001 - the document was validated; fall back to its name
        return str(doc.get("name") or "tree")


def _same_file(a: Path | str, b: Path | str) -> bool:
    return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


def _spm_original(st, doc: dict) -> Path:
    """The existing original .spm file a document was imported from (write-back), else ApiError 400."""
    original = api.spm_original_path(doc)
    if not original:
        raise ApiError(400, "cannot write back: this project has no source.spm.original; export a new .spm instead")
    path = st.resolve(original, must_exist=False)
    if not path.is_file():
        raise ApiError(400, f"cannot write back: the original .spm file is missing: {original}")
    return path


def _existing_spm_original(st, doc: dict) -> Path | None:
    original = api.spm_original_path(doc)
    if not original:
        return None
    try:
        path = st.resolve(original, must_exist=False)
    except ApiError:
        return None
    return path if path.is_file() else None


def _write_spm_copy(doc: dict, target: Path, base_dir: str, original: Path | None) -> tuple[dict, list[dict]]:
    """Patch a copy of the original ``.spm`` when it exists (falling back to synthesis), else synthesize."""
    from .spm_write import SpmWriteError

    extra: list[dict] = []
    if original is not None:
        if _same_file(target, original):
            raise ApiError(400, f"refusing to overwrite the original .spm file {original}; use spm_write_back "
                                "to update it, or choose another output folder")
        try:
            return api.export_spm(doc, str(target), base_dir=base_dir, write_back=True,
                                        original=str(original), allow_overwrite=False), extra
        except SpmWriteError as e:
            extra.append({"node": None, "message": f"patch failed ({e}); wrote a new .spm project instead"})
    try:
        return api.export_spm(doc, str(target), base_dir=base_dir, write_back=False), extra
    except (ValueError, OSError) as e:
        raise ApiError(400, str(e)) from None


def _report_warnings(report: dict) -> list[dict]:
    return [{"node": None, "message": str(w)} for w in report.get("warnings", [])]


def r_export(st, q, body):
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        raise ApiError(400, "the document has errors", {"errors": check["errors"]})
    doc = project.migrate(doc)
    fmts = body.get("formats") or [doc.get("export", {}).get("default_format", "glb")]
    if isinstance(fmts, str):
        fmts = [fmts]
    if not isinstance(fmts, list) or not all(isinstance(f, str) for f in fmts):
        raise ApiError(400, "formats must be a list of format names")
    fmts = list(dict.fromkeys(fmts))
    allowed = set(api.EXPORT_FORMATS) | {"spm"}
    unknown = [f for f in fmts if f not in allowed]
    if unknown:
        raise ApiError(400, f"unknown format {unknown[0]!r}; choose from {list(api.EXPORT_FORMATS) + ['spm']}")
    name = "".join(c if c.isalnum() or c in "-_" else "_" for c in (doc.get("name") or "tree")).lower()
    textures = body.get("textures", True)
    delivery = body.get("delivery") or "folder"
    archive = body.get("archive") or "auto"
    if not isinstance(textures, bool):
        raise ApiError(400, "textures must be true or false")
    if delivery not in ("folder", "download"):
        raise ApiError(400, "delivery must be folder or download")
    if archive not in ("auto", "zip"):
        raise ApiError(400, "archive must be auto or zip")
    base_dir = st.base_dir(body.get("path"))
    # one merged texture set (atlas) and/or crossed vegetation cards: knowledge/product/export-options.md
    atlas = body.get("atlas", False)
    cards = body.get("cards") or None
    if not isinstance(atlas, bool):
        raise ApiError(400, "atlas must be true or false")
    if cards is not None and not isinstance(cards, dict):
        raise ApiError(400, "cards must be an object: {planes, px, only}")
    impostor = body.get("impostor")  # None: as the output node says; true / false: include it or not
    if impostor is not None and not isinstance(impostor, bool):
        raise ApiError(400, "impostor must be true, false or left out")
    quality = body.get("impostor_quality") or None  # sharper or lighter than the output node says
    if quality is not None and (not isinstance(quality, str) or quality not in IMPOSTOR_QUALITY):
        raise ApiError(400, f"impostor_quality must be one of {list(IMPOSTOR_QUALITY)}")
    if quality and impostor is not False:
        impostor = quality
    variants = body.get("variants") or None  # {class: count}: several trees, knowledge/product/variants.md
    if variants is not None:
        from .variants import parse

        try:
            variants = parse(variants)
        except ValueError as e:
            raise ApiError(400, str(e)) from None
        if "spm" in fmts:
            raise ApiError(400, "variants are written in mesh formats only, not spm")
    spm_write_back = body.get("spm_write_back", False)
    if not isinstance(spm_write_back, bool):
        raise ApiError(400, "spm_write_back must be true or false")
    if spm_write_back and "spm" not in fmts:
        raise ApiError(400, 'spm_write_back needs "spm" in formats')
    more = {"fbx_via": body.get("fbx_via", "native"), "textures": textures, "atlas": atlas, "cards": cards,
            "impostor": impostor, **({"variants": variants} if variants else {})}
    try:
        return _export(st, doc, fmts, name, base_dir, delivery, archive, body.get("out_dir"), more,
                       spm_write_back=spm_write_back, project_path=body.get("path"))
    except ValueError as e:
        raise ApiError(400, str(e)) from None


def _write_meshes(doc, fmts, out, base_dir, more) -> dict:
    write = api.export_variants if "variants" in more else api.export
    return write(doc, fmts, str(out), base_dir=base_dir, **more)


def _export(st, doc, fmts, name, base_dir, delivery, archive, out_dir, more, spm_write_back=False,
            project_path=None):
    mesh_fmts = [f for f in fmts if f != "spm"]
    want_spm = "spm" in fmts
    if delivery == "folder":
        out = st.resolve(out_dir or (st.library / "exports" / name).as_posix(), must_exist=False)
        files: list[str] = []
        warnings: list[dict] = []
        spm_report = None
        spm_path: Path | None = None
        if mesh_fmts:
            with st.lock:
                info = _write_meshes(doc, mesh_fmts, out, base_dir, more)
            files += [st.rel(f) for f in info["files"]]
            warnings += list(info.get("warnings", []))
        if want_spm:
            if spm_write_back:
                orig = _spm_original(st, doc)
                try:
                    spm_report = api.export_spm(doc, str(orig), base_dir=base_dir, write_back=True,
                                                      allow_overwrite=True)
                except (ValueError, OSError) as e:
                    raise ApiError(400, str(e)) from None
                spm_path = orig
            else:
                stem = _tree_result_name(doc) if mesh_fmts else _spm_slug_name(doc, project_path)
                target = out / f"{stem}.spm"
                spm_report, extra = _write_spm_copy(doc, target, base_dir, _existing_spm_original(st, doc))
                warnings += extra
                spm_path = target
            files.append(st.rel(spm_path))
            files += [st.rel(Path(p)) for p in spm_report.get("files", [])]
            warnings += _report_warnings(spm_report)
        result = {"delivery": "folder", "out_dir": st.rel(out), "files": files, "warnings": warnings}
        if not mesh_fmts and want_spm and spm_write_back and spm_path is not None:
            result["out_dir"] = st.rel(spm_path.parent)
        if want_spm:
            result["spm"] = spm_report
        return result
    tmp_root = st.root / ".cache" / "tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="export_", dir=tmp_root))
    warnings = []
    spm_report = None
    try:
        if mesh_fmts:
            with st.lock:
                info = _write_meshes(doc, mesh_fmts, tmp, base_dir, more)
            warnings += list(info.get("warnings", []))
        if want_spm:
            stem = _tree_result_name(doc) if mesh_fmts else _spm_slug_name(doc, project_path)
            if spm_write_back:
                orig = _spm_original(st, doc)
                try:
                    spm_report = api.export_spm(doc, str(orig), base_dir=base_dir, write_back=True,
                                                      allow_overwrite=True)
                except (ValueError, OSError) as e:
                    raise ApiError(400, str(e)) from None
                shutil.copyfile(orig, tmp / f"{stem}.spm")
            else:
                spm_report, extra = _write_spm_copy(doc, tmp / f"{stem}.spm", base_dir,
                                                    _existing_spm_original(st, doc))
                warnings += extra
            warnings += _report_warnings(spm_report)
        entries = {}
        for f in sorted(tmp.rglob("*")):
            if f.is_file():
                entries[f.relative_to(tmp).as_posix()] = f.read_bytes()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    payload = [k for k in entries if not k.endswith("_export.json")]
    if archive == "auto" and len(payload) == 1:
        filename = payload[0].rsplit("/", 1)[-1]
        data = entries[payload[0]]
        files = [filename]
        ctype = mimetypes.guess_type(filename)[0] or (
            "model/gltf-binary" if filename.endswith(".glb") else "application/octet-stream")
    else:
        filename = f"{name}.zip"
        data = zip_bytes(entries)
        files = sorted(k.rsplit("/", 1)[-1] for k in entries)
        ctype = "application/zip"
    result = {"delivery": "download", "download": st.keep(data, ctype), "filename": filename, "bytes": len(data),
              "files": files, "warnings": warnings}
    if want_spm:
        result["spm"] = spm_report
    return result


def r_import(st, q, body):
    base = st.base_dir(body.get("project"))
    rel = body.get("path") or ""
    if not rel:
        raise ApiError(400, "missing path")
    path = st.resolve(rel if _is_abs(rel) else os.path.normpath(os.path.join(base, rel)))
    if not (_inside(path, st.root) or _inside(path, Path(base))):
        raise ApiError(403, f"path outside the project: {rel}")
    if path.name.endswith("_manifest.json") or body.get("kind") == "manifest":
        return {"kind": "manifest", **api.import_manifest_info(str(path), base)}
    info = api.import_mesh_info(str(path))
    info["path"] = os.path.relpath(path, base).replace("\\", "/")
    return {"kind": "mesh", **info}



LAYOUTS_DIR = "layouts"  # <library>/layouts/<name>.json: the editor's saved dock layouts
_BAD_LAYOUT_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_NAMES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def layout_name(raw) -> str:
    """A layout's name as a safe file stem: no path or reserved characters, no reserved Windows names, <= 60 chars."""
    if not isinstance(raw, str):
        raise ApiError(400, "missing layout name")
    name = _BAD_LAYOUT_CHARS.sub("", raw).strip().strip(".")[:60].rstrip(". ")
    if not name or name.split(".")[0].lower() in _RESERVED_NAMES:
        raise ApiError(400, "bad layout name")
    return name


def _layout_file(st, name) -> Path:
    return st.library / LAYOUTS_DIR / f"{layout_name(name)}.json"


def r_layouts_get(st, q, body):
    """Every saved layout: ``{dir, layouts: [{name, file, modified, data}]}``; unreadable files are skipped."""
    d = st.library / LAYOUTS_DIR
    out = []
    if d.is_dir():
        for p in sorted(d.glob("*.json"), key=lambda f: f.name.lower()):
            try:
                out.append({"name": p.stem, "file": p.as_posix(), "modified": p.stat().st_mtime,
                            "data": json.loads(p.read_text(encoding="utf-8"))})
            except (OSError, ValueError):
                continue
    return {"dir": d.as_posix(), "layouts": out}


def r_layouts_save(st, q, body):
    """``{name, layout}``: stores the (client-validated) layout document as ``<library>/layouts/<name>.json``."""
    p = _layout_file(st, body.get("name"))
    doc = body.get("layout")
    if not isinstance(doc, dict):
        raise ApiError(400, "layout must be a JSON object")
    created = not p.exists()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f"{p.stem}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError as e:
        raise ApiError(500, f"cannot write the layout: {e.strerror or e}")
    return {"name": p.stem, "file": p.as_posix(), "created": created}


def r_layouts_delete(st, q, body):
    p = _layout_file(st, body.get("name"))
    if not p.is_file():
        raise ApiError(404, "no such layout")
    try:
        p.unlink()
    except OSError as e:
        raise ApiError(500, f"cannot delete the layout: {e.strerror or e}")
    return {"ok": True, "name": p.stem}


def r_layouts_rename(st, q, body):
    """``{name, to}``: renames the file (409 when ``to`` exists) and the ``name`` key inside it."""
    src, dst = _layout_file(st, body.get("name")), _layout_file(st, body.get("to"))
    if not src.is_file():
        raise ApiError(404, "no such layout")
    if dst != src and dst.exists():
        raise ApiError(409, "a layout with that name already exists")
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data["name"] = dst.stem
            src.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if dst != src:
            os.replace(src, dst)
    except (OSError, ValueError) as e:
        raise ApiError(500, f"cannot rename the layout: {e}")
    return {"ok": True, "name": dst.stem, "from": src.stem}

ROUTES = {
    ("GET", "/api/nodes"): r_nodes,
    ("GET", "/api/presets"): r_presets,
    ("POST", "/api/new"): r_new,
    ("GET", "/api/projects"): r_projects,
    ("GET", "/api/files"): r_files,
    ("POST", "/api/adopt"): r_adopt,
    ("GET", "/api/library"): r_library,
    ("GET", "/api/project"): r_project_get,
    ("POST", "/api/project"): r_project_save,
    ("POST", "/api/validate"): r_validate,
    ("POST", "/api/build"): r_build,
    ("POST", "/api/stems"): r_stems,
    ("POST", "/api/cutout"): r_cutout,
    ("POST", "/api/impostor"): with_gpu_notice(r_impostor),
    ("POST", "/api/export"): with_gpu_notice(r_export),
    ("POST", "/api/import"): r_import,
    ("GET", "/api/gallery"): r_gallery,
    ("POST", "/api/fs"): r_fs,
    ("GET", "/api/settings"): r_settings_get,
    ("POST", "/api/settings"): r_settings_set,
    ("GET", "/api/apps"): r_apps,
    ("POST", "/api/apps"): r_apps_set,
    ("GET", "/api/draft"): r_draft_get,
    ("POST", "/api/draft"): r_draft_set,
    ("GET", "/api/browse"): r_browse,
    ("POST", "/api/pick"): r_pick,
    ("GET", "/api/pbrgen"): r_pbrgen_status,
    ("GET", "/api/pbrgen/options"): r_pbrgen_options,
    ("POST", "/api/pbrgen/run"): r_pbrgen_run,
    ("GET", "/api/engines"): r_engines,
    ("POST", "/api/engine-package"): r_engine_package,
    ("POST", "/api/reveal"): r_reveal,
    ("GET", "/api/layouts"): r_layouts_get,
    ("POST", "/api/layouts"): r_layouts_save,
    ("POST", "/api/layouts/delete"): r_layouts_delete,
    ("POST", "/api/layouts/rename"): r_layouts_rename,
}


def make_handler(st: State):
    class Handler(BaseHTTPRequestHandler):
        server_version = "treegen"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet: one line per error only
            if args and str(args[1] if len(args) > 1 else "").startswith(("4", "5")):
                super().log_message(fmt, *args)

        def _send(self, status: int, data: bytes, ctype: str, extra: dict | None = None):
            extra = dict(extra or {})
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in extra.items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _json(self, status: int, obj):
            self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host not in LOCAL_HOSTS:
                return False
            origin = self.headers.get("Origin")  # sent by browsers on cross-site requests: only our own page
            if origin:
                return (urlparse(origin).hostname or "") in ("127.0.0.1", "localhost", "::1")
            return True

        def _handle(self, method: str):
            if not self._host_ok():
                return self._json(403, {"error": "only local requests are served"})
            url = urlparse(self.path)
            q = {k: v[-1] for k, v in parse_qs(url.query).items()}
            try:
                if url.path.startswith(("/api/glb/", "/api/blob/")) and method in ("GET", "HEAD"):
                    blob = st.blobs.get(url.path.rsplit("/", 1)[-1])
                    if blob is None:
                        raise ApiError(404, "preview expired; build again")
                    extra = {}
                    if q.get("name") and safe_name(q["name"]):
                        extra["Content-Disposition"] = f'attachment; filename="{safe_name(q["name"])}"'
                    return self._send(200, *blob, extra)
                if url.path == "/api/file" and method == "GET":
                    rel = q.get("path")
                    if rel and q.get("project") and not _is_abs(rel):
                        rel = os.path.normpath(os.path.join(st.base_dir(q["project"]), rel))
                    if rel and not rel.lower().endswith(FILE_EXTS):
                        raise ApiError(403, "only textures and meshes are served")
                    return self._file(st.resolve(rel))
                if url.path == "/api/thumb" and method == "GET":
                    return self._thumb(q)
                if url.path == "/api/upload" and method == "POST":
                    return self._json(200, r_upload(st, q, self._body()))
                if url.path == "/api/texpack" and method == "POST":
                    return self._json(200, r_texpack(st, q, self._body()))
                if url.path == "/api/heartbeat" and method == "POST":
                    st.presence.beat()
                    return self._json(200, {"ok": True})
                if url.path == "/api/bye" and method == "POST":
                    st.presence.bye()
                    return self._json(200, {"ok": True})
                if url.path == "/api/feedback" and method == "POST":
                    return self._feedback()
                fn = ROUTES.get((method, url.path))
                if fn is None:
                    if url.path.startswith("/api/"):
                        raise ApiError(404, f"no route {method} {url.path}")
                    return self._static(url.path)
                body = {}
                if method == "POST":
                    raw = self._body() or b"{}"
                    try:
                        body = json.loads(raw.decode("utf-8") or "{}")
                    except (UnicodeDecodeError, json.JSONDecodeError) as e:
                        raise ApiError(400, f"bad JSON: {e}")
                self._json(200, fn(st, q, body))
            except ApiError as e:
                self._json(e.status, {"error": str(e), **e.extra})
            except (ValueError, KeyError, project.ProjectError) as e:
                self._json(400, {"error": f"{type(e).__name__}: {e}"})
            except ConnectionError:
                return  # the page aborted the request (a superseded preview build): nobody is listening
            except Exception as e:  # noqa: BLE001 - report, keep serving
                traceback.print_exc()
                try:
                    self._json(500, {"error": f"{type(e).__name__}: {e}"})
                except ConnectionError:
                    pass

        def _feedback(self):
            try:
                form = json.loads(self._body().decode("utf-8") or "{}")
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                raise ApiError(400, f"bad JSON: {e}")
            if not isinstance(form, dict):
                raise ApiError(400, "bad JSON: expected an object")
            try:
                return self._json(201, feedback.send(form))
            except feedback.FeedbackError as e:
                return self._json(e.status, {"error": e.code, "detail": e.detail, "retry_after": e.retry_after})

        def _body(self) -> bytes:
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = -1
            if n < 0 or n > MAX_BODY:
                self.close_connection = True  # the unread body would garble the next request
                raise ApiError(413, f"request too large (limit {MAX_BODY} bytes)")
            return self.rfile.read(n) if n else b""

        def _thumb(self, q):
            with st.thumb_slots:
                try:
                    data = thumbnail(st, q)
                except ApiError:
                    raise
                except Exception as e:  # noqa: BLE001 - a broken project still gets a (blank) picture
                    if not isinstance(e, (ValueError, KeyError, project.ProjectError)):
                        traceback.print_exc()
                    msg = " ".join(f"{type(e).__name__}: {e}".split())[:300]
                    return self._send(200, EMPTY_PNG, "image/png", {
                        "X-Treegen-Error": msg.encode("ascii", "replace").decode("ascii")})
            self._send(200, data, "image/png", {"Cache-Control": "private, max-age=3600"})

        def _file(self, p: Path):
            if not p.is_file():
                raise ApiError(404, "not a file")
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            self._send(200, p.read_bytes(), ctype)

        def _static(self, path: str):
            if not WEB_DIST.is_dir():
                msg = b"web/dist is missing: run 'npm install' and 'npm run build' in web/ (or 'npm run dev')."
                return self._send(503, msg, "text/plain; charset=utf-8")
            rel = path.lstrip("/") or "index.html"
            p = (WEB_DIST / rel).resolve()
            if WEB_DIST.resolve() not in p.parents or not p.is_file():
                p = WEB_DIST / "index.html"  # single-page app
            ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
            if p.suffix == ".js":
                ctype = "text/javascript"
            self._send(200, p.read_bytes(), ctype)

        def do_GET(self):
            self._handle("GET")

        def do_HEAD(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

    return Handler


def make_server(host: str = "127.0.0.1", port: int = 8770, root: str = ".", library: str | None = None,
                config_dir: str | None = None) -> ThreadingHTTPServer:
    """``library``: the folder for saved trees and exports (default: the saved setting, else
    ``<Documents>/AskrGarden``). ``config_dir``: where ``settings.json`` is kept."""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("askrgarden-cli serve binds to 127.0.0.1 only (local, single user)")
    state = State(root, library, config_dir)
    from . import interop

    interop.register_self(state.library)  # the other Forge apps find this one (treegen/interop.py)
    srv = ThreadingHTTPServer((host, port), make_handler(state))
    srv.state = state
    srv.daemon_threads = True
    return srv


def find_app_browser() -> str | None:
    """Microsoft Edge or Chrome/Chromium for a chromeless ``--app=<url>`` window; None when none is installed."""
    candidates: list[str] = []
    if sys.platform == "win32":
        for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                candidates += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                               os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        for app in ("Microsoft Edge", "Google Chrome", "Chromium"):
            for base in ("/Applications", os.path.expanduser("~/Applications")):
                candidates.append(f"{base}/{app}.app/Contents/MacOS/{app}")
    for c in candidates:
        if os.path.isfile(c):
            return c
    for name in ("msedge", "microsoft-edge", "chrome", "google-chrome", "google-chrome-stable", "chromium",
                 "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def open_editor(url: str, app: bool = False) -> str:
    """Open the editor: an app window (``--app``) when Edge/Chrome is found, else the default browser.

    Returns ``"app"`` or ``"browser"``. Never installs anything.
    """
    if app:
        exe = find_app_browser()
        if exe:
            try:
                subprocess.Popen([exe, f"--app={url}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return "app"
            except OSError:
                pass
    webbrowser.open(url)
    return "browser"


def project_url(url: str, path: str | None) -> str:
    """The editor's address that opens a project file; ``url`` itself without one, or when it is not a file."""
    from urllib.parse import quote

    if not path or not os.path.isfile(path):
        return url
    return f"{url}?project={quote(Path(path).resolve().as_posix())}"


def running_instance(port: int) -> str | None:
    """The URL of an AskrGarden editor already answering on this port, else None."""
    import urllib.request

    url = f"http://127.0.0.1:{port}/"
    try:
        with urllib.request.urlopen(url + "api/settings", timeout=2) as response:  # noqa: S310 - local
            return url if json.loads(response.read()).get("name") == APP_NAME else None
    except (OSError, ValueError, AttributeError):
        return None


def watch_presence(srv: ThreadingHTTPServer, period_s: float = 5.0, **limits) -> threading.Thread:
    """Stops the server once its page is gone (``Presence.gone``); runs in a daemon thread."""

    def loop():
        while not srv.state.presence.gone(**limits):
            time.sleep(period_s)
        srv.shutdown()

    thread = threading.Thread(target=loop, name="presence", daemon=True)
    thread.start()
    return thread


def serve(host: str = "127.0.0.1", port: int = 8770, root: str = ".", open_browser: bool = False,
          app: bool = False, library: str | None = None, exit_when_closed: bool = False,
          open_project: str | None = None) -> None:
    """Runs the editor. ``exit_when_closed`` (the desktop program): stop when the editor window is closed.
    ``open_project``: the file the window shows first."""
    srv = make_server(host, port, root, library)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    stop = "close the window to stop" if exit_when_closed else "Ctrl+C to stop"
    print(f"{APP_NAME} editor on {url}  (app folder: {Path(root).resolve()}; trees are saved in "
          f"{srv.state.library})  {stop}", flush=True)
    if open_browser or app:
        threading.Timer(0.5, open_editor, args=(project_url(url, open_project), app)).start()
    if exit_when_closed:
        watch_presence(srv)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
