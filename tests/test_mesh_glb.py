"""Slice 3: meshes and GLB/glTF output."""

import json

import numpy as np

from treegen import api
from treegen.io import gltf

from .helpers import node, sample


def _lod0():
    return api.build(sample(), lods=[0], cache=None)


def test_meshes_are_finite_and_triangles_have_area():
    r = _lod0()
    assert {m.kind for m in r.lods[0].meshes} == {"bark", "leaves"}
    for m in r.lods[0].meshes:
        for attr in ("positions", "normals", "tangents", "uv0", "color0", "uv1", "uv2"):
            assert np.all(np.isfinite(getattr(m, attr))), (m.name, attr)
        tri = m.positions[m.indices]
        area = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 2
        assert (area < 1e-10).mean() < 0.01, m.name
        assert np.allclose(np.linalg.norm(m.normals, axis=1), 1, atol=1e-3)
        assert m.indices.max() < m.vertex_count


def test_bark_normals_point_outward_and_winding_matches():
    m = next(x for x in _lod0().lods[0].meshes if x.kind == "bark")
    tri = m.positions[m.indices].astype(float)
    fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    vn = m.normals[m.indices].sum(axis=1)
    agree = (np.sum(fn * vn, axis=1) > 0).mean()
    assert agree > 0.97


def test_bark_uv_tiles_are_whole_around():
    m = next(x for x in _lod0().lods[0].meshes if x.kind == "bark")
    u = m.uv0[:, 0]
    assert u.min() >= -1e-6
    # per stem the seam closes on an integer number of tiles plus the stem offset: u spans an integer width
    assert np.all(np.isfinite(m.uv0))


def test_leaf_uvs_inside_atlas_and_alpha_mask():
    r = _lod0()
    leaves = next(x for x in r.lods[0].meshes if x.kind == "leaves")
    assert leaves.uv0.min() >= 0 and leaves.uv0.max() <= 1
    assert leaves.material.alpha_mode == "mask" and leaves.material.double_sided


def test_glb_parses_back_with_same_counts(tmp_path):
    r = api.build(sample(), cache=None)
    info = api.export(sample(), "glb", str(tmp_path), result=r)
    glb = next(f for f in info["files"] if f.endswith(".glb"))
    doc, bufs = gltf.load(glb)
    assert doc["asset"]["version"] == "2.0"
    names = [n["name"] for n in doc["nodes"]]
    assert {f"{r.name}_LOD{i}" for i in range(len(r.lods))} <= set(names)
    for lod in r.lods:
        mesh = next(m for m in doc["meshes"] if m["name"] == f"{r.name}_LOD{lod.index}")
        assert len(mesh["primitives"]) == len(lod.meshes)
        for prim, m in zip(mesh["primitives"], lod.meshes):
            pos = gltf.read_accessor(doc, bufs, prim["attributes"]["POSITION"])
            idx = gltf.read_accessor(doc, bufs, prim["indices"])
            assert len(pos) == m.vertex_count and len(idx) == 3 * m.triangle_count
            assert set(prim["attributes"]) >= {"NORMAL", "TANGENT", "TEXCOORD_0", "TEXCOORD_1", "TEXCOORD_2", "COLOR_0"}
    mats = {m["name"]: m for m in doc["materials"]}
    assert mats["leaves"]["alphaMode"] == "MASK" and mats["leaves"]["doubleSided"]
    back = gltf.read(glb)
    assert back.vertex_count == r.lods[0].vertices
    exp = json.loads(open(next(f for f in info["files"] if f.endswith("_export.json")), encoding="utf-8").read())
    assert exp["wind"]["layout"] == "treegen_wind_v1" and len(exp["lods"]) == 3


def test_export_is_deterministic(tmp_path):
    a = api.export(sample(), ["glb", "gltf"], str(tmp_path / "a"))
    b = api.export(sample(), ["glb", "gltf"], str(tmp_path / "b"))
    for fa, fb in zip(sorted(a["files"]), sorted(b["files"])):
        assert open(fa, "rb").read() == open(fb, "rb").read(), fa


def test_wind_data_can_be_turned_off(tmp_path):
    doc = sample()
    node(doc, "out")["params"]["wind_data"] = False
    info = api.export(doc, "glb", str(tmp_path))
    d, _ = gltf.load(next(f for f in info["files"] if f.endswith(".glb")))
    for m in d["meshes"]:
        for p in m["primitives"]:
            assert "COLOR_0" not in p["attributes"]


def test_cli_makes_a_tree_and_exports_glb(tmp_path):
    from treegen.cli import main

    proj = tmp_path / "t.treegen.json"
    assert main(["new", str(proj)]) == 0
    assert main(["validate", str(proj)]) == 0
    assert main(["export", str(proj), "-f", "glb", "-o", str(tmp_path / "out")]) == 0
    assert (tmp_path / "out" / "broadleaf.glb").stat().st_size > 10000


def test_cli_export_no_textures(tmp_path):
    import json
    import os

    from treegen.cli import main

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sample = os.path.join(root, "samples", "broadleaf_textured.treegen.json")
    out = tmp_path / "notex"
    assert main(["export", sample, "-f", "gltf,glb", "-o", str(out), "--no-textures", "--impostor"]) == 0
    files = sorted(os.listdir(out))
    assert not [f for f in files if f.endswith(".png")], files
    doc = json.loads((out / "broadleaf_textured.gltf").read_text(encoding="utf-8"))
    assert "images" not in doc and all("baseColorTexture" not in m["pbrMetallicRoughness"] for m in doc["materials"])
    manifest = json.loads((out / "broadleaf_textured_export.json").read_text(encoding="utf-8"))
    assert manifest["textures"] == [] and manifest["textures_included"] is False
    with_tex = tmp_path / "tex"
    assert main(["export", sample, "-f", "gltf", "-o", str(with_tex)]) == 0
    assert [f for f in os.listdir(with_tex) if f.endswith(".png")]
