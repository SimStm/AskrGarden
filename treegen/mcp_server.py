"""MCP server (stdio): lets AI agents build, edit, preview and export trees. ``askrgarden-cli mcp``.

Standard library only (no ``mcp`` SDK). A thin wrapper over ``treegen.api`` and the helpers the CLI uses: it holds no
geometry code and no state between calls (every tool takes the project file path and reads / writes the file), so the
same document gives the same bytes as ``askrgarden-cli export``. Contract and tool reference:
``knowledge/product/mcp-server.md``.

Protocol. Followed: the Model Context Protocol specification, revision **2026-07-28** (read online on 2026-12-04:
https://modelcontextprotocol.io/specification/2026-07-28), the "modern" era without a handshake. Every request carries
``_meta["io.modelcontextprotocol/protocolVersion"]``; ``server/discover`` reports versions, capabilities and identity;
an unknown version gets ``UnsupportedProtocolVersionError`` (-32022) listing what is supported; results carry
``resultType: "complete"`` and the server identity in ``_meta``. The server is also *dual-era*: a client that opens
with ``initialize`` (revisions 2025-11-25, 2025-06-18, 2025-03-26 and 2024-11-05) is served the legacy way: the
requested version is echoed when we support it, else the newest legacy one (2025-11-25) is offered, and results
carry no ``resultType``. Transport: stdio, one JSON-RPC 2.0 message per line (UTF-8, no embedded newlines) on
stdin / stdout; everything else (logs, stray prints) goes to stderr; the process ends when stdin closes.

Features: tools (with ``inputSchema``, ``outputSchema``, ``structuredContent`` and annotations), resources (and one
resource template), prompts. Not implemented, by design: subscriptions, progress, cancellation, logging
notifications, multi round-trip input (every request is answered at once, one request at a time).

File safety. Tools read and write only inside *allowed roots*: the working folder (``--root``), the user library
folder (as ``askrgarden-cli serve`` resolves it, or ``--library``) and every ``--allow DIR``; the ``samples`` folder that
ships with treegen is readable only. A path outside the roots is refused with an actionable message, and so is a
project whose texture, manifest or mesh references point outside them. No network access of any kind.
"""

from __future__ import annotations

import base64
import copy
import difflib
import json
import os
import re
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import __version__, api, project, texpack
from .variants import CLASSES as VARIANT_CLASSES

MODERN_VERSION = "2026-07-28"
LEGACY_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SUPPORTED_VERSIONS = (MODERN_VERSION, *LEGACY_VERSIONS)
KEY_VERSION = "io.modelcontextprotocol/protocolVersion"
KEY_SERVER_INFO = "io.modelcontextprotocol/serverInfo"
SERVER_INFO = {"name": "treegen", "title": "AskrGarden treegen", "version": __version__}
ERR_PARSE, ERR_REQUEST, ERR_METHOD, ERR_PARAMS, ERR_INTERNAL = -32700, -32600, -32601, -32602, -32603
ERR_UNSUPPORTED_VERSION = -32022
PROJECT_SUFFIX = project.EXT
SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"
SCHEMA_FILE = Path(__file__).resolve().parent / "schema" / "project.schema.json"
SKIP_DIRS = {".git", ".venv", ".cache", "node_modules", "__pycache__", "dist", ".trash", "out", "textures", "exports",
             "layouts", "thumbnails"}

INSTRUCTIONS = """\
AskrGarden treegen builds 3D trees, bushes and grass for game engines from a node graph saved as a .askrgarden file (JSON; older
files end in .treegen.json and work the same).
Units are meters, axes right-handed with +Y up, trees grow from the origin. Same file = same bytes (deterministic).

Typical workflow:
1. list_presets (species and base trees) -> new_project(path, preset). Or list_samples / list_library, then
   save_project(path, copy_from=...) to start from a textured sample. Textured species live in the samples folder.
2. Learn the nodes: list_nodes, then describe_node(type) for ports, parameters, ranges and help (en / pt).
3. Edit the file with explicit tools: set_params, add_node, connect, disconnect, remove_node, set_project_settings.
   apply_patch (JSON Patch) is the generic fallback. Every edit saves the file and reports the validation issues.
   Useful params: tree_output.season with pbr_material.seasons (leaves by season), pbr_material.cutouts (leaf meshes that
   hug the picture), edits of trunk / branches (single stems by path), leaves.spacing and branches.clearance (pruning),
   tree_output.bones (skeleton for physics).
4. validate_project, then build_project (stats, warnings, triangles per LOD) and render_preview (PNG) to look at it.
5. export_project writes GLB / glTF / FBX / OBJ / USDA files, with textures, an optional atlas, vegetation cards and
   the impostor.

Paths: relative paths resolve against the workspace root; absolute paths must be inside an allowed folder (see
workspace_info). Texture and mesh paths stored in a project are relative to the project file.
"""


# ---- errors and results -------------------------------------------------------------------------------------------


class ToolError(Exception):
    """A tool execution error: reported to the model with ``isError: true`` so it can fix the call and retry."""


class RpcError(Exception):
    """A protocol error: reported as a JSON-RPC error response."""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


@dataclass
class Out:
    """What a tool handler returns: the structured result and extra content (images, resource links)."""

    data: dict
    content: list = field(default_factory=list)  # content blocks placed before the JSON text
    text: str | None = None  # replaces the default text (the JSON of ``data``)


def _log(msg: str) -> None:
    print(f"[treegen-mcp] {msg}", file=sys.stderr, flush=True)


# ---- allowed folders ----------------------------------------------------------------------------------------------


def _norm(p: Path | str) -> str:
    return os.path.normcase(os.path.abspath(str(p)))


def _inside(p: Path, folder: Path) -> bool:
    a, b = _norm(p), _norm(folder)
    try:
        return os.path.commonpath([a, b]) == b
    except ValueError:  # another drive
        return False


class Workspace:
    """The folders the tools may touch, and path resolution against them."""

    def __init__(self, root: str | os.PathLike = ".", library: str | os.PathLike | None = None,
                 allow: list | tuple = (), unrestricted: bool = False):
        self.root = Path(root).resolve()
        # ``unrestricted``: any path of this computer (``askrgarden-cli call``: a person or another Forge app at the
        # command line, like every other CLI command); the MCP server always confines the tools.
        self.unrestricted = unrestricted
        self.library = Path(library).resolve() if library else self._default_library()
        self.allow = [Path(a).resolve() for a in allow]
        self.writable: list[Path] = []
        for p in (self.root, self.library, *self.allow):
            if not any(_norm(p) == _norm(q) for q in self.writable):
                self.writable.append(p)
        self.samples = SAMPLES_DIR if SAMPLES_DIR.is_dir() else None
        self.readable = list(self.writable) + ([self.samples] if self.samples else [])

    def _default_library(self) -> Path:
        from . import server  # the user library as the editor resolves it (settings file, Documents/AskrGarden)

        return server.State(str(self.root)).library

    def pbrgen_path(self) -> str | None:
        """The PBRGenerator folder saved in the editor's settings (None: the environment variable or the sibling)."""
        from . import server

        return server.State(str(self.root)).pbrgen_path

    def roots_text(self) -> str:
        return ", ".join(p.as_posix() for p in self.writable)

    def resolve(self, raw: Any, *, write: bool = False, what: str = "path") -> Path:
        if not isinstance(raw, str) or not raw.strip():
            raise ToolError(f"{what}: a non-empty path string is required")
        p = Path(raw)
        p = (p if p.is_absolute() else self.root / p).resolve()
        roots = self.writable if write else self.readable
        if not self.unrestricted and not any(_inside(p, r) for r in roots):
            extra = ""
            if write and self.samples and _inside(p, self.samples):
                extra = " (the bundled samples folder is read-only: save a copy into the workspace with save_project)"
            raise ToolError(f"{what} {raw!r} is outside the allowed folders: {self.roots_text()}{extra}. Use a path "
                            "inside one of them (relative paths start at the workspace root), or ask the user to "
                            "restart the server with --allow DIR.")
        return p

    def rel(self, p: Path | str) -> str:
        """Display form: relative to the workspace root when inside it, else the full path (forward slashes)."""
        p = Path(p).resolve()
        if _inside(p, self.root):
            return os.path.relpath(p, self.root).replace("\\", "/")
        return p.as_posix()

    def project_path(self, raw: Any, *, write: bool = False, must_exist: bool = True) -> Path:
        p = self.resolve(raw, write=write, what="path")
        if not project.is_project_file(p.name):
            raise ToolError(f"{raw!r}: a project file name must end with {PROJECT_SUFFIX}")
        if must_exist and not p.is_file():
            raise ToolError(f"project not found: {raw!r} (looked for {p.as_posix()}). list_library, list_samples or "
                            "new_project can give you a file.")
        return p

    def check_refs(self, doc: dict, base_dir: Path) -> None:
        """Refuse a project whose file references (textures, manifests, meshes) resolve outside the readable roots."""
        from .bundle import _refs

        for params, key, kind in _refs(copy.deepcopy(doc)):
            rel = params[key] if kind == "path" else params[key]["path"]
            target = (base_dir / rel).resolve()
            if not self.unrestricted and not any(_inside(target, r) for r in self.readable):
                raise ToolError(f"the project references {rel!r} (param {key!r}), which resolves to "
                                f"{target.as_posix()}, outside the allowed folders: {self.roots_text()}. Move or copy "
                                "the file into an allowed folder and point the param at it.")


# ---- a small JSON Schema checker for tool arguments ----------------------------------------------------------------


