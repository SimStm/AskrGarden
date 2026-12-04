"""Tidy node positions of the built-in documents (treegen/layouts.py, treegen/layouts.json)."""

from __future__ import annotations

import json

from treegen import api, layouts, presets, species


def _keys():
    return [f"preset:{k}" for k in presets.BASE_PRESETS] + [f"species:{s}" for s in species.SPECIES]


def test_table_covers_every_builtin_document():
    table = layouts.table()
    for key in _keys():
        assert key in table, f"{key} has no tidy layout: run node scripts/layout_samples.mjs"
    assert set(table) == set(_keys()), "layouts.json has entries for unknown documents"


def test_new_documents_use_the_tidy_positions():
    for name in ("broadleaf", "bush", "oak" if "oak" in species.SPECIES else next(iter(species.SPECIES))):
        doc = api.new_project(name)
        key = f"preset:{name}" if name in presets.BASE_PRESETS else f"species:{name}"
        ids = {n["id"] for n in doc["graph"]["nodes"]}
        assert set(layouts.table()[key]) == ids, f"{key} is stale: run node scripts/layout_samples.mjs"
        for nid, xy in layouts.table()[key].items():
            assert doc["editor"]["positions"][nid] == xy


def test_apply_ignores_unknown_nodes_and_keys():
    doc = {"graph": {"nodes": [{"id": "a"}]}, "editor": {"positions": {"a": [1, 2]}}}
    assert layouts.apply(doc, "preset:nope")["editor"]["positions"] == {"a": [1, 2]}
    json.dumps(doc)
