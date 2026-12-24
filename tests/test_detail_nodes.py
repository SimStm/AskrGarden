"""Detail nodes: cap, knots, fins, decals; bark_mesher level filtering."""

from __future__ import annotations

import numpy as np
import pytest

from treegen import api, graph, project
from treegen.mesh import finite_check
from treegen.nodes.base import REGISTRY, EvalContext
from treegen.nodes.foliage import eval_decals, eval_fins
from treegen.nodes.meshers import eval_cap, eval_knots
from treegen.skeleton import Skeleton


def _n(nid: str, ntype: str, **params) -> dict:
    return {"id": nid, "type": ntype, "params": REGISTRY[ntype].full_params(params)}


def _edges(*pairs: tuple[str, str]) -> list[dict]:
    return [{"from": a, "to": b} for a, b in pairs]


def _doc(nodes: list[dict], edges: list[dict], seed: int = 1234, name: str = "extra_test") -> dict:
    return project.new_document(name, seed, nodes, edges)


def _skeleton_nodes() -> list[dict]:
    return [
        _n("trunk", "trunk", count=1, length=3.0, base_radius=0.15, wobble=0.0, segments=10,
           tip_radius_ratio=0.5, flare=0.0, lean_angle=0.0),
        _n("boughs", "branches", count=3, placement="spiral", range_start=0.2, range_end=0.8, angle=45.0,
           length_of_parent=0.4, segments=5, position_jitter=0.0, roll_jitter=0.0, wobble=0.0, radius_ratio=0.4),
    ]


def _skeleton_edges() -> list[dict]:
    return _edges(("trunk.skeleton", "boughs.parent"))


def _mesh_doc(ntype: str, params: dict, seed: int = 1234) -> dict:
    nodes = _skeleton_nodes() + [
        _n("bark_mat", "pbr_material", name="bark"),
        _n(ntype, ntype, **params),
        _n("out", "tree_output", name=f"{ntype}_test"),
    ]
    edges = _skeleton_edges() + _edges(
        ("boughs.skeleton", f"{ntype}.skeleton"), ("bark_mat.material", f"{ntype}.material"),
        (f"{ntype}.mesh", "out.meshes"))
    return _doc(nodes, edges, seed=seed, name=f"{ntype}_test")


def _foliage_doc(ntype: str, params: dict, foliage_source: bool = False, seed: int = 99) -> dict:
    nodes = _skeleton_nodes() + [
        _n("bark_mat", "pbr_material", name="bark"),
        _n("leaf_mat", "pbr_material", name="leaves", alpha_mode="mask", double_sided=True),
        _n("bark", "bark_mesher"),
        _n(ntype, ntype, **params),
        _n("foliage", "leaf_mesher"),
        _n("out", "tree_output", name=f"{ntype}_test"),
    ]
    edges = _skeleton_edges() + _edges(
        ("boughs.skeleton", "bark.skeleton"), ("bark_mat.material", "bark.material"),
        ("boughs.skeleton", f"{ntype}.skeleton"),
        ("leaf_mat.material", "foliage.material"), (f"{ntype}.foliage", "foliage.foliage"),
        ("bark.mesh", "out.meshes"), ("foliage.mesh", "out.meshes"))
    if foliage_source:
        nodes.append(_n("leaves", "leaves", select="level_0", count=2, size=0.1, tip_cluster=0))
        edges += _edges(("boughs.skeleton", "leaves.skeleton"), ("leaves.foliage", f"{ntype}.foliage"))
    return _doc(nodes, edges, seed=seed, name=f"{ntype}_test")


# ---- catalog -----------------------------------------------------------------------------------------------------