def schema_problems(value: Any, schema: dict, path: str = "") -> list[str]:
    """Problems of ``value`` against the subset of JSON Schema our tool schemas use (type, enum, minimum, maximum,
    minLength, items, minItems, maxItems, required, properties, additionalProperties: false)."""
    types = schema.get("type")
    types = [types] if isinstance(types, str) else (types or [])
    where = path or "arguments"
    if types:
        py = {"string": str, "boolean": bool, "array": list, "object": dict, "null": type(None)}
        ok = False
        for t in types:
            if t == "number":
                ok = ok or (isinstance(value, (int, float)) and not isinstance(value, bool))
            elif t == "integer":
                ok = ok or (isinstance(value, int) and not isinstance(value, bool))
            elif isinstance(value, py[t]):
                ok = True
        if not ok:
            return [f"{where}: expected {' or '.join(types)}, got {type(value).__name__}"]
    out: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{where}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            out.append(f"{where}: {value} is below the minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            out.append(f"{where}: {value} is above the maximum {schema['maximum']}")
    if isinstance(value, str) and "minLength" in schema and len(value) < schema["minLength"]:
        out.append(f"{where}: must not be empty")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            out.append(f"{where}: needs at least {schema['minItems']} item(s)")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            out.append(f"{where}: allows at most {schema['maxItems']} item(s)")
        if "items" in schema:
            for i, v in enumerate(value):
                out += schema_problems(v, schema["items"], f"{path}[{i}]")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for r in schema.get("required", []):
            if r not in value:
                out.append(f"{(path + '.') if path else ''}{r}: required")
        for k, v in value.items():
            sub = f"{path}.{k}" if path else k
            if k in props:
                out += schema_problems(v, props[k], sub)
            elif schema.get("additionalProperties") is False:
                near = difflib.get_close_matches(k, list(props), n=1)
                out.append(f"{sub}: unknown property" + (f" (did you mean {near[0]!r}?)" if near else
                                                         f"; allowed: {sorted(props)}"))
    return out


# ---- schema building helpers ---------------------------------------------------------------------------------------


def _s(desc: str, **kw) -> dict:
    return {"type": "string", "description": desc, **kw}


def _b(desc: str, default: bool | None = None) -> dict:
    return {"type": "boolean", "description": desc, **({"default": default} if default is not None else {})}


def _i(desc: str, **kw) -> dict:
    return {"type": "integer", "description": desc, **kw}


def _n(desc: str, **kw) -> dict:
    return {"type": "number", "description": desc, **kw}


def _obj(props: dict, required: tuple | list = (), desc: str | None = None, strict: bool = True) -> dict:
    out: dict = {"type": "object", "properties": props}
    if required:
        out["required"] = list(required)
    if strict:
        out["additionalProperties"] = False
    if desc:
        out["description"] = desc
    return out


def _arr(items: dict, desc: str, **kw) -> dict:
    return {"type": "array", "items": items, "description": desc, **kw}


PATH_DESC = ("Project file, name ending in .askrgarden (or .treegen.json, older files). A relative path starts at the "
             "workspace root; an absolute "
             "path must be inside an allowed folder (see workspace_info).")
PATH = _s(PATH_DESC)
ISSUE = _obj({"node": {"type": ["string", "null"], "description": "Node id the issue belongs to, null for the document."},
              "path": _s("Where: a document path such as graph.nodes[3].params.length, or the node."),
              "message": _s("What is wrong and how it is limited.")}, ("path", "message"), strict=False)
VALIDATION = _obj({
    "ok": _b("True when the project has no blocking error (it can be built and exported)."),
    "errors": _arr(ISSUE, "Blocking problems: the build and export refuse a project that has any."),
    "warnings": _arr(ISSUE, "Non-blocking: mostly nodes that do not feed tree_output (detached branches)."),
}, ("ok", "errors", "warnings"), "Validation of the document as saved.", strict=False)
LANG = _s("Language of labels and help: en, pt (Portuguese) or both.", enum=["en", "pt", "both"], default="en")
FORMATS = ["glb", "gltf", "fbx", "obj", "usda"]
EXPORT_FORMAT_OPTIONS = [*FORMATS, "spm"]  # export_project formats (all_formats stays mesh formats only)

# ---- document helpers ----------------------------------------------------------------------------------------------

_CATALOG: dict | None = None


def catalog() -> dict:
    global _CATALOG
    if _CATALOG is None:
        _CATALOG = api.describe_nodes()
    return _CATALOG


def node_entry(ntype: str) -> dict:
    for n in catalog()["nodes"]:
        if n["type"] == ntype:
            return n
    near = difflib.get_close_matches(ntype, [n["type"] for n in catalog()["nodes"]], n=3)
    raise ToolError(f"unknown node type {ntype!r}" + (f"; did you mean {near}?" if near else "") +
                    ". list_nodes shows every type.")


def _pick_lang(x: Any, lang: str) -> Any:
    """Keep only the wanted language of every {en, pt} dict inside ``x``."""
    if isinstance(x, dict):
        if set(x) == {"en", "pt"} and all(isinstance(v, str) for v in x.values()):
            return x if lang == "both" else {lang: x[lang]}
        return {k: _pick_lang(v, lang) for k, v in x.items()}
    if isinstance(x, list):
        return [_pick_lang(v, lang) for v in x]
    return x


def load_doc(ws: Workspace, raw: Any, *, write: bool = False) -> tuple[dict, Path]:
    p = ws.project_path(raw, write=write)
    try:
        return project.load(p), p
    except project.ProjectError as e:
        raise ToolError(f"{raw!r} is not a usable treegen project: {e}")
    except (OSError, UnicodeDecodeError) as e:
        raise ToolError(f"cannot read {raw!r}: {e}")


def save_doc(ws: Workspace, doc: dict, p: Path) -> None:
    try:
        project.save(doc, p)
    except project.ProjectError as e:
        raise ToolError(str(e))
    except OSError as e:
        raise ToolError(f"cannot write {p.as_posix()}: {e.strerror or e}")


def validation_report(doc: dict, limit: int = 60) -> dict:
    res = api.validate(doc)
    out = {"ok": res["ok"], "errors": res["errors"][:limit], "warnings": res["warnings"][:limit]}
    cut = max(len(res["errors"]) - limit, 0) + max(len(res["warnings"]) - limit, 0)
    if cut:
        out["truncated"] = cut
    return out


def _nodes(doc: dict) -> list:
    return doc["graph"]["nodes"]


def _find_node(doc: dict, nid: Any) -> dict:
    for n in _nodes(doc):
        if n.get("id") == nid:
            return n
    ids = [n.get("id") for n in _nodes(doc)]
    near = difflib.get_close_matches(str(nid), [str(i) for i in ids], n=3)
    raise ToolError(f"no node with id {nid!r} in this project" + (f"; did you mean {near}?" if near else "") +
                    f". Node ids: {ids}")


def _port_ref(doc: dict, ref: Any, direction: str) -> tuple[dict, dict, dict]:
    """(node, spec entry, port) of ``'node.port'``; ``direction`` is outputs (a source) or inputs (a target)."""
    if not isinstance(ref, str) or "." not in ref:
        raise ToolError(f"{ref!r}: a port reference is 'node_id.port_name', for example 'trunk.skeleton'")
    nid, port = ref.rsplit(".", 1)
    node = _find_node(doc, nid)
    entry = node_entry(node["type"])
    ports = entry[direction]
    for p in ports:
        if p["name"] == port:
            return node, entry, p
    kind = "output" if direction == "outputs" else "input"
    raise ToolError(f"node {nid!r} ({node['type']}) has no {kind} {port!r}; its {kind}s are "
                    f"{[p['name'] for p in ports]}")


def _edge_list(doc: dict) -> list[dict]:
    return doc["graph"].setdefault("edges", [])


def _doc_summary(doc: dict) -> dict:
    return {"name": doc.get("name"), "seed": doc.get("seed", 0), "nodes": len(_nodes(doc)),
            "edges": len(_edge_list(doc))}


def _unique_id(doc: dict, base: str) -> str:
    taken = {n.get("id") for n in _nodes(doc)}
    if base not in taken:
        return base
    i = 2
    while f"{base}_{i}" in taken:
        i += 1
    return f"{base}_{i}"


def _place(doc: dict, nid: str) -> None:
    pos = (doc.setdefault("editor", {})).get("positions")
    if isinstance(pos, dict) and pos:
        ys = [v[1] for v in pos.values() if isinstance(v, list) and len(v) == 2]
        pos[nid] = [0, (max(ys) if ys else 0) + 190]


def edited(ws: Workspace, doc: dict, p: Path, changes: dict) -> Out:
    """Save an edited document and answer with what changed plus the validation of the result."""
    save_doc(ws, doc, p)
    return Out({"path": ws.rel(p), "saved": True, **changes, "validation": validation_report(doc)})


# ---- tool handlers: catalog ---------------------------------------------------------------------------------------


def t_workspace_info(ws: Workspace, a: dict) -> Out:
    return Out({
        "version": __version__, "protocol_versions": list(SUPPORTED_VERSIONS),
        "workspace_root": ws.root.as_posix(), "library": ws.library.as_posix(), "library_exists": ws.library.is_dir(),
        "samples": ws.samples.as_posix() if ws.samples else None,
        "writable_folders": [p.as_posix() for p in ws.writable],
        "readable_folders": [p.as_posix() for p in ws.readable],
        "export_formats": list(api.EXPORT_FORMATS), "node_types": len(catalog()["nodes"]),
        "presets": len(api.presets()), "units": "meters", "up_axis": "+Y",
        "default_export_folder": (ws.root / "out" / "exports").as_posix() + "/<project name>",
    })


def t_list_nodes(ws: Workspace, a: dict) -> Out:
    lang = a.get("language", "en")
    cat = a.get("category")
    rows = []
    for n in catalog()["nodes"]:
        if cat and n["category"] != cat:
            continue
        rows.append({"type": n["type"], "category": n["category"], "label": _pick_lang(n["label"], lang),
                     "summary": _pick_lang(n["help"], lang), "unique": n["unique"],
                     "inputs": [{k: p[k] for k in ("name", "type", "multi", "optional")} for p in n["inputs"]],
                     "outputs": [{k: p[k] for k in ("name", "type")} for p in n["outputs"]],
                     "param_count": len(n["params"])})
    cats = sorted({n["category"] for n in catalog()["nodes"]})
    if cat and not rows:
        raise ToolError(f"unknown category {cat!r}; categories: {cats}")
    return Out({"nodes": rows, "categories": cats, "value_types": catalog()["value_types"]})


def t_describe_node(ws: Workspace, a: dict) -> Out:
    n = node_entry(a["type"])
    lang = a.get("language", "en")
    params = []
    for p in n["params"]:
        row = {k: p[k] for k in ("name", "kind", "default", "min", "max", "options", "varying", "group") if k in p}
        if p.get("fields"):
            row["fields"] = p["fields"]
        row["label"], row["help"] = p["label"], p["help"]
        params.append(row)
    data = {"type": n["type"], "category": n["category"], "label": n["label"], "help": n["help"],
            "unique": n["unique"], "inputs": n["inputs"], "outputs": n["outputs"], "params": params,
            "value_hint": "Params with varying=true take a number, {value, variance} or {curve: [[t, v], ...], "
                          "domain}; vec3 is [x, y, z]; texture is null or {path, color_space, channel}."}
    return Out(_pick_lang(data, lang))


def _preset_rows() -> list[dict]:
    from .presets import BASE_PRESETS
    from .species import SPECIES

    cats = api.preset_categories()
    rows = []
    for name in api.presets():
        sp = SPECIES.get(name)
        rows.append({"name": name, "kind": "species" if sp else "base", "category": cats.get(name, ""),
                     "label": sp["label"] if sp else {"en": name.replace("_", " ").title(),
                                                      "pt": name.replace("_", " ").title()},
                     "height_m": sp["height_m"] if sp else None, "in_base_set": name in BASE_PRESETS})
    return rows


def t_list_presets(ws: Workspace, a: dict) -> Out:
    rows = _preset_rows()
    if a.get("category"):
        rows = [r for r in rows if r["category"] == a["category"]]
    if a.get("kind"):
        rows = [r for r in rows if r["kind"] == a["kind"]]
    cats = sorted({r["category"] for r in _preset_rows() if r["category"]})
    if a.get("category") and not rows and a["category"] not in cats:
        raise ToolError(f"unknown category {a['category']!r}; categories: {cats}")
    lang = a.get("language", "en")
    for r in rows:
        r["label"] = _pick_lang(r["label"], lang)
    return Out({"presets": rows, "categories": cats})


# ---- tool handlers: project files ----------------------------------------------------------------------------------


def t_new_project(ws: Workspace, a: dict) -> Out:
    p = ws.project_path(a["path"], write=True, must_exist=False)
    preset = a.get("preset", "broadleaf")
    if p.exists() and not a.get("overwrite", False):
        raise ToolError(f"{a['path']!r} already exists; pass overwrite=true to replace it, or pick another name")
    try:
        doc = api.new_project(preset, a.get("name"))
    except ValueError as e:
        raise ToolError(str(e))
    if a.get("seed") is not None:
        doc["seed"] = a["seed"]
    save_doc(ws, doc, p)
    return Out({"path": ws.rel(p), "preset": preset, **_doc_summary(doc), "validation": validation_report(doc)})


def t_read_project(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"])
    if a.get("node"):
        n = _find_node(doc, a["node"])
        entry = node_entry(n["type"])
        edges = _edge_list(doc)
        pref = f"{n['id']}."
        eff = {pm["name"]: pm["default"] for pm in entry["params"]}
        eff.update(n.get("params") or {})
        return Out({"path": ws.rel(p), "node": {"id": n["id"], "type": n["type"], "params": n.get("params") or {},
                                                 "effective_params": eff},
                    "connections_in": [e for e in edges if str(e.get("to", "")).startswith(pref)],
                    "connections_out": [e for e in edges if str(e.get("from", "")).startswith(pref)]})
    if a.get("view", "summary") == "full":
        return Out({"path": ws.rel(p), "document": doc})
    return Out({"path": ws.rel(p), **_doc_summary(doc), "schema_version": doc.get("schema_version"),
                "export": doc.get("export", {}),
                "nodes": [{"id": n["id"], "type": n["type"], "params_set": sorted((n.get("params") or {}))}
                          for n in _nodes(doc)],
                "edges": [f"{e.get('from')} -> {e.get('to')}" for e in _edge_list(doc)]})


def t_validate_project(ws: Workspace, a: dict) -> Out:
    p = ws.project_path(a["path"])
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ToolError(f"cannot read {a['path']!r} as JSON: {e}")
    rep = validation_report(doc, limit=200)
    return Out({"path": ws.rel(p), **rep})


def t_save_project(ws: Workspace, a: dict) -> Out:
    p = ws.project_path(a["path"], write=True, must_exist=False)
    if (a.get("doc") is None) == (a.get("copy_from") is None):
        raise ToolError("give exactly one of doc (a full project document) or copy_from (an existing project path)")
    if p.exists() and not a.get("overwrite", False):
        raise ToolError(f"{a['path']!r} already exists; pass overwrite=true to replace it")
    notes: list[str] = []
    if a.get("copy_from") is not None:
        src_doc, src = load_doc(ws, a["copy_from"])
        doc, changed = api.rebase_paths(src_doc, str(src.parent), str(p.parent))
        if changed:
            notes.append(f"{changed} relative file path(s) were rewritten so they still point at the same files")
        if a.get("name"):
            doc["name"] = a["name"]
    else:
        doc = a["doc"]
        issues = project.validate_shell(doc)
        if issues:
            raise ToolError("the document is not a treegen project: " + "; ".join(
                f"{i['path']}: {i['message']}" for i in issues[:8]))
        try:
            doc = project.migrate(doc)
        except project.ProjectError as e:
            raise ToolError(str(e))
    rep = validation_report(doc)
    if not rep["ok"] and not a.get("allow_invalid", False):
        raise ToolError("not saved: the document has blocking issues (pass allow_invalid=true to save it anyway): " +
                        "; ".join(f"[{e.get('node') or '-'}] {e['path']}: {e['message']}" for e in rep["errors"][:8]))
    ws.check_refs(doc, p.parent)
    save_doc(ws, doc, p)
    from .bundle import _refs

    for params, key, kind in _refs(copy.deepcopy(doc)):
        rel = params[key] if kind == "path" else params[key]["path"]
        if not (p.parent / rel).exists():
            notes.append(f"file not found next to the project: {rel} (param {key})")
    return Out({"path": ws.rel(p), **_doc_summary(doc), "validation": rep, "notes": notes})


# ---- tool handlers: edits ------------------------------------------------------------------------------------------


def _check_param_value(entry: dict, name: str, value: Any, ws: Workspace | None = None) -> None:
    from .nodes.base import REGISTRY, check_param

    spec = REGISTRY[entry["type"]]
    names = [p.name for p in spec.params]
    if name not in names:
        near = difflib.get_close_matches(name, names, n=2)
        raise ToolError(f"node type {entry['type']!r} has no param {name!r}" + (f" (did you mean {near}?)" if near
                                                                                  else "") +
                        f". Params: {names}. describe_node({entry['type']!r}) shows them.")
    err = check_param(spec.param(name), value)
    if err:
        p = spec.param(name)
        hint = f" ({p.kind}" + (f", range {p.min}..{p.max}" if p.min is not None or p.max is not None else "") + \
               (f", options {list(p.options)}" if p.options else "") + ")"
        raise ToolError(f"param {name!r} of node type {entry['type']!r}: {err}{hint}")


def t_set_params(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    n = _find_node(doc, a["node"])
    entry = node_entry(n["type"])
    from .nodes.base import REGISTRY

    spec = REGISTRY[n["type"]]
    params = n.setdefault("params", {})
    changed: dict = {}
    reset: list[str] = []
    for name, value in a["params"].items():
        if value is None and name in [q.name for q in spec.params] and spec.param(name).kind not in ("texture", "path"):
            params.pop(name, None)  # null = back to the default
            reset.append(name)
            continue
        _check_param_value(entry, name, value)
        if spec.param(name).kind == "object" and isinstance(value, dict) and isinstance(params.get(name), dict):
            value = {**params[name], **value}  # object params (for example impostor) merge key by key
        params[name] = value
        changed[name] = value
    if not changed and not reset:
        raise ToolError("params is empty: give at least one param name and value")
    return edited(ws, doc, p, {"node": n["id"], "set": changed, "reset_to_default": reset})


def t_add_node(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    entry = node_entry(a["type"])
    if entry["unique"] and any(n["type"] == a["type"] for n in _nodes(doc)):
        raise ToolError(f"a project can have only one {a['type']!r} node, and it already has one")
    nid = a.get("id") or _unique_id(doc, a["type"])
    if not re.fullmatch(r"[A-Za-z0-9_\-]+", nid):
        raise ToolError(f"node id {nid!r}: use letters, digits, '_' and '-' only (no '.')")
    if any(n["id"] == nid for n in _nodes(doc)):
        raise ToolError(f"node id {nid!r} is already used; pick another or omit id to get one generated")
    params = a.get("params") or {}
    for name, value in params.items():
        _check_param_value(entry, name, value)
    _nodes(doc).append({"id": nid, "type": a["type"], "params": copy.deepcopy(params)})
    _place(doc, nid)
    return edited(ws, doc, p, {"node": nid, "type": a["type"],
                               "inputs": [{k: q[k] for k in ("name", "type", "multi", "optional")}
                                          for q in entry["inputs"]],
                               "outputs": [{k: q[k] for k in ("name", "type")} for q in entry["outputs"]],
                               "hint": "Not connected yet: use connect to wire its inputs and outputs."})


def t_connect(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    src, _, out_port = _port_ref(doc, a["from"], "outputs")
    dst, _, in_port = _port_ref(doc, a["to"], "inputs")
    if out_port["type"] != in_port["type"]:
        raise ToolError(f"type mismatch: {a['from']} is {out_port['type']} but {a['to']} wants {in_port['type']}")
    edges = _edge_list(doc)
    if any(e.get("from") == a["from"] and e.get("to") == a["to"] for e in edges):
        raise ToolError(f"{a['from']} -> {a['to']} already exists")
    existing = [e for e in edges if e.get("to") == a["to"]]
    replaced = []
    if existing and not in_port["multi"]:
        if not a.get("replace", False):
            raise ToolError(f"input {a['to']} takes one connection and is already fed by {existing[0].get('from')}; "
                            "pass replace=true to swap it, or disconnect it first")
        replaced = [e["from"] for e in existing]
        doc["graph"]["edges"] = [e for e in edges if e.get("to") != a["to"]]
    doc["graph"]["edges"].append({"from": a["from"], "to": a["to"]})
    return edited(ws, doc, p, {"connected": f"{a['from']} -> {a['to']}", "replaced": replaced})


def t_disconnect(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    edges = _edge_list(doc)
    keep, gone = [], []
    for e in edges:
        hit = e.get("to") == a["to"] and (a.get("from") is None or e.get("from") == a["from"])
        (gone if hit else keep).append(e)
    if not gone:
        have = [f"{e.get('from')} -> {e.get('to')}" for e in edges if e.get("to") == a["to"]]
        raise ToolError(f"no such connection into {a['to']!r}" + (f"; it has: {have}" if have else
                                                                 "; that input has no connections"))
    doc["graph"]["edges"] = keep
    return edited(ws, doc, p, {"removed": [f"{e['from']} -> {e['to']}" for e in gone]})


def t_remove_node(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    n = _find_node(doc, a["node"])
    if n["type"] == "tree_output" and not a.get("force", False):
        raise ToolError("tree_output is the node every export reads; removing it leaves a project that cannot be "
                        "built. Pass force=true if you really want that.")
    pref = f"{n['id']}."
    edges = _edge_list(doc)
    gone = [e for e in edges if str(e.get("from", "")).startswith(pref) or str(e.get("to", "")).startswith(pref)]
    doc["graph"]["nodes"] = [x for x in _nodes(doc) if x is not n]
    doc["graph"]["edges"] = [e for e in edges if e not in gone]
    pos = (doc.get("editor") or {}).get("positions")
    if isinstance(pos, dict):
        pos.pop(n["id"], None)
    return edited(ws, doc, p, {"removed_node": n["id"], "removed_connections": [
        f"{e['from']} -> {e['to']}" for e in gone]})


def t_set_project_settings(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    changed = {}
    if "name" in a:
        doc["name"] = a["name"]
        changed["name"] = a["name"]
    if "seed" in a:
        doc["seed"] = a["seed"]
        changed["seed"] = a["seed"]
    if a.get("export"):
        fmt = a["export"].get("default_format")
        if fmt is not None and fmt not in api.EXPORT_FORMATS:
            raise ToolError(f"export.default_format {fmt!r}: choose from {list(api.EXPORT_FORMATS)}")
        doc["export"] = {**(doc.get("export") or {}), **a["export"]}
        changed["export"] = doc["export"]
    if not changed:
        raise ToolError("nothing to change: give name, seed and/or export")
    return edited(ws, doc, p, changed)


def _pointer(path: str) -> list[str]:
    if path == "":
        return []
    if not path.startswith("/"):
        raise ToolError(f"JSON Pointer {path!r} must be '' or start with '/', for example /graph/nodes/0/params")
    return [t.replace("~1", "/").replace("~0", "~") for t in path[1:].split("/")]


def _walk(doc: Any, toks: list[str], op_path: str) -> tuple[Any, str]:
    """The container holding the last token, and that token."""
    cur = doc
    for t in toks[:-1]:
        cur = _step(cur, t, op_path)
    return cur, toks[-1]


def _step(cur: Any, t: str, op_path: str) -> Any:
    try:
        if isinstance(cur, list):
            return cur[int(t)]
        return cur[t]
    except (KeyError, IndexError, ValueError, TypeError):
        raise ToolError(f"patch path {op_path!r}: nothing at {t!r}")


def _get(doc: Any, path: str) -> Any:
    cur = doc
    for t in _pointer(path):
        cur = _step(cur, t, path)
    return cur


def _add(doc: Any, path: str, value: Any) -> Any:
    toks = _pointer(path)
    if not toks:
        return value
    parent, last = _walk(doc, toks, path)
    if isinstance(parent, list):
        if last == "-":
            parent.append(value)
        else:
            try:
                i = int(last)
            except ValueError:
                raise ToolError(f"patch path {path!r}: {last!r} is not an array index")
            if not 0 <= i <= len(parent):
                raise ToolError(f"patch path {path!r}: index {i} is out of range 0..{len(parent)}")
            parent.insert(i, value)
    elif isinstance(parent, dict):
        parent[last] = value
    else:
        raise ToolError(f"patch path {path!r}: cannot add inside a {type(parent).__name__}")
    return doc


def _remove(doc: Any, path: str) -> Any:
    toks = _pointer(path)
    if not toks:
        raise ToolError("cannot remove the whole document")
    parent, last = _walk(doc, toks, path)
    _step(parent, last, path)  # existence check
    if isinstance(parent, list):
        del parent[int(last)]
    else:
        del parent[last]
    return doc


def apply_json_patch(doc: dict, ops: list[dict]) -> dict:
    """RFC 6902 on a deep copy: add, remove, replace, move, copy, test. Raises ``ToolError`` and changes nothing."""
    doc = copy.deepcopy(doc)
    for i, op in enumerate(ops):
        kind = op.get("op")
        path = op.get("path")
        if not isinstance(path, str):
            raise ToolError(f"operations[{i}]: path is required")
        try:
            if kind == "add":
                if "value" not in op:
                    raise ToolError("value is required")
                doc = _add(doc, path, copy.deepcopy(op["value"]))
            elif kind == "remove":
                doc = _remove(doc, path)
            elif kind == "replace":
                if "value" not in op:
                    raise ToolError("value is required")
                _get(doc, path)  # must exist
                toks = _pointer(path)
                if not toks:
                    doc = copy.deepcopy(op["value"])
                else:
                    parent, last = _walk(doc, toks, path)
                    if isinstance(parent, list):
                        parent[int(last)] = copy.deepcopy(op["value"])
                    else:
                        parent[last] = copy.deepcopy(op["value"])
            elif kind in ("move", "copy"):
                src = op.get("from")
                if not isinstance(src, str):
                    raise ToolError("from is required")
                val = copy.deepcopy(_get(doc, src))
                if kind == "move":
                    doc = _remove(doc, src)
                doc = _add(doc, path, val)
            elif kind == "test":
                if _get(doc, path) != op.get("value"):
                    raise ToolError(f"test failed: {path} is not {json.dumps(op.get('value'))[:80]}")
            else:
                raise ToolError(f"op must be add, remove, replace, move, copy or test (got {kind!r})")
        except ToolError as e:
            raise ToolError(f"operations[{i}] ({kind} {path}): {e}")
    return doc


def t_apply_patch(ws: Workspace, a: dict) -> Out:
    doc, p = load_doc(ws, a["path"], write=True)
    new = apply_json_patch(doc, a["operations"])
    shell = project.validate_shell(new)
    if shell:
        raise ToolError("not saved: the patched document is not a treegen project: " + "; ".join(
            f"{i['path']}: {i['message']}" for i in shell[:8]))
    if a.get("dry_run", False):
        return Out({"path": ws.rel(p), "saved": False, "dry_run": True, "operations": len(a["operations"]),
                    "validation": validation_report(new)})
    ws.check_refs(new, p.parent)
    return edited(ws, new, p, {"operations": len(a["operations"])})


# ---- tool handlers: build, preview, export --------------------------------------------------------------------------


def _blocking(rep: dict, path: str) -> None:
    if not rep["ok"]:
        raise ToolError(f"{path} has blocking validation errors; fix them first: " + "; ".join(
            f"[{e.get('node') or '-'}] {e['path']}: {e['message']}" for e in rep["errors"][:10]) +
            (" ..." if len(rep["errors"]) > 10 else ""))


def _ready(ws: Workspace, raw: Any) -> tuple[dict, Path, str]:
    doc, p = load_doc(ws, raw)
    _blocking(validation_report(doc), str(raw))
    ws.check_refs(doc, p.parent)
    return doc, p, str(p.parent)


def t_build_project(ws: Workspace, a: dict) -> Out:
    doc, p, base = _ready(ws, a["path"])
    try:
        r = api.build(doc, base_dir=base, impostor=True if a.get("impostor") else False)
    except (ValueError, OSError) as e:
        raise ToolError(f"build failed: {e}")
    md = r.metadata
    # The card is not baked here unless asked, but the sizes are those export_project will write.
    for lod, size in zip(md["lods"], api.switch_sizes(r.settings, True if a.get("impostor") else None)):
        lod["screen_size"] = size
    data = {"path": ws.rel(p), "name": md["name"], "species": md["species"], "height_m": md["height_m"],
            "crown_radius_m": md["crown_radius_m"], "trunk_base_radius_m": md["trunk_base_radius_m"],
            "bounds": md["bounds"], "units": "meters", "up_axis": "+Y",
            "stats": r.stats, "lods": [{k: l[k] for k in ("index", "detail", "screen_size", "triangles", "vertices",
                                                           "meshes")} for l in md["lods"]],
            "materials": sorted(r.materials), "warnings": r.warnings}
    if "impostor" in md:
        data["impostor"] = md["impostor"]
    return Out(data)


def t_render_preview(ws: Workspace, a: dict) -> Out:
    doc, p, base = _ready(ws, a["path"])
    size = a.get("size", 256)
    save_to = None
    if a.get("save_to"):
        save_to = ws.resolve(a["save_to"], write=True, what="save_to")
        if save_to.suffix.lower() != ".png":
            raise ToolError("save_to must end with .png")
    try:
        png = api.render_thumbnail(doc, base_dir=base, size=size)
    except (ValueError, OSError) as e:
        raise ToolError(f"preview failed: {e}")
    if save_to is not None:
        try:
            save_to.parent.mkdir(parents=True, exist_ok=True)
            save_to.write_bytes(png)
        except OSError as e:
            raise ToolError(f"cannot write {save_to.as_posix()}: {e.strerror or e}")
    data = {"path": ws.rel(p), "size_px": size, "bytes": len(png), "mime_type": "image/png",
            "view": "orthographic three-quarter view from slightly above, lowest LOD that still has leaves, "
                    "transparent background", "saved_to": ws.rel(save_to) if save_to else None}
    img = {"type": "image", "data": base64.b64encode(png).decode("ascii"), "mimeType": "image/png"}
    return Out(data, content=[img], text=json.dumps({k: v for k, v in data.items() if k != "view"}))


def _out_dir(ws: Workspace, a: dict, p: Path) -> Path:
    if a.get("out_dir"):
        return ws.resolve(a["out_dir"], write=True, what="out_dir")
    name = project.stem(p.name)
    return ws.resolve(str(ws.root / "out" / "exports" / name), write=True, what="out_dir")


def _slug(text: str, fallback: str = "tree") -> str:
    name = "".join(c if c.isalnum() or c in "-_" else "_" for c in (text or "")).lower()
    return name or fallback


def _spm_export_name(doc: dict, p: Path) -> str:
    raw = doc.get("name")
    if isinstance(raw, str) and raw.strip():
        return _slug(raw)
    stem = project.stem(p.name)
    return _slug(stem)


def _same_file(a: Path | str, b: Path | str) -> bool:
    return os.path.normcase(os.path.abspath(str(a))) == os.path.normcase(os.path.abspath(str(b)))


def _write_spm_copy(doc: dict, target: Path, base: str, original: Path | None) -> tuple[dict, list[dict]]:
    """Patch a copy of the recorded original ``.spm`` when it exists (falling back to synthesis), else synthesize."""
    from .spm_write import SpmWriteError

    extra: list[dict] = []
    if original is not None:
        if _same_file(target, original):
            raise ToolError(f"refusing to overwrite the original .spm file {original}; use spm_write_back to "
                            "update it, or choose another out_dir")
        try:
            return api.export_spm(doc, str(target), base_dir=base, write_back=True, original=str(original),
                                        allow_overwrite=False), extra
        except SpmWriteError as e:
            extra.append({"node": None, "message": f"patch failed ({e}); wrote a new .spm project instead"})
    return api.export_spm(doc, str(target), base_dir=base, write_back=False), extra


def t_export_project(ws: Workspace, a: dict) -> Out:
    doc, p, base = _ready(ws, a["path"])
    if a.get("all_formats"):
        fmts = list(api.EXPORT_FORMATS)
    elif a.get("formats"):
        fmts = list(dict.fromkeys(a["formats"]))
    else:
        fmts = [doc.get("export", {}).get("default_format", "glb")]
    want_spm = "spm" in fmts
    mesh_fmts = [f for f in fmts if f != "spm"]
    out_dir = _out_dir(ws, a, p)
    textures = a.get("textures", True)
    cards = a.get("cards") or None
    if cards is not None and not cards.get("planes"):
        raise ToolError("cards.planes is required (1 = billboard, 2-4 = crossed planes)")
    only_cards = bool(cards and cards.get("only"))
    impostor = a.get("impostor")
    if a.get("impostor_quality") and impostor is not False:
        impostor = a["impostor_quality"]
    spm_write_back = bool(a.get("spm_write_back", False))
    if spm_write_back and not want_spm:
        raise ToolError("spm_write_back needs format \"spm\" in formats")
    original_ref = api.spm_original_path(doc) if want_spm else None
    original_path: Path | None = None
    if want_spm and original_ref:
        try:
            cand = ws.resolve(original_ref, what="source.spm.original")
        except ToolError:
            cand = None
        if cand is not None and cand.is_file():
            original_path = cand
    write_back_target: Path | None = None
    if spm_write_back:
        if not original_ref:
            raise ToolError("spm_write_back: this project has no source.spm.original; export a new .spm instead")
        write_back_target = ws.resolve(original_ref, write=True, what="source.spm.original")
        if not write_back_target.is_file():
            raise ToolError(f"spm_write_back: the original .spm file is missing: {original_ref}")
    variants = a.get("variants") or None
    if variants and want_spm:
        raise ToolError("variants are written in mesh formats only, not spm")
    result = None
    files: list[str] = []
    warnings_out: list[dict] = []
    spm_report = None
    trees: list[dict] = []
    stats: dict = {}
    try:
        if variants:
            info = api.export_variants(doc, mesh_fmts, str(out_dir), variants, base_dir=base,
                                       fbx_via=a.get("fbx_via", "native"), textures=textures,
                                       atlas=bool(a.get("atlas", False)), cards=cards, impostor=impostor)
            files, warnings_out, stats, trees = info["files"], info["warnings"], info["stats"], info["variants"]
        elif mesh_fmts:
            if cards:
                from .vegcards import normalize_options

                cards = normalize_options(cards)
            result = api.build(doc, base_dir=base, lods=[0] if only_cards else None,
                               impostor=False if only_cards else (impostor if impostor is not None
                                                                  else (None if textures else False)))
            info = api.export(doc, mesh_fmts, str(out_dir), base_dir=base, result=result,
                              fbx_via=a.get("fbx_via", "native"), textures=textures,
                              atlas=bool(a.get("atlas", False)), cards=cards, impostor=impostor)
            files += list(info["files"])
            warnings_out += list(info["warnings"])
        if want_spm:
            if spm_write_back and write_back_target is not None:
                out_spm = write_back_target
                try:
                    spm_report = api.export_spm(doc, str(out_spm), base_dir=base, write_back=True,
                                                      original=str(out_spm), allow_overwrite=True)
                except (ValueError, OSError) as e:
                    raise ToolError(f"export failed: {e}")
            else:
                spm_stem = result.name if result is not None else _spm_export_name(doc, p)
                out_spm = out_dir / f"{spm_stem}.spm"
                try:
                    spm_report, extra = _write_spm_copy(doc, out_spm, base, original_path)
                except ToolError:
                    raise
                except (ValueError, OSError) as e:
                    raise ToolError(f"export failed: {e}")
                warnings_out += extra
            files.append(str(out_spm))
            warnings_out += [{"node": None, "message": str(w)} for w in spm_report.get("warnings", [])]
    except ToolError:
        raise
    except (ValueError, OSError, RuntimeError) as e:
        raise ToolError(f"export failed: {e}")
    file_rows = [{"path": ws.rel(f), "bytes": os.path.getsize(f)} for f in files]
    stats = result.stats if result is not None else stats
    data = {"path": ws.rel(p), "out_dir": ws.rel(out_dir), "formats": fmts, "files": file_rows,
            "warnings": warnings_out,
            "lod0_triangles": stats["lods"][0]["triangles"] if stats.get("lods") else 0,
            "stats": stats, "spm": spm_report, **({"variants": trees} if trees else {})}
    return Out(data)


# ---- tool handlers: textures, meshes, bundles -----------------------------------------------------------------------


def t_import_info(ws: Workspace, a: dict) -> Out:
    p = ws.resolve(a["path"], what="path")
    if not p.is_file():
        raise ToolError(f"file not found: {a['path']!r}")
    base = ws.resolve(a["project"], what="project").parent if a.get("project") else ws.root
    try:
        if p.name.lower().endswith(texpack.EXTENSIONS):
            if a.get("extract"):
                dest = ws.resolve(a["extract"], write=True, what="extract")
                info = texpack.import_pack(p.read_bytes(), str(dest), base_dir=str(dest))
            else:
                info = texpack.describe_pack(str(p))
            kind = "texture_pack"
        elif p.name.endswith("_manifest.json"):
            info, kind = api.import_manifest_info(str(p), str(base)), "pbrgen_manifest"
        else:
            info, kind = api.import_mesh_info(str(p)), "mesh"
    except (texpack.PackError, ValueError, OSError, KeyError) as e:
        raise ToolError(f"cannot read {a['path']!r}: {e}")
    return Out({"kind": kind, "info": json.loads(json.dumps(info, default=str))})


def t_import_speedtree(ws: Workspace, a: dict) -> Out:
    p = ws.resolve(a["path"], what="path")
    if not p.is_file():
        raise ToolError(f"file not found: {a['path']!r}")
    out = ws.project_path(a["out"], write=True, must_exist=False) if a.get("out") else None
    try:
        res = api.import_speedtree(str(p), name=a.get("name"), scale=a.get("scale"),
                                   out_dir=str(out.parent) if out is not None else None)
    except (ValueError, OSError, project.ProjectError) as e:
        raise ToolError(f"import failed: {e}")
    saved = None
    if out is not None:
        ws.check_refs(res["doc"], out.parent)
        save_doc(ws, res["doc"], out)
        saved = ws.rel(out)
    return Out({"doc": res["doc"], "report": res["report"], "saved": saved})


def t_pack_textures(ws: Workspace, a: dict) -> Out:
    manifest = ws.resolve(a["manifest"], what="manifest")
    if not manifest.name.endswith("_manifest.json") or not manifest.is_file():
        raise ToolError("manifest must be an existing <prefix>_manifest.json written by PBRGenerator")
    material = {k: a[k] for k in ("tile_size_m", "alpha_mode", "alpha_cutoff") if a.get(k) is not None}
    if a.get("double_sided") is not None:
        material["double_sided"] = bool(a["double_sided"])
    out = a.get("out")
    out_p = ws.resolve(out, write=True, what="out") if out else ws.resolve(
        str(manifest.with_name(manifest.name[: -len("_manifest.json")] + ".pbrpack")), write=True, what="out")
    try:
        written = texpack.write_pack(str(manifest), str(out_p), kind=a.get("kind", "generic"), name=a.get("name"),
                                     material=material or None)
    except (texpack.PackError, OSError, ValueError, KeyError) as e:
        raise ToolError(f"pack failed: {e}")
    return Out({"path": ws.rel(written), "bytes": os.path.getsize(written), "kind": a.get("kind", "generic")})


def t_pack_project(ws: Workspace, a: dict) -> Out:
    from .bundle import pack

    doc, p = load_doc(ws, a["path"])
    ws.check_refs(doc, p.parent)
    out = ws.resolve(a["out"], write=True, what="out") if a.get("out") else ws.resolve(
        str(p.with_name(project.stem(p.name) + ".treegenz")), write=True, what="out")
    try:
        written = pack(str(p), str(out))
    except (OSError, ValueError, project.ProjectError) as e:
        raise ToolError(f"pack failed: {e}")
    return Out({"path": ws.rel(written), "bytes": os.path.getsize(written)})


def t_unpack_project(ws: Workspace, a: dict) -> Out:
    from .bundle import unpack

    src = ws.resolve(a["path"], what="path")
    if not src.is_file():
        raise ToolError(f"file not found: {a['path']!r}")
    out = ws.resolve(a["out"], write=True, what="out") if a.get("out") else ws.resolve(
        str(src.with_suffix("")), write=True, what="out")
    try:
        written = unpack(str(src), str(out))
    except (OSError, ValueError, KeyError) as e:
        raise ToolError(f"unpack failed: {e}")
    return Out({"project": ws.rel(written), "folder": ws.rel(out)})


# ---- tool handlers: finding projects --------------------------------------------------------------------------------


def _scan(folder: Path, query: str | None, limit: int, ws: Workspace) -> dict:
    rows: list[dict] = []
    total = 0
    q = (query or "").lower()
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for f in sorted(filenames):
            if not project.is_project_file(f):
                continue
            full = Path(dirpath) / f
            rel = os.path.relpath(full, folder).replace("\\", "/")
            name, species = project.stem(f), ""
            try:
                if full.stat().st_size < 2_000_000:
                    d = json.loads(full.read_text(encoding="utf-8"))
                    name = d.get("name") or name
                    out = next((n for n in d.get("graph", {}).get("nodes", []) if n.get("type") == "tree_output"), {})
                    species = str((out.get("params") or {}).get("species") or "")
            except (OSError, ValueError):
                pass
            if q and q not in rel.lower() and q not in str(name).lower() and q not in species.lower():
                continue
            total += 1
            if len(rows) < limit:
                rows.append({"path": ws.rel(full), "name": name, "species": species,
                             "folder": rel.rsplit("/", 1)[0] if "/" in rel else "", "bytes": full.stat().st_size})
    return {"folder": folder.as_posix(), "exists": folder.is_dir(), "projects": rows, "total": total,
            "truncated": total > len(rows)}


def t_list_library(ws: Workspace, a: dict) -> Out:
    return Out(_scan(ws.library, a.get("query"), a.get("limit", 100), ws))


def t_list_samples(ws: Workspace, a: dict) -> Out:
    if ws.samples is None:
        return Out({"folder": None, "exists": False, "projects": [], "total": 0, "truncated": False})
    return Out({**_scan(ws.samples, a.get("query"), a.get("limit", 100), ws),
                "note": "Read-only. save_project(path, copy_from=<sample path>) copies one into the workspace."})


# ---- tool handlers: PBRGenerator ------------------------------------------------------------------------------------


def t_pbrgen_status(ws: Workspace, a: dict) -> Out:
    from . import pbrgen

    return Out(pbrgen.status(ws.pbrgen_path()))


def t_make_textures(ws: Workspace, a: dict) -> Out:
    from . import pbrgen

    image = ws.resolve(a["image"], what="image")
    base = ws.project_path(a["project"], write=True).parent if a.get("project") else ws.root
    textures = ws.resolve(a["out"] if a.get("out") else str(base / "textures"), write=True, what="textures folder")
    options = {"resize": a.get("size"), "tile_size_m": a.get("tile_size_m"), "seam_mode": a.get("seam_mode"),
               "normal_strength": a.get("normal_strength")}
    try:
        res = pbrgen.run(str(image), str(textures), str(base), kind=a.get("kind", "generic"), name=a.get("name"),
                         input_kind=a.get("input_kind", "photo"), preset=a.get("preset"),
                         options={k: v for k, v in options.items() if v is not None},
                         explicit=ws.pbrgen_path(), timeout=a.get("timeout", 300))
    except pbrgen.PbrgenError as e:
        raise ToolError(str(e) + (f"\nPBRGenerator log (tail):\n{e.log}" if e.log else ""))
    res.pop("log", None)
    return Out(json.loads(json.dumps(res, default=str)))


# ---- tool handlers: engine support packages ---------------------------------------------------------------------------


def t_install_engine_package(ws: Workspace, a: dict) -> Out:
    from . import engines

    dest = ws.resolve(a["dest"], write=True, what="dest")
    try:
        res = engines.install_engine_package(a["engine"], dest, as_zip=bool(a.get("zip", False)),
                                             overwrite=a.get("overwrite", True))
    except engines.EngineError as e:
        raise ToolError(str(e))
    except OSError as e:
        raise ToolError(f"cannot write to {dest}: {e.strerror or e}")
    return Out(res)


# ---- tool table -----------------------------------------------------------------------------------------------------


@dataclass
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict
    output_schema: dict
    handler: Callable[[Workspace, dict], Out]
    read_only: bool = False
    destructive: bool = False
    idempotent: bool = True

    def listing(self) -> dict:
        ann = {"title": self.title, "readOnlyHint": self.read_only, "openWorldHint": False}
        if not self.read_only:
            ann.update(destructiveHint=self.destructive, idempotentHint=self.idempotent)
        return {"name": self.name, "title": self.title, "description": self.description,
                "inputSchema": self.input_schema, "outputSchema": self.output_schema, "annotations": ann}


def _out(props: dict, required: tuple | list = ()) -> dict:
    return _obj(props, required, strict=False)


_PORT_OUT = _obj({"name": _s("Port name."), "type": _s("Value type: skeleton, foliage, volume, mesh or material.")},
                 ("name", "type"), strict=False)
_PORT_IN = _obj({"name": _s("Port name."), "type": _s("Value type."), "multi": _b("Takes several connections."),
                 "optional": _b("May stay unconnected.")}, ("name", "type"), strict=False)
_EDIT_PROPS = {"path": _s("Project file that was saved."), "saved": _b("True: the file on disk has the edit."),
               "validation": VALIDATION}
_FILE_ROW = _obj({"path": _s("File path."), "bytes": _i("Size in bytes.")}, ("path", "bytes"), strict=False)
_PROJECT_ROW = _obj({"path": _s("Path to pass to the other tools."), "name": _s("Project name."),
                     "species": _s("tree_output species tag, may be empty."),
                     "folder": _s("Sub-folder (category) under the scanned folder."), "bytes": _i("File size.")},
                    ("path", "name"), strict=False)
_LISTING = {"folder": _s("The folder scanned."), "exists": _b("False when the folder does not exist (yet)."),
            "projects": _arr(_PROJECT_ROW, "Projects found, sorted by folder and name."),
            "total": _i("Matches found (before the limit)."), "truncated": _b("True when limit cut the list.")}

TOOLS: list[Tool] = [
    Tool("workspace_info", "Workspace and server info",
         "Reports the folders this server may read and write, the user library and bundled samples folders, the "
         "export formats and the version. Call it first when you are unsure where files may go. Read-only.",
         _obj({}), _out({"version": _s("treegen version."), "workspace_root": _s("Where relative paths start."),
                         "library": _s("The user's folder for saved trees."), "library_exists": _b("Library exists."),
                         "samples": {"type": ["string", "null"], "description": "Bundled samples (read-only)."},
                         "writable_folders": _arr(_s("Folder."), "Folders tools may write (and read)."),
                         "readable_folders": _arr(_s("Folder."), "Folders tools may read."),
                         "export_formats": _arr(_s("Format."), "Valid export formats."),
                         "default_export_folder": _s("Where export_project writes without out_dir.")},
              ("workspace_root", "writable_folders")), t_workspace_info, read_only=True),

    Tool("list_nodes", "List node types",
         "Lists every node type of the tree graph with its category, one-line summary, input and output ports "
         "(typed: skeleton, foliage, volume, mesh, material) and how many parameters it has. A tree is a graph: "
         "generators (trunk, branches, space_colonization) make a skeleton of stems, modifiers (bend, prune, wobble, "
         "radius_rule) reshape it, meshers (bark_mesher, leaf_mesher) turn it into meshes, pbr_material adds "
         "materials and tree_output gathers everything for export. Use describe_node for the parameters of one "
         "type. Same data as `askrgarden-cli nodes`. Read-only.",
         _obj({"category": _s("Only this category: generators, modifiers, foliage, meshers, materials, output."),
               "language": LANG}),
         _out({"nodes": _arr(_out({"type": _s("Node type name, used by add_node."), "category": _s("Category."),
                                   "label": {"type": "object", "description": "Display name per language."},
                                   "summary": {"type": "object", "description": "One-sentence help per language."},
                                   "unique": _b("At most one per project (tree_output)."),
                                   "inputs": _arr(_PORT_IN, "Input ports."), "outputs": _arr(_PORT_OUT, "Outputs."),
                                   "param_count": _i("Number of parameters.")}, ("type", "category")),
                            "Node types."),
               "categories": _arr(_s("Category."), "All categories."),
               "value_types": _arr(_s("Type."), "Port value types; only equal types connect.")}, ("nodes",)),
         t_list_nodes, read_only=True),

    Tool("describe_node", "Describe a node type",
         "Full description of one node type: its ports and every parameter with kind (float, int, bool, enum, "
         "string, path, list, vec3, texture, object), default, minimum, maximum, enum options, whether it is "
         "'varying' (accepts a number, {value, variance} or {curve, domain}), group, and help text in English "
         "and Portuguese. Read it before set_params or add_node so that values are valid. Lengths are meters, "
         "angles degrees. Same data as `askrgarden-cli nodes -v` and the node catalog resource. Read-only.",
         _obj({"type": _s("Node type, for example trunk, branches, leaves, bark_mesher, pbr_material, tree_output."),
               "language": LANG}, ("type",)),
         _out({"type": _s("Node type."), "category": _s("Category."), "label": {"type": "object"},
               "help": {"type": "object"}, "unique": _b("At most one per project."),
               "inputs": _arr(_PORT_IN, "Input ports."), "outputs": _arr(_PORT_OUT, "Output ports."),
               "params": _arr(_out({"name": _s("Param name."), "kind": _s("Param kind."), "default": {},
                                    "min": {}, "max": {}, "options": {"type": "array"}, "varying": _b("See above."),
                                    "group": _s("UI group."), "label": {"type": "object"}, "help": {"type": "object"}},
                                   ("name", "kind")), "Parameters, each settable with set_params."),
               "value_hint": _s("How values of each kind are written.")}, ("type", "params")),
         t_describe_node, read_only=True),

    Tool("list_presets", "List presets and species",
         "Lists the starting trees new_project can make: 5 base presets (broadleaf, conifer, colonized, birch, bush) "
         "and about 40 species (english_oak, scots_pine, royal_palm, weeping_willow, round_boxwood_ball...), each "
         "with category, bilingual label and researched height in meters (species only). Presets are colour-only: "
         "for textured trees see list_samples. Read-only.",
         _obj({"category": _s("Only this category: broadleaf, conifer, palm, swamp, shrub, exotic."),
               "kind": _s("base presets or species.", enum=["base", "species"]), "language": LANG}),
         _out({"presets": _arr(_out({"name": _s("Preset name for new_project."), "kind": _s("base or species."),
                                     "category": _s("Category."), "label": {"type": "object"},
                                     "height_m": {"type": ["number", "null"], "description": "Typical height, m."}},
                                    ("name", "kind")), "Presets."),
               "categories": _arr(_s("Category."), "All categories.")}, ("presets",)),
         t_list_presets, read_only=True),

    Tool("new_project", "Create a project from a preset",
         "Writes a new .askrgarden file from a preset or species (see list_presets), the same as `askrgarden-cli new`. The "
         "project is a complete, valid, buildable graph (colour materials, no textures). Refuses to replace an "
         "existing file unless overwrite is true. Next: read_project / set_params to tune it, build_project, "
         "render_preview, export_project.",
         _obj({"path": PATH, "preset": _s("Preset or species name from list_presets.", default="broadleaf"),
               "name": _s("Project (and tree) display name; default is the preset's."),
               "seed": _i("Random seed (>= 0): the same graph with another seed is another tree of the same kind.",
                          minimum=0),
               "overwrite": _b("Replace the file if it exists.", False)}, ("path",)),
         _out({"path": _s("File written."), "preset": _s("Preset used."), "name": {"type": ["string", "null"]},
               "seed": _i("Seed."), "nodes": _i("Node count."), "edges": _i("Edge count."),
               "validation": VALIDATION}, ("path", "validation")),
         t_new_project, destructive=True),

    Tool("read_project", "Read a project",
         "Reads a project file. view=summary (default) lists node ids, types, which params are explicitly set and "
         "the connections as 'node.port -> node.port', which is enough to plan edits. view=full returns the whole "
         "document JSON. With node, returns that node's stored params, its effective params (defaults filled in) "
         "and its connections. Read-only.",
         _obj({"path": PATH, "view": _s("summary or full document.", enum=["summary", "full"], default="summary"),
               "node": _s("Node id: return just this node in detail.")}, ("path",)),
         _out({"path": _s("Project file."), "name": {"type": ["string", "null"]}, "seed": _i("Seed."),
               "nodes": {"type": ["array", "integer"], "description": "Summary: list of nodes; ignore otherwise."},
               "edges": {"type": "array", "description": "Summary: 'a.out -> b.in' strings."},
               "document": {"type": "object", "description": "view=full: the project document."},
               "node": {"type": "object", "description": "node=...: the node detail."}}, ("path",)),
         t_read_project, read_only=True),

    Tool("validate_project", "Validate a project",
         "Checks a project file like `askrgarden-cli validate`: document shell, node types, parameter types and ranges, "
         "port names and value types, required inputs, cycles, tree_output presence, absolute paths. Returns "
         "blocking errors (each with node id and param path) and warnings (mostly nodes that do not reach "
         "tree_output). A project with errors cannot be built or exported. Read-only, never fails because the "
         "project is invalid: read ok and errors.",
         _obj({"path": PATH}, ("path",)), _out({"path": _s("Project file."), **{
             k: v for k, v in VALIDATION["properties"].items()}}, ("path", "ok", "errors", "warnings")),
         t_validate_project, read_only=True),

    Tool("save_project", "Save a project document or copy",
         "Writes a project file in canonical form. Either doc (a complete project object, for example one you "
         "composed or fetched with read_project view=full) or copy_from (an existing project, such as a textured "
         "sample from list_samples; relative texture paths are rewritten to keep working). Refuses a document "
         "with blocking errors unless allow_invalid, and refuses to replace a file unless overwrite.",
         _obj({"path": PATH, "doc": {"type": "object", "description": "Complete project document (format "
               "'treegen', schema_version, graph). Not with copy_from."},
               "copy_from": _s("Existing project to copy (any readable folder, including samples). Not with doc."),
               "name": _s("New display name (copy_from only)."),
               "overwrite": _b("Replace an existing file.", False),
               "allow_invalid": _b("Save even with blocking errors.", False)}, ("path",)),
         _out({"path": _s("File written."), "validation": VALIDATION, "notes": _arr(_s("Note."), "Things to know, "
               "for example texture files not found next to the new location.")}, ("path", "validation")),
         t_save_project, destructive=True),

    Tool("set_params", "Set node parameters",
         "Sets one or more parameters of one node and saves the file. Every name and value is checked against the "
         "node registry (type, range, enum options) before anything is written, so a wrong call changes nothing. "
         "Values: numbers; booleans; enum strings; [x, y, z]; for 'varying' params a number, {value, variance} or "
         "{curve: [[t, v], ...], domain}; for object params (tree_output.impostor) the keys you give are merged "
         "into the existing object; null resets a param to its default. Lengths are meters, angles degrees. Use "
         "describe_node to see what is valid. Returns what changed and the validation of the saved project.",
         _obj({"path": PATH, "node": _s("Node id (see read_project), for example 'trunk' or 'out'."),
               "params": {"type": "object", "description": "Param name -> new value."}}, ("path", "node", "params")),
         _out({**_EDIT_PROPS, "node": _s("Node edited."), "set": {"type": "object", "description": "Applied."},
               "reset_to_default": _arr(_s("Param."), "Params reset to defaults.")}, ("path", "saved", "validation")),
         t_set_params),

    Tool("add_node", "Add a node",
         "Adds a node of the given type to the graph and saves the file. The node starts unconnected (a detached "
         "node only yields a warning). Optional id (letters, digits, _ and -; generated from the type when "
         "omitted) and initial params, validated like set_params. Returns the node id and its ports; wire it "
         "with connect. tree_output is unique per project.",
         _obj({"path": PATH, "type": _s("Node type from list_nodes."), "id": _s("Node id; unique in the project."),
               "params": {"type": "object", "description": "Initial param values (others use defaults)."}},
              ("path", "type")),
         _out({**_EDIT_PROPS, "node": _s("New node id."), "type": _s("Node type."),
               "inputs": _arr(_PORT_IN, "Input ports to feed."), "outputs": _arr(_PORT_OUT, "Output ports."),
               "hint": _s("Next step.")}, ("path", "saved", "node", "validation")),
         t_add_node),

    Tool("connect", "Connect two ports",
         "Adds an edge from an output port to an input port ('node_id.port_name' both) and saves the file. Ports "
         "must exist and have the same value type (skeleton, foliage, volume, mesh, material). An input that takes "
         "one connection and is already fed is refused unless replace is true. Example: from 'twigs.skeleton', to "
         "'radius.skeleton'.",
         _obj({"path": PATH, "from": _s("Source output, 'node.port'."), "to": _s("Target input, 'node.port'."),
               "replace": _b("Replace the existing connection of a single-connection input.", False)},
              ("path", "from", "to")),
         _out({**_EDIT_PROPS, "connected": _s("The new edge."), "replaced": _arr(_s("Source."), "Replaced sources.")},
              ("path", "saved", "validation")), t_connect),

    Tool("disconnect", "Remove a connection",
         "Removes the edge(s) into an input port and saves the file. With from, removes only that edge; without it, "
         "every edge into the input (needed for multi-connection inputs such as tree_output.meshes).",
         _obj({"path": PATH, "to": _s("Target input, 'node.port'."),
               "from": _s("Source output 'node.port'; omit to remove all edges into the input.")}, ("path", "to")),
         _out({**_EDIT_PROPS, "removed": _arr(_s("Edge."), "Edges removed.")}, ("path", "saved", "validation")),
         t_disconnect, destructive=True),

    Tool("remove_node", "Remove a node",
         "Deletes a node and every edge touching it, and saves the file. Nodes that fed it keep their other "
         "connections. Refuses to remove tree_output unless force is true.",
         _obj({"path": PATH, "node": _s("Node id."), "force": _b("Allow removing tree_output.", False)},
              ("path", "node")),
         _out({**_EDIT_PROPS, "removed_node": _s("Node id removed."), "removed_connections": _arr(
             _s("Edge."), "Edges removed.")}, ("path", "saved", "validation")), t_remove_node, destructive=True),

    Tool("set_project_settings", "Set name, seed, export defaults",
         "Changes the project-level fields and saves the file: name, seed (the global random seed; "
         "another seed grows another tree from the same graph) and export defaults (for example "
         "{default_format: 'fbx'}, merged into the existing export block). Per-tree settings (LODs, wind data, "
         "impostor) are params of the tree_output node: use set_params.",
         _obj({"path": PATH, "name": _s("Project name."), "seed": _i("Global seed, >= 0.", minimum=0),
               "export": _obj({"default_format": _s("Format used when export_project gets no formats.",
                                                    enum=FORMATS)},
                              desc="Export defaults to merge.", strict=False)}, ("path",)),
         _out({**_EDIT_PROPS}, ("path", "saved", "validation")), t_set_project_settings),

    Tool("apply_patch", "Apply a JSON Patch",
         "Generic fallback edit: applies RFC 6902 JSON Patch operations (add, remove, replace, move, copy, test) "
         "to the project document, all or nothing. Paths are JSON Pointers into the document, for example "
         "/graph/nodes/0/params/length or /graph/edges/- (append). Prefer set_params, add_node, connect, "
         "disconnect and remove_node: they check names, ranges and port types and are much harder to get "
         "wrong. Refuses a result that is not a treegen project; use dry_run to see the validation without saving.",
         _obj({"path": PATH, "operations": _arr(_obj({
             "op": _s("Operation.", enum=["add", "remove", "replace", "move", "copy", "test"]),
             "path": _s("JSON Pointer of the target, '' is the whole document."),
             "value": {"description": "Value for add, replace, test."},
             "from": _s("JSON Pointer of the source for move and copy.")}, ("op", "path"), strict=False),
             "Operations applied in order.", minItems=1),
             "dry_run": _b("Validate the patched document without saving.", False)}, ("path", "operations")),
         _out({"path": _s("Project file."), "saved": _b("Written to disk."), "operations": _i("Operations applied."),
               "dry_run": _b("True when nothing was saved."), "validation": VALIDATION}, ("path", "saved")),
         t_apply_patch, destructive=True),

    Tool("build_project", "Build and report stats",
         "Evaluates the graph for every LOD and reports what the tree is, like `askrgarden-cli build`: height, crown radius "
         "and trunk radius in meters, bounds, stem count, leaf cards, triangles and vertices per LOD with screen "
         "sizes, material names and build warnings. Writes no files. Use it after edits to check size and budget; "
         "use export_project to get files. Errors if the project has blocking validation errors. The impostor is "
         "not baked unless impostor is true (slow: seconds).",
         _obj({"path": PATH, "impostor": _b("Also bake the impostor and report its metadata (slow).", False)},
              ("path",)),
         _out({"path": _s("Project file."), "name": _s("Tree name."), "species": _s("Species tag."),
               "height_m": _n("Height in meters."), "crown_radius_m": _n("Crown radius in meters."),
               "trunk_base_radius_m": _n("Trunk base radius in meters."), "bounds": {"type": "object"},
               "stats": _out({"build_ms": _n("Build time."), "stems": _i("Stems."), "levels": _i("Branch levels."),
                              "leaf_cards": _i("Leaf cards in LOD 0."), "lods": _arr(_out({
                                  "index": _i("LOD."), "triangles": _i("Triangles."), "vertices": _i("Vertices.")},
                                  ("index", "triangles")), "Per LOD counts."),
                              "warnings": _i("Warning count.")}, ("lods",)),
               "lods": _arr(_out({"index": _i("LOD."), "detail": _n("Detail fraction."),
                                  "screen_size": _n("Screen height fraction where the LOD ends."),
                                  "triangles": _i("Triangles."), "vertices": _i("Vertices."),
                                  "meshes": _arr(_s("Mesh name."), "Meshes.")}, ("index", "triangles")), "LODs."),
               "materials": _arr(_s("Material."), "Material names."),
               "warnings": _arr(_out({"node": {"type": ["string", "null"]}, "message": _s("Warning.")},
                                     ("message",)), "Build warnings.")},
              ("path", "height_m", "stats", "lods")), t_build_project, read_only=True),

    Tool("render_preview", "Render a PNG preview",
         "Renders a PNG picture of the tree so you can look at it: one orthographic three-quarter view from slightly "
         "above, on a transparent background, using the lowest-detail LOD that still has leaves, with textures "
         "and alpha masks. Deterministic. Returned as image content; save_to also writes the PNG into an allowed "
         "folder. About 0.2-1 s at 256 px. Use after edits to judge shape and proportions (height and crown "
         "numbers come from build_project).",
         _obj({"path": PATH, "size": _i("Square image side in pixels, 64-1024.", minimum=64, maximum=1024,
                                        default=256),
               "save_to": _s("Also write the PNG here (must end with .png, inside an allowed folder).")}, ("path",)),
         _out({"path": _s("Project file."), "size_px": _i("Image side."), "bytes": _i("PNG size."),
               "mime_type": _s("image/png."), "view": _s("What the picture shows."),
               "saved_to": {"type": ["string", "null"], "description": "Where the PNG was written, if asked."}},
              ("path", "size_px", "bytes")), t_render_preview, read_only=False, destructive=False),

    Tool("export_project", "Export model files",
         "Builds the tree and writes engine-ready files, like `askrgarden-cli export`: GLB/glTF, FBX (binary 7.4), OBJ+MTL "
         "and USDA, every LOD, with wind vertex data, PBR textures bound to bark and leaves, and a "
         "<name>_export.json manifest. Format spm writes a .spm project instead of or besides the mesh "
         "formats: a patched copy of the original when the project was imported from a .spm, else a newly synthesized "
         "project (the program that opens it grows the tree again); with only spm requested no geometry is built. spm_write_back=true overwrites "
         "the source .spm named in doc.source.spm.original (it must be inside an allowed folder). Options: atlas "
         "merges all materials into one material and texture set (one mesh per LOD); cards adds crossed textured "
         "vegetation planes (planes 1 = billboard; cards.only writes just those); impostor bakes the billboard atlas "
         "as the last LOD (default: as the tree_output node says; baking takes seconds); textures=false writes no "
         "texture files (factors only, no impostor); variants writes several trees in size classes instead of one, with their "
         "weights for a scatter tool in <name>_variants.json. Units are meters, +Y up (writers convert per format). Overwrites "
         "files of the same name in out_dir. Default out_dir: <root>/out/exports/<project name>.",
         _obj({"path": PATH,
               "formats": _arr(_s("Format.", enum=EXPORT_FORMAT_OPTIONS), "Formats to write; default: the project's "
                               "export.default_format, else glb.", minItems=1),
               "all_formats": _b("Write every mesh format (overrides formats).", False),
               "out_dir": _s("Output folder, inside an allowed folder."),
               "textures": _b("Write texture files and bind them.", True),
               "atlas": _b("Merge all materials into one atlas material.", False),
               "cards": _obj({"planes": _i("Crossed planes: 1 (billboard) to 4.", minimum=1, maximum=4),
                              "px": _i("Long side of one card frame in pixels, 128-2048.", minimum=128, maximum=2048,
                                       default=512),
                              "only": _b("Write only the card files and the manifest.", False),
                              "back": _s("Back of each plane: mirror the front or render its own frame.",
                                         enum=["mirror", "render"], default="mirror")}, ("planes",),
                             "Also write vegetation cards."),
               "impostor": _b("true: bake and export the impostor even if the node has it off; false: leave it out; "
                              "omit: follow the tree_output node."),
               "impostor_quality": _s("Bake the impostor this sharp, whatever the node says: atlas of 1024, 2048, 4096 or "
                                      "8192 px. high = twice the views, the best look for its memory.",
                                      enum=["light", "standard", "high", "max"]),
               "variants": _obj({c: _i(f"How many {c} trees.", minimum=0, maximum=32) for c in VARIANT_CLASSES}, (),
                                "Export several trees with seeds of their own: sapling, young, mature (the project as it "
                                "is) and dead (bare). 32 in all at most."),
               "fbx_via": _s("FBX writer: built-in native, or blender (needs Blender installed).",
                             enum=["native", "blender"], default="native"),
               "spm_write_back": _b("With format spm: overwrite the original .spm the project was imported "
                                    "from (doc.source.spm.original) instead of writing a new .spm in out_dir.", False)},
              ("path",)),
         _out({"path": _s("Project file."), "out_dir": _s("Folder written."), "formats": _arr(_s("Format."),
                                                                                              "Formats."),
               "files": _arr(_FILE_ROW, "Files written."), "warnings": _arr(_out({
                   "node": {"type": ["string", "null"]}, "message": _s("Warning.")}, ("message",)), "Warnings."),
               "lod0_triangles": _i("Triangles of LOD 0 (0 when only format spm was requested)."),
               "stats": {"type": "object"},
               "spm": {"type": ["object", "null"],
                       "description": "report of the .spm when format spm was written (mode patch or new, out, changed, "
                                      "unchanged, skipped, warnings, or generators), else null."},
               "variants": _arr({"type": "object"}, "With variants: name, class, seed, weight, edge_weight and size of each "
                                                    "tree.")},
              ("path", "out_dir", "files", "warnings")), t_export_project, destructive=True),

    Tool("import_info", "Inspect a mesh, manifest or texture pack",
         "Inspects a file without changing any project, like `askrgarden-cli import`: a mesh (.glb .gltf .obj .fbx) -> "
         "vertices, triangles, bounds; a PBRGenerator <prefix>_manifest.json -> the material slots it maps to; a "
         ".pbrpack / .zip texture pack -> name, kind and the pbr_material params it would set. With extract (packs "
         "only) the pack is unpacked into extract/<pack name> and the params to put on a pbr_material node are "
         "returned.",
         _obj({"path": _s("File to inspect (inside an allowed folder, samples included)."),
               "project": _s("Project file that manifest paths are relative to (default: workspace root)."),
               "extract": _s("Pack only: folder to unpack into (must be writable).")}, ("path",)),
         _out({"kind": _s("mesh, pbrgen_manifest or texture_pack.", enum=["mesh", "pbrgen_manifest",
                                                                           "texture_pack"]),
               "info": {"type": "object", "description": "What was found; shape depends on kind."}},
              ("kind", "info")), t_import_info, destructive=True),

    Tool("import_speedtree", "Import a SpeedTree file (.spm / .stt)",
         "Converts a SpeedTree Modeler project (.spm) or template (.stt) into an editable AskrGarden graph, faithfully "
         "carrying its generators, materials, textures and embedded card meshes. Returns the converted project "
         "document and a report: mapped generators, skipped generators, warnings and approximations. The source file "
         "is not modified. With out, saves the converted .askrgarden project (must be inside an allowed folder; an existing "
         "file is overwritten) and copies its referenced textures into <out folder>/<name>_textures/ and embedded "
         "card meshes into <out folder>/<name>_meshes/, so the saved project builds with its assets.",
         _obj({"path": _s("SpeedTree file (.spm or .stt) to import, inside an allowed folder."),
               "out": _s("Optional .askrgarden file to write the converted project to (must be writable)."),
               "name": _s("Project display name (default: from the file)."),
               "scale": _n("Unit scale to meters (default 0.3048 for SpeedTree feet).", minimum=0.000001)},
              ("path",)),
         _out({"doc": _obj({}, strict=False, desc="The converted AskrGarden project document."),
               "report": _obj({}, strict=False, desc="Conversion report: format, file, version, generators, "
                                                     "skipped, warnings and approximations."),
               "saved": {"type": ["string", "null"],
                         "description": "The project file written, or null when out was not given."}},
              ("doc", "report", "saved")),
         t_import_speedtree, idempotent=True),

    Tool("pack_textures", "Write a .pbrpack texture pack",
         "Bundles a PBRGenerator <prefix>_manifest.json and the maps it lists (they sit beside it) into one "
         ".pbrpack zip, like `askrgarden-cli pack-textures`, with an optional material descriptor (tile size in meters, "
         "alpha mode, cutoff, double sided). Deterministic bytes.",
         _obj({"manifest": _s("Path to <prefix>_manifest.json."),
               "out": _s("Output .pbrpack (default beside the manifest)."),
               "kind": _s("What the pack is for.", enum=list(texpack.KINDS), default="generic"),
               "name": _s("Pack and material name (default: the manifest's output prefix)."),
               "tile_size_m": _n("Physical size of one texture tile in meters.", minimum=0.001),
               "alpha_mode": _s("opaque or mask.", enum=["opaque", "mask"]),
               "alpha_cutoff": _n("Alpha cutoff for mask, 0-1.", minimum=0, maximum=1),
               "double_sided": _b("Render both faces.")}, ("manifest",)),
         _out({"path": _s("Pack written."), "bytes": _i("Size."), "kind": _s("Pack kind.")}, ("path", "bytes")),
         t_pack_textures, destructive=True),

    Tool("pack_project", "Bundle a project into .treegenz",
         "Zips a project and every texture, manifest and mesh it references into one .treegenz file you can move "
         "to another computer, like `askrgarden-cli pack`. Missing files are skipped with a note on stderr.",
         _obj({"path": PATH, "out": _s("Output .treegenz (default beside the project).")}, ("path",)),
         _out({"path": _s("Bundle written."), "bytes": _i("Size.")}, ("path", "bytes")), t_pack_project,
         destructive=True),

    Tool("unpack_project", "Unpack a .treegenz bundle",
         "Unzips a .treegenz into a folder and returns the project file inside, like `askrgarden-cli unpack`. Unsafe paths "
         "in the archive are refused.",
         _obj({"path": _s("The .treegenz file."), "out": _s("Folder to unpack into (default: beside the bundle, "
                                                            "named after it).")}, ("path",)),
         _out({"project": _s("The unpacked project file."), "folder": _s("Folder written.")}, ("project", "folder")),
         t_unpack_project, destructive=True),

    Tool("list_library", "List saved projects in the user library",
         "Lists .askrgarden files in the user's library folder (default Documents/AskrGarden, organised as "
         "trees|bushes|grass/<category>/<name>.askrgarden). Each row gives the path to pass to the other tools. "
         "Read-only.",
         _obj({"query": _s("Case-insensitive text matched in the path, name and species."),
               "limit": _i("Maximum rows, 1-500.", minimum=1, maximum=500, default=100)}),
         _out(_LISTING, ("projects",)), t_list_library, read_only=True),

    Tool("list_samples", "List bundled sample projects",
         "Lists the sample projects that ship with treegen (samples/ and the textured species library under "
         "samples/library/<category>/). They are read-only; start from one with save_project(path, "
         "copy_from=<its path>), which copies it into the workspace keeping its textures working. Read-only.",
         _obj({"query": _s("Case-insensitive text matched in the path, name and species."),
               "limit": _i("Maximum rows, 1-500.", minimum=1, maximum=500, default=100)}),
         _out({**_LISTING, "note": _s("How to use a sample.")}, ("projects",)), t_list_samples, read_only=True),

    Tool("pbrgen_status", "Check for PBrokkR",
         "Reports whether the sibling Forge app PBrokkR (PBRGenerator; makes PBR texture sets from photos) is "
         "found, as the installed program or as a source checkout, its version, the command used, the texture kinds "
         "and the defaults each kind implies. Same as `askrgarden-cli pbrgen`. Call it before make_textures; when "
         "found is false the message says how to point treegen at it (the editor setting or the TREEGEN_PBRGEN "
         "environment variable, either the program folder or the source folder). Read-only.",
         _obj({}),
         _out({"found": _b("PBrokkR is found and answers."), "path": {"type": ["string", "null"],
                                                                       "description": "Its folder."},
               "kind": {"type": ["string", "null"], "description": "installed (the program) or source (a checkout)."},
               "source": {"type": ["string", "null"], "description": "Where the choice came from: setting, env, "
                          "registry, path, installed or sibling."},
               "version": {"type": ["string", "null"], "description": "Version it reports."},
               "error": {"type": ["string", "null"], "description": "Why it was not found."},
               "kinds": _arr(_s("Kind."), "Texture kinds for make_textures."),
               "input_kinds": _arr(_s("Kind."), "What the source image can be.")}, ("found",)),
         t_pbrgen_status, read_only=True),

    Tool("make_textures", "Make a PBR texture set from an image",
         "Runs PBrokkR on an image (a photo, or a height or normal map) and unpacks the resulting PBR set "
         "into <project folder>/textures/<name>/ (or out/<name>/), like `askrgarden-cli make-textures`. Returns the "
         "manifest and the pbr_material params that bind the set (feed them to set_params on a pbr_material "
         "node). Slow: seconds to minutes. Needs PBrokkR (check pbrgen_status). Overwrites a set of the "
         "same name.",
         _obj({"image": _s("Source image (png, jpg, tif...), inside an allowed folder."),
               "kind": _s("What the set is for; chooses material defaults.", enum=list(texpack.KINDS),
                          default="generic"),
               "name": _s("Material and folder name (default: the image name)."),
               "project": _s("Project file: the set goes into the textures folder beside it. Without it, into "
                             "<workspace root>/textures."),
               "out": _s("Textures folder to write into (the set goes to out/<name>/); overrides the project's."),
               "input_kind": _s("What the image is.", enum=["photo", "height", "normal"], default="photo"),
               "preset": _s("A PBRGenerator preset name."),
               "size": _i("Work at this square size in pixels.", minimum=16),
               "tile_size_m": _n("Physical size of one tile in meters.", minimum=0.001),
               "seam_mode": _s("How a photo is made to tile (for example periodic; default depends on kind)."),
               "normal_strength": _n("Normal map strength."),
               "timeout": _n("Seconds before the run is stopped.", minimum=10, default=300)}, ("image",)),
         _out({"name": _s("Material and folder name."), "kind": _s("Kind."), "folder": _s("Folder written."),
               "manifest": {"type": "object", "description": "The manifest to bind."},
               "params": {"type": "object", "description": "pbr_material params that use the set."},
               "files": {"type": "array", "description": "Files unpacked."},
               "seconds": _n("Run time.")}, ("name",)),
         t_make_textures, destructive=True),

    Tool("install_engine_package", "Install engine support (Unity, Godot, Unreal)",
         "Installs the AskrGarden support package for a game engine (shaders, wind component, importer that set up "
         "exported trees by themselves) into an engine project, into any folder, or as a zip; same as `treegen "
         "engine-package`. dest must be an existing folder inside an allowed folder (see workspace_info). A Unity "
         "project (Assets + Packages) receives Packages/br.dev.sims.askrgarden.forest, a Godot project (project.godot) "
         "addons/askrgarden, an Unreal project (.uproject) Plugins/AskrGarden; any other folder gets the package "
         "folder inside it. With zip=true it writes AskrGarden-<Engine>-<version>.zip into dest instead "
         "(deterministic). An older install is replaced: files that no longer exist in the package are removed, "
         "nothing outside the package folder is touched. Returns the mode (project, folder, zip), the path "
         "written, the file count, whether a project was detected and a next-step hint to relay to the user.",
         _obj({"engine": _s("Which engine.", enum=["unity", "godot", "unreal"]),
               "dest": _s("Existing folder to install into (the engine project folder, or any folder), inside an "
                          "allowed folder. With zip=true the folder for the zip file."),
               "zip": _b("Write a zip file into dest instead of copying the package.", False),
               "overwrite": _b("Replace an existing install or zip (false: refuse when it exists).", True)},
              ("engine", "dest")),
         _out({"engine": _s("Engine id."), "mode": _s("project, folder or zip.", enum=["project", "folder", "zip"]),
               "path": _s("Folder or zip file written."), "files": _i("Files in the package."),
               "detected_project": _b("dest was recognised as a project of that engine."),
               "hint": _s("What to do next in the engine.")}, ("engine", "mode", "path")),
         t_install_engine_package, destructive=True),
]
TOOL_BY_NAME = {t.name: t for t in TOOLS}

# ---- resources and prompts -------------------------------------------------------------------------------------------

URI_CATALOG = "treegen://nodes/catalog"
URI_SCHEMA = "treegen://schema/project"
URI_GUIDE = "treegen://guide"
URI_NODE = "treegen://nodes/{type}"
URI_SAMPLE = "treegen://samples/"


def _sample_files() -> list[Path]:
    return sorted(SAMPLES_DIR.glob("*" + PROJECT_SUFFIX)) if SAMPLES_DIR.is_dir() else []


def list_resources() -> list[dict]:
    out = [
        {"uri": URI_GUIDE, "name": "guide", "title": "treegen MCP guide", "mimeType": "text/markdown",
         "description": "Workflow, conventions and units: read it before the first edit."},
        {"uri": URI_CATALOG, "name": "node_catalog", "title": "Node catalog (JSON)", "mimeType": "application/json",
         "description": "Every node type with ports, params, defaults, ranges and en/pt help (as `askrgarden-cli nodes "
                        "--json`). Large; list_nodes and describe_node give slices."},
        {"uri": URI_SCHEMA, "name": "project_schema", "title": "Project JSON Schema",
         "mimeType": "application/schema+json", "description": "JSON Schema of the .askrgarden document shell."},
    ]
    for f in _sample_files():
        out.append({"uri": URI_SAMPLE + f.name, "name": f.name, "title": f"Sample: {project.stem(f.name)}",
                    "mimeType": "application/json", "size": f.stat().st_size,
                    "description": "A sample project document (colour materials). Use save_project(copy_from=...)."})
    return out


def read_resource(uri: str) -> list[dict]:
    if uri == URI_GUIDE:
        return [{"uri": uri, "mimeType": "text/markdown", "text": INSTRUCTIONS}]
    if uri == URI_CATALOG:
        return [{"uri": uri, "mimeType": "application/json", "text": json.dumps(catalog(), ensure_ascii=False)}]
    if uri == URI_SCHEMA:
        return [{"uri": uri, "mimeType": "application/schema+json", "text": SCHEMA_FILE.read_text(encoding="utf-8")}]
    if uri.startswith(URI_SAMPLE):
        name = uri[len(URI_SAMPLE):]
        f = SAMPLES_DIR / name
        if "/" in name or "\\" in name or f not in _sample_files():
            raise RpcError(ERR_PARAMS, f"unknown resource: {uri}")
        return [{"uri": uri, "mimeType": "application/json", "text": f.read_text(encoding="utf-8")}]
    m = re.fullmatch(r"treegen://nodes/([A-Za-z0-9_]+)", uri)
    if m:
        try:
            n = node_entry(m.group(1))
        except ToolError as e:
            raise RpcError(ERR_PARAMS, f"unknown resource: {uri}: {e}")
        return [{"uri": uri, "mimeType": "application/json", "text": json.dumps(n, ensure_ascii=False)}]
    raise RpcError(ERR_PARAMS, f"unknown resource: {uri}")


RESOURCE_TEMPLATES = [{"uriTemplate": URI_NODE, "name": "node_type", "title": "One node type (JSON)",
                       "mimeType": "application/json",
                       "description": "Catalog entry of a node type, for example treegen://nodes/trunk."}]

PROMPTS = [
    {"name": "build_tree_from_description", "title": "Build a tree from a description",
     "description": "Guides the model to pick a preset, tune it to a description and export it.",
     "arguments": [{"name": "description", "description": "The tree wanted, in words (species, size, mood).",
                    "required": True},
                   {"name": "path", "description": "Project file to create, for example trees/oak.askrgarden.",
                    "required": True},
                   {"name": "formats", "description": "Export formats, comma separated (default glb).",
                    "required": False}]},
    {"name": "tune_tree", "title": "Adjust an existing tree",
     "description": "Guides the model to change an existing project according to feedback, checking each step.",
     "arguments": [{"name": "path", "description": "Existing project file.", "required": True},
                   {"name": "feedback", "description": "What to change (taller, denser crown, thinner trunk...).",
                    "required": True}]},
]


def get_prompt(name: str, args: dict) -> dict:
    def need(*keys):
        miss = [k for k in keys if not args.get(k)]
        if miss:
            raise RpcError(ERR_PARAMS, f"missing prompt argument(s): {miss}")

    if name == "build_tree_from_description":
        need("description", "path")
        text = (f"Build this tree with the treegen tools and save it as {args['path']}: {args['description']}\n\n"
                "1. list_presets and choose the closest species or base preset; new_project from it.\n"
                "2. describe_node for the nodes you will change (trunk length and radius, branches, leaves, "
                "tree_output), then set_params. Lengths are meters, +Y is up.\n"
                "3. validate_project, build_project (check height_m, crown_radius_m, triangles per LOD) and "
                "render_preview; adjust until it matches the description.\n"
                f"4. export_project with formats {args.get('formats') or 'glb'} and report the files written.")
    elif name == "tune_tree":
        need("path", "feedback")
        text = (f"Change the tree {args['path']} as follows: {args['feedback']}\n\n"
                "read_project first, then make the smallest set of set_params / add_node / connect edits that "
                "does it (describe_node for valid ranges). After editing run validate_project, build_project and "
                "render_preview, and report the before / after numbers (height_m, crown_radius_m, triangles).")
    else:
        raise RpcError(ERR_PARAMS, f"unknown prompt: {name}")
    return {"description": next(p["description"] for p in PROMPTS if p["name"] == name),
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}


# ---- the protocol --------------------------------------------------------------------------------------------------


CAPABILITIES = {"tools": {"listChanged": False}, "resources": {"subscribe": False, "listChanged": False},
                "prompts": {"listChanged": False}}


class Server:
    def __init__(self, ws: Workspace):
        self.ws = ws
        self.legacy_version: str | None = None  # set by ``initialize``: the client is served the legacy way

    # -- one message in, zero or one out ----------------------------------------------------------------------------

    def handle(self, msg: Any) -> Any:
        if isinstance(msg, list):  # a batch (2025-03-26 clients)
            out = [r for r in (self.handle(m) for m in msg) if r is not None]
            return out or None
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return self._error(None, ERR_REQUEST, "not a JSON-RPC 2.0 message")
        method, rid = msg.get("method"), msg.get("id")
        if method is None:  # a response to a request of ours: we send none
            return None
        if "id" not in msg:  # notification: never answered (initialized, cancelled, progress, ...)
            return None
        if isinstance(rid, bool) or not isinstance(rid, (str, int)):
            return self._error(None, ERR_REQUEST, "id must be a string or an integer")
        params = msg.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return self._error(rid, ERR_PARAMS, "params must be an object")
        try:
            return self._dispatch(rid, method, params)
        except RpcError as e:
            return self._error(rid, e.code, e.message, e.data)
        except Exception as e:  # noqa: BLE001 - never let one request kill the server
            _log("internal error:\n" + traceback.format_exc())
            return self._error(rid, ERR_INTERNAL, f"internal error: {e}")

    @staticmethod
    def _error(rid: Any, code: int, message: str, data: Any = None) -> dict:
        err: dict = {"code": code, "message": message}
        if data is not None:
            err["data"] = data
        return {"jsonrpc": "2.0", "id": rid, "error": err}

    def _dispatch(self, rid: Any, method: str, params: dict) -> dict:
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": rid, "result": self._initialize(params)}
        meta = params.get("_meta")
        meta = meta if isinstance(meta, dict) else {}
        version = meta.get(KEY_VERSION)
        modern = version is not None
        if method == "ping" and not modern:  # legacy keep-alive: allowed even before ``initialize``
            return {"jsonrpc": "2.0", "id": rid, "result": {}}
        if modern:
            if version != MODERN_VERSION:
                raise RpcError(ERR_UNSUPPORTED_VERSION, "Unsupported protocol version",
                               {"supported": list(SUPPORTED_VERSIONS), "requested": version})
        elif self.legacy_version is None:
            raise RpcError(ERR_PARAMS, f"params._meta[{KEY_VERSION!r}] is required (protocol {MODERN_VERSION}); "
                                       "older clients must send initialize first")
        handler = self._methods().get(method)
        if handler is None:
            raise RpcError(ERR_METHOD, f"method not found: {method}")
        result = handler(params)
        if modern:
            meta_out = {**result.get("_meta", {}), KEY_SERVER_INFO: SERVER_INFO}
            result = {"resultType": "complete", **result, "_meta": meta_out}
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def _methods(self) -> dict:
        return {"server/discover": self._discover, "tools/list": self._tools_list, "tools/call": self._tools_call,
                "resources/list": lambda p: {"resources": list_resources()},
                "resources/templates/list": lambda p: {"resourceTemplates": RESOURCE_TEMPLATES},
                "resources/read": self._resources_read, "ping": lambda p: {},
                "prompts/list": lambda p: {"prompts": PROMPTS}, "prompts/get": self._prompts_get}

    def _initialize(self, params: dict) -> dict:
        asked = params.get("protocolVersion")
        if not isinstance(asked, str):
            raise RpcError(ERR_PARAMS, "initialize: protocolVersion (string) is required")
        self.legacy_version = asked if asked in LEGACY_VERSIONS else LEGACY_VERSIONS[0]
        _log(f"initialize: client asked {asked}, serving {self.legacy_version}")
        return {"protocolVersion": self.legacy_version, "capabilities": CAPABILITIES, "serverInfo": SERVER_INFO,
                "instructions": INSTRUCTIONS}

    def _discover(self, params: dict) -> dict:
        return {"supportedVersions": list(SUPPORTED_VERSIONS), "capabilities": CAPABILITIES,
                "instructions": INSTRUCTIONS, "ttlMs": 3_600_000, "cacheScope": "public"}

    def _tools_list(self, params: dict) -> dict:
        return {"tools": [t.listing() for t in TOOLS], "ttlMs": 3_600_000, "cacheScope": "public"}

    def _resources_read(self, params: dict) -> dict:
        uri = params.get("uri")
        if not isinstance(uri, str):
            raise RpcError(ERR_PARAMS, "resources/read: uri (string) is required")
        return {"contents": read_resource(uri)}

    def _prompts_get(self, params: dict) -> dict:
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(args, dict):
            raise RpcError(ERR_PARAMS, "prompts/get: name (string) and arguments (object) are required")
        return get_prompt(name, args)

    def _tools_call(self, params: dict) -> dict:
        name, args = params.get("name"), params.get("arguments")
        if not isinstance(name, str):
            raise RpcError(ERR_PARAMS, "tools/call: name (string) is required")
        tool = TOOL_BY_NAME.get(name)
        if tool is None:
            near = difflib.get_close_matches(name, list(TOOL_BY_NAME), n=3)
            raise RpcError(ERR_PARAMS, f"Unknown tool: {name}" + (f" (did you mean {near}?)" if near else ""))
        if args is None:
            args = {}
        if not isinstance(args, dict):
            raise RpcError(ERR_PARAMS, "tools/call: arguments must be an object")
        problems = schema_problems(args, tool.input_schema)
        if problems:
            return self._tool_error(f"invalid arguments for {name}: " + "; ".join(problems[:10]) +
                                    f". Input schema: call tools/list for '{name}'.")
        try:
            out = tool.handler(self.ws, args)
        except ToolError as e:
            return self._tool_error(str(e))
        except (OSError, ValueError, KeyError, project.ProjectError, texpack.PackError) as e:
            return self._tool_error(f"{type(e).__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            _log(f"tool {name} crashed:\n" + traceback.format_exc())
            return self._tool_error(f"internal error in {name}: {type(e).__name__}: {e}")
        text = out.text if out.text is not None else json.dumps(out.data, ensure_ascii=False)
        return {"content": [*out.content, {"type": "text", "text": text}], "structuredContent": out.data,
                "isError": False}

    @staticmethod
    def _tool_error(message: str) -> dict:
        return {"content": [{"type": "text", "text": message}], "isError": True}


def feature_manifest() -> list[dict]:
    """The tools as features of the Forge app manifest (``askrgarden-cli manifest``, ``treegen/interop.py``)."""
    return [{"name": t.name, "command": t.name, "group": "mcp", "title": {"en": t.title, "pt": t.title},
             "summary": {"en": t.description, "pt": t.description}, "input_schema": t.input_schema,
             "read_only": t.read_only} for t in TOOLS]


def call_feature(ws: Workspace, name: str, args: dict) -> tuple[int, dict]:
    """``askrgarden-cli call NAME --args JSON``: one tool through the same path as ``tools/call``. Answers
    ``(0, result)`` or ``(1, {"error", "status"})``."""
    if name not in TOOL_BY_NAME:
        near = difflib.get_close_matches(name, list(TOOL_BY_NAME), n=3)
        return 1, {"error": f"unknown feature {name!r}" + (f" (did you mean {', '.join(near)}?)" if near else ""),
                   "status": 404}
    res = Server(ws)._tools_call({"name": name, "arguments": args})
    if res.get("isError"):
        text = " ".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        status = 404 if re.search(r"\bnot found\b", text) else 403 if "outside the allowed folders" in text else 400
        return 1, {"error": text, "status": status}
    data = res.get("structuredContent")
    images = [c for c in res.get("content", []) if c.get("type") == "image"]
    if images and isinstance(data, dict):
        data = {**data, "images": [{"mimeType": c.get("mimeType"), "data": c.get("data")} for c in images]}
    return 0, data if data is not None else {}


def serve_stdio(ws: Workspace, stdin=None, stdout=None) -> int:
    """Run until stdin closes. stdout carries only protocol messages: ``sys.stdout`` is pointed at stderr meanwhile."""
    stdin = stdin or sys.stdin.buffer
    out = stdout or sys.stdout.buffer
    real_stdout, sys.stdout = sys.stdout, sys.stderr  # a stray print() must never corrupt the channel
    server = Server(ws)
    _log(f"treegen {__version__} ready; protocol {MODERN_VERSION} (+ legacy {', '.join(LEGACY_VERSIONS)}); "
         f"folders: {ws.roots_text()}")
    try:
        while True:
            line = stdin.readline()
            if not line:
                return 0
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line.decode("utf-8") if isinstance(line, bytes) else line)
            except (ValueError, UnicodeDecodeError) as e:
                resp = Server._error(None, ERR_PARSE, f"parse error: {e}")
            else:
                resp = server.handle(msg)
            if resp is not None:
                out.write(json.dumps(resp, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
                out.flush()
    finally:
        sys.stdout = real_stdout


def run(root: str = ".", library: str | None = None, allow: list | tuple = ()) -> int:
    for a in allow:
        if not Path(a).is_dir():
            _log(f"warning: --allow {a} is not an existing folder")
    return serve_stdio(Workspace(root, library, allow))
