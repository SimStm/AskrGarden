"""The Age node: one tree at several moments of its life."""
import numpy as np
import pytest

from treegen import api
from treegen.nodes.modifiers import aged
from treegen.skeleton import Skeleton, Stem


def _tree() -> Skeleton:
    line = lambda a, b, n=9: np.linspace(a, b, n)  # noqa: E731
    return Skeleton((
        Stem(line([0, 0, 0], [0, 10, 0]), np.linspace(0.3, 0.1, 9)),
        Stem(line([0, 4, 0], [3, 5, 0]), np.linspace(0.1, 0.02, 9), parent=0, level=1, parent_t=0.4),
        Stem(line([0, 10, 0], [0, 13, 1]), np.linspace(0.1, 0.02, 9), parent=0, level=1, parent_t=1.0),
        Stem(line([1.5, 4.5, 0], [1.5, 5.5, 1]), np.linspace(0.02, 0.01, 9), parent=1, level=2, parent_t=0.5)))


@pytest.mark.parametrize("rises", [0.0, 0.5, 1.0])
def test_a_tree_grows_without_shrinking_or_coming_apart(rises):
    whole = _tree()
    assert aged(whole, 1.0, 0.6, 1.0, rises) is whole
    before = None
    for age in (0.05, 0.2, 0.4, 0.6, 0.8, 0.95, 0.9999):
        now = aged(whole, age, 0.6, 1.0, rises)
        assert len(now.stems) == len(whole.stems) and np.array_equal(now.numbers, whole.numbers)
        for s, old in zip(now.stems, whole.stems):
            if s.hidden:
                continue
            assert np.isfinite(s.points).all() and s.length <= old.length + 1e-9 and (s.radii <= old.radii[0] + 1e-9).all()
            if s.parent >= 0:
                assert 0 <= s.parent_t <= 1 and not now.stems[s.parent].hidden
                np.testing.assert_allclose(s.points[0], now.stems[s.parent].sample(s.parent_t)[0], atol=1e-9)
        if before is not None:
            for s, b in zip(now.stems, before.stems):
                assert b.hidden or (not s.hidden and s.length >= b.length - 1e-9 and s.radii[0] >= b.radii[0] - 1e-9)
        before = now
    for s, old in zip(before.stems, whole.stems):
        np.testing.assert_allclose(s.points[-1], old.points[-1], atol=2e-2)
        np.testing.assert_allclose(s.radii[0], old.radii[0], rtol=1e-2)


def test_branches_wait_for_the_trunk_or_climb_with_it():
    waits, climbs = (aged(_tree(), 0.2, 0.6, 1.0, r) for r in (0.0, 1.0))
    assert [s.hidden for s in waits.stems] == [False, True, True, True]
    assert not any(s.hidden for s in climbs.stems)
    trunk = climbs.stems[0]
    assert trunk.radii[-1] < trunk.radii[0] and climbs.stems[1].points[0, 1] == pytest.approx(trunk.length * 0.4)


def test_a_young_tree_builds():
    doc = api.new_project("broadleaf")
    g = doc["graph"]
    for e in g["edges"]:
        if e["from"] == "radius.skeleton":
            e["from"] = "age.skeleton"
    g["nodes"].append({"id": "age", "type": "age", "params": {"age": 0.3}})
    g["edges"].append({"from": "radius.skeleton", "to": "age.skeleton"})
    young = api.build(doc, lods=[0], impostor=False)
    grown = api.build(api.new_project("broadleaf"), lods=[0], impostor=False)
    top = [max(m.positions[:, 1].max() for m in r.lods[0].meshes if m.vertex_count) for r in (young, grown)]
    assert 0.2 * top[1] < top[0] < 0.8 * top[1]
