"""Growth nodes: stem_fork, fronds, lsystem; presets fern, grass_tuft, forked_oak."""

from __future__ import annotations

import importlib.util
import json
import os
import time

import numpy as np
import pytest

from treegen import api, graph, layouts, presets, project
from treegen.material import DEFAULT_LEAF
from treegen.mesh import Mesh, cards
from treegen.nodes.base import REGISTRY, EvalContext
from treegen.nodes.foliage import eval_fronds
from treegen.nodes.generators import SELECT_OPTIONS, eval_lsystem
from treegen.nodes.modifiers import eval_stem_fork
from treegen.skeleton import Skeleton, transport_frames


def _n(nid: str, ntype: str, **params) -> dict:
    return {"id": nid, "type": ntype, "params": REGISTRY[ntype].full_params(params)}


def _edges(*pairs: tuple[str, str]) -> list[dict]:
    return [{"from": a, "to": b} for a, b in pairs]


def _doc(nodes: list[dict], edges: list[dict], seed: int = 1234, name: str = "test") -> dict:
    return project.new_document(name, seed, nodes, edges)


def _children_start_on_parents(skel: Skeleton, tol: float = 1e-6) -> None:
    for s in skel.stems:
        if s.parent < 0:
            continue
        p, _, _ = skel.stems[s.parent].sample(s.parent_t)
        assert np.linalg.norm(s.points[0] - p) < tol + 1e-3 * skel.stems[s.parent].length


# ---- stem_fork ---------------------------------------------------------------------------------------------------


def _fork_doc(seed: int = 1234, **fork_params) -> dict:
    fork = dict(select="level_0", at=0.6, count=3, repeat=1, wobble=0.0)
    fork.update(fork_params)
    nodes = [
        _n("trunk", "trunk", count=1, length=6.0, base_radius=0.3, wobble=0.0, segments=12,
           tip_radius_ratio=0.15, flare=0.0),
        _n("fork", "stem_fork", **fork),
        _n("leaves", "leaves", select="newest_level", count=2, size=0.2, tip_cluster=1),
        _n("bark_mat", "pbr_material", name="bark"),
        _n("leaf_mat", "pbr_material", name="leaves", alpha_mode="mask", double_sided=True),
        _n("bark", "bark_mesher"),
        _n("foliage", "leaf_mesher"),
        _n("out", "tree_output", name="fork_test"),
    ]
    edges = _edges(("trunk.skeleton", "fork.skeleton"), ("fork.skeleton", "bark.skeleton"),
                   ("fork.skeleton", "leaves.skeleton"), ("bark_mat.material", "bark.material"),
                   ("leaf_mat.material", "foliage.material"), ("leaves.foliage", "foliage.foliage"),
                   ("bark.mesh", "out.meshes"), ("foliage.mesh", "out.meshes"))
    return _doc(nodes, edges, seed=seed)


def test_stem_fork_truncates_and_splits():
    doc = _fork_doc()
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "fork"]
    trunk0 = res["trunk"]["skeleton"].stems[0]
    sk = res["fork"]["skeleton"]
    trunk = sk.stems[0]
    cut_pos = trunk0.sample(0.6)[0]
    assert abs(trunk.length - 0.6 * trunk0.length) < 1e-6
    assert np.all(trunk.points[:, 1] <= cut_pos[1] + 1e-9)
    assert np.allclose(trunk.points[-1], cut_pos, atol=1e-9)
    # count limbs + count^2 grandchildren
    assert len(sk.stems) == 1 + 3 + 9
    assert [s.level for s in sk.stems[1:]].count(1) == 3
    assert [s.level for s in sk.stems[1:]].count(2) == 9
    for i, s in enumerate(sk.stems):
        if s.parent >= 0:
            assert s.parent < i
            assert s.level == sk.stems[s.parent].level + 1
            assert s.parent_t == 1.0
    _children_start_on_parents(sk)

    # pipe-model continuity at each fork
    e = 2.3
    kids = sk.children()
    r0 = float(trunk.radii[-1])
    bases = [float(sk.stems[c].radii[0]) for c in kids[0]]
    assert len(bases) == 3
    assert abs(r0 ** e - sum(b ** e for b in bases)) <= 1e-6 * r0 ** e
    for c in kids[0]:
        limb = sk.stems[c]
        gc = kids[c]
        assert len(gc) == 3
        r_cut = float(limb.radii[-1])
        assert abs(r_cut ** e - sum(float(sk.stems[g].radii[0]) ** e for g in gc)) <= 1e-6 * r_cut ** e
        for g in gc:
            assert sk.stems[g].level == 2
            assert sk.stems[g].parent == c

    res2, _ = graph.evaluate(doc, cache=None)
    for a, b in zip(sk.stems, res2["fork"]["skeleton"].stems):
        assert np.array_equal(a.points, b.points) and np.array_equal(a.radii, b.radii)


