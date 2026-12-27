import json

import numpy as np
import pytest

from treegen import api
from treegen.io import gltf
from treegen.mesh.parts import quaternions, split


def tree(name="broadleaf", **leaf):
    doc = api.new_project(name)
    for n in doc["graph"]["nodes"]:
        if n["type"] == "tree_output":
            n["params"].update(leaf_instances=True, lods=[1.0, 0.4])
        if n["type"] == "leaf_mesher":
            n["params"].update(leaf)
    return doc


def drawn(part):
    x, y, z, w = part.turn.T.astype(float)
    turn = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], 1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], 1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1)], 1)
    return np.einsum("nij,vj->nvi", turn, part.shape.positions) * part.size[:, None, None] + part.at[:, None]


@pytest.mark.parametrize("name, leaf", [("broadleaf", {}), ("conifer", {}), ("coconut_palm", {}),
                                        ("broadleaf", {"card": "cross", "pivot": "center"}), ("broadleaf", {"fold": 0.4})])
def test_the_copies_are_the_leaves_of_the_mesh(name, leaf):
    leaves = [m for m in api.build(tree(name, **leaf), lods=[0]).lods[0].meshes if m.kind == "leaves"]
    assert leaves and all(m.copies for m in leaves)
    for m in leaves:
        rest, parts = split(m)
        assert rest is None and sum(p.count for p in parts) == m.cards
        assert sum(p.count * p.shape.triangle_count for p in parts) == m.triangle_count
        for part, c in zip(parts, m.copies):
            at = c.starts[:, None] + np.arange(part.shape.vertex_count)
            assert np.abs(drawn(part) - m.positions[at]).max() < 1e-4
            assert np.allclose(part.wind[:, 0], m.color0[at[:, 0], 1]) and np.allclose(part.pivot[:, :2], m.uv1[at[:, 0]])
            assert np.allclose(np.linalg.norm(part.shape.normals, axis=1), 1, atol=1e-4)


def test_leaves_that_are_all_different_stay_in_the_mesh(tmp_path):
    doc = tree(shape_jitter=0.5)
    assert not any(m.copies for m in api.build(doc, lods=[0]).lods[0].meshes)
    info = api.export(doc, "glb", str(tmp_path), impostor=False)
    assert any("no two leaves" in w["message"] for w in info["warnings"])


def test_quaternions_of_any_turn():
    rng = np.random.default_rng(3)
    q = rng.normal(size=(200, 4))
    q[:4] = np.eye(4)  # half turns about each axis, and none
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    x, y, z, w = q.T
    m = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], 1),
                  np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], 1),
                  np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1)], 1)
    assert np.allclose(np.abs((quaternions(m) * q).sum(1)), 1)


def test_glb_holds_each_shape_once(tmp_path):
    doc = tree()
    small = api.export(doc, ["glb", "usda"], str(tmp_path / "a"), impostor=False)
    for n in doc["graph"]["nodes"]:
        n["params"].pop("leaf_instances", None)
    api.export(doc, "glb", str(tmp_path / "b"), impostor=False)
    a, b = (tmp_path / k / "broadleaf.glb" for k in "ab")
    assert not small["warnings"] and a.stat().st_size < 0.75 * b.stat().st_size
    file, _ = gltf.load(str(a))
    assert file["extensionsRequired"] == [gltf.INSTANCING] and "extensionsUsed" not in gltf.load(str(b))[0]
    one, two = gltf.read(str(a)), gltf.read(str(b))
    assert one.triangle_count == two.triangle_count and np.allclose(np.ptp(one.positions, 0), np.ptp(two.positions, 0), atol=1e-3)
    row = json.loads((tmp_path / "a" / "broadleaf_export.json").read_text(encoding="utf-8"))["leaf_instances"][0]
    usda = (tmp_path / "a" / "broadleaf.usda").read_text(encoding="utf-8")
    assert row["lod"] == 0 and row["copies"] > 100 and usda.count("def PointInstancer") == 1
    assert "/Shapes/broadleaf_LOD0_leaves_part0_shape>" in usda


def test_an_atlas_moves_the_picture_of_the_shape(tmp_path):
    from treegen import imageio
    from treegen.atlas import build_atlas

    imageio.write_png(tmp_path / "leaf.png", np.ones((16, 16, 4), np.float32) * 0.5)
    doc = tree()
    for n in doc["graph"]["nodes"]:
        if n["type"] == "pbr_material" and n["params"].get("alpha_mode") == "mask":
            n["params"]["base_color"] = {"path": "leaf.png"}
    merged, info, _ = build_atlas(api.build(doc, base_dir=str(tmp_path), lods=[0], impostor=False))
    rest, (part,) = split(merged.lods[0].meshes[0])
    x0, y0, x1, y1 = info["regions"]["leaves"]
    assert rest.vertex_count and part.shape.uv0[:, 0].min() >= x0 - 1e-6 and part.shape.uv0[:, 0].max() <= x1 + 1e-6
    assert part.shape.uv0[:, 1].min() >= y0 - 1e-6 and part.shape.uv0[:, 1].max() <= y1 + 1e-6


def test_formats_and_bones_that_need_the_whole_mesh_say_so(tmp_path):
    doc = tree()
    info = api.export(doc, ["glb", "obj"], str(tmp_path), impostor=False)
    assert any("obj" in w["message"] for w in info["warnings"])
    next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")["params"]["bones"] = True
    info = api.export(doc, "glb", str(tmp_path), impostor=False)
    assert any("bones" in w["message"] for w in info["warnings"])
    assert "extensionsUsed" not in gltf.load(str(tmp_path / "broadleaf.glb"))[0]


def test_the_preview_keeps_the_whole_mesh():
    data, _ = api.build_preview_glb(tree())
    assert gltf.INSTANCING.encode() not in data


def test_a_file_says_what_it_holds(tmp_path):
    bones = tree()
    next(n for n in bones["graph"]["nodes"] if n["type"] == "tree_output")["params"]["bones"] = True
    api.export(bones, "glb", str(tmp_path), impostor=False)
    assert not json.load(open(tmp_path / "broadleaf_export.json", encoding="utf-8")).get("leaf_instances")  # bones need the whole mesh


def test_reading_a_file_with_a_group_above_its_levels(tmp_path):
    api.export(tree(), "gltf", str(tmp_path), impostor=False)
    p = tmp_path / "broadleaf.gltf"
    whole = gltf.read(str(p))
    doc = json.loads(p.read_text(encoding="utf-8"))
    scene = doc["scenes"][doc.get("scene", 0)]
    doc["nodes"].append({"name": "broadleaf_LODGroup", "children": scene["nodes"]})
    scene["nodes"] = [len(doc["nodes"]) - 1]
    p.write_text(json.dumps(doc), encoding="utf-8")
    assert gltf.read(str(p)).triangle_count == whole.triangle_count