def test_catalog_describes_extra_nodes():
    cat = {n["type"]: n for n in api.describe_nodes()["nodes"]}
    for ntype, category in (("cap", "meshers"), ("knots", "meshers"), ("fins", "foliage"), ("decals", "foliage")):
        spec = cat[ntype]
        assert spec["category"] == category
        assert spec["label"]["en"] and spec["label"]["pt"]
        assert spec["help"]["en"] and spec["help"]["pt"]
        assumed = {p["name"] for p in spec["params"]}
        assert "seed_offset" in assumed
        for p in spec["params"]:
            assert p["help"]["en"] and p["help"]["pt"], (ntype, p["name"])
            assert p["label"]["en"] and p["label"]["pt"], (ntype, p["name"])

    for ntype in ("cap", "knots"):
        assert [p["name"] for p in cat[ntype]["inputs"]] == ["skeleton", "material"]
        assert cat[ntype]["inputs"][0]["optional"] is False
        assert cat[ntype]["inputs"][1]["optional"] is True
        assert [p["name"] for p in cat[ntype]["outputs"]] == ["mesh"]
    for ntype in ("fins", "decals"):
        assert [p["name"] for p in cat[ntype]["inputs"]] == ["skeleton", "foliage"]
        assert cat[ntype]["inputs"][0]["optional"] is False
        assert cat[ntype]["inputs"][1]["optional"] is True
        assert [p["name"] for p in cat[ntype]["outputs"]] == ["foliage"]

    cp = {p["name"]: p for p in cat["cap"]["params"]}
    assert set(cp) == {"select", "size", "height", "lip_height", "lip_thickness", "slope", "segments", "rings", "bottom",
                       "source_node", "saved", "seed_offset"}
    assert cp["select"]["default"] == "level_0" and "all" in cp["select"]["options"]
    assert cp["size"]["default"] == 1.0 and cp["size"]["min"] == 0.05 and cp["size"]["max"] == 5
    assert cp["height"]["default"] == 0.8 and cp["height"]["min"] == 0 and cp["height"]["max"] == 4
    assert cp["lip_height"]["default"] == 0.0 and cp["lip_height"]["min"] == 0 and cp["lip_height"]["max"] == 2
    assert cp["lip_thickness"]["default"] == 0.0 and cp["lip_thickness"]["max"] == 2
    assert cp["slope"]["default"] == 0.0 and cp["slope"]["max"] == 1
    assert cp["segments"]["default"] == 8 and cp["segments"]["min"] == 3 and cp["segments"]["max"] == 24

    kp = {p["name"]: p for p in cat["knots"]["params"]}
    assert set(kp) == {"select", "count", "range_start", "range_end", "size", "height", "segments", "source_node", "saved",
                       "seed_offset"}
    assert kp["select"]["default"] == "level_0" and "all" in kp["select"]["options"]
    assert kp["count"]["default"] == 4 and kp["count"]["min"] == 0 and kp["count"]["max"] == 64
    assert kp["range_start"]["default"] == 0.15 and kp["range_end"]["default"] == 0.85
    assert kp["size"]["default"] == 1.0 and kp["size"]["min"] == 0.1 and kp["size"]["max"] == 3
    assert kp["height"]["default"] == 0.7 and kp["height"]["min"] == 0.1 and kp["height"]["max"] == 3
    assert kp["segments"]["default"] == 8 and kp["segments"]["min"] == 3 and kp["segments"]["max"] == 24

    fp = {p["name"]: p for p in cat["fins"]["params"]}
    assert set(fp) == {"select", "count", "range_start", "range_end", "size", "angle", "atlas_variants",
                       "seed_offset"}
    assert fp["select"]["default"] == "level_0" and "all" in fp["select"]["options"]
    assert fp["count"]["default"] == 12 and fp["count"]["min"] == 1 and fp["count"]["max"] == 500
    assert fp["range_start"]["default"] == 0.05 and fp["range_end"]["default"] == 0.95
    assert fp["size"]["default"] == 0.25 and fp["size"]["varying"] is True
    assert fp["angle"]["default"] == 45.0
    assert fp["atlas_variants"]["default"] == [1.0]

    dp = {p["name"]: p for p in cat["decals"]["params"]}
    assert set(dp) == {"select", "count", "range_start", "range_end", "size", "tilt", "atlas_variants",
                       "seed_offset"}
    assert dp["select"]["default"] == "level_0" and "all" in dp["select"]["options"]
    assert dp["count"]["default"] == 6 and dp["count"]["min"] == 0 and dp["count"]["max"] == 500
    assert dp["range_start"]["default"] == 0.05 and dp["range_end"]["default"] == 0.95
    assert dp["size"]["default"] == 0.3 and dp["size"]["varying"] is True
    assert dp["tilt"]["default"] == 0.0 and dp["tilt"]["min"] == -45 and dp["tilt"]["max"] == 45
    assert dp["atlas_variants"]["default"] == [1.0]

    bp = {p["name"]: p for p in cat["bark_mesher"]["params"]}
    assert bp["levels"]["kind"] == "string" and bp["levels"]["default"] == ""


