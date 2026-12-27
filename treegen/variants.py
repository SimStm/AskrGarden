"""Variants: several trees of one project in one export, in size classes, with the weights a scatter tool needs.

A class is an age of the same tree: ``sapling``, ``young``, ``mature`` (the project as it is) and ``dead`` (mature, bare,
with part of its thin branches gone). Each variant gets its own seed; the first mature one keeps the project's. The
list goes to ``<name>_variants.json``. Product notes: knowledge/product/variants.md.
"""

from __future__ import annotations

import copy
import json
import os
import re

from . import __version__
from .nodes.base import REGISTRY
from .project import migrate

# age: the ages the variants of the class are spread over; weight: share of the trees inside a forest; edge: at its border.
CLASSES = {
    "sapling": {"age": (0.12, 0.25), "weight": 0.15, "edge": 0.4},
    "young": {"age": (0.45, 0.7), "weight": 0.25, "edge": 0.4},
    "mature": {"age": (1.0, 1.0), "weight": 0.55, "edge": 0.15},
    "dead": {"age": (1.0, 1.0), "weight": 0.05, "edge": 0.05},
}
MOST = 32
HEIGHT_FIRST = 0.8  # of the age modifier: a young tree is still shorter than a grown one
FALLEN = 0.35  # part of the last branches a dead tree has lost


def parse(spec) -> dict[str, int]:
    """``{class: count}`` in the order of ``CLASSES``, from ``"sapling:1,mature:3"``, ``"4"`` (mature) or a dict."""
    if isinstance(spec, str):
        rows = {}
        for part in filter(None, (s.strip() for s in spec.split(","))):
            name, colon, count = part.partition(":")
            if not colon:
                name, count = ("mature", name) if name.isdigit() else (name, "1")
            if not count.strip().isdigit():
                raise ValueError(f"variants: {part!r} is not class:count")
            rows[name.strip()] = rows.get(name.strip(), 0) + int(count)
    elif isinstance(spec, dict):
        rows = dict(spec)
    else:
        raise ValueError("variants must be text like 'sapling:1,mature:3' or an object {class: count}")
    for name, count in rows.items():
        if name not in CLASSES:
            raise ValueError(f"unknown variant class {name!r}; choose from {list(CLASSES)}")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError(f"variants: {name} needs a whole number, 0 or more")
    out = {name: rows[name] for name in CLASSES if rows.get(name)}
    total = sum(out.values())
    if not 1 <= total <= MOST:
        raise ValueError(f"variants: ask for 1 to {MOST} trees in all, not {total}")
    return out


def _stem(doc: dict) -> str:
    out = next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")
    return out.get("params", {}).get("name") or "tree"


