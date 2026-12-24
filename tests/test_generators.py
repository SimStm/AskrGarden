"""Slice 2: skeleton generators and modifiers."""

import json
import os
import time

import numpy as np

from treegen import api, graph, skeleton
from treegen.nodes.modifiers import pipe_radii

from .helpers import node, sample, schema_errors


def _eval(doc):
    res, warns = graph.evaluate(doc, cache=None)
    return res, warns


def _children_start_on_parents(skel, tol=1e-6):
    for s in skel.stems:
        if s.parent < 0:
            continue
        p, _, _ = skel.stems[s.parent].sample(s.parent_t)
        assert np.linalg.norm(s.points[0] - p) < tol + 1e-3 * skel.stems[s.parent].length


def test_project_schema_accepts_samples():
    schema = json.load(open(os.path.join("treegen", "schema", "project.schema.json"), encoding="utf-8"))
    for name in api.presets():
        assert schema_errors(api.new_project(name), schema) == []


def test_trunk_counts_and_ranges():
    doc = sample()
    node(doc, "trunk")["params"].update(count=3, length=6.0, base_radius=0.2, spread=0.5)
    res, _ = _eval(doc)
    sk = res["trunk"]["skeleton"]
    assert len(sk.stems) == 3
    for s in sk.stems:
        assert abs(s.length - 6.0) < 1e-6
        assert s.level == 0 and s.parent == -1
        assert s.radii[0] >= 0.2 and s.radii[-1] < s.radii[0]
        assert np.all(np.isfinite(s.points))


def test_branches_children_start_on_parents_and_levels():
    res, _ = _eval(sample())
    sk = res["twigs"]["skeleton"]
    assert sk.max_level == 2
    _children_start_on_parents(sk)
    for s in sk.stems:
        if s.parent >= 0:
            assert s.level == sk.stems[s.parent].level + 1
            assert 0 <= s.parent_t <= 1
            assert s.radii[0] <= sk.stems[s.parent].sample(s.parent_t)[2] + 1e-9


def test_branch_placements():
    for placement in ("spiral", "alternate", "opposite", "whorled", "random"):
        doc = sample()
        node(doc, "boughs")["params"].update(placement=placement, count=12, position_jitter=0)
        res, _ = _eval(doc)
        level1 = [s for s in res["boughs"]["skeleton"].stems if s.level == 1]
        assert len(level1) >= 8, placement
        if placement in ("opposite", "whorled"):
            ts = [round(s.parent_t, 6) for s in level1]
            assert len(set(ts)) < len(ts)  # several children share a height


def test_opposite_pairs_cross_the_pair_before():
    from treegen.nodes import generators

    _, rolls = generators._positions("opposite", 8, 0.0, 1.0, 3, np.random.default_rng(1), 0.0)
    turn = np.degrees(rolls[::2]) % 180
    assert np.allclose(np.abs(np.diff(turn)), 90)


def test_generation_is_deterministic():
    a, _ = _eval(sample())
    b, _ = _eval(sample())
    for x, y in zip(a["twigs"]["skeleton"].stems, b["twigs"]["skeleton"].stems):
        assert np.array_equal(x.points, y.points) and np.array_equal(x.radii, y.radii)


def test_pipe_rule_holds():
    res, _ = _eval(sample())
    e = 2.3
    sk = res["radius"]["skeleton"]
    kids = sk.children()
    for i, s in enumerate(sk.stems):
        if not kids[i]:
            continue
        need = s.radii[-1] ** e + sum(sk.stems[c].radii[0] ** e for c in kids[i])
        # at the base (before every child) the trunk carries all children (flare and taper multiply it)
        assert s.radii[0] ** e >= need * 0.999


def test_pipe_radii_function():
    res, _ = _eval(sample())
    sk = pipe_radii(res["twigs"]["skeleton"], 2.0, 0.01)
    kids = sk.children()
    for i, s in enumerate(sk.stems):
        expect = s.radii[-1] ** 2 + sum(sk.stems[c].radii[0] ** 2 for c in kids[i])
        assert abs(s.radii[0] ** 2 - expect) < 1e-9


def test_space_colonization_fills_volume():
    doc = api.new_project("colonized")
    res, warns = _eval(doc)
    sk = res["grow"]["skeleton"]
    assert len(sk.stems) > 20, warns
    _children_start_on_parents(sk, tol=1e-3)
    vol = res["crown"]["volume"]
    tips = np.array([s.points[-1] for s in sk.stems if s.level > 0])
    lo, hi = vol.bounds()
    assert np.all(tips > lo - 1.0) and np.all(tips < hi + 1.0)


def test_modifiers_bend_prune_wobble():
    doc = sample()
    nodes = doc["graph"]["nodes"]
    nodes.insert(3, {"id": "bend", "type": "bend", "params": {"direction": "gravity", "strength": 40, "select": "level_1"}})
    nodes.insert(4, {"id": "prune", "type": "prune", "params": {"knockout": 0.5, "select": "level_2"}})
    nodes.insert(5, {"id": "wob", "type": "wobble", "params": {"amount": 0.05}})
    edges = [e for e in doc["graph"]["edges"] if e["to"] != "radius.skeleton"]
    edges += [{"from": "twigs.skeleton", "to": "bend.skeleton"}, {"from": "bend.skeleton", "to": "prune.skeleton"},
              {"from": "prune.skeleton", "to": "wob.skeleton"}, {"from": "wob.skeleton", "to": "radius.skeleton"}]
    doc["graph"]["edges"] = edges
    assert api.validate(doc)["ok"]
    res, _ = _eval(doc)
    before = res["twigs"]["skeleton"]
    bent = res["bend"]["skeleton"]
    pruned = res["prune"]["skeleton"]
    wob = res["wob"]["skeleton"]
    l1 = [i for i, s in enumerate(before.stems) if s.level == 1]
    assert np.mean([bent.stems[i].points[-1][1] for i in l1]) < np.mean([before.stems[i].points[-1][1] for i in l1])
    _children_start_on_parents(bent, tol=1e-6)
    assert len(pruned.stems) < len(bent.stems)
    _children_start_on_parents(pruned, tol=1e-6)
    _children_start_on_parents(wob, tol=1e-6)


def test_sample_builds_under_budget():
    doc = sample()
    api.build(doc, lods=[0], cache=None)  # warm imports
    skeleton._FRAMES.clear()  # measure a first build, not one helped by the frame cache
    t = time.perf_counter()
    graph.evaluate(doc, cache=None, options={"detail": 1.0})
    ms = (time.perf_counter() - t) * 1000
    # target ~300 ms; the bound leaves headroom for slower machines and CI load (an unmodified checkout measures
    # 310-320 ms on some hosts) while still catching order-of-magnitude regressions
    assert ms < 450, f"{ms:.0f} ms"