# ---- cap ---------------------------------------------------------------------------------------------------------


def test_cap_mesh_geometry_and_determinism():
    doc = _mesh_doc("cap", {"select": "level_0"})
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "cap"]
    m = res["cap"]["mesh"]
    assert m.name == "cap" and m.kind == "bark"
    assert m.vertex_count > 0 and m.triangle_count > 0
    assert not finite_check(m)
    assert m.material.name == "bark"
    assert np.allclose(np.linalg.norm(m.normals, axis=1), 1.0, atol=1e-5)
    assert int(m.indices.max()) < m.vertex_count
    sk = res["boughs"]["skeleton"]
    tip = sk.stems[0].points[-1]
    assert m.positions[:, 1].max() > tip[1]
    assert m.positions[:, 1].min() == pytest.approx(tip[1], abs=1e-5)

    res2, _ = graph.evaluate(doc, cache=None)
    m2 = res2["cap"]["mesh"]
    for attr in ("positions", "normals", "tangents", "uv0", "color0", "uv1", "uv2", "indices"):
        assert np.array_equal(getattr(m, attr), getattr(m2, attr))


def test_cap_params_change_mesh_and_select_all():
    base = _mesh_doc("cap", {})
    res, _ = graph.evaluate(base, cache=None)
    bm = res["cap"]["mesh"]
    all_res, _ = graph.evaluate(_mesh_doc("cap", {"select": "all"}), cache=None)
    all_m = all_res["cap"]["mesh"]
    assert all_m.triangle_count == 4 * bm.triangle_count  # trunk + 3 boughs
    assert all_m.vertex_count == 4 * bm.vertex_count

    for params in ({"size": 2.0}, {"height": 2.0}, {"slope": 1.0}, {"lip_height": 0.5},
                   {"lip_height": 0.5, "lip_thickness": 0.5}, {"segments": 12}, {"select": "level_1"},
                   {"seed_offset": 3}):
        res, _ = graph.evaluate(_mesh_doc("cap", params), cache=None)
        m = res["cap"]["mesh"]
        assert m.triangle_count > 0, params
        changed = (not np.array_equal(m.positions, bm.positions) or not np.array_equal(m.indices, bm.indices)
                   or not np.array_equal(m.uv0, bm.uv0))
        assert changed, params
    lip_res, _ = graph.evaluate(_mesh_doc("cap", {"lip_height": 0.5}), cache=None)
    lm = lip_res["cap"]["mesh"]
    assert lm.positions[:, 1].min() < bm.positions[:, 1].min() - 1e-6


def test_cap_warns_on_empty_skeleton():
    ctx = EvalContext("cap", 7, ".", [])
    out = eval_cap(ctx, {"skeleton": Skeleton(), "material": None}, REGISTRY["cap"].full_params({}))
    assert ctx.warnings and out["mesh"].vertex_count == 0


# ---- knots -------------------------------------------------------------------------------------------------------


def test_knots_mesh_geometry_and_determinism():
    doc = _mesh_doc("knots", {"select": "level_0", "count": 4})
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "knots"]
    m = res["knots"]["mesh"]
    assert m.name == "knots" and m.kind == "bark"
    assert m.vertex_count > 0 and m.triangle_count > 0
    assert not finite_check(m)
    assert m.material.name == "bark"
    assert np.allclose(np.linalg.norm(m.normals, axis=1), 1.0, atol=1e-5)
    assert int(m.indices.max()) < m.vertex_count

    res2, _ = graph.evaluate(doc, cache=None)
    m2 = res2["knots"]["mesh"]
    for attr in ("positions", "normals", "tangents", "uv0", "color0", "uv1", "uv2", "indices"):
        assert np.array_equal(getattr(m, attr), getattr(m2, attr))


def test_knots_params_change_mesh():
    res, _ = graph.evaluate(_mesh_doc("knots", {"count": 4}), cache=None)
    bm = res["knots"]["mesh"]
    more, _ = graph.evaluate(_mesh_doc("knots", {"count": 8}), cache=None)
    assert more["knots"]["mesh"].vertex_count == 2 * bm.vertex_count
    assert more["knots"]["mesh"].triangle_count == 2 * bm.triangle_count
    for params in ({"size": 2.0}, {"height": 1.5}, {"segments": 12}, {"range_start": 0.0, "range_end": 1.0},
                   {"select": "level_1"}, {"seed_offset": 5}):
        r, _ = graph.evaluate(_mesh_doc("knots", params), cache=None)
        m = r["knots"]["mesh"]
        assert m.triangle_count > 0, params
        assert (not np.array_equal(m.positions, bm.positions)
                or not np.array_equal(m.indices, bm.indices)), params


