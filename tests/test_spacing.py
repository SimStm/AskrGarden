"""Leaves and branches left out for touching others (treegen/spacing.py)."""

import copy

import numpy as np

from treegen import api, presets, spacing
from treegen.nodes import foliage as F


def _greedy(points, sizes, k, order):
    keep = []
    for i in np.argsort(order, kind="stable"):
        if all(np.linalg.norm(points[i] - points[j]) >= k * 0.5 * (sizes[i] + sizes[j]) for j in keep):
            keep.append(i)
    return sorted(keep)


def test_spreading_equals_going_one_by_one():
    rng = np.random.default_rng(3)
    p, s, order = rng.random((400, 3)), 0.1 + 0.1 * rng.random(400), rng.random(400)
    kept = np.nonzero(spacing.spread_leaves(p, s, 0.8, order))[0]
    assert kept.tolist() == _greedy(p, s, 0.8, order) and 20 < len(kept) < 300


def test_near_finds_every_pair(monkeypatch):
    monkeypatch.setattr(spacing, "CHUNK", 50)
    rng = np.random.default_rng(1)
    a, b = rng.random((90, 3)), rng.random((120, 3))
    got = {(int(i), int(j)) for ii, jj, _ in spacing.near(a, b, 0.2) for i, j in zip(ii, jj)}
    d = np.linalg.norm(a[:, None] - b[None], axis=2)
    assert got == {tuple(x) for x in np.argwhere(d <= 0.2).tolist()}


def _doc(**params):
    doc = copy.deepcopy(presets.broadleaf())
    for n in doc["graph"]["nodes"]:
        n["params"].update(params.get(n["type"], {}))
    return doc


def _leaves(r):
    return r.stats["leaf_cards"]


def test_leaves_are_thinned_and_the_rest_stays(monkeypatch):
    seen = {}
    real = F._with_room
    monkeypatch.setattr(F, "_with_room", lambda ctx, f, p, key: seen.setdefault(p["spacing"], (f, real(ctx, f, p, key)))[1])
    full = api.build(_doc(), lods=[0])
    thin = api.build(_doc(leaves={"spacing": 0.6}), lods=[0])
    before, after = seen[0.6]
    assert 0.2 * _leaves(full) < _leaves(thin) < _leaves(full) and after.count < before.count
    assert {tuple(x) for x in after.positions} <= {tuple(x) for x in before.positions}
    mid = after.positions + after.yaxis * (after.sizes * 0.5)[:, None]
    for i, j, d in spacing.near(mid, mid, 0.6 * after.sizes.max()):
        assert not ((i != j) & (d < 0.3 * (after.sizes[i] + after.sizes[j]))).any()


def test_leaves_stay_out_of_the_bark():
    skel_leaves = []
    real = spacing.inside_bark

    def spy(points, sizes, own, skel):
        out = real(points, sizes, own, skel)
        skel_leaves.append((points, own, skel, out))
        return out

    spacing.inside_bark, _ = spy, None
    try:
        doc = _doc(leaves={"clear_of_bark": True, "select": "all", "count": 40})
        api.build(doc, lods=[0])
    finally:
        spacing.inside_bark = real
    points, own, skel, out = skel_leaves[0]
    trunk = skel.stems[0]
    t = skel.table.closest(np.zeros(len(points), int), points)
    axis, _, r = skel.table.sample(np.zeros(len(points), int), t)
    deep = (np.linalg.norm(points - axis, axis=1) < 0.7 * r) & (own != 0) & (t > 0) & (t < 1)
    assert trunk.level == 0 and out[deep].all()


def test_branches_with_room_do_not_change_the_others():
    a = api.tree_stems(_doc())["stems"]
    b = api.tree_stems(_doc(branches={"clearance": 0.15}))["stems"]
    gone = [s["path"] for s in b if s.get("hidden")]
    assert 0 < len(gone) < 0.9 * len(b) and [s["path"] for s in a] == [s["path"] for s in b]
    assert all(x["points"] == y["points"] for x, y in zip(a, b))
    first = next(p for p in gone if p.rsplit("/", 1)[0] not in gone)
    node = first.rsplit("/", 1)[1].split(":")[0]
    doc = _doc(branches={"clearance": 0.15})
    next(n for n in doc["graph"]["nodes"] if n["id"] == node)["params"]["edits"] = [{"stem": first, "hide": False}]
    back = {s["path"]: s for s in api.tree_stems(doc)["stems"]}
    assert not back[first].get("hidden")