def _letter(i: int) -> str:
    return chr(65 + i % 26) + (str(i // 26) if i >= 26 else "")


def plan(doc: dict, spec) -> list[dict]:
    """One row per variant: name, class, seed, age and weights. The weight of a class is shared by its variants, and the
    weights of the classes asked for add up to 1."""
    counts = parse(spec)
    stem, seed = _stem(doc), int(doc.get("seed", 0))
    total = {k: sum(CLASSES[c][k] for c in counts) for k in ("weight", "edge")}
    order = sorted(counts, key=lambda c: c != "mature")  # the first mature tree is the one in the project
    rows, k = {}, 0
    for c in order:
        lo, hi = CLASSES[c]["age"]
        for i in range(counts[c]):
            rows[c, i] = {
                "name": f"{stem}_{_letter(i)}" if list(counts) == ["mature"] else f"{stem}_{c}_{_letter(i)}",
                "class": c, "seed": seed + k, "age": round(lo + (hi - lo) * (i + 0.5) / counts[c], 4),
                "weight": round(CLASSES[c]["weight"] / total["weight"] / counts[c], 4),
                "edge_weight": round(CLASSES[c]["edge"] / total["edge"] / counts[c], 4)}
            k += 1
    return [rows[c, i] for c in counts for i in range(counts[c])]


def _split(end: str) -> tuple[str, str]:
    node, _, port = end.rpartition(".")
    return node, port


def _on_last_skeleton(doc: dict, kind: str, params: dict) -> int:
    """Put a modifier between the finished skeletons and what is built on them (bark, leaves, knots). Returns how many."""
    g = doc["graph"]
    types = {n["id"]: n["type"] for n in g["nodes"]}
    made: dict[str, str] = {}
    for e in g["edges"]:
        src, port = _split(e["from"])
        to, _ = _split(e["to"])
        given = {p.name: p.type for p in REGISTRY[types[src]].outputs}
        if given.get(port) != "skeleton" or any(p.type == "skeleton" for p in REGISTRY[types[to]].outputs):
            continue
        if e["from"] not in made:
            made[e["from"]] = f"variant_{kind}" + (f"_{len(made)}" if made else "")
        e["from"] = made[e["from"]] + ".skeleton"
    for source, new in made.items():
        g["nodes"].append({"id": new, "type": kind, "params": dict(params)})
        g["edges"].append({"from": source, "to": f"{new}.skeleton"})
    return len(made)


def _bare(doc: dict) -> None:
    """Take the leaves off; what else grows on the bark (decals, knots) stays. A plant made only of leaves keeps them."""
    g = doc["graph"]
    types = {n["id"]: n["type"] for n in g["nodes"]}
    into: dict[str, list[str]] = {}
    for e in g["edges"]:
        into.setdefault(_split(e["to"])[0], []).append(_split(e["from"])[0])

    def leafy(node: str) -> bool:
        return types[node] in ("leaves", "fronds") or any(leafy(n) for n in into.get(node, [])
                                                          if types[n] in ("leaves", "fronds", "fins", "decals"))

    gone = {n for n, t in types.items() if t == "leaf_mesher" and leafy(n)}
    left = [e for e in g["edges"] if not gone & {_split(e["from"])[0], _split(e["to"])[0]}]
    out = next(n for n, t in types.items() if t == "tree_output")
    if any(_split(e["to"])[0] == out for e in left):
        g["edges"] = left
        g["nodes"] = [n for n in g["nodes"] if n["id"] not in gone]


def document(doc: dict, row: dict) -> tuple[dict, list[str]]:
    """The project of one variant and what could not be done to it."""
    doc = migrate(copy.deepcopy(doc))
    doc["seed"] = row["seed"]
    for n in doc["graph"]["nodes"]:
        if n["type"] == "tree_output":
            n.setdefault("params", {})["name"] = row["name"]
    notes = []
    if row["class"] == "dead":
        _bare(doc)
        _on_last_skeleton(doc, "prune", {"select": "newest_level", "knockout": FALLEN})
    if row["age"] < 1:
        aged = [n for n in doc["graph"]["nodes"] if n["type"] == "age"]
        for n in aged:  # the project already says how old the tree is: that is its grown tree
            p = n.setdefault("params", {})
            p["age"] = max(float(p.get("age", 0.5)) * row["age"], 0.02)
        if not aged and not _on_last_skeleton(doc, "age", {"age": row["age"], "height_first": HEIGHT_FIRST}):
            notes.append(f"{row['name']}: this plant has no branches to make younger; only its seed changes")
    return doc, notes


def export(doc: dict, fmts: list[str], out_dir: str, spec, base_dir: str = ".", **options) -> dict:
    """Export every variant into ``out_dir`` and write ``<name>_variants.json``. ``options`` are those of ``api.export``."""
    from . import api

    doc = migrate(doc)
    rows = plan(doc, spec)
    files: list[str] = []
    warnings: list[dict] = []
    said = set()
    trees, species = [], ""
    stats: dict = {}
    stem = _stem(doc)
    for row in rows:
        one, notes = document(doc, row)
        info = api.export(one, fmts, out_dir, base_dir=base_dir, variant={"of": stem, **row}, **options)
        files += [f for f in info["files"] if f not in files]
        for w in [{"node": None, "message": n} for n in notes] + list(info["warnings"]):
            key = w.get("node"), re.sub(re.escape(row["name"]), "", w["message"])
            if key not in said:  # the same remark about every tree is said once
                said.add(key)
                warnings.append(w)
        with open(os.path.join(out_dir, f"{row['name']}_export.json"), encoding="utf-8") as fh:
            made = json.load(fh)
        stats, species = stats or info.get("stats", {}), made["species"]
        trees.append({**row, "height_m": made["height_m"], "crown_radius_m": made["crown_radius_m"],
                      "export": f"{row['name']}_export.json", "files": made["files"]})
    path = os.path.join(out_dir, f"{stem}_variants.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"format": "treegen-variants", "generator": f"treegen {__version__}", "name": stem,
                   "species": species, "variants": trees}, fh, indent=2)
        fh.write("\n")
    files.append(path)
    return {"files": files, "warnings": warnings, "stats": stats, "variants": trees}