def test_stem_fork_repeat_zero_and_param_changes():
    res, _ = graph.evaluate(_fork_doc(repeat=0), cache=None)
    sk = res["fork"]["skeleton"]
    assert len(sk.stems) == 1 + 3
    assert all(s.level == 1 and s.parent == 0 and s.parent_t == 1.0 for s in sk.stems[1:])
    _children_start_on_parents(sk)

    doc = _fork_doc(count=4, at=0.4, repeat=0, up_bend=0.0, gravity=0.0, wobble=0.0, angle=40.0)
    res, _ = graph.evaluate(doc, cache=None)
    sk = res["fork"]["skeleton"]
    assert abs(sk.stems[0].length - 0.4 * res["trunk"]["skeleton"].stems[0].length) < 1e-6
    assert len(sk.stems) == 1 + 4
    tan = sk.stems[0].sample(1.0)[1]
    for s in sk.stems[1:]:
        d = (s.points[1] - s.points[0]) / np.linalg.norm(s.points[1] - s.points[0])
        assert abs(float(np.dot(d, tan)) - np.cos(np.radians(40.0))) < 0.02

    doc = _fork_doc(count=2, repeat=1, decay=0.5, length_ratio=0.5, up_bend=20.0, gravity=5.0)
    res, _ = graph.evaluate(doc, cache=None)
    sk = res["fork"]["skeleton"]
    assert len(sk.stems) == 1 + 2 + 4
    _children_start_on_parents(sk)


def test_stem_fork_reattaches_existing_children():
    nodes = [
        _n("trunk", "trunk", count=1, length=6.0, base_radius=0.3, wobble=0.0, segments=12, flare=0.0),
        _n("boughs", "branches", count=4, range_start=0.3, range_end=0.9, length_of_parent=0.3, segments=4,
           wobble=0.0, position_jitter=0.0),
        _n("fork", "stem_fork", select="level_0", at=0.5, count=3, repeat=0, wobble=0.0),
    ]
    doc = _doc(nodes, _edges(("trunk.skeleton", "boughs.parent"), ("boughs.skeleton", "fork.skeleton")))
    res, _ = graph.evaluate(doc, target="fork", cache=None)
    before = res["boughs"]["skeleton"]
    after = res["fork"]["skeleton"]
    assert len(after.stems) == len(before.stems) + 3
    _children_start_on_parents(after)
    # reattach keeps every old child on the truncated parent at the same parent_t
    old_kids = before.stems[1:]
    for old, s in zip(old_kids, after.stems[1:1 + len(old_kids)]):
        assert s.parent == 0
        expect = after.stems[0].sample(old.parent_t)[0]
        assert np.allclose(s.points[0], expect, atol=1e-9)
        assert np.allclose(s.points - old.points, s.points[0] - old.points[0], atol=1e-9)


def test_stem_fork_warns_without_stems_or_selection():
    ctx = EvalContext("fork", 123, ".", [])
    p = REGISTRY["stem_fork"].full_params({})
    out = eval_stem_fork(ctx, {"skeleton": Skeleton()}, p)
    assert ctx.warnings and len(out["skeleton"].stems) == 0

    doc = _fork_doc(select="level_4")
    res, warns = graph.evaluate(doc, cache=None)
    assert any(w["node"] == "fork" for w in warns)
    assert len(res["fork"]["skeleton"].stems) == len(res["trunk"]["skeleton"].stems)


def test_stem_fork_builds_and_validates():
    doc = _fork_doc()
    check = api.validate(doc)
    assert check["ok"], check["errors"][:3]
    r = api.build(doc, lods=[0], cache=None)
    kinds = {m.kind for m in r.lods[0].meshes}
    assert {"bark", "leaves"} <= kinds
    assert r.lods[0].triangles > 0
    assert not r.warnings
    assert not api.validate(_fork_doc(at=0.01))["ok"]


# ---- fronds ------------------------------------------------------------------------------------------------------


def _fronds_doc(seed: int = 99, foliage_source: bool = False, **frond_params) -> dict:
    params = dict(select="newest_level", pairs=5, angle_jitter=0.0)
    params.update(frond_params)
    nodes = [
        _n("trunk", "trunk", count=1, length=3.0, base_radius=0.12, wobble=0.0, segments=12, lean_angle=0.0),
        _n("boughs", "branches", count=3, placement="spiral", range_start=0.2, range_end=0.8, angle=45.0,
           length_of_parent=0.4, segments=6, position_jitter=0.0, roll_jitter=0.0, wobble=0.0, radius_ratio=0.4),
        _n("fronds", "fronds", **params),
        _n("bark_mat", "pbr_material", name="bark"),
        _n("leaf_mat", "pbr_material", name="leaves", alpha_mode="mask", double_sided=True),
        _n("bark", "bark_mesher"),
        _n("foliage", "leaf_mesher"),
        _n("out", "tree_output", name="frond_test"),
    ]
    edges = _edges(("trunk.skeleton", "boughs.parent"), ("boughs.skeleton", "fronds.skeleton"),
                   ("boughs.skeleton", "bark.skeleton"), ("bark_mat.material", "bark.material"),
                   ("leaf_mat.material", "foliage.material"), ("fronds.foliage", "foliage.foliage"),
                   ("bark.mesh", "out.meshes"), ("foliage.mesh", "out.meshes"))
    if foliage_source:
        nodes.append(_n("leaves", "leaves", select="newest_level", count=2, size=0.1, tip_cluster=0))
        edges += _edges(("boughs.skeleton", "leaves.skeleton"), ("leaves.foliage", "fronds.foliage"))
    return _doc(nodes, edges, seed=seed)


