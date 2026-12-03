"""Local editor server (standard library only). Binds to 127.0.0.1; single user, no accounts.

Every route goes through ``treegen.api`` (knowledge/rules/one-pipeline.md). Contract: knowledge/product/web-editor.md.
Files are read and written only under the working folder (``root``); requests whose Host is not local are refused
(protection against DNS rebinding from a web page).
"""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import threading
import time
import traceback
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import api, project

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}
SKIP_DIRS = {".git", ".venv", ".cache", "node_modules", "__pycache__", "dist"}
MAX_BODY = 64 * 1024 * 1024


class ApiError(Exception):
    def __init__(self, status: int, message: str, extra: dict | None = None):
        super().__init__(message)
        self.status = status
        self.extra = extra or {}


class State:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.lock = threading.Lock()  # the graph cache is not thread-safe: one build at a time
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
    return {"presets": api.presets(), "version": api.version(), "root": str(st.root)}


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
    try:
        project.save(project.migrate(body["doc"]), path)
    except project.ProjectError as e:
        raise ApiError(400, str(e))
    return {"path": st.rel(path), "saved": True}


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


def r_export(st, q, body):
    doc = body.get("doc")
    check = api.validate(doc)
    if not check["ok"]:
        raise ApiError(400, "the document has errors", {"errors": check["errors"]})
    doc = project.migrate(doc)
    fmts = body.get("formats") or [doc.get("export", {}).get("default_format", "glb")]
    name = "".join(c if c.isalnum() or c in "-_" else "_" for c in (doc.get("name") or "tree")).lower()
    out = st.resolve(body.get("out_dir") or f"out/exports/{name}", must_exist=False)
    with st.lock:
        info = api.export(doc, fmts, str(out), base_dir=st.base_dir(body.get("path")),
                          fbx_via=body.get("fbx_via", "native"))
    return {"out_dir": st.rel(out), "files": [st.rel(f) for f in info["files"]], "warnings": info.get("warnings", [])}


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
}


def make_handler(st: State):
    class Handler(BaseHTTPRequestHandler):
        server_version = "treegen"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quiet: one line per error only
            if args and str(args[1] if len(args) > 1 else "").startswith(("4", "5")):
                super().log_message(fmt, *args)

        def _send(self, status: int, data: bytes, ctype: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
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
                    return self._send(200, *blob)
                if url.path == "/api/file" and method == "GET":
                    return self._file(st.resolve(q.get("path")))
                fn = ROUTES.get((method, url.path))
                if fn is None:
                    if url.path.startswith("/api/"):
                        raise ApiError(404, f"no route {method} {url.path}")
                    return self._static(url.path)
                body = {}
                if method == "POST":
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > MAX_BODY:
                        raise ApiError(413, "request too large")
                    raw = self.rfile.read(n) if n else b"{}"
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


def serve(host: str = "127.0.0.1", port: int = 8770, root: str = ".", open_browser: bool = False) -> None:
    srv = make_server(host, port, root)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"treegen editor on {url}  (working folder: {Path(root).resolve()})  Ctrl+C to stop", flush=True)
    if open_browser:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