def test_knots_empty_selection_warns():
    ctx = EvalContext("knots", 7, ".", [])
    out = eval_knots(ctx, {"skeleton": Skeleton(), "material": None}, REGISTRY["knots"].full_params({}))
    assert ctx.warnings and out["mesh"].vertex_count == 0
    res, warns = graph.evaluate(_mesh_doc("knots", {"count": 0}), cache=None)
    assert any(w["node"] == "knots" for w in warns)
    assert res["knots"]["mesh"].vertex_count == 0


# ---- fins --------------------------------------------------------------------------------------------------------


def test_fins_counts_frames_and_tangent_alignment():
    doc = _foliage_doc("fins", {"select": "level_0", "count": 6})
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "fins"]
    sk = res["boughs"]["skeleton"]
    sel = sk.select("level_0")
    assert sel
    fol = res["fins"]["foliage"]
    assert fol.count == len(sel) * 6
    assert fol.skeleton is sk
    assert np.isfinite(fol.positions).all()
    assert np.allclose(fol.yaxis, np.array([0.0, 1.0, 0.0]), atol=1e-6)  # straight trunk, wobble 0
    for a in (fol.xaxis, fol.yaxis, fol.zaxis):
        assert np.allclose(np.linalg.norm(a, axis=1), 1.0, atol=1e-6)
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.xaxis, fol.yaxis))) < 1e-6
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.yaxis, fol.zaxis))) < 1e-6
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.xaxis, fol.zaxis))) < 1e-6
    assert np.allclose(np.cross(fol.xaxis, fol.yaxis), fol.zaxis, atol=1e-6)


def test_fins_angle_size_and_determinism():
    res, _ = graph.evaluate(_foliage_doc("fins", {"count": 5, "size": 0.4, "angle": 0.0}), cache=None)
    fol0 = res["fins"]["foliage"]
    assert np.allclose(fol0.sizes, 0.4, atol=1e-12)
    radial = fol0.positions[..., [0, 2]]
    radial = radial / np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
    radial3 = np.column_stack([radial[:, 0], np.zeros(len(radial)), radial[:, 1]])
    assert np.min(np.einsum("ij,ij->i", fol0.zaxis, radial3)) > 0.999  # flat against the stem

    res90, _ = graph.evaluate(_foliage_doc("fins", {"count": 5, "angle": 90.0}), cache=None)
    fol90 = res90["fins"]["foliage"]
    assert np.max(np.abs(np.einsum("ij,ij->i", fol90.zaxis, radial3))) < 1e-3  # sticking straight out
    assert not np.allclose(fol0.xaxis, fol90.xaxis)

    doc = _foliage_doc("fins", {"count": 5, "size": 0.3, "angle": 45.0})
    a, _ = graph.evaluate(doc, cache=None)
    b, _ = graph.evaluate(doc, cache=None)
    fa, fb = a["fins"]["foliage"], b["fins"]["foliage"]
    for name in ("positions", "xaxis", "yaxis", "zaxis", "sizes", "variants", "stems", "phases"):
        assert np.array_equal(getattr(fa, name), getattr(fb, name))


def test_fins_combines_with_existing_foliage_and_builds():
    plain, _ = graph.evaluate(_foliage_doc("fins", {"select": "level_0", "count": 6}), cache=None)
    n_fin = plain["fins"]["foliage"].count
    res, _ = graph.evaluate(_foliage_doc("fins", {"select": "level_0", "count": 6}, foliage_source=True),
                            cache=None)
    leaves_f = res["leaves"]["foliage"]
    fol = res["fins"]["foliage"]
    assert leaves_f.count > 0
    assert fol.count == leaves_f.count + n_fin
    assert np.array_equal(fol.positions[:leaves_f.count], leaves_f.positions)
    assert np.array_equal(fol.yaxis[:leaves_f.count], leaves_f.yaxis)
    assert fol.skeleton is leaves_f.skeleton

    doc = _foliage_doc("fins", {"select": "level_0", "count": 6})
    check = api.validate(doc)
    assert check["ok"], check["errors"][:3]
    r = api.build(doc, lods=[0], cache=None)
    kinds = {m.kind for m in r.lods[0].meshes}
    assert {"bark", "leaves"} <= kinds
    assert r.lods[0].triangles > 0
    assert not r.warnings
    assert not api.validate(_foliage_doc("fins", {"count": 0}))["ok"]