def test_fronds_counts_pairs_tip_and_frames():
    doc = _fronds_doc(pairs=5, tip_leaf=False)
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "fronds"]
    sk = res["boughs"]["skeleton"]
    sel = sk.select("newest_level")
    assert sel
    fol = res["fronds"]["foliage"]
    assert fol.count == len(sel) * 5 * 2
    assert fol.skeleton is sk
    assert np.isfinite(fol.positions).all()

    res2, _ = graph.evaluate(_fronds_doc(pairs=5, tip_leaf=True), cache=None)
    fol2 = res2["fronds"]["foliage"]
    assert fol2.count == len(sel) * (5 * 2 + 1)
    for si in sel:
        idx = np.nonzero(fol2.stems == si)[0]
        assert len(idx) == 11
        tip_i = int(idx[-1])
        _, tan, _ = sk.stems[si].sample(1.0)
        assert np.allclose(fol2.yaxis[tip_i], tan, atol=1e-6)

    for a in (fol.xaxis, fol.yaxis, fol.zaxis):
        assert np.allclose(np.linalg.norm(a, axis=1), 1.0, atol=1e-6)
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.xaxis, fol.yaxis))) < 1e-6
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.yaxis, fol.zaxis))) < 1e-6
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.xaxis, fol.zaxis))) < 1e-6
    assert np.allclose(np.cross(fol.xaxis, fol.yaxis), fol.zaxis, atol=1e-6)


def test_fronds_sizes_and_determinism():
    doc = _fronds_doc(pairs=4, size=0.4, droop=0.35, angle_jitter=8.0, tip_leaf=True)
    res, _ = graph.evaluate(doc, cache=None)
    fol = res["fronds"]["foliage"]
    assert np.allclose(fol.sizes, 0.4, atol=1e-12)
    for a in (fol.positions, fol.xaxis, fol.yaxis, fol.zaxis, fol.sizes, fol.phases):
        assert np.isfinite(a).all()
    res2, _ = graph.evaluate(doc, cache=None)
    fol2 = res2["fronds"]["foliage"]
    for name in ("positions", "xaxis", "yaxis", "zaxis", "sizes", "variants", "stems", "phases"):
        assert np.array_equal(getattr(fol, name), getattr(fol2, name))


def test_fronds_size_curve_along_stem():
    curve = {"curve": [[0.0, 0.1], [1.0, 0.5]], "domain": "along_stem"}
    doc = _fronds_doc(pairs=6, range_start=0.0, range_end=1.0, size=curve, tip_leaf=True)
    res, _ = graph.evaluate(doc, cache=None)
    fol = res["fronds"]["foliage"]
    sk = res["boughs"]["skeleton"]
    si = sk.select("newest_level")[0]
    sizes = fol.sizes[np.nonzero(fol.stems == si)[0]]
    assert len(sizes) == 13
    assert sizes[0] < sizes[10] and sizes[-1] > sizes[10]
    assert np.all(np.diff(sizes) >= -1e-12)
    assert sizes[-1] == pytest.approx(0.5, abs=0.02)


def test_fronds_combines_with_existing_foliage():
    plain, _ = graph.evaluate(_fronds_doc(pairs=4, tip_leaf=True), cache=None)
    n_frond = plain["fronds"]["foliage"].count
    res, _ = graph.evaluate(_fronds_doc(foliage_source=True, pairs=4, tip_leaf=True), cache=None)
    leaves_f = res["leaves"]["foliage"]
    fol = res["fronds"]["foliage"]
    assert leaves_f.count > 0
    assert fol.count == leaves_f.count + n_frond
    assert np.array_equal(fol.positions[:leaves_f.count], leaves_f.positions)
    assert np.array_equal(fol.xaxis[:leaves_f.count], leaves_f.xaxis)
    assert np.array_equal(fol.yaxis[:leaves_f.count], leaves_f.yaxis)
    assert fol.skeleton is leaves_f.skeleton

    # no new leaflets and input foliage present: return the input unchanged
    keep, _ = graph.evaluate(_fronds_doc(foliage_source=True, pairs=0, tip_leaf=False), cache=None)
    assert keep["fronds"]["foliage"].count == keep["leaves"]["foliage"].count
    assert np.array_equal(keep["fronds"]["foliage"].positions, keep["leaves"]["foliage"].positions)


def test_fronds_warns_when_empty():
    ctx = EvalContext("fronds", 7, ".", [])
    out = eval_fronds(ctx, {"skeleton": Skeleton(), "foliage": None}, REGISTRY["fronds"].full_params({}))
    assert ctx.warnings and out["foliage"].count == 0
    res, warns = graph.evaluate(_fronds_doc(pairs=0, tip_leaf=False), cache=None)
    assert any(w["node"] == "fronds" for w in warns)
    assert res["fronds"]["foliage"].count == 0


