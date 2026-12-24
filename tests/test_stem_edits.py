"""Branches changed and drawn by hand (treegen/stem_edits.py)."""

import copy

import numpy as np

from treegen import api, presets
from treegen.skeleton import Skeleton, Stem
from treegen.stem_edits import DRAWN, displacement, paths

PRESET = "broadleaf"


def _doc(**edits):
    """The preset with ``edits`` per generator node: ``{node id: rows}``."""
    doc = copy.deepcopy(presets.PRESETS[PRESET]())
    for n in doc["graph"]["nodes"]:
        if n["id"] in edits:
            n["params"]["edits"] = edits.pop(n["id"])
    assert not edits
    return doc


def _generators():
    return [n["id"] for n in presets.PRESETS[PRESET]()["graph"]["nodes"] if n["type"] in ("trunk", "branches")]


def _stems(doc):
    return {s["path"]: s for s in api.tree_stems(doc)["stems"]}


def _points(stem):
    return np.array(stem["points"]).reshape(-1, 3)


def _tris(doc):
    return api.build(doc, lods=[0]).lods[0].triangles


def test_paths_name_every_stem_once():
    stems = api.tree_stems(_doc())["stems"]
    names = [s["path"] for s in stems]
    trunk, boughs = _generators()[:2]
    assert len(set(names)) == len(names) and names[0] == f"{trunk}:0"
    assert any(n.startswith(f"{trunk}:0/{boughs}:") for n in names)
    for s in stems:
        if s["parent"] >= 0:
            assert s["path"].startswith(names[s["parent"]] + "/")


def test_a_bent_branch_moves_what_grows_on_it_and_nothing_else():
    trunk, boughs = _generators()[:2]
    path = f"{trunk}:0/{boughs}:2"
    before = _stems(_doc())
    after = _stems(_doc(**{boughs: [{"stem": path, "bend": [[1.0, 0.0, 1.5, 0.0]]}]}))
    assert list(before) == list(after)
    a, b = _points(before[path]), _points(after[path])
    assert np.allclose(a[0], b[0], atol=1e-3) and np.allclose(b[-1] - a[-1], [0, 1.5, 0], atol=2e-3)
    for name in before:
        same = np.allclose(_points(before[name]), _points(after[name]), atol=1e-3)
        assert same != name.startswith(path), name


def test_a_hidden_branch_takes_its_children_and_leaves_the_rest_as_it_was():
    trunk, boughs = _generators()[:2]
    path = f"{trunk}:0/{boughs}:2"
    doc = _doc(**{boughs: [{"stem": path, "hide": True}]})
    before, after = _stems(_doc()), _stems(doc)
    assert {n for n in after if after[n].get("hidden")} == {n for n in before if n == path or n.startswith(path + "/")}
    assert all(before[n]["points"] == after[n]["points"] for n in before)
    full, cut = api.build(_doc(), lods=[0]), api.build(doc, lods=[0])
    assert cut.stats["stems"] < full.stats["stems"]
    for m, k in zip(full.lods[0].meshes, cut.lods[0].meshes):
        kept = {tuple(p) for p in np.round(m.positions, 4)}
        assert 0 < k.vertex_count < m.vertex_count and all(tuple(p) in kept for p in np.round(k.positions, 4))


def test_a_drawn_branch_grows_like_the_others_and_does_not_change_them():
    trunk, boughs = _generators()[:2]
    row = {"draw": 0, "on": f"{trunk}:0", "at": 0.5, "points": [[0.5, 0.2, 0], [1.2, 0.8, 0.3], [2, 1.0, 0.6]], "radius": 0.05}
    before, after = _stems(_doc()), _stems(_doc(**{boughs: [row]}))
    path = f"{trunk}:0/{boughs}:{DRAWN}"
    assert after[path]["drawn"] and np.allclose(_points(after[path])[-1] - _points(after[path])[0], [2, 1.0, 0.6], atol=1e-3)
    assert all(before[n]["points"] == after[n]["points"] for n in before)
    assert any(n.startswith(path + "/") for n in after)
    m, k = (next(m for m in api.build(d, lods=[0]).lods[0].meshes if m.kind == "leaves").positions[2::4]
            for d in (_doc(), _doc(**{boughs: [row]})))
    assert len(k) > len(m)
    away = [np.abs(k - p).max(1).min() for p in m]  # bark may thicken where the branch joins; the leaves stay put
    assert max(away) < 0.02
    # a second change, to the drawn stem itself
    longer = _stems(_doc(**{boughs: [row, {"stem": path, "length": 2.0}]}))
    assert np.isclose(np.linalg.norm(_points(longer[path])[-1] - _points(longer[path])[0]),
                      2 * np.linalg.norm([2, 1.0, 0.6]), atol=1e-2)