def test_fins_warns_when_empty():
    ctx = EvalContext("fins", 7, ".", [])
    out = eval_fins(ctx, {"skeleton": Skeleton(), "foliage": None}, REGISTRY["fins"].full_params({}))
    assert ctx.warnings and out["foliage"].count == 0


# ---- decals ------------------------------------------------------------------------------------------------------


def test_decals_frames_on_surface_and_determinism():
    doc = _foliage_doc("decals", {"select": "level_0", "count": 6})
    res, warns = graph.evaluate(doc, cache=None)
    assert not [w for w in warns if w["node"] == "decals"]
    sk = res["boughs"]["skeleton"]
    sel = sk.select("level_0")
    assert sel
    fol = res["decals"]["foliage"]
    assert fol.count == len(sel) * 6
    assert np.isfinite(fol.positions).all()
    for a in (fol.xaxis, fol.yaxis, fol.zaxis):
        assert np.allclose(np.linalg.norm(a, axis=1), 1.0, atol=1e-6)
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.xaxis, fol.yaxis))) < 1e-6
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.yaxis, fol.zaxis))) < 1e-6
    assert np.max(np.abs(np.einsum("ij,ij->i", fol.xaxis, fol.zaxis))) < 1e-6
    assert np.allclose(np.cross(fol.xaxis, fol.yaxis), fol.zaxis, atol=1e-6)
    assert np.allclose(fol.yaxis, np.array([0.0, 1.0, 0.0]), atol=1e-6)  # stem tangent, tilt 0
    radial = fol.positions[..., [0, 2]]
    dist = np.linalg.norm(radial, axis=1)
    radial3 = np.column_stack([radial[:, 0] / dist, np.zeros(len(dist)), radial[:, 1] / dist])
    assert np.min(np.einsum("ij,ij->i", fol.zaxis, radial3)) > 0.999  # normal outward radially
    # positions sit on the tapered trunk surface
    t = fol.positions[:, 1] / 3.0
    expect_r = 0.15 * (1.0 - 0.5 * t)
    assert np.allclose(dist, expect_r, atol=1e-4)

    res2, _ = graph.evaluate(doc, cache=None)
    f2 = res2["decals"]["foliage"]
    for name in ("positions", "xaxis", "yaxis", "zaxis", "sizes", "variants", "stems", "phases"):
        assert np.array_equal(getattr(fol, name), getattr(f2, name))


def test_decals_params_and_combine_build():
    res, _ = graph.evaluate(_foliage_doc("decals", {"count": 4, "size": 0.4}), cache=None)
    fol = res["decals"]["foliage"]
    assert np.allclose(fol.sizes, 0.4, atol=1e-12)

    tilted, _ = graph.evaluate(_foliage_doc("decals", {"count": 4, "tilt": 30.0}), cache=None)
    ft = tilted["decals"]["foliage"]
    radial = ft.positions[..., [0, 2]]
    radial3 = np.column_stack([radial[:, 0] / np.linalg.norm(radial, axis=1),
                               np.zeros(len(radial)), radial[:, 1] / np.linalg.norm(radial, axis=1)])
    assert np.min(np.einsum("ij,ij->i", ft.zaxis, radial3)) > 0.999  # still tangent, normal radial
    assert not np.allclose(ft.yaxis, np.array([0.0, 1.0, 0.0]))  # turned in the tangent plane

    plain, _ = graph.evaluate(_foliage_doc("decals", {"count": 4}), cache=None)
    n_decal = plain["decals"]["foliage"].count
    combined, _ = graph.evaluate(_foliage_doc("decals", {"count": 4}, foliage_source=True), cache=None)
    leaves_f = combined["leaves"]["foliage"]
    fc = combined["decals"]["foliage"]
    assert leaves_f.count > 0
    assert fc.count == leaves_f.count + n_decal
    assert np.array_equal(fc.positions[:leaves_f.count], leaves_f.positions)
    assert fc.skeleton is leaves_f.skeleton

    doc = _foliage_doc("decals", {"count": 4})
    check = api.validate(doc)
    assert check["ok"], check["errors"][:3]
    r = api.build(doc, lods=[0], cache=None)
    kinds = {m.kind for m in r.lods[0].meshes}
    assert {"bark", "leaves"} <= kinds
    assert r.lods[0].triangles > 0
    assert not r.warnings
    assert not api.validate(_foliage_doc("decals", {"tilt": 60}))["ok"]


