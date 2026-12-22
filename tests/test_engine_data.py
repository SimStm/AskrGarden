"""Slice 7: engine vertex data and the LOD chain (knowledge/product/engine-data.md)."""

import json

import numpy as np
import pytest

from treegen import api
from treegen.io import fbx, gltf

from .helpers import node, sample

PRESETS = ("broadleaf", "conifer", "colonized", "birch", "bush")


@pytest.fixture(scope="module")
def trees():
    return {p: api.build(sample(p), cache=None) for p in PRESETS}


def _area(m):
    tri = m.positions[m.indices]
    return 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum()


@pytest.mark.parametrize("preset", PRESETS)
def test_wind_channels_stay_in_range(trees, preset):
    r = trees[preset]
    lo, hi = r.metadata["bounds"]["min"], r.metadata["bounds"]["max"]
    for lod in r.lods:
        for m in lod.meshes:
            c = m.color0
            assert c.min() >= 0 and c.max() <= 1, m.name
            assert c[:, 3].min() >= 0.3, m.name  # crown AO never goes black
            if m.kind == "bark":
                assert c[:, 3].min() >= 0.55 - 1e-6, m.name  # wood is never darkened as much as inner leaves
            assert m.uv2[:, 1].min() >= 0 and m.uv2[:, 1].max() <= 1, m.name  # normalized level
            pivots = np.c_[m.uv1, m.uv2[:, 0]]
            assert np.all(pivots >= np.array(lo) - 1e-3) and np.all(pivots <= np.array(hi) + 1e-3), m.name


@pytest.mark.parametrize("preset", PRESETS)
def test_lod_chain_gets_cheaper_and_keeps_leaf_area(trees, preset):
    r = trees[preset]
    tris = [lod.triangles for lod in r.lods]
    assert all(a > b for a, b in zip(tris, tris[1:])), tris
    assert tris[-1] <= 0.4 * tris[0], tris
    leaf_area = [sum(_area(m) for m in lod.meshes if m.kind == "leaves") for lod in r.lods]
    for a in leaf_area[1:]:
        assert abs(a - leaf_area[0]) <= 0.1 * leaf_area[0], leaf_area  # the crown does not thin out
    sizes = [lod.screen_size for lod in r.lods]
    assert all(a > b for a, b in zip(sizes, sizes[1:])), sizes
    for lod in r.lods:
        for m in lod.meshes:
            assert m.vertex_count <= 65535, m.name


def test_the_impostor_takes_over_at_12_percent():
    assert api.suggested_screen_sizes(3, False) == [0.5, 0.225, 0.02]  # nothing follows: stay on screen
    for n in range(1, 7):
        sizes = api.suggested_screen_sizes(n, True)
        assert len(sizes) == n and sizes[-1] == 0.12, sizes
        assert all(a > b for a, b in zip(sizes, sizes[1:])), sizes


def test_switch_sizes_follow_what_is_exported():
    on, off = {"impostor": {"enabled": True}}, {"impostor": {"enabled": False}}
    for p in (on, off):
        p.update(lods=[1.0, 0.5, 0.2], lod_screen_sizes=[])
    assert api.switch_sizes(on)[-1] == api.switch_sizes(off, True)[-1] == 0.12  # asked for in the export
    assert api.switch_sizes(off)[-1] == api.switch_sizes(on, False)[-1] == 0.02  # left out of the export
    assert api.switch_sizes({**on, "lod_screen_sizes": [0.6, 0.3, 0.05]}) == [0.6, 0.3, 0.05]


def test_an_impostor_asked_for_in_the_export_moves_the_last_switch(monkeypatch):
    class Card:
        def metadata(self):
            return {"screen_size": 0.005}

    monkeypatch.setattr("treegen.impostor.bake_impostor", lambda *a, **k: Card())
    for flag, last in ((None, 0.02), (True, 0.12), (False, 0.02)):
        r = api.build(sample("bush"), cache=None, impostor=flag)
        assert r.lods[-1].screen_size == r.metadata["lods"][-1]["screen_size"] == last


def test_wind_data_of_a_stem_is_the_same_in_every_lod(trees):
    for preset, r in trees.items():
        ref = {}
        for m in r.lods[0].meshes:
            if m.kind == "bark":
                for p, lvl, ph in zip(np.round(np.c_[m.uv1, m.uv2[:, 0]], 4), m.uv2[:, 1], m.color0[:, 1]):
                    ref.setdefault(tuple(p), set()).add((round(float(lvl), 4), round(float(ph), 4)))
        for lod in r.lods[1:]:
            for m in lod.meshes:
                if m.kind != "bark":
                    continue
                keys = np.round(np.c_[m.uv1, m.uv2[:, 0]], 4)
                for p, lvl, ph in zip(keys, m.uv2[:, 1], m.color0[:, 1]):
                    assert (round(float(lvl), 4), round(float(ph), 4)) in ref.get(tuple(p), set()), (preset, lod.index)


def test_shadow_proxies_are_cheaper_and_carry_no_wind(tmp_path):
    doc = sample()
    node(doc, "out")["params"]["shadow_proxy"] = True
    r = api.build(doc, cache=None)
    for lod in r.lods:
        assert lod.shadow, lod.index
        assert sum(m.triangle_count for m in lod.shadow) < lod.triangles, lod.index
    info = api.export(doc, ["glb", "fbx"], str(tmp_path), result=r)
    d, _ = gltf.load(next(f for f in info["files"] if f.endswith(".glb")))
    shadow = [m for m in d["meshes"] if m["name"].endswith("_Shadow")]
    assert len(shadow) == len(r.lods)
    for m in shadow:
        for p in m["primitives"]:
            assert "COLOR_0" not in p["attributes"]
    nodes = {n.name: n for n in fbx.parse(open(next(f for f in info["files"] if f.endswith(".fbx")), "rb").read())}
    models = [c.props[1].split("\x00")[0] for c in nodes["Objects"].children if c.name == "Model"]
    assert sum(1 for n in models if n.endswith("_Shadow")) == len(r.lods)
    exp = json.loads(open(next(f for f in info["files"] if f.endswith("_export.json")), encoding="utf-8").read())
    assert all("shadow_meshes" in lod for lod in exp["lods"])


def test_collision_capsules_follow_the_trunk(trees):
    r = trees["broadleaf"]
    caps = r.metadata["collision_capsules"]
    assert caps, "no capsules"
    trunk_r = r.metadata["trunk_base_radius_m"]
    first = caps[0]
    assert abs(first["a"][0]) < 0.2 and abs(first["a"][2]) < 0.2 and first["a"][1] < 0.5
    for c in caps:
        assert 0 < c["radius"] <= trunk_r * 1.01
        assert c["b"][1] >= c["a"][1] - 1e-6 or c["stem"] != 0
    assert r.metadata["height_m"] > 2 and r.metadata["crown_radius_m"] > 0.5


def test_budget_warning_over_65535_vertices():
    doc = sample()
    node(doc, "leaves")["params"]["count"] = {"value": 400, "variance": 0}
    r = api.build(doc, lods=[0], cache=None)
    big = [m for m in r.lods[0].meshes if m.vertex_count > 65535]
    assert big, [m.vertex_count for m in r.lods[0].meshes]
    assert any("65,535" in w["message"] and big[0].name in w["message"] for w in r.warnings)
    assert all("65,535" not in w["message"] for w in api.build(sample(), lods=[0], cache=None).warnings)