def test_turn_tilt_slide_and_thickness():
    trunk, boughs = _generators()[:2]
    path = f"{trunk}:0/{boughs}:1"
    base = _stems(_doc())[path]
    b = _points(base)
    turned = _points(_stems(_doc(**{boughs: [{"stem": path, "turn": 90}]}))[path])
    assert abs(np.dot((b[-1] - b[0])[[0, 2]], (turned[-1] - turned[0])[[0, 2]])) < 0.4 * np.linalg.norm(b[-1] - b[0])
    down = _points(_stems(_doc(**{boughs: [{"stem": path, "tilt": 40}]}))[path])
    assert down[-1][1] < b[-1][1] - 0.2
    moved = _stems(_doc(**{boughs: [{"stem": path, "at": 0.9, "radius": 0.5}]}))[path]
    assert moved["at"] == 0.9 and _points(moved)[0][1] > b[0][1]
    assert np.allclose(moved["radii"], np.array(base["radii"]) / 2, atol=1e-4)


def test_edits_that_fit_nothing_are_reported_and_skipped():
    trunk, boughs = _generators()[:2]
    rows = [{"stem": f"{trunk}:7/{boughs}:2", "hide": True}, {"draw": 1, "on": "nowhere:0", "points": [[1, 1, 1]]}, 3,
            {"draw": True, "points": []}, {"stem": f"{trunk}:0/{boughs}:1", "bend": [["x"]], "length": "long"}]
    doc = _doc(**{boughs: rows})
    assert _tris(doc) == _tris(_doc())
    assert any("4 hand edits" in w["message"] for w in api.build(doc, lods=[0]).warnings)


def test_a_trunk_can_be_drawn():
    trunk = _generators()[0]
    after = _stems(_doc(**{trunk: [{"draw": 3, "from": [2, 0, 1], "points": [[0, 1, 0], [0.3, 3, 0]], "radius": 0.1}]}))
    assert np.allclose(_points(after[f"{trunk}:{DRAWN + 3}"])[0], [2, 0, 1])


def test_the_move_is_smooth_and_held_past_the_last_knot():
    t = np.linspace(0, 1, 101)
    d = displacement(np.array([[0.5, 0, 1.0, 0]]), t)[:, 1]
    assert d[0] == 0 and np.isclose(d[50], 1) and np.allclose(d[50:], 1) and (np.diff(d[:51]) >= -1e-9).all()
    two = displacement(np.array([[1.0, 0, 2.0, 0], [0.5, 1.0, 0, 0]]), t)
    assert np.allclose(two[50], [1, 0, 0]) and np.allclose(two[-1], [0, 2, 0]) and np.abs(np.diff(two, axis=0)).max() < 0.08


def test_the_editor_reads_the_stems_from_the_server(tmp_path):
    from treegen.server import State, r_stems

    r = r_stems(State(str(tmp_path), config_dir=str(tmp_path / "cfg")), {}, {"doc": _doc()})
    assert r["ok"] and len(r["stems"][0]["points"]) == 3 * len(r["stems"][0]["radii"])


def test_a_branch_drawn_on_a_twig_leaves_the_other_twigs_alone():
    base = Skeleton((Stem(np.array([[0, 0, 0], [0, 5, 0.0]]), np.array([0.2, 0.1])),
                     Stem(np.array([[0, 2, 0], [2, 3, 0.0]]), np.array([0.05, 0.02]), 0, 1, 0.4)))
    drawn = base.add([Stem(np.array([[1, 2.5, 0], [1, 3, 1.0]]), np.array([0.01, 0.005]), 1, 2, 0.5, drawn=True)])
    assert drawn.max_level == base.max_level == 1
