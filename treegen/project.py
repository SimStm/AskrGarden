"""Native format ``.askrgarden`` (JSON; ``.treegen.json`` up to version 1.5): load, save (canonical bytes), shell
validation and migrations.

See knowledge/product/file-format.md and knowledge/rules/file-format.md.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import os
import threading
from pathlib import Path
from typing import Any, Callable

from . import __version__, params

FORMAT = "treegen"
SCHEMA_VERSION = 1
EXT = ".askrgarden"  # the extension of a new project file
OLD_EXT = ".treegen.json"  # up to 1.5: the same document, still read and written in place
TOP_KEYS = ("format", "schema_version", "generator", "preview", "name", "units", "up_axis", "seed", "graph", "export", "editor")

# migrations[n] turns a version-n document into version n+1 (pure functions)
MIGRATIONS: dict[int, Callable[[dict], dict]] = {}


_WRITING = threading.RLock()  # a picture added after a save never overwrites a newer save


class ProjectError(Exception):
    pass


def is_project_file(name: str | os.PathLike) -> bool:
    """Whether a file name is a project's: the current extension or the one of older versions."""
    return str(name).lower().endswith((EXT, OLD_EXT))


def stem(name: str | os.PathLike) -> str:
    """The file name without its folder and its project extension (or its only extension)."""
    base = os.path.basename(str(name).replace("\\", "/"))
    for ext in (EXT, OLD_EXT):
        if base.lower().endswith(ext):
            return base[: -len(ext)]
    return os.path.splitext(base)[0]


def migrate(doc: dict) -> dict:
    version = doc.get("schema_version")
    if not isinstance(version, int):
        raise ProjectError("schema_version must be an integer")
    if version > SCHEMA_VERSION:
        raise ProjectError(f"this file has schema_version {version}; this treegen reads up to {SCHEMA_VERSION}. "
                           "Update treegen to open it.")
    doc = params.json_copy(doc)
    while doc["schema_version"] < SCHEMA_VERSION:
        step = MIGRATIONS[doc["schema_version"]]
        doc = step(doc)
    return doc


def loads(text: str) -> dict:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise ProjectError(f"not valid JSON: {e}") from e
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise ProjectError("not a treegen project (missing \"format\": \"treegen\")")
    doc.pop("preview", None)  # a picture of the tree, not part of it: see the picture section below
    return migrate(doc)


def load(path: str | os.PathLike) -> dict:
    return loads(Path(path).read_text(encoding="utf-8"))


# ---- canonical output --------------------------------------------------------------------------------------------


def _round(x: Any) -> Any:
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, float):
        if not math.isfinite(x):
            raise ProjectError("numbers must be finite")
        return float(f"{x:.6g}")
    if isinstance(x, list):
        return [_round(v) for v in x]
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    return x


def _sorted(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _sorted(x[k]) for k in sorted(x)}
    if isinstance(x, list):
        return [_sorted(v) for v in x]
    return x


def canonical(doc: dict) -> dict:
    """Key order and rounding of the saved file."""
    out: dict = {}
    for k in TOP_KEYS:
        if k in doc:
            out[k] = doc[k]
    for k in sorted(set(doc) - set(TOP_KEYS)):
        out[k] = doc[k]
    out["generator"] = f"treegen {__version__}"
    g = doc.get("graph", {})
    out["graph"] = {
        "nodes": [
            {"id": n.get("id"), "type": n.get("type"), "params": _sorted(_round(n.get("params", {})))}
            | {k: _sorted(n[k]) for k in sorted(n) if k not in ("id", "type", "params")}
            for n in g.get("nodes", [])
        ],
        "edges": [{"from": e.get("from"), "to": e.get("to")} for e in g.get("edges", [])],
    }
    for k in ("export", "editor"):
        if k in doc:
            out[k] = _sorted(_round(doc[k]))
    return out


def dumps(doc: dict) -> str:
    return json.dumps(canonical(doc), indent=2, ensure_ascii=False) + "\n"


def absolute_paths(doc: dict) -> list[str]:
    """Param paths that are absolute (refused on save)."""
    found: list[str] = []

    def walk(x: Any, where: str) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("path", "pbrgen_manifest") and isinstance(v, str) and v:
                    if os.path.isabs(v) or v.startswith("/") or (len(v) > 1 and v[1] == ":"):
                        found.append(f"{where}.{k}")
                walk(v, f"{where}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{where}[{i}]")

    for i, n in enumerate(doc.get("graph", {}).get("nodes", [])):
        walk(n.get("params", {}), f"graph.nodes[{i}].params")
    return found


# ---- the picture kept in the file --------------------------------------------------------------------------------
# ``preview`` = {"of": content key, "view": PNG in base64}, near the start of the file so a file manager finds it without
# reading the graph. ``loads`` leaves it out, so documents in memory, the API and MCP answers never carry it.


UNSEEN = ("wind", "bones")  # groups of params that never change the picture


