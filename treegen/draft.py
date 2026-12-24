"""The editor's automatic backup: one unsaved tree kept beside the settings file.

The editor sends the open document a few seconds after an edit and clears it once the tree is saved; "Recover draft"
(welcome window, File menu) brings it back after a crash, a closed window or a discarded change. It is a wrapper around
the document, never a project file: it is not listed in the library and does not replace the user's file.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

FORMAT = "askrgarden-draft"
FILE = "draft.json"
MAX_BYTES = 64 * 1024 * 1024


def _file(config_dir: Path) -> Path:
    return config_dir / FILE


def write(config_dir: Path, doc: dict, path: str | None = None, example: bool = False) -> dict:
    if not isinstance(doc, dict) or not isinstance(doc.get("graph"), dict):
        raise ValueError("the draft must be a tree document")
    data = {"format": FORMAT, "version": 1, "saved": time.time(), "name": str(doc.get("name") or ""),
            "path": path or None, "example": bool(example), "doc": doc}
    raw = json.dumps(data, ensure_ascii=False)
    if len(raw) > MAX_BYTES:
        raise ValueError("the tree is too large for a draft")
    config_dir.mkdir(parents=True, exist_ok=True)
    tmp = config_dir / f"{FILE}.{os.getpid()}.tmp"
    tmp.write_text(raw, encoding="utf-8")
    os.replace(tmp, _file(config_dir))
    return info(config_dir)


def read(config_dir: Path) -> dict | None:
    """The saved draft, or None when there is none (or it cannot be read)."""
    try:
        data = json.loads(_file(config_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("doc"), dict):
        return None
    return data


def info(config_dir: Path, with_doc: bool = False) -> dict:
    """``{exists, saved, name, path, example}``; with ``with_doc`` also the document."""
    data = read(config_dir)
    if data is None:
        return {"exists": False}
    out = {"exists": True, **{k: data.get(k) for k in ("saved", "name", "path", "example")}}
    if with_doc:
        out["doc"] = data["doc"]
    return out


def clear(config_dir: Path) -> dict:
    _file(config_dir).unlink(missing_ok=True)
    return {"exists": False}
