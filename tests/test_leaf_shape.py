"""Leaf mesh shaping: subdivision, fold, curl, cup, twist and seeded variation on leaf cards."""

import copy

import numpy as np
import pytest

from treegen import api

from .helpers import node, sample


def _leaves(doc, lod=0, **params):
    doc = copy.deepcopy(doc)
    node(doc, "foliage")["params"].update(params)
    res = api.build(doc, cache=None)
    ms = [m for m in res.lods[lod].meshes if m.kind == "leaves"]
    assert ms
    return ms[0]


@pytest.fixture(scope="module")
def doc():
    return sample("broadleaf")


@pytest.fixture(scope="module")
def flat(doc):
    return _leaves(doc)


def test_defaults_are_the_flat_cards(doc, flat):
    again = _leaves(doc, subdiv_x=1, subdiv_y=1, fold=0, curl=0, cup=0, twist=0, shape_jitter=0)
    assert again.vertex_count == flat.vertex_count and flat.vertex_count % 4 == 0
    for a in ("positions", "normals", "tangents", "uv0", "indices"):
        assert np.array_equal(getattr(again, a), getattr(flat, a))


def test_subdivided_counts_and_extent(doc, flat):
    m = _leaves(doc, subdiv_x=3, subdiv_y=4)
    n = flat.vertex_count // 4
    assert m.vertex_count == n * 4 * 5
    assert m.triangle_count == n * 3 * 4 * 2
    # a flat grid covers the same corners as the flat card, with UVs spanning the same region
    assert np.allclose(m.positions.reshape(n, 20, 3).min(1), flat.positions.reshape(n, 4, 3).min(1), atol=1e-4)
    assert np.allclose(m.uv0.reshape(n, 20, 2).max(1), flat.uv0.reshape(n, 4, 2).max(1), atol=1e-5)
    assert m.indices.max() < m.vertex_count


def test_cross_cards_double_the_grid(doc):
    m = _leaves(doc, card="cross", subdiv_x=2, subdiv_y=2)
    q = _leaves(doc, card="quad", subdiv_x=2, subdiv_y=2)
    assert m.vertex_count == 2 * q.vertex_count


def test_fold_lifts_edges_keeps_midrib(doc):
    base = _leaves(doc, subdiv_x=2, subdiv_y=1, normals="flat")
    f = _leaves(doc, subdiv_x=2, subdiv_y=1, normals="flat", fold=1.0)
    assert f.vertex_count == base.vertex_count
    n = f.vertex_count // 6
    b, p = base.positions.reshape(n, 6, 3), f.positions.reshape(n, 6, 3)
    mid = [1, 4]  # middle column of each row
    assert np.allclose(b[:, mid], p[:, mid], atol=1e-5)
    edge = [0, 2, 3, 5]
    assert np.linalg.norm(b[:, edge] - p[:, edge], axis=2).min() > 1e-3


def test_fold_with_one_column_is_raised_to_two(doc):
    m = _leaves(doc, subdiv_x=1, fold=0.5)
    n = _leaves(doc).vertex_count // 4
    assert m.vertex_count == n * 6


def test_curl_raises_rows_and_cup_raises_columns(doc):
    n = _leaves(doc).vertex_count // 4
    assert _leaves(doc, curl=0.5).vertex_count == n * 2 * 4
    assert _leaves(doc, cup=0.5).vertex_count == n * 5 * 2


@pytest.mark.parametrize("kw", [dict(fold=0.7), dict(curl=1.0), dict(cup=-1.0), dict(twist=1.0),
                                dict(fold=0.5, curl=-0.6, cup=0.4, twist=-0.8, shape_jitter=0.5, card="cross")])
def test_normals_tangents_unit_and_finite(doc, kw):
    m = _leaves(doc, subdiv_x=4, subdiv_y=4, **kw)
    for a in (m.normals, m.tangents[:, :3], m.positions, m.uv0):
        assert np.isfinite(a).all()
    assert np.allclose(np.linalg.norm(m.normals, axis=1), 1.0, atol=1e-3)
    assert np.allclose(np.linalg.norm(m.tangents[:, :3], axis=1), 1.0, atol=1e-3)


def test_curl_bends_the_tip_toward_the_normal(doc):
    f = _leaves(doc, subdiv_y=4, normals="flat")
    c = _leaves(doc, subdiv_y=4, normals="flat", curl=1.0)
    assert f.vertex_count == c.vertex_count
    n = f.vertex_count // 10
    fp, cp = f.positions.reshape(n, 10, 3), c.positions.reshape(n, 10, 3)
    assert np.allclose(fp[:, :2], cp[:, :2], atol=1e-5)  # base row stays
    base = np.linalg.norm(fp[:, 8:] - fp[:, :2].mean(1, keepdims=True), axis=2)
    bent = np.linalg.norm(cp[:, 8:] - cp[:, :2].mean(1, keepdims=True), axis=2)
    assert (bent < base).all()  # the arc is shorter chord than the straight card


def test_flutter_weight_runs_base_to_tip(doc):
    m = _leaves(doc, subdiv_y=4, fold=0.3)
    n = m.vertex_count // 15
    r = m.color0[:, 0].reshape(n, 5, 3)
    assert np.allclose(r[:, 0], 0.5) and np.allclose(r[:, -1], 1.0) and (np.diff(r[:, :, 0], axis=1) > 0).all()


def test_jitter_is_deterministic_and_varies_leaves(doc):
    kw = dict(subdiv_x=3, subdiv_y=3, fold=0.2, shape_jitter=0.8)
    a, b = _leaves(doc, **kw), _leaves(doc, **kw)
    assert np.array_equal(a.positions, b.positions) and np.array_equal(a.normals, b.normals)
    flatj = _leaves(doc, subdiv_x=3, subdiv_y=3, fold=0.2)
    assert not np.allclose(a.positions, flatj.positions)
    n = a.vertex_count // 16
    shape = (a.positions.reshape(n, 16, 3) - flatj.positions.reshape(n, 16, 3))
    assert shape.std(axis=0).max() > 1e-4  # leaves differ from one another, not one shared offset


def test_lod_reduces_triangles_and_keeps_a_fold(doc):
    kw = dict(subdiv_x=6, subdiv_y=6, fold=0.5, curl=0.3)
    d = copy.deepcopy(doc)
    node(d, "out")["params"]["lods"] = [1.0, 0.5]
    full = _leaves(d, lod=0, **kw)
    half = _leaves(d, lod=1, **kw)
    assert half.triangle_count < full.triangle_count
    assert half.vertex_count > 0 and half.indices.max() < half.vertex_count
