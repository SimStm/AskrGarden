"""Local editor server (standard library only). Binds to 127.0.0.1; single user, no accounts.

Every route goes through ``treegen.api`` (knowledge/rules/one-pipeline.md). Contract: knowledge/product/web-editor.md.
Files are read and written only under the working folder (``root``); requests whose Host is not local are refused
(protection against DNS rebinding from a web page).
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
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import api, project

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
SKIP_DIRS = {".git", ".venv", ".cache", "node_modules", "__pycache__", "dist"}
GALLERY_SKIP = SKIP_DIRS | {".trash", "out"}
MAX_BODY = 64 * 1024 * 1024
PROJECT_EXT = ".treegen.json"
UPLOAD_EXTS = {"texture": (".png",), "mesh": (".glb", ".gltf", ".obj", ".fbx"), "manifest": (".json",)}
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


class State:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.lock = threading.Lock()  # the graph cache is not thread-safe: one build at a time
        self.thumb_slots = threading.Semaphore(2)  # thumbnails use a private cache; cap parallel renders
        self.blobs: OrderedDict[str, tuple[bytes, str]] = OrderedDict()  # preview GLBs and impostor atlases

    # ---- paths ---------------------------------------------------------------------------------------------------

    def resolve(self, rel: str | None, must_exist: bool = True) -> Path:
        if not rel:
            raise ApiError(400, "missing path")
        p = (self.root / rel).resolve() if not os.path.isabs(rel) else Path(rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise ApiError(403, f"path outside the working folder: {rel}")
        if must_exist and not p.exists():
            raise ApiError(404, f"not found: {rel}")
        return p

    def rel(self, p: Path | str) -> str:
        return os.path.relpath(Path(p).resolve(), self.root).replace("\\", "/")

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
            "categories": api.preset_categories()}


def r_new(st, q, body):
    return {"doc": api.new_project(body.get("preset", "broadleaf"), body.get("name"))}


def r_projects(st, q, body):
    found = []
    for dirpath, dirnames, filenames in os.walk(st.root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for f in sorted(filenames):
            if f.endswith(".treegen.json"):
                found.append(st.rel(os.path.join(dirpath, f)))
        if len(found) > 500:
            break
    return {"projects": found}


def _project_card(st, path: Path) -> dict:
    rel = st.rel(path)
    stat = path.stat()
    card = {"path": rel, "name": path.name[: -len(PROJECT_EXT)], "file": path.name,
            "folder": rel.rsplit("/", 1)[0] if "/" in rel else "", "species": "", "modified": stat.st_mtime,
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
    for dirpath, dirnames, filenames in os.walk(st.root):
        dirnames[:] = sorted(d for d in dirnames if d not in GALLERY_SKIP)
        here = st.rel(dirpath)
        here = "" if here == "." else here
        found = [f for f in sorted(filenames) if f.endswith(PROJECT_EXT)]
        for f in found:
            projects.append(_project_card(st, Path(dirpath) / f))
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
    return {"root": str(st.root), "folders": sorted(folders), "projects": projects}


def _thumb_size(q) -> int:
    try:
        size = int(q.get("size") or 256)
    except ValueError:
        raise ApiError(400, "size must be an integer (64-512)")
    return min(512, max(64, size))


def thumbnail(st, q) -> bytes:
    """PNG bytes of a project's or a preset's thumbnail, from the disk cache when the source is unchanged."""
    size = _thumb_size(q)
    if q.get("preset"):
        name = q["preset"]
        if name not in api.presets():
            raise ApiError(404, f"unknown preset {name!r}")
        doc = api.new_project(name)
        source = json.dumps(doc, sort_keys=True).encode("utf-8")
        base_dir = str(st.root)
    else:
        path = st.resolve(q.get("path"))
        if not path.is_file():
            raise ApiError(404, "not a file")
        source = path.read_bytes()
        doc = None
        base_dir = str(path.parent)
    key = hashlib.sha256(source + f"\n{size}\n{api.version()}".encode("utf-8")).hexdigest()
    cached = st.root / ".cache" / "thumbs" / f"{key}.png"
    if cached.is_file():
        return cached.read_bytes()
    if doc is None:
        try:
            doc = project.loads(source.decode("utf-8"))
        except UnicodeDecodeError as e:
            raise project.ProjectError(f"not UTF-8 text: {e}")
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
        raise ApiError(400, "kind must be texture, mesh or manifest")
    name = safe_name(q.get("name") or "")
    if not name or not name.lower().endswith(UPLOAD_EXTS[kind]):
        raise ApiError(400, f"a {kind} upload must be a {' / '.join(UPLOAD_EXTS[kind])} file name")
    if kind == "texture" and not data.startswith(PNG_SIGNATURE):
        raise ApiError(400, "not a PNG file (textures are uploaded as PNG)")
    if not data:
        raise ApiError(400, "empty upload")
    base = st.project_dir(q.get("project")) if q.get("project") else st.root  # "path" is relative to this
    folder = (base if q.get("project") else base / "uploads") / ("meshes" if kind == "mesh" else "textures")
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


def _check_project_path(rel: str, field: str) -> None:
    if not isinstance(rel, str) or not rel.endswith(PROJECT_EXT):
        raise ApiError(400, f"{field} must be a {PROJECT_EXT} file")


def _place_project(st, src: Path, dst: Path, keep_source: bool) -> int:
    """Write ``src`` at ``dst`` (copy or move), rewriting relative file references when the folder changes."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    rewritten = 0
    doc = None
    if src.parent != dst.parent:
        try:
            doc, rewritten = api.rebase_paths(project.load(src), str(src.parent), str(dst.parent))
        except (OSError, UnicodeDecodeError, project.ProjectError):
            doc = None  # unreadable: moved as is
    if doc is not None and rewritten:
        project.save(doc, dst)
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
        if p == st.root:
            raise ApiError(400, "missing folder name")
        for part in Path(st.rel(p)).parts:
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
        trash = st.root / ".trash"
        trash.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest = trash / f"{stamp}_{src.name}"
        n = 2
        while dest.exists():
            dest = trash / f"{stamp}_{n}_{src.name}"
            n += 1
        os.replace(src, dest)
        return {"ok": True, "path": st.rel(dest), "trashed": st.rel(dest), "from": st.rel(src)}
    to = body.get("to") or ""
    _check_project_path(to, "to")
    dst = st.resolve(to, must_exist=False)
    if dst.exists():
        raise ApiError(409, f"already exists: {st.rel(dst)}")
    rewritten = _place_project(st, src, dst, keep_source=(op == "duplicate"))
    return {"ok": True, "path": st.rel(dst), "from": st.rel(src), "rewritten_paths": rewritten}


