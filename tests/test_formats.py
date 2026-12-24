"""Slice 6: OBJ, USDA and FBX writers, readers, mesh_input and .treegenz bundles."""

import json
import os
import struct
import zipfile

import numpy as np
import pytest

from treegen import api, bundle, imageio, project
from treegen.io import blender, fbx, obj, read_mesh

from .helpers import node, sample

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def built():
    return api.build(sample(), cache=None)


@pytest.fixture(scope="module")
def exported(tmp_path_factory, built):
    d = tmp_path_factory.mktemp("formats")
    info = api.export(sample(), ["obj", "usda", "fbx"], str(d), result=built)
    return d, info["files"]


def _lod0_points(r):
    return np.concatenate([m.positions for m in r.lods[0].meshes])


def test_every_lod_gets_a_file(exported, built):
    d, files = exported
    names = {os.path.basename(f) for f in files}
    n = built.name
    for lod in built.lods:
        suffix = "" if lod.index == 0 else f"_LOD{lod.index}"
        assert f"{n}{suffix}.obj" in names and f"{n}{suffix}.usda" in names
    assert {f"{n}.mtl", f"{n}.fbx", f"{n}_export.json"} <= names


def test_obj_round_trip(exported, built):
    d, _ = exported
    back = obj.read(str(d / f"{built.name}.obj"))
    assert back.triangle_count == built.lods[0].triangles
    pts = _lod0_points(built)
    assert np.allclose(back.positions.min(axis=0), pts.min(axis=0), atol=1e-5)
    assert np.allclose(back.positions.max(axis=0), pts.max(axis=0), atol=1e-5)
    uv0 = np.concatenate([m.uv0 for m in built.lods[0].meshes])
    assert np.allclose(back.uv0.min(axis=0), uv0.min(axis=0), atol=1e-5)
    assert np.allclose(back.uv0.max(axis=0), uv0.max(axis=0), atol=1e-5)
    mtl = (d / f"{built.name}.mtl").read_text(encoding="utf-8")
    assert "newmtl bark" in mtl and "newmtl leaves" in mtl


def test_obj_reader_handles_quads_and_negative_indices(tmp_path):
    p = tmp_path / "quad.obj"
    p.write_text("v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\nf -4/-4 -3/-3 -2/-2 -1/-1\n")
    m = obj.read(str(p))
    assert m.triangle_count == 2 and m.vertex_count == 4
    assert np.allclose(m.normals, [0, 0, 1], atol=1e-6)
    assert np.allclose(sorted(m.uv0[:, 1]), [0, 0, 1, 1])  # v flipped back to the glTF convention


def test_usda_mesh_counts(exported, built):
    d, _ = exported
    text = (d / f"{built.name}.usda").read_text(encoding="utf-8")
    assert text.startswith("#usda 1.0") and 'upAxis = "Y"' in text and "metersPerUnit = 1" in text
    assert text.count("def Mesh ") == len(built.lods[0].meshes)
    assert text.count('info:id = "UsdPreviewSurface"') == 2
    counts = sum(len(line.split("=", 1)[1].split(",")) for line in text.splitlines() if "faceVertexCounts" in line)
    assert counts == built.lods[0].triangles
    assert "primvars:treegen_wind" in text and "primvars:st1" in text


def test_fbx_structure_and_round_trip(exported, built):
    d, _ = exported
    data = (d / f"{built.name}.fbx").read_bytes()
    assert data.startswith(b"Kaydara FBX Binary  \x00\x1a\x00")
    assert struct.unpack("<I", data[23:27])[0] == 7400
    assert data.endswith(fbx._FOOT_END) and (len(data) - 140) % 16 == 0  # aligned before version + tail
    nodes = {n.name: n for n in fbx.parse(data)}
    assert {"FBXHeaderExtension", "GlobalSettings", "Objects", "Connections", "Definitions"} <= set(nodes)
    models = [c.props[1].split("\x00")[0] for c in nodes["Objects"].children if c.name == "Model"]
    assert models[0] == built.name
    assert [f"{built.name}_LOD{lod.index}" for lod in built.lods] == models[1:]
    back = fbx.read(str(d / f"{built.name}.fbx"))
    assert back.triangle_count == built.lods[0].triangles
    pts = _lod0_points(built)
    assert np.allclose(back.positions.min(axis=0), pts.min(axis=0), atol=1e-5)
    geo = next(c for c in nodes["Objects"].children if c.name == "Geometry")
    layers = {c.name for c in geo.children}
    assert {"LayerElementNormal", "LayerElementUV", "LayerElementColor", "LayerElementMaterial"} <= layers
    assert sum(1 for c in geo.children if c.name == "LayerElementUV") == 3


