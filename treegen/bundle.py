"""``.treegenz`` bundles: a zip of a project and every file it references, for sharing.

Layout (knowledge/product/file-format.md): ``project.treegen.json`` at the root, ``bundle.json``
(``{"format": "treegen-bundle", "bundle_version": 1}``), and each referenced file under its path relative to the
project. Files outside the project folder go under ``external/<n>/`` (one folder per source folder, so a
PBRGenerator manifest keeps its maps beside it) and the document is rewritten to point there. The zip is
deterministic: sorted entries, fixed timestamps.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import zipfile

from . import project
from .nodes import REGISTRY
from .seasons import PICTURES

BUNDLE_FORMAT = "treegen-bundle"
BUNDLE_VERSION = 1
PROJECT_NAME = "project.treegen.json"  # kept, so versions up to 1.5 still open a new bundle
_DATE = (1980, 1, 1, 0, 0, 0)


class _Mapper:
    """Maps absolute file paths to bundle paths."""

    def __init__(self, base: str):
        self.base = base
        self.folders: dict[str, str] = {}
        self.files: dict[str, str] = {}  # bundle path -> absolute path

    def folder(self, abs_folder: str) -> str:
        rel = os.path.relpath(abs_folder, self.base)
        if not rel.startswith(".."):
            return "" if rel == "." else rel.replace("\\", "/")
        if abs_folder not in self.folders:
            self.folders[abs_folder] = f"external/{len(self.folders) + 1}"
        return self.folders[abs_folder]

    def add(self, abs_path: str) -> str:
        folder = self.folder(os.path.dirname(abs_path))
        name = (folder + "/" if folder else "") + os.path.basename(abs_path)
        self.files[name] = abs_path
        return name


def _refs(doc: dict):
    """Yield (params dict, key, kind) for every file reference in the document."""
    for node in doc.get("graph", {}).get("nodes", []):
        spec = REGISTRY.get(node.get("type"))
        if spec is None:
            continue
        params = node.setdefault("params", {})
        for p in spec.params:
            v = params.get(p.name)
            if p.kind == "path" and isinstance(v, str) and v:
                yield params, p.name, "path"
            elif p.kind == "texture" and isinstance(v, dict) and isinstance(v.get("path"), str) and v["path"]:
                yield params, p.name, "texture"
            elif p.name == "seasons" and isinstance(v, dict):
                for row in v.values():
                    for slot in PICTURES if isinstance(row, dict) else ():
                        if isinstance(row.get(slot), dict) and row[slot].get("path"):
                            yield row, slot, "texture"


def pack(path: str, out: str | None = None) -> str:
    """Write ``<name>.treegenz`` next to the project (or to ``out``); returns its path."""
    src = os.path.abspath(path)
    base = os.path.dirname(src)
    doc = copy.deepcopy(project.load(src))
    mapper = _Mapper(base)
    for params, key, kind in _refs(doc):
        rel = params[key] if kind == "path" else params[key]["path"]
        abs_path = os.path.normpath(os.path.join(base, rel))
        if not os.path.isfile(abs_path):
            print(f"warning: missing file not bundled: {rel}", file=sys.stderr)
            continue
        new = mapper.add(abs_path)
        if kind == "path":
            params[key] = new
        else:
            params[key] = {**params[key], "path": new}
        if abs_path.lower().endswith("_manifest.json"):
            _add_manifest_files(abs_path, mapper)
    if out is None:
        out = os.path.join(base, project.stem(src) + ".treegenz")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    entries = {PROJECT_NAME: project.dumps(doc).encode("utf-8"),
               "bundle.json": (json.dumps({"format": BUNDLE_FORMAT, "bundle_version": BUNDLE_VERSION}, indent=2)
                               + "\n").encode("utf-8")}
    for name, abs_path in mapper.files.items():
        with open(abs_path, "rb") as fh:
            entries[name] = fh.read()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, _DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, entries[name])
    return out


def _add_manifest_files(manifest: str, mapper: _Mapper) -> None:
    try:
        data = json.loads(open(manifest, encoding="utf-8").read())
    except (OSError, ValueError):
        return
    folder = os.path.dirname(manifest)
    for row in data.get("files", []):
        f = row.get("file")
        if not isinstance(f, str):
            continue
        abs_path = os.path.normpath(os.path.join(folder, f))
        if not abs_path.startswith(folder + os.sep) or not os.path.isfile(abs_path):
            print(f"warning: manifest file not bundled: {f}", file=sys.stderr)
            continue
        prefix = mapper.folder(folder)
        mapper.files[(prefix + "/" if prefix else "") + f.replace("\\", "/")] = abs_path


def unpack(path: str, out: str | None = None) -> str:
    """Unzip a bundle into a folder (default: beside it, named after it); returns the project file path."""
    src = os.path.abspath(path)
    if out is None:
        out = os.path.splitext(src)[0]
    out = os.path.abspath(out)
    with zipfile.ZipFile(src) as zf:
        names = zf.namelist()
        if "bundle.json" not in names or PROJECT_NAME not in names:
            raise ValueError(f"{path}: not a treegen bundle (bundle.json or {PROJECT_NAME} missing)")
        meta = json.loads(zf.read("bundle.json"))
        if meta.get("format") != BUNDLE_FORMAT or int(meta.get("bundle_version", 0)) > BUNDLE_VERSION:
            raise ValueError(f"{path}: unsupported bundle {meta}")
        for name in names:
            target = os.path.normpath(os.path.join(out, name))
            if os.path.isabs(name) or not (target == out or target.startswith(out + os.sep)):
                raise ValueError(f"{path}: unsafe path in bundle: {name}")
        for name in names:
            if name.endswith("/"):
                continue
            target = os.path.join(out, name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as fh:
                fh.write(zf.read(name))
    return os.path.join(out, PROJECT_NAME)
