"""Bones and skin weights (treegen/bones.py) and how GLB and FBX carry them."""

import copy

import numpy as np
import pytest

from treegen import api, bones, presets
from treegen.io import fbx, gltf
from treegen.textures import TextureExporter


def _build(lods=None, **params):
    doc = copy.deepcopy(presets.broadleaf())
    next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")["params"].update({"bones": True, **params})
    return api.build(doc, lods=lods)


@pytest.fixture(scope="module")
def tree():
    return _build()


def test_bones_follow_the_big_branches(tree):
    b = tree.bones
    rows = tree.metadata["bones"]
    assert 5 < len(b) <= 64 and len(rows) == len(b) and rows[0]["name"] == "root" and rows[0]["parent"] == -1
    assert all(r["parent"] < i for i, r in enumerate(rows)) and max(r["level"] for r in rows) == 1
    assert len(set(b.names)) == len(b)
    for i in range(1, len(b)):  # a chain is joined end to end
        if b.level[i] == b.level[b.parent[i]] and b.parent[i] > 0:
            assert np.allclose(b.head[i], b.tail[b.parent[i]])
    only_trunk = bones.make(tree.skeleton, levels=0, per_stem=4)
    assert len(only_trunk) == 5
    assert len(bones.make(tree.skeleton, levels=3, per_stem=4, most=20)) <= 20


def test_every_vertex_has_its_weights(tree):
    for lod in tree.lods:
        for m in lod.meshes:
            stem = bones.stems_of(m, tree.skeleton)
            assert (stem >= 0).all()
            j, w = tree.bones.weights(m)
            assert np.allclose(w.sum(1), 1) and (w >= 0).all() and j.max() < len(tree.bones)
            assert len(np.unique(j[:, 0])) > 5


def _pose(tree, turns):
    """World matrices with extra local turns (radians around X)."""
    local, out = tree.bones.local(), []
    for i, p in enumerate(tree.bones.parent):
        c, s = np.cos(turns[i]), np.sin(turns[i])
        turn = np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]])
        m = local[i] @ turn
        out.append(m if p < 0 else out[p] @ m)
    return np.array(out)


def test_a_pose_bends_without_tearing(tree):
    rng = np.random.default_rng(2)
    skin = _pose(tree, rng.uniform(-0.15, 0.15, len(tree.bones))) @ np.linalg.inv(tree.bones.world())
    for m in tree.lods[0].meshes:
        j, w = tree.bones.weights(m)
        p = np.c_[m.positions, np.ones(m.vertex_count)]
        moved = sum(w[:, k, None] * np.einsum("nij,nj->ni", skin[j[:, k]], p) for k in (0, 1))[:, :3]
        edge = m.indices[:, [0, 1]]
        before = np.linalg.norm(np.subtract(*m.positions[edge].astype(float).transpose(1, 0, 2)), axis=1)
        after = np.linalg.norm(np.subtract(*moved[edge].transpose(1, 0, 2)), axis=1)
        assert np.abs(moved - m.positions).max() > 0.2
        assert np.percentile(after / np.maximum(before, 1e-6), 99) < 1.6


def test_glb_has_a_skin_that_rests_where_it_was(tree, tmp_path):
    path = gltf.write_glb(tree, str(tmp_path / "t.glb"), TextureExporter(prefix="t", target="gltf"))
    doc, buffers = gltf.load(path)
    skin = doc["skins"][0]
    world = {}

    def visit(i, m):
        world[i] = m @ gltf._node_matrix(doc["nodes"][i])
        for c in doc["nodes"][i].get("children", []):
            visit(c, world[i])

    visit(0, np.eye(4))
    inverse = gltf.read_accessor(doc, buffers, skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    for joint, inv in zip(skin["joints"], inverse):
        assert np.allclose(world[joint] @ inv, np.eye(4), atol=1e-3)
    prims = [p for n in doc["nodes"] if "mesh" in n for p in doc["meshes"][n["mesh"]]["primitives"]]
    assert all("JOINTS_0" in p["attributes"] and "WEIGHTS_0" in p["attributes"] for p in prims)
    assert all(n["skin"] == 0 for n in doc["nodes"] if "mesh" in n)
    assert gltf.read(path).vertex_count == sum(m.vertex_count for m in tree.lods[0].meshes)


def test_fbx_bones_rest_where_the_clusters_say(tree):
    nodes = {n.name: n for n in fbx.parse(fbx.fbx_bytes(tree, None))}
    models = {c.props[0]: c for c in nodes["Objects"].children if c.name == "Model"}
    links = [c.props for c in nodes["Connections"].children]
    up = {c[1]: c[2] for c in links if c[1] in models and c[2] in models}

    def world(i):
        rows = {p.props[0]: p.props[4:] for p in fbx._child(models[i], "Properties70").children}
        m = np.eye(4)
        if "Lcl Rotation" in rows:
            (sx, sy, sz), (cx, cy, cz) = np.sin(np.radians(rows["Lcl Rotation"])), np.cos(np.radians(rows["Lcl Rotation"]))
            x = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
            y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
            m[:3, :3], m[:3, 3] = z @ y @ x, rows["Lcl Translation"]
        return world(up[i]) @ m if i in up else m

    clusters = {c.props[0]: c for c in nodes["Objects"].children if c.name == "Deformer" and c.props[2] == "Cluster"}
    pairs = [(c[1], clusters[c[2]]) for c in links if c[2] in clusters]
    assert len(pairs) == len(tree.bones) * len(tree.lods)
    for bone, cluster in pairs[:len(tree.bones)]:
        rest = fbx._child(cluster, "TransformLink").props[0].reshape(4, 4).T
        assert np.allclose(world(bone), rest, atol=1e-5)


def test_without_bones_nothing_changes():
    doc = presets.broadleaf()
    r = api.build(copy.deepcopy(doc))
    assert r.bones is None and "bones" not in r.metadata
    d, _ = gltf.build_document(r, None, embed_images=True)
    assert "skins" not in d
    data, info = api.build_preview_glb(copy.deepcopy(doc))
    next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")["params"]["bones"] = True
    same, more = api.build_preview_glb(doc)
    assert same == data and more["metadata"]["bones"] and "bones" not in info["metadata"]
