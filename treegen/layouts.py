"""Tidy node positions of the built-in documents (presets and the species library).

``treegen/layouts.json`` maps a layout key (``preset:<name>``, ``species:<id>``) to ``{node id: [x, y]}``. It is
written by ``node scripts/layout_samples.mjs``, which runs the editor's own automatic layout (ELK, the options of
``web/src/graphLayout.ts``) over the built documents. ``new_document(..., layout=key)`` applies it, so
``askrgarden-cli new``, the editor's New-from-preset, ``scripts/make_samples.py`` and ``scripts/make_library.py`` all produce
the same tidy documents and ``samples/`` stays in step with the code. Positions are editor state only: they never
change geometry. A node missing from the table keeps the position the generator gave it.
"""

from __future__ import annotations

import json
import os

TABLE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "layouts.json")
_table: dict | None = None


def table() -> dict:
    global _table
    if _table is None:
        try:
            with open(TABLE_PATH, encoding="utf-8") as fh:
                _table = json.load(fh).get("layouts", {})
        except (OSError, ValueError):
            _table = {}
    return _table


def apply(doc: dict, key: str) -> dict:
    """Write the tidy positions for ``key`` into ``doc["editor"]["positions"]`` (in place) and return ``doc``."""
    known = table().get(key)
    if known:
        pos = doc.setdefault("editor", {}).setdefault("positions", {})
        ids = {n["id"] for n in doc["graph"]["nodes"]}
        for nid, xy in known.items():
            if nid in ids:
                pos[nid] = [int(xy[0]), int(xy[1])]
    return doc