def test_decals_warns_when_empty():
    ctx = EvalContext("decals", 7, ".", [])
    out = eval_decals(ctx, {"skeleton": Skeleton(), "foliage": None}, REGISTRY["decals"].full_params({}))
    assert ctx.warnings and out["foliage"].count == 0


# ---- bark_mesher levels ------------------------------------------------------------------------------------------


def _levels_doc(levels: str | None = None) -> dict:
    params = {} if levels is None else {"levels": levels}
    nodes = _skeleton_nodes() + [
        _n("bark_mat", "pbr_material", name="bark"),
        _n("bark", "bark_mesher", **params),
        _n("out", "tree_output", name="levels_test"),
    ]
    edges = _skeleton_edges() + _edges(
        ("boughs.skeleton", "bark.skeleton"), ("bark_mat.material", "bark.material"),
        ("bark.mesh", "out.meshes"))
    return _doc(nodes, edges, name="levels_test")


def test_bark_mesher_levels_filter():
    default_res, _ = graph.evaluate(_levels_doc(), cache=None)
    m_all = default_res["bark"]["mesh"]
    empty_res, _ = graph.evaluate(_levels_doc(""), cache=None)
    m_empty = empty_res["bark"]["mesh"]
    for attr in ("positions", "normals", "tangents", "uv0", "color0", "uv1", "uv2", "indices"):
        assert np.array_equal(getattr(m_all, attr), getattr(m_empty, attr))  # default unchanged

    only0, _ = graph.evaluate(_levels_doc("0"), cache=None)
    only1, _ = graph.evaluate(_levels_doc("1"), cache=None)
    both, _ = graph.evaluate(_levels_doc("0, 1"), cache=None)
    m0, m1, mb = only0["bark"]["mesh"], only1["bark"]["mesh"], both["bark"]["mesh"]
    assert 0 < m0.triangle_count < m_all.triangle_count
    assert 0 < m1.triangle_count < m_all.triangle_count
    assert m0.vertex_count + m1.vertex_count == m_all.vertex_count
    assert m0.triangle_count + m1.triangle_count == m_all.triangle_count
    for attr in ("positions", "normals", "uv0", "indices"):
        assert np.array_equal(getattr(mb, attr), getattr(m_all, attr))

    none_res, warns = graph.evaluate(_levels_doc("7"), cache=None)
    assert any(w["node"] == "bark" for w in warns)
    assert none_res["bark"]["mesh"].vertex_count == 0

    partial, wp = graph.evaluate(_levels_doc("abc,0"), cache=None)
    assert any("levels" in w["message"] for w in wp if w["node"] == "bark")
    assert partial["bark"]["mesh"].vertex_count == m0.vertex_count

    assert api.validate(_levels_doc("0"))["ok"]
    assert not api.validate(_levels_doc(0))["ok"]


# ---- build / validate / determinism smoke ------------------------------------------------------------------------


@pytest.mark.parametrize("ntype,params", [
    ("cap", {}), ("knots", {}), ("fins", {}), ("decals", {}),
])
def test_extra_nodes_validate_and_build(ntype, params):
    doc = _mesh_doc(ntype, params) if ntype in ("cap", "knots") else _foliage_doc(ntype, params)
    check = api.validate(doc)
    assert check["ok"], check["errors"][:3]
    r = api.build(doc, lods=[0], cache=None)
    assert r.lods[0].triangles > 0
    assert not r.warnings


def test_extra_params_reject_out_of_range():
    assert not api.validate(_mesh_doc("cap", {"size": 99}))["ok"]
    assert not api.validate(_mesh_doc("cap", {"segments": 2}))["ok"]
    assert not api.validate(_mesh_doc("knots", {"count": 65}))["ok"]
    assert not api.validate(_foliage_doc("fins", {"count": 0}))["ok"]
    assert not api.validate(_foliage_doc("decals", {"tilt": 60}))["ok"]