def test_fronds_builds_and_validates():
    for tip in (False, True):
        doc = _fronds_doc(pairs=4, tip_leaf=tip)
        check = api.validate(doc)
        assert check["ok"], check["errors"][:3]
        r = api.build(doc, lods=[0], cache=None)
        kinds = {m.kind for m in r.lods[0].meshes}
        assert {"bark", "leaves"} <= kinds
        assert r.lods[0].triangles > 0
        assert not r.warnings
    assert not api.validate(_fronds_doc(pairs=-1))["ok"]
    assert not api.validate(_fronds_doc(range_end=0.0))["ok"]


def test_fronds_spine_one_card_per_stem_at_base():
    doc = _fronds_doc(style="spine", size=1.0, pairs=0, angle_jitter=0.0)
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "fronds"]
    sk = res["boughs"]["skeleton"]
    sel = sk.select("newest_level")
    fol = res["fronds"]["foliage"]
    assert sel and fol.count == len(sel)
    assert sorted(int(s) for s in fol.stems) == sorted(sel)
    for k, si in enumerate(fol.stems):
        s = sk.stems[int(si)]
        pos, tan0, _ = s.sample(0.0)
        assert np.allclose(fol.positions[k], pos, atol=1e-9)  # anchored at the stem base
        assert np.allclose(fol.yaxis[k], tan0, atol=1e-6)  # y = base tangent
        assert np.allclose(fol.sizes[k], s.length, atol=1e-9)  # 1.0 multiplies the stem length
        up = np.array([0.0, 1.0, 0.0]) - tan0[1] * tan0
        assert np.allclose(fol.zaxis[k], up / np.linalg.norm(up), atol=1e-6)  # z = the sky side of the stem
    for a in (fol.xaxis, fol.yaxis, fol.zaxis):
        assert np.allclose(np.linalg.norm(a, axis=1), 1.0, atol=1e-6)
    assert np.allclose(np.cross(fol.xaxis, fol.yaxis), fol.zaxis, atol=1e-6)

    doubled = _fronds_doc(style="spine", size=2.0, pairs=0)  # pairs ignored in spine style
    res2, _ = graph.evaluate(doubled, cache=None)
    fol2 = res2["fronds"]["foliage"]
    assert fol2.count == len(sel)
    for k, si in enumerate(fol2.stems):
        assert np.allclose(fol2.sizes[k], 2.0 * sk.stems[int(si)].length, atol=1e-9)
    # determinism
    res3, _ = graph.evaluate(_fronds_doc(style="spine", size=1.0, pairs=0), cache=None)
    fol3 = res3["fronds"]["foliage"]
    for name in ("positions", "xaxis", "yaxis", "zaxis", "sizes", "variants", "stems", "phases"):
        assert np.array_equal(getattr(fol, name), getattr(fol3, name))