def r_files(st, q, body):
    """Files for the pickers (textures, manifests, meshes), relative to the project folder when one is given."""
    exts = tuple(e.strip().lower() for e in (q.get("ext") or ".png,.jpg,.jpeg").split(","))
    base = Path(st.base_dir(q.get("project")))
    found = []
    for dirpath, dirnames, filenames in os.walk(st.root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for f in sorted(filenames):
            if f.lower().endswith(exts):
                found.append(os.path.relpath(os.path.join(dirpath, f), base).replace("\\", "/"))
        if len(found) > 2000:
            break
    return {"files": found, "base": st.rel(base) or "."}


def r_project_get(st, q, body):
    path = st.resolve(q.get("path"))
    try:
        doc = project.load(path)
    except project.ProjectError as e:
        raise ApiError(400, str(e))
    return {"path": st.rel(path), "doc": doc}


def r_project_save(st, q, body):
    rel = body.get("path") or ""
    if not rel.endswith(".treegen.json"):
        raise ApiError(400, "a project file name ends with .treegen.json")
    path = st.resolve(rel, must_exist=False)
    check = api.validate(body.get("doc"))
    if not check["ok"]:
        raise ApiError(400, "the document has errors", {"errors": check["errors"]})
    doc = project.migrate(body["doc"])
    # "Save as" into another folder: relative file references keep pointing to the same files. ``from`` is the
    # project file the document was opened from (absent or null: never saved, references are relative to the root).
    old_dir = st.project_dir(body["from"]) if body.get("from") else st.root
    rewritten = 0
    if "from" in body and old_dir != path.parent:
        doc, rewritten = api.rebase_paths(doc, str(old_dir), str(path.parent))
    try:
        project.save(doc, path)
    except project.ProjectError as e:
        raise ApiError(400, str(e))
    out = {"path": st.rel(path), "saved": True, "rewritten": rewritten}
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
    with st.lock:
        data, info = api.build_preview_glb(project.migrate(doc), base_dir=st.base_dir(body.get("path")),
                                           lod=int(body.get("lod", 0)))
    info["glb"] = st.keep(data)
    info["bytes"] = len(data)
    info["ok"] = True
    info["server_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return info


def r_impostor(st, q, body):
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        return {"ok": False, "errors": check["errors"]}
    t0 = time.perf_counter()
    with st.lock:
        files, meta = api.build_impostor_preview(project.migrate(doc), base_dir=st.base_dir(body.get("path")))
    ids = {name: st.keep(data, "image/png") for name, data in files.items()}
    return {"ok": True, "metadata": meta, "base_color": ids[meta["base_color"]],
            "normal_depth": ids[meta["normal_depth"]], "server_ms": round((time.perf_counter() - t0) * 1000, 1)}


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


def r_export(st, q, body):
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        raise ApiError(400, "the document has errors", {"errors": check["errors"]})
    doc = project.migrate(doc)
    fmts = body.get("formats") or [doc.get("export", {}).get("default_format", "glb")]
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
    fbx_via = body.get("fbx_via", "native")
    if delivery == "folder":
        out = st.resolve(body.get("out_dir") or f"out/exports/{name}", must_exist=False)
        with st.lock:
            info = api.export(doc, fmts, str(out), base_dir=base_dir, fbx_via=fbx_via, textures=textures)
        return {"delivery": "folder", "out_dir": st.rel(out), "files": [st.rel(f) for f in info["files"]],
                "warnings": info.get("warnings", [])}
    tmp_root = st.root / ".cache" / "tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="export_", dir=tmp_root))
    try:
        with st.lock:
            info = api.export(doc, fmts, str(tmp), base_dir=base_dir, fbx_via=fbx_via, textures=textures)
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
    return {"delivery": "download", "download": st.keep(data, ctype), "filename": filename, "bytes": len(data),
            "files": files, "warnings": info.get("warnings", [])}


def r_import(st, q, body):
    base = st.base_dir(body.get("project"))
    rel = body.get("path") or ""
    path = st.resolve(os.path.relpath(os.path.join(base, rel), st.root) if not os.path.isabs(rel) else rel)
    if path.name.endswith("_manifest.json") or body.get("kind") == "manifest":
        return {"kind": "manifest", **api.import_manifest_info(str(path), base)}
    info = api.import_mesh_info(str(path))
    info["path"] = os.path.relpath(path, base).replace("\\", "/")
    return {"kind": "mesh", **info}


ROUTES = {
    ("GET", "/api/nodes"): r_nodes,
    ("GET", "/api/presets"): r_presets,
    ("POST", "/api/new"): r_new,
    ("GET", "/api/projects"): r_projects,
    ("GET", "/api/files"): r_files,
    ("GET", "/api/project"): r_project_get,
    ("POST", "/api/project"): r_project_save,
    ("POST", "/api/validate"): r_validate,
    ("POST", "/api/build"): r_build,
    ("POST", "/api/impostor"): r_impostor,
    ("POST", "/api/export"): r_export,
    ("POST", "/api/import"): r_import,
    ("GET", "/api/gallery"): r_gallery,
    ("POST", "/api/fs"): r_fs,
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
            return host in LOCAL_HOSTS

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
                    if rel and q.get("project") and not os.path.isabs(rel):
                        rel = os.path.join(st.base_dir(q["project"]), rel)
                    return self._file(st.resolve(rel))
                if url.path == "/api/thumb" and method == "GET":
                    return self._thumb(q)
                if url.path == "/api/upload" and method == "POST":
                    return self._json(200, r_upload(st, q, self._body()))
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
            except Exception as e:  # noqa: BLE001 - report, keep serving
                traceback.print_exc()
                self._json(500, {"error": f"{type(e).__name__}: {e}"})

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


def make_server(host: str = "127.0.0.1", port: int = 8770, root: str = ".") -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("treegen serve binds to 127.0.0.1 only (local, single user)")
    srv = ThreadingHTTPServer((host, port), make_handler(State(root)))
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


def serve(host: str = "127.0.0.1", port: int = 8770, root: str = ".", open_browser: bool = False,
          app: bool = False) -> None:
    srv = make_server(host, port, root)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"treegen editor on {url}  (working folder: {Path(root).resolve()})  Ctrl+C to stop", flush=True)
    if open_browser or app:
        threading.Timer(0.5, open_editor, args=(url, app)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
