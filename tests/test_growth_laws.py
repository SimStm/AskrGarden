"""How stems, leaves and bark take shape: forces, the ball around a parent, relief, turns and curves that add up."""
import numpy as np
import pytest

from treegen import api, graph
from treegen import leafpose as pose
from treegen import params as P
from treegen.material import DEFAULT_LEAF
from treegen.skeleton import Skeleton, Stem
from treegen.mesh.tube import Relief, Weld, _rooted, tube_mesh
from treegen.spine import KINDS, Force, bent, grown

UP = np.array([0.0, 1.0, 0.0])


def _node(nid, node_type, /, **params):
    return {"id": nid, "type": node_type, "params": params}


def _doc(nodes, edges):
    nodes = [*nodes, _node("mat", "pbr_material", name="bark"), _node("bark", "bark_mesher"), _node("out", "tree_output")]
    edges = edges + [("mat.material", "bark.material"), ("bark.mesh", "out.meshes")]
    return {"format": "treegen", "schema_version": 1, "name": "t", "seed": 5, "units": "meters",
            "graph": {"nodes": nodes, "edges": [{"from": a, "to": b} for a, b in edges]}}


def _limbs(**params):
    """A straight 10 m trunk with 8 limbs, and the skeleton of the limbs."""
    doc = _doc([_node("trunk", "trunk", count=1, length=10.0, base_radius=0.2, wobble=0.0, lean_angle=0.0, segments=10),
                _node("limbs", "branches", **{**dict(select="level_0", count=8, wobble=0.0, up_bend=0.0, gravity=0.0,
                                                     length=2.0, length_of_parent=0.0, segments=6), **params})],
               [("trunk.skeleton", "limbs.parent"), ("limbs.skeleton", "bark.skeleton")])
    return doc


def _stems(doc, node, level=1):
    out, warnings = graph.evaluate(doc, cache=None)
    assert not warnings
    return [s for s in out[node]["skeleton"].stems if s.level == level]


def _starts(n=5):
    r = np.random.default_rng(2)
    first = r.normal(size=(n, 3))
    out = first * [1, 0, 1]
    return r.normal(size=(n, 3)), first / np.linalg.norm(first, axis=1)[:, None], np.linspace(1, 3, n), \
        out / np.linalg.norm(out, axis=1)[:, None]


@pytest.mark.parametrize("kind", KINDS)
def test_a_force_on_a_finished_stem_bends_it_as_it_does_while_growing(kind):
    start, first, length, out = _starts()
    still = np.zeros((5, 7))
    how = dict(hang=still, follow=still, curl=np.zeros((5, 7, 3)))
    trunk = np.tile(UP, (5, 1))
    force = Force(kind, np.full((5, 7), 0.2), np.array([1.0, 4.0, -2.0]), np.array([0.6, 0.0, 0.8]))
    grew = grown(start, first, length, trunk, out, forces=[force], **how)[0]
    late = bent(grown(start, first, length, trunk, out, **how)[0], [force])
    assert np.allclose(grew, late, atol=1e-9)
    assert np.allclose(np.linalg.norm(np.diff(late, axis=1), axis=2), (length / 7)[:, None])  # the length stays


def test_gravity_follows_the_measured_step():
    start, first, length, out = _starts(1)
    hang = np.full((1, 4), 0.3)
    pts = grown(start, first, length, UP[None], out, hang=hang, follow=0 * hang, curl=np.zeros((1, 4, 3)))[0]
    d = first[0]
    for i in range(4):
        d = d - 0.3 * UP
        d /= np.linalg.norm(d)
        assert np.allclose(pts[0, i + 1] - pts[0, i], d * length[0] / 4)


def _forced(**params):
    doc = _limbs(angle=90.0)
    doc["graph"]["nodes"] += [_node("force", "force", **params)]
    doc["graph"]["edges"][1]["to"] = "force.skeleton"
    doc["graph"]["edges"] += [{"from": "force.skeleton", "to": "bark.skeleton"}]
    assert api.validate(doc)["ok"], api.validate(doc)["errors"]
    return doc


