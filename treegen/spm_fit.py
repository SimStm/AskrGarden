"""Fronds of a converted SpeedTree file, turned to meet the leaves they carry.

The file keeps where each leaf on a frond stands, and the card says where its anchors are. Those points give what the file
does not say: which way the stem under the frond leaves its parent, how far the frond is turned about it and whether it is
mirrored. The converted project is grown once to compare. Product notes: knowledge/product/spm-import.md.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from . import graph
from .nodes import foliage as fo

ENOUGH = 3  # anchors a frond needs to be fitted
MISS = 0.15  # most distance left between anchors and leaves, in lengths of the stem
TURNS = 24  # turns about the stem tried for each frond
PLAIN = 1.3  # a stem keeps its length while that leaves at most this many times the distance another length would


class _Quiet:
    """Stands for the context of a node."""

    def warn(self, *_):
        pass


def _by_frond(conv, params: dict, fronds, record: dict, turned=None) -> dict:
    """``{frond: {mirror: (places of the anchors on our frond, places in the file)}}`` for one node of fronds.
    ``turned``: degrees to turn each frond about its stem first."""
    found: dict = {}
    along = fronds.blade.along.copy()
    if turned is not None:
        along[:, :, 1] += np.reshape(turned, (-1, 1))
    for mirror in (1, -1):
        as_if = replace(fronds, blade=replace(fronds.blade, along=along, mirror=np.full(fronds.count, float(mirror))))
        for kid in record["kids"]:
            p = params[kid["node"]]
            grown = fo._on_leaves(_Quiet(), p, as_if)
            place = {row: conv._to_meters(conv.node_by_guid[g].position) for g, row in kid["rows"].items()}
            for at, row in zip(grown["at"], grown["rows"]) if grown is not None else ():
                pair = found.setdefault(int(p["saved"][row][0]), {}).setdefault(mirror, ([], []))
                pair[0].append(at)
                pair[1].append(place[row])
    return {i: {m: (np.array(a), np.array(b)) for m, (a, b) in v.items()} for i, v in found.items() if len(v) == 2}


def _tries(conv, params: dict, fronds, record: dict):
    """``(turn, frond, mirror, ours, in the file)`` for every turn and side a frond may have."""
    for turn in np.arange(TURNS) * 360.0 / TURNS:
        for i, sides in _by_frond(conv, params, fronds, record, np.full(fronds.count, turn)).items():
            for mirror, (a, b) in sides.items():
                yield turn, i, mirror, a, b


def _turn_and_size(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, float]:
    """The rotation and factor that take the points ``a`` closest to ``b``, both about the origin."""
    u, _, w = np.linalg.svd(a.T @ b)
    turn = (u @ np.diag([1.0, 1.0, np.sign(np.linalg.det(u @ w))]) @ w).T
    return turn, float(np.clip(np.sqrt((b * b).sum() / max((a * a).sum(), 1e-18)), 0.7, 1.4))


def _grow(doc: dict, base_dir: str, records: list, cache) -> dict:
    out: dict = {}
    for r in records:
        out.update(graph.evaluate(doc, target=r["node"], base_dir=base_dir, cache=cache)[0])
    return out


def fit(conv, doc: dict) -> int:
    """Change ``doc`` in place; returns how many fronds were fitted."""
    params = {n["id"]: n["params"] for n in doc["graph"]["nodes"]}
    source = {e["to"]: e["from"].split(".")[0] for e in doc["graph"]["edges"]}
    every = [r for layers in conv.leaf_rows.values() for r in layers]
    records = []
    for guid in conv.leaf_rows:
        for r in conv.leaf_rows[guid]:
            if "cover_start" not in params[r["node"]]:
                continue
            kids = [k for k in every if source.get(k["node"] + ".parents") == r["node"] and len(params[k["node"]]["saved"][0]) == 2]
            if kids:
                carrier = {row: conv.node_by_guid[g].parent_guid for g, row in r["rows"].items()}
                records.append({**r, "kids": kids, "carrier": carrier})
    if not records:
        return 0
    cache, done, fitted = graph.Cache(), set(), set()
    out = _grow(doc, conv.out_dir, records, cache)
    for r in records:
        fronds = out[r["node"]]["foliage"]
        best: dict = {}
        for _, i, mirror, a, b in _tries(conv, params, fronds, r):
            stem = r["carrier"].get(i)
            if stem not in conv.stem_row or stem not in conv.to_fit or len(a) < ENOUGH:
                continue
            base = np.asarray(fronds.skeleton.stems[int(fronds.stems[i])].points[0], float)
            turn, size = _turn_and_size(a - base, b - base)
            free, left = (float(np.linalg.norm((a - base) @ turn.T * k - (b - base), axis=1).mean()) for k in (size, 1.0))
            if left > PLAIN * free:
                left = free
            else:
                size = 1.0
            if i not in best or left < best[i][0]:
                best[i] = left, turn, size
        for i, (left, turn, size) in best.items():
            stem = r["carrier"][i]
            hit = conv.stem_row[stem]
            row = params[conv.mapped_branch[hit[0]]["node_id"]]["saved"][hit[1]]
            pts = np.array(row[1:]).reshape(-1, 3)
            if left > MISS * fronds.skeleton.stems[int(fronds.stems[i])].length:
                continue
            row[1:] = [round(float(v), 4) for v in ((pts - pts[0]) @ turn.T * size + pts[0]).ravel()]
            fitted.add((r["node"], i))
            done.add(stem)
    for stem in conv.to_fit - done:  # not enough to go by: the stem follows the middle of what it carries
        gen_guid, k = conv.stem_row[stem]
        node = conv.node_by_guid[stem]
        knots = conv._stem_knots(node, conv.model.generators[gen_guid], fit=False)
        row = params[conv.mapped_branch[gen_guid]["node_id"]]["saved"][k]
        row[1:] = [round(float(v), 4) for p in knots for v in p]
    out = _grow(doc, conv.out_dir, records, cache)
    for r in records:
        p, fronds = params[r["node"]], out[r["node"]]["foliage"]
        plain = graph.evaluate({**doc, "graph": {**doc["graph"], "nodes": [
            {**n, "params": {**n["params"], "roll": 0.0}} if n["id"] == r["node"] else n for n in doc["graph"]["nodes"]]}},
            target=r["node"], base_dir=conv.out_dir, cache=cache)[0][r["node"]]["foliage"]
        turns, flips = plain.blade.along[:, 0, 1].copy(), fronds.blade.mirror.copy()
        table = fronds.skeleton.table
        best = {}
        for turn, i, mirror, a, b in _tries(conv, params, fronds, r):
            left = float(np.linalg.norm(a - b, axis=1).mean())
            if (r["node"], i) in fitted and (i not in best or left < best[i][0]):
                best[i] = left, turn, mirror
        extra = np.zeros(fronds.count)
        for i, (_, turn, mirror) in best.items():
            extra[i], flips[i] = turn, mirror
        for i, sides in _by_frond(conv, params, fronds, r, extra).items():
            if i not in best:
                continue
            a, b = sides[int(flips[i])]
            stem = np.full(len(a), int(fronds.stems[i]))
            middle, along, _ = table.sample(stem, table.closest(stem, a))
            a, b = a - middle, b - middle
            a, b = (v - along * (v * along).sum(1)[:, None] for v in (a, b))
            extra[i] += np.degrees(np.arctan2((np.cross(a, b) * along).sum(), (a * b).sum()))
        turns += extra
        p["turn"] = {"value": 0.0, "variance": 180.0}
        p["mirror"] = 0.5
        p["saved_draws"] = [c for c in p["saved_draws"] if c[0] not in ("turn", "mirror")] + [
            ["turn", *(round(float(v), 5) for v in ((turns + 180.0) % 360.0) / 360.0)],
            ["mirror", *(0.0 if v < 0 else 1.0 for v in flips)]]
    return len(done)
