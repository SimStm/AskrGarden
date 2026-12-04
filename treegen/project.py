"""Native format ``.treegen.json``: load, save (canonical bytes), shell validation and migrations.

See knowledge/product/file-format.md and knowledge/rules/file-format.md.
"""

from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path
from typing import Any, Callable

from . import __version__

FORMAT = "treegen"
SCHEMA_VERSION = 1
TOP_KEYS = ("format", "schema_version", "generator", "name", "units", "up_axis", "seed", "graph", "export", "editor")

# migrations[n] turns a version-n document into version n+1 (pure functions)
MIGRATIONS: dict[int, Callable[[dict], dict]] = {}


class ProjectError(Exception):
    pass


def migrate(doc: dict) -> dict:
    version = doc.get("schema_version")
    if not isinstance(version, int):
        raise ProjectError("schema_version must be an integer")
    if version > SCHEMA_VERSION:
        raise ProjectError(f"this file has schema_version {version}; this treegen reads up to {SCHEMA_VERSION}. "
                           "Update treegen to open it.")
    doc = copy.deepcopy(doc)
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


def save(doc: dict, path: str | os.PathLike) -> None:
    bad = absolute_paths(doc)
    if bad:
        raise ProjectError("absolute paths are not allowed (use paths relative to the project file): " + ", ".join(bad))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(dumps(doc))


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