def test_force_node_pulls_the_chosen_stems():
    plain = _stems(_limbs(angle=90.0), "limbs")
    lifted = _stems(_forced(kind="direction", direction=[0, 1, 0], strength=2.0), "force")
    for a, b in zip(plain, lifted):
        assert np.allclose(a.points[0], b.points[0]) and b.points[-1][1] > a.points[-1][1] + 0.5
        assert b.length == pytest.approx(a.length)
    goal = np.array([0.0, 5.0, 0.0])
    near = _stems(_forced(kind="magnet", position=goal.tolist(), strength=3.0), "force")
    assert all(np.linalg.norm(b.points[-1] - goal) < np.linalg.norm(a.points[-1] - goal) for a, b in zip(plain, near))
    kept = _stems(_forced(strength=2.0, source_node="trunk"), "force")
    assert all(np.array_equal(a.points, b.points) for a, b in zip(plain, kept))


def test_children_of_a_ball_end_on_it():
    ball = dict(angle=60.0, ball_radius=0.4, ball_position=0.5, range_start=0.2, range_end=0.8)
    for s in _stems(_limbs(**ball), "limbs"):
        assert np.linalg.norm(s.points[-1] - [0, 5, 0]) == pytest.approx(4.0, abs=0.05)
    half = _stems(_limbs(**ball, ball_fill=0.5), "limbs")
    for a, b in zip(_stems(_limbs(**ball), "limbs"), half):
        assert b.length == pytest.approx(a.length / 2)
    assert not _stems(_limbs(**{**ball, "ball_radius": 0.05, "ball_position": 0.0, "range_start": 0.7}), "limbs")


def test_relief_widens_the_foot_and_keeps_the_top():
    skel = graph.evaluate(_limbs(), cache=None)[0]["trunk"]["skeleton"]
    build = lambda relief: tube_mesh(skel, DEFAULT_LEAF, "bark", 12, 12, 0.2, 1, 0.0, False, 3, relief=relief)
    flat, foot = build(None), build(Relief(foot=2.0, foot_height=0.3))
    r = lambda m: np.hypot(m.positions[:, 0], m.positions[:, 2])
    y = flat.positions[:, 1]
    assert r(foot)[y < 0.01].mean() > 1.3 * r(flat)[y < 0.01].mean()
    assert np.allclose(foot.positions[y > 3.1], flat.positions[y > 3.1])
    lumpy = build(Relief(lumps=lambda t: np.full(len(t), 0.5)))
    assert 1.05 < (r(lumpy) / r(flat))[y < 9].mean() < 1.4
    assert np.allclose(np.linalg.norm(lumpy.normals, axis=1), 1.0, atol=1e-5)
    assert np.array_equal(lumpy.positions, build(Relief(lumps=lambda t: np.full(len(t), 0.5))).positions)


def test_a_weld_opens_a_branch_onto_the_bark_it_leaves():
    line = lambda a, b, n: np.linspace(a, b, n)
    trunk = Stem(line([0.0, 0, 0], [0.0, 10, 0], 11), np.full(11, 0.5), -1, 0, 0.0, 1)
    limb = Stem(line([0.0, 5, 0], [4.0, 8, 0], 9), np.full(9, 0.1), 0, 1, 0.5, 2)
    build = lambda weld: tube_mesh(Skeleton((trunk, limb)), DEFAULT_LEAF, "bark", 12, 12, 1.0, 1, 0.0, False, 3, weld=weld)
    plain, welded = build(None), build(Weld(0.5))
    on = welded.positions[13 * 11:]
    away = np.hypot(on[:, 0], on[:, 2])
    assert away.min() > 0.48 and np.allclose(away[:13], 0.97 * 0.5, atol=1e-5)  # nothing hidden; the foot lies on the bark
    assert np.ptp(on[:13, 2]) > 1.3 * np.ptp(on[-13:, 2])  # and is wider than the branch
    assert np.allclose(np.linalg.norm(welded.normals, axis=1), 1.0, atol=1e-5)
    assert np.array_equal(build(Weld(0.5, above=0.3)).positions, plain.positions)  # too thin to weld