def test_fronds_spine_bend_along_stem_bends_the_custom_card(tmp_path):
    doc = _fronds_doc(style="spine", size=1.0, pairs=0)
    res, _ = graph.evaluate(doc, cache=None)
    sk = res["boughs"]["skeleton"]
    fol = res["fronds"]["foliage"]
    custom = _flat_strip_card()
    bent = cards.card_mesh(fol, DEFAULT_LEAF, "bent", "custom", "base", "flat", 0.0, 0.12, custom=custom,
                           bend_along_stem=True)
    flat = cards.card_mesh(fol, DEFAULT_LEAF, "flat", "custom", "base", "flat", 0.0, 0.12, custom=custom,
                           bend_along_stem=False)
    n = fol.count
    assert bent.vertex_count == n * len(custom.positions) and flat.vertex_count == bent.vertex_count
    p = bent.positions.reshape(n, 6, 3)
    fp = flat.positions.reshape(n, 6, 3)
    for k in range(n):
        stem = sk.stems[int(fol.stems[k])]
        assert np.allclose(p[k, 0:2].mean(0), stem.points[0], atol=1e-4)  # base row at the stem base
        assert np.allclose(p[k, 4:6].mean(0), stem.points[-1], atol=1e-4)  # tip row at the stem tip
        assert np.allclose(p[k, 2:4].mean(0), stem.sample(0.5)[0], atol=1e-4)  # follows the stem spine
        # the bend follows the stem curve instead of the straight card frame
        assert np.linalg.norm(p[k, 2:4].mean(0) - fp[k, 2:4].mean(0)) > 1e-4
        # normals are the stem normal, tangents the stem binormal; flutter runs base -> tip
        T, N, B = transport_frames(stem.points)
        up = np.array([0.0, 1.0, 0.0]) - T[0][1] * T[0]
        up /= np.linalg.norm(up)
        N = (up @ N[0]) * N + (up @ B[0]) * B  # the sky side at the base, carried along the stem
        assert np.allclose(bent.normals.reshape(n, 6, 3)[k, 2:4], N[len(N) // 2], atol=0.25)
    flut = bent.color0[:, 0].reshape(n, 6)
    assert np.allclose(flut[:, [0, 1]], 0.5) and np.allclose(flut[:, [4, 5]], 1.0)
    assert np.allclose(flut[:, [2, 3]], 0.75)
    bend_ch = bent.color0[:, 2].reshape(n, 6)
    for k in range(n):
        thin = 1.0 - float(sk.stems[int(fol.stems[k])].radii[0]) / 0.12
        assert np.allclose(bend_ch[k, [2, 3]], 0.25 * thin, atol=1e-4)
        assert np.allclose(bend_ch[k, [0, 1]], 0.0, atol=1e-5) and np.allclose(bend_ch[k, [4, 5]], thin, atol=1e-4)
    assert np.all(np.isfinite(bent.positions)) and np.isfinite(bent.tangents).all()

    # lower LODs still build with bent custom cards (subset and clustering paths)
    obj = tmp_path / "card.obj"
    obj.write_text(
        "v -0.1 0 0\nv 0.1 0 0\nv 0.1 0.5 0\nv -0.1 0.5 0\nv 0.1 1 0\nv -0.1 1 0\n"
        "vt 0 0\nvt 1 0\nvt 1 0.5\nvt 0 0.5\nvt 1 1\nvt 0 1\n"
        "vn 0 0 1\n"
        "f 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n"
        "f 4/4/1 3/3/1 5/5/1\nf 4/4/1 5/5/1 6/6/1\n", encoding="utf-8")
    base_doc = _fronds_doc(style="spine", size=1.0, pairs=0)
    base_doc["graph"]["nodes"].append(_n("card", "mesh_input", path="card.obj", scale=1.0))
    for n in base_doc["graph"]["nodes"]:
        if n["type"] == "leaf_mesher":
            n["params"].update(card="custom", bend_along_stem=True)
        if n["type"] == "tree_output":
            n["params"]["lods"] = [1.0, 0.5, 0.1]
    base_doc["graph"]["edges"] += _edges(("card.mesh", "foliage.custom_card"))
    assert api.validate(base_doc)["ok"]
    r = api.build(base_doc, base_dir=str(tmp_path), lods=None, cache=None)
    assert len(r.lods) == 3 and all(lod.triangles > 0 for lod in r.lods)
    assert not r.warnings


def _flat_strip_card() -> Mesh:
    positions = np.array([[-0.1, 0.0, 0.0], [0.1, 0.0, 0.0], [0.1, 0.5, 0.0], [-0.1, 0.5, 0.0],
                          [0.1, 1.0, 0.0], [-0.1, 1.0, 0.0]], float)
    normals = np.tile([0.0, 0.0, 1.0], (6, 1))
    tangents = np.tile([1.0, 0.0, 0.0, 1.0], (6, 1))
    uv = np.zeros((6, 2))
    idx = np.array([[0, 1, 2], [0, 2, 3], [3, 2, 4], [3, 4, 5]], np.uint32)
    return Mesh("card", DEFAULT_LEAF, positions, normals, tangents, uv, np.zeros((6, 4)), uv, uv, idx, "custom")


def _sibling_source_doc() -> dict:
    nodes = [
        _n("trunk", "trunk", count=1, length=3.0, base_radius=0.12, wobble=0.0, segments=10, lean_angle=0.0),
        _n("bough_a", "branches", select="level_0", count=2, angle=45.0, length_of_parent=0.3, segments=3,
           wobble=0.0, position_jitter=0.0, roll_jitter=0.0, range_start=0.2, range_end=0.4),
        _n("bough_b", "branches", select="level_0", count=2, angle=45.0, length_of_parent=0.3, segments=3,
           wobble=0.0, position_jitter=0.0, roll_jitter=0.0, range_start=0.6, range_end=0.8),
        _n("frond_a", "fronds", select="newest_level", style="spine", source_node="bough_a", size=1.0),
        _n("frond_b", "fronds", select="newest_level", style="spine", source_node="bough_b", size=1.0),
        _n("leaves_a", "leaves", select="newest_level", count=2, size=0.1, tip_cluster=0, source_node="bough_a"),
        _n("bark_mat", "pbr_material", name="bark"),
        _n("bark", "bark_mesher"),
        _n("out", "tree_output", name="sibling_test"),
    ]
    edges = _edges(("trunk.skeleton", "bough_a.parent"), ("bough_a.skeleton", "bough_b.parent"),
                   ("bough_b.skeleton", "frond_a.skeleton"), ("bough_b.skeleton", "frond_b.skeleton"),
                   ("bough_b.skeleton", "leaves_a.skeleton"), ("bough_b.skeleton", "bark.skeleton"),
                   ("bark_mat.material", "bark.material"), ("bark.mesh", "out.meshes"))
    return _doc(nodes, edges, seed=11)


def test_fronds_and_leaves_source_node_filter():
    doc = _sibling_source_doc()
    assert api.validate(doc)["ok"]
    res_sk, _ = graph.evaluate(doc, target="bough_b", cache=None)
    sk = res_sk["bough_b"]["skeleton"]
    all_level1 = sk.select("newest_level")
    assert len(all_level1) == 4
    assert {sk.stems[i].node for i in all_level1} == {"bough_a", "bough_b"}
    for node_id, source in (("frond_a", "bough_a"), ("frond_b", "bough_b")):
        res, warns = graph.evaluate(doc, target=node_id, cache=None)
        assert not [w for w in warns if w["node"] == node_id]
        fol = res[node_id]["foliage"]
        assert fol.count == 2
        assert all(fol.skeleton.stems[int(si)].node == source for si in fol.stems)
        assert (fol.sizes > 0).all()
    res_l, warns_l = graph.evaluate(doc, target="leaves_a", cache=None)
    assert not [w for w in warns_l if w["node"] == "leaves_a"]
    leaves = res_l["leaves_a"]["foliage"]
    assert leaves.count == 4  # 2 leaves on each of bough_a's 2 stems only
    assert all(leaves.skeleton.stems[int(si)].node == "bough_a" for si in leaves.stems)
    # an empty source_node keeps every selected stem
    all_doc = _sibling_source_doc()
    for n in all_doc["graph"]["nodes"]:
        if n["type"] == "fronds":
            n["params"]["source_node"] = ""
    res_all, _ = graph.evaluate(all_doc, target="frond_a", cache=None)
    assert res_all["frond_a"]["foliage"].count == 4


def test_catalog_lists_style_source_node_and_bend():
    cat = {n["type"]: n for n in api.describe_nodes()["nodes"]}
    fr = {p["name"]: p for p in cat["fronds"]["params"]}
    assert fr["style"]["default"] == "pairs" and tuple(fr["style"]["options"]) == ("pairs", "spine")
    assert fr["source_node"]["default"] == ""
    lv = {p["name"]: p for p in cat["leaves"]["params"]}
    assert lv["source_node"]["default"] == "" and lv["source_node"]["kind"] == "string"
    lm = {p["name"]: p for p in cat["leaf_mesher"]["params"]}
    assert lm["bend_along_stem"]["default"] is False and lm["bend_along_stem"]["kind"] == "bool"


# ---- lsystem -----------------------------------------------------------------------------------------------------


def _lsystem_doc(seed: int = 1234, **params) -> dict:
    cfg = dict(grammar="binary_tree", iterations=2)
    cfg.update(params)
    nodes = [
        _n("lsys", "lsystem", **cfg),
        _n("leaves", "leaves", select="newest_level", count=2, size=0.15, tip_cluster=1),
        _n("bark_mat", "pbr_material", name="bark"),
        _n("leaf_mat", "pbr_material", name="leaves", alpha_mode="mask", double_sided=True),
        _n("bark", "bark_mesher", radial_segments_min=3, radial_segments_max=8),
        _n("foliage", "leaf_mesher"),
        _n("out", "tree_output", name="lsys_test"),
    ]
    edges = _edges(("lsys.skeleton", "bark.skeleton"), ("lsys.skeleton", "leaves.skeleton"),
                   ("bark_mat.material", "bark.material"), ("leaf_mat.material", "foliage.material"),
                   ("leaves.foliage", "foliage.foliage"), ("bark.mesh", "out.meshes"),
                   ("foliage.mesh", "out.meshes"))
    return _doc(nodes, edges, seed=seed)


@pytest.mark.parametrize("grammar,iterations", [("binary_tree", 2), ("fern", 3), ("bush", 2)])
def test_lsystem_grammars_parenting_and_radii(grammar, iterations):
    doc = _lsystem_doc(grammar=grammar, iterations=iterations)
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "lsys"]
    sk = res["lsys"]["skeleton"]
    assert len(sk.stems) > 5, (grammar, len(sk.stems))
    assert sk.max_level >= 1
    for i, s in enumerate(sk.stems):
        assert np.isfinite(s.points).all() and np.isfinite(s.radii).all()
        base = 0.03 * 0.65 ** s.level
        assert abs(float(s.radii[0]) - base) < 1e-9
        assert abs(float(s.radii[-1]) - base * 0.15) < 1e-9
        if s.parent >= 0:
            assert s.parent < i
            assert s.level == sk.stems[s.parent].level + 1
            p = sk.stems[s.parent].sample(s.parent_t)[0]
            assert np.linalg.norm(s.points[0] - p) < 1e-5
        else:
            assert s.level == 0
            assert np.allclose(s.points[0], [0.0, 0.0, 0.0], atol=1e-9)
    res2, _ = graph.evaluate(doc, cache=None)
    for a, b in zip(sk.stems, res2["lsys"]["skeleton"].stems):
        assert np.array_equal(a.points, b.points) and np.array_equal(a.radii, b.radii)


def test_lsystem_iterations_increase_stems():
    counts = []
    for it in (1, 2, 3):
        res, _ = graph.evaluate(_lsystem_doc(grammar="binary_tree", iterations=it), cache=None)
        counts.append(len(res["lsys"]["skeleton"].stems))
    assert counts[0] < counts[1] < counts[2]


def test_lsystem_custom_rules_and_pure_turtle():
    doc = _lsystem_doc(grammar="custom", axiom="F", rules="F=F[+F][-F]", iterations=1, angle=25.0)
    res, _ = graph.evaluate(doc, cache=None)
    sk = res["lsys"]["skeleton"]
    assert len(sk.stems) == 3
    assert len(sk.stems[0].points) == 2
    assert abs(sk.stems[0].length - 0.5) < 1e-9
    for child in sk.stems[1:]:
        assert child.parent == 0 and child.parent_t == pytest.approx(1.0)
        assert np.allclose(child.points[0], sk.stems[0].points[-1], atol=1e-9)
        assert abs(child.length - 0.5 * 0.85) < 1e-9

    # several rules separated by semicolons; a later rule for the same symbol wins
    doc = _lsystem_doc(grammar="custom", axiom="F", rules="F=FF;F=F", iterations=2)
    res, _ = graph.evaluate(doc, cache=None)
    sk = res["lsys"]["skeleton"]
    assert len(sk.stems) == 1
    assert abs(sk.stems[0].length - 0.5) < 1e-9

    # pure turtle: straight line along +Y, exact positions
    doc = _lsystem_doc(grammar="custom", axiom="FFF", rules="", iterations=1, length=0.25, angle_jitter=0.0,
                       up_bend=0.0, wobble=0.0)
    res, _ = graph.evaluate(doc, cache=None)
    sk = res["lsys"]["skeleton"]
    assert len(sk.stems) == 1
    assert np.allclose(sk.stems[0].points, [[0, 0, 0], [0, 0.25, 0], [0, 0.5, 0], [0, 0.75, 0]], atol=1e-12)

    # no F: warn and empty
    ctx = EvalContext("lsys", 5, ".", [])
    p = REGISTRY["lsystem"].full_params({"grammar": "custom", "axiom": "X", "rules": "X=X", "iterations": 1})
    out = eval_lsystem(ctx, {}, p)
    assert ctx.warnings and len(out["skeleton"].stems) == 0


def test_lsystem_jitter_bend_wobble():
    doc = _lsystem_doc(grammar="binary_tree", iterations=2, angle_jitter=15.0)
    ra, _ = graph.evaluate(doc, cache=None)
    rb, _ = graph.evaluate(doc, cache=None)
    sa, sb = ra["lsys"]["skeleton"], rb["lsys"]["skeleton"]
    assert len(sa.stems) == len(sb.stems)
    for a, b in zip(sa.stems, sb.stems):
        assert np.array_equal(a.points, b.points)
    base, _ = graph.evaluate(_lsystem_doc(grammar="binary_tree", iterations=2, angle_jitter=0.0), cache=None)
    sbase = base["lsys"]["skeleton"]
    assert len(sbase.stems) == len(sa.stems)
    assert any(not np.allclose(a.points, b.points) for a, b in zip(sa.stems, sbase.stems))

    bent, _ = graph.evaluate(_lsystem_doc(grammar="fern", iterations=3, up_bend=15.0, wobble=0.15), cache=None)
    skb = bent["lsys"]["skeleton"]
    assert len(skb.stems) > 5
    for s in skb.stems:
        if s.parent >= 0:
            p = skb.stems[s.parent].sample(s.parent_t)[0]
            assert np.linalg.norm(s.points[0] - p) < 1e-5


def test_lsystem_builds_validates_and_is_fast():
    for grammar, it in (("binary_tree", 3), ("fern", 4), ("bush", 3)):
        doc = _lsystem_doc(grammar=grammar, iterations=it)
        check = api.validate(doc)
        assert check["ok"], check["errors"][:3]
        r = api.build(doc, lods=[0], cache=None)
        assert r.lods[0].triangles > 0
        assert not r.warnings
    assert not api.validate(_lsystem_doc(iterations=8))["ok"]

    t = time.perf_counter()
    res4, _ = graph.evaluate(_lsystem_doc(grammar="fern", iterations=4), target="lsys", cache=None)
    ms4 = (time.perf_counter() - t) * 1000
    assert len(res4["lsys"]["skeleton"].stems) > 20
    assert ms4 < 1000, f"fern iterations 4: {ms4:.0f} ms"
    t = time.perf_counter()
    res5, _ = graph.evaluate(_lsystem_doc(grammar="fern", iterations=5), target="lsys", cache=None)
    ms5 = (time.perf_counter() - t) * 1000
    assert len(res5["lsys"]["skeleton"].stems) > 50
    assert ms5 < 1000, f"fern iterations 5: {ms5:.0f} ms"


# ---- catalog, presets, layouts, samples --------------------------------------------------------------------------

PRESET_BUDGET = {"fern": 20_000, "grass_tuft": 10_000, "forked_oak": 120_000}


def test_catalog_describes_new_nodes():
    cat = {n["type"]: n for n in api.describe_nodes()["nodes"]}
    for ntype, category in (("stem_fork", "modifiers"), ("fronds", "foliage"), ("lsystem", "generators")):
        spec = cat[ntype]
        assert spec["category"] == category
        assert spec["label"]["en"] and spec["label"]["pt"]
        assert spec["help"]["en"] and spec["help"]["pt"]
        assumed = {p["name"] for p in spec["params"]}
        assert "seed_offset" in assumed
        for p in spec["params"]:
            assert p["help"]["en"] and p["help"]["pt"], (ntype, p["name"])
            assert p["label"]["en"] and p["label"]["pt"], (ntype, p["name"])

    assert [p["name"] for p in cat["stem_fork"]["inputs"]] == ["skeleton"]
    assert [p["name"] for p in cat["stem_fork"]["outputs"]] == ["skeleton"]
    sf = {p["name"]: p for p in cat["stem_fork"]["params"]}
    assert sf["select"]["default"] == "newest_level"
    assert tuple(sf["select"]["options"]) == SELECT_OPTIONS
    assert sf["at"]["default"] == 0.65 and sf["at"]["min"] == 0.05 and sf["at"]["max"] == 0.99
    assert sf["count"]["default"] == 3 and sf["count"]["min"] == 2 and sf["count"]["max"] == 8
    assert sf["radius_exponent"]["default"] == 2.3
    assert sf["repeat"]["default"] == 0 and sf["repeat"]["max"] == 3

    assert [p["name"] for p in cat["fronds"]["inputs"]] == ["skeleton", "foliage"]
    assert cat["fronds"]["inputs"][1]["optional"] is True
    assert [p["name"] for p in cat["fronds"]["outputs"]] == ["foliage"]
    fr = {p["name"]: p for p in cat["fronds"]["params"]}
    assert fr["pairs"]["default"] == 12.0 and fr["pairs"]["max"] == 200
    assert fr["size"]["default"] == {"value": 0.5, "variance": 0.08}
    assert fr["tip_leaf"]["default"] is False
    assert fr["angle"]["default"] == 60.0
    assert fr["atlas_variants"]["default"] == [1.0]
    assert fr["pairs"]["varying"] and fr["size"]["varying"] and fr["angle"]["varying"]

    assert cat["lsystem"]["inputs"] == []
    assert [p["name"] for p in cat["lsystem"]["outputs"]] == ["skeleton"]
    ls = {p["name"]: p for p in cat["lsystem"]["params"]}
    assert ls["grammar"]["default"] == "binary_tree"
    assert tuple(ls["grammar"]["options"]) == ("binary_tree", "fern", "bush", "custom")
    assert ls["axiom"]["default"] == "F"
    assert ls["rules"]["default"] == "F=FF+[+F-F-F]-[-F+F+F]"
    assert ls["iterations"]["default"] == 3 and ls["iterations"]["max"] == 7
    assert ls["angle"]["default"] == 25.0
    assert ls["length"]["default"] == 0.5
    assert ls["wobble_frequency"]["default"] == 0.8


@pytest.mark.parametrize("name", list(PRESET_BUDGET))
def test_new_presets_build_and_validate(name):
    doc = api.new_project(name)
    check = api.validate(doc)
    assert check["ok"], check["errors"][:3]
    assert check["warnings"] == []
    assert doc["seed"] == {"fern": 31, "grass_tuft": 52, "forked_oak": 77}[name]
    assert presets.PRESET_CATEGORIES[name] == {"fern": "fern", "grass_tuft": "grass",
                                                "forked_oak": "broadleaf"}[name]
    out = next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")
    assert out["params"]["species"] == {"fern": "fern", "grass_tuft": "grass", "forked_oak": "broadleaf"}[name]
    types = {n["type"] for n in doc["graph"]["nodes"]}
    expected = {"fern": {"lsystem", "fronds", "bark_mesher", "leaf_mesher"},
                "grass_tuft": {"trunk", "fronds", "bark_mesher", "leaf_mesher"},
                "forked_oak": {"trunk", "stem_fork", "branches", "leaves"}}[name]
    assert expected <= types
    r = api.build(doc, lods=[0], cache=None)
    assert r.stats["stems"] > 0
    assert 0 < r.lods[0].triangles < PRESET_BUDGET[name]
    assert not r.warnings
    assert r.stats["build_ms"] < 15000


@pytest.mark.parametrize("name", list(PRESET_BUDGET))
def test_new_presets_are_deterministic(name):
    a, _ = api.build_preview_glb(api.new_project(name), cache=None)
    b, _ = api.build_preview_glb(api.new_project(name), cache=None)
    assert a == b


def test_new_presets_have_layouts():
    table = layouts.table()
    for name in PRESET_BUDGET:
        key = f"preset:{name}"
        assert key in table
        doc = api.new_project(name)
        ids = {n["id"] for n in doc["graph"]["nodes"]}
        assert set(table[key]) == ids
        for nid, xy in table[key].items():
            assert doc["editor"]["positions"][nid] == xy


def test_new_samples_match_the_script(monkeypatch):
    """samples/ is written by scripts/make_samples.py; rerun it after changing the presets or the script."""
    monkeypatch.syspath_prepend("scripts")
    spec = importlib.util.spec_from_file_location("make_samples", os.path.join("scripts", "make_samples.py"))
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    for name, doc in script.documents().items():
        name = name.removesuffix(".askrgarden")
        path = os.path.join("samples", f"{name}.askrgarden")
        assert os.path.isfile(path), path
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
        fresh = json.loads(project.dumps(doc))
        # The sample keeps the version that wrote it, which every release changes.
        for key in ("generator", "preview"):  # ... and the picture made on saving
            saved.pop(key, None), fresh.pop(key, None)
        assert saved == fresh