def content_key(doc: dict) -> str:
    """Changes when the tree may look different: everything but the picture, the editor layout and the app version."""
    from .nodes.base import REGISTRY

    kept = {k: v for k, v in canonical(doc).items() if k not in ("preview", "editor", "generator")}
    for n in kept["graph"]["nodes"]:  # a value left at its default says nothing: a new param keeps the old pictures
        spec = REGISTRY.get(n["type"])
        usual = {p.name: _round(p.default) for p in spec.params if p.group not in UNSEEN} if spec else None
        if usual is not None:
            n["params"] = {k: v for k, v in n["params"].items() if k in usual and v != usual[k]}
    return hashlib.sha256(json.dumps(kept, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _preview_of(path: str | os.PathLike) -> dict | None:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    block = raw.get("preview") if isinstance(raw, dict) else None
    return block if isinstance(block, dict) and isinstance(block.get("view"), str) else None


def picture(path: str | os.PathLike, doc: dict | None = None) -> bytes | None:
    """The PNG kept in a project file. With ``doc`` (the file's document) only when it still shows that tree."""
    block = _preview_of(path)
    if block is None or (doc is not None and block.get("of") != content_key(doc)):
        return None
    try:
        data = base64.b64decode(block["view"], validate=True)
    except ValueError:
        return None
    return data if data.startswith(b"\x89PNG") else None


def set_picture(path: str | os.PathLike, doc: dict, png: bytes) -> bool:
    """Add the picture of ``doc`` to its file. False when the file holds another tree by now (saved again meanwhile).
    The modified time stays: the tree did not change."""
    path = Path(path)
    with _WRITING:
        stat = path.stat()
        now = load(path)
        if content_key(now) != content_key(doc):
            return False
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            tmp.write_text(_with_preview(now, _block(now, png)), encoding="utf-8", newline="\n")
            os.utime(tmp, ns=(stat.st_atime_ns, stat.st_mtime_ns))
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    return True


def _block(doc: dict, png: bytes) -> dict:
    return {"of": content_key(doc), "view": base64.b64encode(png).decode("ascii")}


def _with_preview(doc: dict, block: dict | None) -> str:
    doc = {k: v for k, v in doc.items() if k != "preview"}
    return dumps({**doc, "preview": block} if block else doc)


def save(doc: dict, path: str | os.PathLike, png: bytes | None = None) -> None:
    """Write the project. ``png`` is its picture; without one, the picture already in the file stays (``picture`` tells
    whether it is still current) until a new one is drawn."""
    bad = absolute_paths(doc)
    if bad:
        raise ProjectError("absolute paths are not allowed (use paths relative to the project file): " + ", ".join(bad))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with _WRITING:
        text = _with_preview(doc, _block(doc, png) if png else _preview_of(path))
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)


# ---- shell validation (mirrors treegen/schema/project.schema.json) ----------------------------------------------


def validate_shell(doc: Any) -> list[dict]:
    issues: list[dict] = []

    def bad(path: str, msg: str) -> None:
        issues.append({"node": None, "path": path, "message": msg})

    if not isinstance(doc, dict):
        bad("", "the document must be a JSON object")
        return issues
    if doc.get("format") != FORMAT:
        bad("format", "must be \"treegen\"")
    if not isinstance(doc.get("schema_version"), int) or isinstance(doc.get("schema_version"), bool):
        bad("schema_version", "must be an integer")
    if "name" in doc and not isinstance(doc["name"], str):
        bad("name", "must be a string")
    if doc.get("units", "meters") != "meters":
        bad("units", "must be \"meters\"")
    if doc.get("up_axis", "+Y") != "+Y":
        bad("up_axis", "must be \"+Y\"")
    seed = doc.get("seed", 0)
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        bad("seed", "must be an integer >= 0")
    g = doc.get("graph")
    if not isinstance(g, dict):
        bad("graph", "must be an object with nodes and edges")
        return issues
    if not isinstance(g.get("nodes"), list):
        bad("graph.nodes", "must be a list")
    else:
        for i, n in enumerate(g["nodes"]):
            if not isinstance(n, dict):
                bad(f"graph.nodes[{i}]", "must be an object")
                continue
            for k in ("id", "type"):
                if not isinstance(n.get(k), str):
                    bad(f"graph.nodes[{i}].{k}", "must be a string")
            if "params" in n and not isinstance(n["params"], dict):
                bad(f"graph.nodes[{i}].params", "must be an object")
    if not isinstance(g.get("edges", []), list):
        bad("graph.edges", "must be a list")
    for k in ("export", "editor"):
        if k in doc and not isinstance(doc[k], dict):
            bad(k, "must be an object")
    return issues


def new_document(name: str, seed: int, nodes: list[dict], edges: list[dict], editor: dict | None = None,
                 export: dict | None = None, layout: str | None = None) -> dict:
    """A new document. ``layout`` is a key of ``treegen/layouts.json``: tidy editor positions for that document."""
    doc = {
        "format": FORMAT,
        "schema_version": SCHEMA_VERSION,
        "generator": f"treegen {__version__}",
        "name": name,
        "units": "meters",
        "up_axis": "+Y",
        "seed": seed,
        "graph": {"nodes": nodes, "edges": edges},
        "export": export or {"default_format": "glb"},
        "editor": editor or {"positions": {}, "viewport": {"x": 0, "y": 0, "zoom": 1}},
    }
    if layout:
        from . import layouts

        layouts.apply(doc, layout)
    return doc