def test_a_stem_that_starts_on_the_bark_is_drawn_from_inside_it():
    skel = graph.evaluate(_limbs(), cache=None)[0]["limbs"]["skeleton"]
    limb = next(s for s in skel.stems if s.level == 1)
    axis, _, thick = skel.stems[0].sample(limb.parent_t)
    from dataclasses import replace

    points = limb.points.copy()
    points[0] = axis + np.array([thick, 0.0, 0.0])
    drawn = _rooted(skel, replace(limb, points=points))
    assert np.linalg.norm(drawn.points[0] - axis) == pytest.approx(0.3 * thick)
    assert np.array_equal(drawn.points[1:], points[1:])
    assert _rooted(skel, skel.stems[0]) is skel.stems[0]


def test_leaf_turns():
    n = 6
    r = np.random.default_rng(4)
    tangent = r.normal(size=(n, 3))
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    out = np.cross(tangent, UP)
    out /= np.linalg.norm(out, axis=1)[:, None]
    side = np.ones(n)
    frame = pose.on_stem(tangent, out, side)
    assert np.allclose(pose.turned(frame, tangent, side, {}), frame)
    sky = pose.turned(frame, tangent, side, {"to_sky": np.ones(n)})
    assert np.allclose(sky[:, :, 2], UP)
    leaned = pose.turned(frame, tangent, side, {"angle": np.full(n, 30.0)})
    assert np.allclose(np.degrees(np.arccos((leaned[:, :, 1] * tangent).sum(1))), 30.0)
    every = pose.turned(frame, tangent, side, {"to_sky": np.full(n, 0.4), "sky_fold": np.full(n, 0.2), "face": side * 20,
                                               "to_stem": side * 0.3, "level": side * 0.5, "pitch": side * 10,
                                               "yaw": side * 5, "spin": side * 15})
    assert np.allclose(np.einsum("nij,nik->njk", every, every), np.eye(3), atol=1e-9)
    assert np.allclose(np.linalg.det(every), 1.0)


def test_leaf_bend_keeps_arc_lengths():
    y = np.linspace(0, 1, 400)
    card = np.c_[0 * y, y, 0 * y]
    for bend in ([0, 0.4, 0, 1, 1], [0, -0.7, 0, 1, 1]):
        p = pose.bent(card, np.array(bend, float))
        assert np.linalg.norm(np.diff(p, axis=0), axis=1).sum() == pytest.approx(1.0, abs=1e-3)
    assert np.allclose(pose.bent(card, np.array([0, 0, 0, 1, 1.0])), card, atol=1e-6)
    at, normal, _ = pose.bent_surface(card, np.tile([0, 0, 1.0], (400, 1)), np.tile([1.0, 0, 0], (400, 1)),
                                      np.array([[0, 0.4, 0, 1, 1.0]]))
    assert np.allclose((np.gradient(at[0], axis=0) * normal[0]).sum(1), 0.0, atol=1e-4)


def test_a_flat_blade_is_the_card_itself():
    x = np.array([[-0.5, 0.5, 0.25]])
    y = np.array([[0.0, 0.5, 1.0]])
    tangent, side = np.tile(UP, (1, 3, 1)), np.tile([1.0, 0.0, 0.0], (1, 3, 1))
    offset = pose.bladed(pose.flat_blade(1), x, y, 0 * x, 0.5, tangent, side)[0]
    assert np.allclose(offset, side * x[..., None], atol=1e-6)


def test_value_curve_and_the_stems_above_multiply():
    v = {"value": 4.0, "variance": 1.0, "curve": [[0, 1], [1, 0]], "domain": "along_parent",
         "above": [[[0, 0], [1, 1]], [[0, 0.5], [1, 0.5]]]}
    assert P.check_value(v) is None
    assert P.base(v, along_parent=0.5, above=(0.5, 0.9)) == pytest.approx(4 * 0.5 * 0.5 * 0.5)
    top = P.sample_many(v, np.ones(3), along_parent=np.array([0.0, 0.5, 1.0]), count=3, above=(np.ones(3), np.ones(3)))
    assert np.allclose(top, [2.5, 1.25, 0.0])  # the spread shrinks with the curve
    old = {"curve": [[0, 4], [1, 0]], "domain": "along_parent"}
    assert P.base(old, along_parent=0.5) == 2.0
    assert P.check_value({**v, "above": [3]}) and P.check_value({"value": "x"})