def test_fbx_textures_link_to_materials(tmp_path):
    doc = project.load(os.path.join(ROOT, "samples", "broadleaf_textured.askrgarden"))
    info = api.export(doc, "fbx", str(tmp_path), base_dir=os.path.join(ROOT, "samples"))
    path = next(f for f in info["files"] if f.endswith(".fbx"))
    nodes = {n.name: n for n in fbx.parse(open(path, "rb").read())}
    textures = {c.props[0]: c for c in nodes["Objects"].children if c.name == "Texture"}
    assert textures
    for t in textures.values():
        fname = next(c for c in t.children if c.name == "RelativeFilename").props[0]
        assert (tmp_path / fname).is_file(), fname
    slots = {c.props[3] for c in nodes["Connections"].children if c.props[0] == "OP"}
    assert {"DiffuseColor", "NormalMap"} <= slots


def test_fbx_brings_the_maps_it_has_no_slot_for(tmp_path):
    """Occlusion and light through the leaf are read by the engine packages from the sidecar, so they must be there."""
    pic = np.zeros((8, 8, 4), np.uint8)
    pic[..., 1], pic[..., 3] = 120, 255
    for name in ("leaf", "through", "ao"):
        (tmp_path / f"{name}.png").write_bytes(imageio.encode_png(pic))
    doc = sample()
    leaf = next(n for n in doc["graph"]["nodes"] if n["id"] == "leaf_mat")
    leaf["params"].update(base_color={"path": "leaf.png"}, translucency={"path": "through.png"}, occlusion={"path": "ao.png"})
    out = tmp_path / "out"
    api.export(doc, "fbx", str(out), base_dir=str(tmp_path))
    side = json.load(open(next(out.glob("*_export.json")), encoding="utf-8"))
    files = {t["slot"]: t["file"] for t in side["textures"]}
    assert {"occlusion", "translucency"} <= set(files)
    assert all((out / f).is_file() for f in files.values())


def test_formats_are_deterministic(tmp_path, built):
    a = api.export(sample(), ["obj", "usda", "fbx"], str(tmp_path / "a"), result=built)
    b = api.export(sample(), ["obj", "usda", "fbx"], str(tmp_path / "b"), result=built)
    for fa, fb in zip(sorted(a["files"]), sorted(b["files"])):
        assert open(fa, "rb").read() == open(fb, "rb").read(), fa


def test_fbx_reader_refuses_ascii(tmp_path):
    p = tmp_path / "a.fbx"
    p.write_text("; FBX 7.4.0 project file\nFBXHeaderExtension:  {\n}\n")
    with pytest.raises(ValueError, match="ASCII"):
        fbx.read(str(p))


def test_mesh_input_reads_every_format(exported, built, tmp_path):
    d, _ = exported
    glb_dir = tmp_path / "glb"
    api.export(sample(), "glb", str(glb_dir), result=built)
    for path in (d / f"{built.name}.obj", d / f"{built.name}.fbx", glb_dir / f"{built.name}.glb"):
        m = read_mesh(str(path))
        assert m.triangle_count == built.lods[0].triangles, path
        doc = sample()
        doc["graph"]["nodes"].append({"id": "prop", "type": "mesh_input",
                                      "params": {"path": os.path.relpath(path, tmp_path).replace("\\", "/"),
                                                 "scale": 0.5}})
        doc["graph"]["edges"].append({"from": "prop.mesh", "to": f"{node(doc, 'out')['id']}.meshes"})
        r = api.build(doc, base_dir=str(tmp_path), lods=[0], cache=None)
        assert r.lods[0].triangles == 2 * built.lods[0].triangles, path


def test_bundle_pack_and_unpack(tmp_path):
    src = os.path.join(ROOT, "samples", "broadleaf_textured.askrgarden")
    out = bundle.pack(src, str(tmp_path / "tree.treegenz"))
    again = bundle.pack(src, str(tmp_path / "tree2.treegenz"))
    assert open(out, "rb").read() == open(again, "rb").read()
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
        assert names == sorted(names) and "project.treegen.json" in names
        assert json.loads(zf.read("bundle.json"))["format"] == "treegen-bundle"
        assert any(n.endswith("_manifest.json") for n in names) and any(n.endswith(".png") for n in names)
    proj = bundle.unpack(out, str(tmp_path / "unpacked"))
    doc = project.load(proj)
    r1 = api.build(project.load(src), base_dir=os.path.join(ROOT, "samples"), lods=[0], cache=None)
    r2 = api.build(doc, base_dir=os.path.dirname(proj), lods=[0], cache=None)
    assert r1.lods[0].triangles == r2.lods[0].triangles
    assert not [w for w in r2.warnings if "not found" in w["message"]]


def test_bundle_refuses_unsafe_paths(tmp_path):
    p = tmp_path / "bad.treegenz"
    with zipfile.ZipFile(p, "w") as zf:
        zf.writestr("bundle.json", json.dumps({"format": "treegen-bundle", "bundle_version": 1}))
        zf.writestr("project.treegen.json", "{}")
        zf.writestr("../evil.txt", "x")
    with pytest.raises(ValueError, match="unsafe"):
        bundle.unpack(str(p), str(tmp_path / "out"))


def test_fbx_via_blender_without_blender_is_a_clear_error(monkeypatch, built, tmp_path):
    monkeypatch.setenv("TREEGEN_BLENDER", "")
    monkeypatch.setattr(blender.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="needs Blender"):
        blender.fbx_via_blender(built, str(tmp_path / "t"), str(tmp_path))
