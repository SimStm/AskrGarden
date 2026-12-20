"""SpeedTree (.spm / .stt) reader and converter: synthetic fixtures, assets/textures/meshes, API/CLI hooks and
optional real templates and samples."""

from __future__ import annotations

import base64
import gzip
import json
import math
import os
import shutil
import struct
import time
import zlib

import pytest

from treegen import api, cli, graph, io as tg_io, project, spm

from .helpers import node

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "spm", "minimal.spm")

ST_ROOT = r"G:\Tools\SpeedTree\SpeedTree Modeler v10.2.1"
ST_TEMPLATES = os.path.join(ST_ROOT, "tree_templates", "Games")
ST_SAMPLE_DIR = os.path.join(ST_ROOT, "samples", "Games", "Broadleaf")
ST_PALM_SAMPLE = os.path.join(ST_ROOT, "samples", "Games", "Palm", "Palm_Desktop.spm")


# ---- synthetic fixture helpers -------------------------------------------------------------------------------


def _png_bytes(width: int = 2, height: int = 2, rgba=(120, 180, 90, 255)) -> bytes:
    """A tiny valid RGBA PNG (no external dependencies)."""
    raw = b"".join(b"\x00" + bytes(rgba) * width for _ in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _pack_vertices(verts) -> bytes:
    """Pack (position, uv, normal) tuples into SpeedTree's 148-byte embedded vertex records."""
    out = bytearray()
    for pos, uv, nrm in verts:
        fl = [0.0] * 37
        fl[0:3] = list(pos)
        fl[3:6] = list(nrm)
        fl[6:9] = [1.0, 0.0, 0.0]
        fl[9:12] = [0.0, 1.0, 0.0]
        fl[12:14] = list(uv)
        fl[16:19] = [1.0, 1.0, 1.0]
        fl[19:21] = list(uv)
        out.extend(struct.pack("<37f", *fl))
    return bytes(out)


def _b64_bytes(data: bytes, drop_last_char: bool = False, pad: bool = False) -> str:
    s = base64.b64encode(data).decode("ascii").rstrip("=")
    if drop_last_char:
        s = s[:-1]
    if pad:
        s += "=" * (-len(s) % 4)
    return s


def _embedded_mesh_xml(mesh_id: str, name: str, cutout: str, verts, indices, drop_last_char: bool = False) -> str:
    vb = _pack_vertices(verts)
    ib = struct.pack(f"<{len(indices)}I", *indices)
    return (
        f'<Mesh ID="{mesh_id}" Name="{name}">'
        f'<Filename></Filename><Embedded>true</Embedded><Scale>1</Scale>'
        f'<EmbeddedData_v7 NumVertices="{len(verts)}" NumIndices="{len(indices)}" NumQuadIndices="4" '
        f'NumAnchors="0" NumLayers="0">'
        f'<Vertices>{_b64_bytes(vb, drop_last_char=drop_last_char)}</Vertices>'
        f'<Indices>{_b64_bytes(ib)}</Indices><QuadIndices></QuadIndices><Extents></Extents>'
        f'<OrigExtents></OrigExtents><OrigScale></OrigScale><Anchors></Anchors>'
        f'</EmbeddedData_v7><Cutout MaterialID="{cutout}"></Cutout></Mesh>'
    )


def _prop(name: str, value) -> str:
    if isinstance(value, bool):
        value = "true" if value else "false"
    return f"<Property><Name>{name}</Name><Value>{value}</Value></Property>"


def _spline(name: str, value: float, variance: float = 0.0) -> str:
    var = f"<Variance>{variance}</Variance>" if variance else ""
    return f"<SplineProperty><Name>{name}</Name><Value>{value}</Value>{var}</SplineProperty>"


def _gen_xml(gtype: str, name: str, guid: str, level: int, props: list[str], hidden: bool = False) -> str:
    return (f'<Generator Type="{gtype}"><Level>{level}</Level><Name>{name}</Name><GUID>{guid}</GUID>'
            f'<Hidden>{"true" if hidden else "false"}</Hidden><Extra />'
            f'<Properties>{"".join(props)}</Properties></Generator>')


def _node_xml(gtype: str, gen_guid: str, parent_guid: str, guid: str) -> str:
    return (f'<Node Type="{gtype}"><GeneratorGUID>{gen_guid}</GeneratorGUID>'
            f'<ParentGUID>{parent_guid}</ParentGUID><GUID>{guid}</GUID><Hidden>false</Hidden><Name />'
            f'</Node>')


def _map_xml(name: str, filename: str = "", *, enabled: bool = True, color=(1.0, 1.0, 1.0),
             tint=(0.0, 0.0, 0.0), invert: bool = False, brightness: float = 0.0) -> str:
    return (f'<Map Name="{name}">'
            f"<TexFilename>{filename}</TexFilename><TexEnabled>{'true' if enabled else 'false'}</TexEnabled>"
            f"<ColorX>{color[0]}</ColorX><ColorY>{color[1]}</ColorY><ColorZ>{color[2]}</ColorZ>"
            f"<TexBrightness>{brightness}</TexBrightness><TexRed>{tint[0]}</TexRed><TexGreen>{tint[1]}</TexGreen>"
            f"<TexBlue>{tint[2]}</TexBlue><TexInvert>{'true' if invert else 'false'}</TexInvert>" + "</Map>")


def _leaf_material_xml() -> str:
    return (
        '<Material_v8 ID="1" Name="Leaf Mat">'
        "<TwoSided>true</TwoSided><VariationAmount>0</VariationAmount>"
        '<Variations R1="0.28" G1="0.37" B1="0" R2="0.59" G2="0.72" B2="0.32" R3="0.46" G3="0.55" B3="0.46" />'
        "<CutoutMeshID>10</CutoutMeshID><Atlas>0</Atlas><AtlasName></AtlasName>"
        + _map_xml("Color", "Leaves/leaf_col.png", tint=(0.1, 0.0, 0.0), brightness=0.05)
        + _map_xml("Opacity", "Leaves/leaf_op.png")
        + _map_xml("Normal", "Leaves/leaf_n.png")
        + _map_xml("Gloss", "Leaves/leaf_g.png", color=(1.0, 0.0, 0.0), invert=False)
        + _map_xml("Specular", "", color=(0.75, 0.75, 0.75))
        + _map_xml("Metallic", "", color=(0.0, 0.0, 0.0))
        + _map_xml("SubsurfaceColor", "Leaves/leaf_sub.png")
        + _map_xml("SubsurfaceAmount", "Leaves/leaf_subamt.png", color=(1.0, 0.0, 0.0))
        + _map_xml("AO", "Leaves/leaf_ao.png")
        + _map_xml("Height", "Leaves/disabled_h.png", enabled=False)
        + "</Material_v8>"
    )


def _bark_material_xml() -> str:
    return (
        '<Material ID="2" Name="Bark Mat">'
        "<TwoSided>false</TwoSided><CutoutMeshID>-1</CutoutMeshID><Atlas>0</Atlas>"
        + _map_xml("Color", "Bark/bark_col.png")
        + _map_xml("Normal", "Bark/bark_n.png")
        + _map_xml("Gloss", "Bark/bark_rough.png", color=(1.0, 0.0, 0.0), invert=True)
        + _map_xml("AO", "Bark/bark_ao.png")
        + "</Material>"
    )


def _group_material_xml() -> str:
    return ('<Material_v8 ID="3" Name="Leaf Group"><IsGroup>true</IsGroup>'
            "<Members><Member><ID>1</ID><Weight>1</Weight></Member></Members></Material_v8>")


def _write_rich_fixture(tmp_path):
    """Write a synthetic .spm with material maps, textures, embedded/external meshes and all generator types."""
    spm_dir = tmp_path / "spm"
    spm_dir.mkdir()
    for rel in ("Leaves/leaf_col.png", "Leaves/leaf_op.png", "Leaves/leaf_n.png", "Leaves/leaf_g.png",
                "Leaves/leaf_sub.png", "Leaves/leaf_subamt.png", "Leaves/leaf_ao.png",
                "Bark/bark_col.png", "Bark/bark_n.png", "Bark/bark_rough.png", "Bark/bark_ao.png"):
        p = spm_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_png_bytes())
    # a disabled map file exists on disk but must never be copied
    (spm_dir / "Leaves" / "disabled_h.png").write_bytes(_png_bytes())

    quad_verts = [
        ((-0.5, 0.2, 0.0), (0.0, 0.2), (0.0, 0.0, 1.0)),
        ((0.5, 0.2, 0.0), (1.0, 0.2), (0.0, 0.0, 1.0)),
        ((0.5, 1.2, 0.0), (1.0, 1.0), (0.0, 0.0, 1.0)),
        ((-0.5, 1.2, 0.0), (0.0, 1.0), (0.0, 0.0, 1.0)),
    ]
    tri_verts = [
        ((0.0, 0.0, 0.0), (0.0, 0.0), (0.0, 0.0, 1.0)),
        ((0.5, 0.5, 0.0), (1.0, 0.0), (0.0, 0.0, 1.0)),
        ((-0.5, 0.5, 0.0), (0.0, 1.0), (0.0, 0.0, 1.0)),
    ]
    mesh10 = _embedded_mesh_xml("10", "Leaf Card", "1", quad_verts, [0, 1, 2, 0, 2, 3], drop_last_char=True)
    mesh11 = _embedded_mesh_xml("11", "Detail Card", "1", tri_verts, [0, 1, 2])
    mesh12 = ('<Mesh ID="12" Name="External Detail"><Filename>Meshes/knot.fbx</Filename>'
              "<Embedded>false</Embedded><Scale>1</Scale><Cutout MaterialID=\"1\"></Cutout></Mesh>")

    ptrunk = [("Spine:Length:Absolute", 30, 0), ("Skin:Radius:Absolute", 1.5, 0),
              ("Skin:Radius:+ % of parent", 0.7, 0), ("Spine:Orientation:Start angle", 0.0, 0),
              ("Spine:Shape:Gravity", 0.0, 0), ("Materials:Branch:0:Material", 2, None),
              ("Generation:First", 0, 0), ("Generation:Last", 1, 0)]
    pbranch = [("Spine:Length:Absolute", 6, 0), ("Spine:Length:+ % of parent", 0.4, 0),
               ("Skin:Radius:+ % of parent", 0.6, 0), ("Spine:Orientation:Start angle", 0.5, 0),
               ("Spine:Shape:Gravity", -0.05, 0), ("Materials:Branch:0:Material", 2, None),
               ("Generation:First", 0.3, 0), ("Generation:Last", 0.9, 0)]

    def props(items):
        out = []
        for item in items:
            if len(item) == 3 and item[2] is not None:
                out.append(_spline(item[0], item[1], item[2]))
            else:
                out.append(_prop(item[0], item[1]))
        return out

    gens = [
        _gen_xml("Tree", "Tree", "tree", 0, []),
        _gen_xml("Branch", "Trunk", "trunk", 1, props(ptrunk)),
        _gen_xml("Branch", "Branches", "branches", 2, props(pbranch)),
        _gen_xml("Leaf Mesh", "Leaves", "leaves", 3, props([
            ("Leaves:Size", 4, 0), ("Generation:First", 0.4, 0), ("Generation:Last", 1, 0),
            ("Leaves:Type:0:Material", 3, None), ("Leaves:Type:0:Mesh", -10, None)])),
        _gen_xml("Frond", "Frond", "frond", 2, props([
            ("Leaves:Size", 5, 0), ("Shape:Gravity", 0.1, 0), ("Generation:First", 0, 0),
            ("Generation:Last", 1, 0), ("Material:Frond:0:Material", 1, None),
            ("Material:Frond:0:Mesh", 10, None)])),
        _gen_xml("Fin", "Fins", "fin", 2, props([
            ("Fins:Size", 0.4, 0.1), ("Generation:First", 0.1, 0), ("Generation:Last", 0.9, 0),
            ("Fins:Type:0:Material", 1, None), ("Fins:Type:0:Mesh", -10, None)])),
        _gen_xml("Decal", "Decals", "decal", 2, props([
            ("Mesh:Scale:Absolute", 0.5, 0), ("Generation:First", 0.1, 0), ("Generation:Last", 0.8, 0),
            ("Mesh:Material:0:Material", 1, None), ("Mesh:Material:0:Mesh", 10, None)])),
        _gen_xml("MeshDetail", "Detail", "detail", 2, props([
            ("Mesh:Scale:Absolute", 0.25, 0), ("Generation:First", 0.2, 0), ("Generation:Last", 0.7, 0),
            ("Mesh:Material:0:Material", 1, None), ("Mesh:Material:0:Mesh", 11, None)])),
        _gen_xml("MeshDetail", "ExternalDetail", "external_detail", 2, props([
            ("Mesh:Scale:Absolute", 0.2, 0), ("Generation:First", 0.1, 0), ("Generation:Last", 0.5, 0),
            ("Mesh:Material:0:Material", 1, None), ("Mesh:Material:0:Mesh", 12, None)])),
        _gen_xml("Cap", "Cap", "cap", 2, props([
            ("Cap:Scale", 0.9, 0), ("Cap:Slope", 2.5, 0), ("Cap:Lip:Height", 0.5, 0),
            ("Cap:Lip:Thickness", 0.2, 0), ("Cap:Material:0:Material", 2, None)])),
        _gen_xml("Knot", "Knot", "knot", 2, props([
            ("Core:Size %", 0.8, 0), ("Outer:Size", 0.5, 0), ("Generation:First", 0.2, 0),
            ("Generation:Last", 0.8, 0), ("Material:Core:0:Material", 2, None)])),
        _gen_xml("Base", "Base", "base", 1, []),
        _gen_xml("Zone", "Zone", "zone", 1, []),
        _gen_xml("Leaf Mesh", "Zone Leaves", "zone_leaves", 2, props([
            ("Leaves:Size", 3, 0), ("Generation:First", 0.5, 0), ("Generation:Last", 1, 0),
            ("Leaves:Type:0:Material", 1, None), ("Leaves:Type:0:Mesh", -10, None)])),
        _gen_xml("Stitch", "Stitch", "stitch", 2, []),
        _gen_xml("BranchMesh", "Scan Mesh", "branchmesh", 1, []),
        _gen_xml("Target", "Target", "target", 2, []),
    ]

    links = [
        ("tree", "trunk"), ("trunk", "branches"), ("branches", "leaves"), ("trunk", "frond"),
        ("trunk", "fin"), ("tree", "base"), ("base", "decal"), ("trunk", "detail"),
        ("trunk", "external_detail"), ("trunk", "cap"), ("trunk", "knot"), ("tree", "zone"),
        ("zone", "zone_leaves"), ("trunk", "stitch"), ("tree", "branchmesh"), ("trunk", "target"),
    ]
    nodes = [
        _node_xml("Tree", "tree", "none", "n_tree"),
        _node_xml("Branch", "trunk", "n_tree", "n_trunk"),
        _node_xml("Base", "base", "n_tree", "n_base"),
        _node_xml("BranchMesh", "branchmesh", "n_tree", "n_bm"),
    ]
    branch_nodes = []
    for i in range(8):
        guid = f"n_branch_{i}"
        nodes.append(_node_xml("Branch", "branches", "n_trunk", guid))
        branch_nodes.append(guid)
    for i in range(16):
        nodes.append(_node_xml("Leaf Mesh", "leaves", branch_nodes[i // 2], f"n_leaf_{i}"))
    for i in range(2):
        nodes.append(_node_xml("Frond", "frond", "n_trunk", f"n_frond_{i}"))
    for i in range(3):
        nodes.append(_node_xml("Fin", "fin", "n_trunk", f"n_fin_{i}"))
    for i in range(2):
        nodes.append(_node_xml("Decal", "decal", "n_base", f"n_decal_{i}"))
    nodes.append(_node_xml("Leaf Mesh", "zone_leaves", "n_tree", "n_zone_leaf"))
    nodes.append(_node_xml("Cap", "cap", "n_trunk", "n_cap"))
    for i in range(4):
        nodes.append(_node_xml("Knot", "knot", "n_trunk", f"n_knot_{i}"))
    for i in range(2):
        nodes.append(_node_xml("MeshDetail", "detail", "n_trunk", f"n_detail_{i}"))
    nodes.append(_node_xml("MeshDetail", "external_detail", "n_trunk", "n_ext_detail"))

    xml = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<SpeedTree Version="8" VersionString="10.0.0" Title="Synthetic">'
        '<Statistics><TotalTriangles>100</TotalTriangles>'
        '<Bounds MinX="-5" MinY="-5" MinZ="0" MaxX="5" MaxY="5" MaxZ="30" /></Statistics>'
        '<TreeInfo><Item Key="Species" Value="synthetic_rich" />'
        '<Item Key="Names" Value="Synthetic Rich" /></TreeInfo>'
        '<Assets>'
        + _bark_material_xml() + _leaf_material_xml() + _group_material_xml() + mesh10 + mesh11 + mesh12
        + '</Assets><Generators>' + "".join(gens) + '</Generators>'
        '<Links>' + "".join(f"<Link><SourceGUID>{a}</SourceGUID><TargetGUID>{b}</TargetGUID></Link>"
                            for a, b in links) + '</Links>'
        '<Nodes>' + "".join(nodes) + '</Nodes></SpeedTree>'
    )
    path = spm_dir / "rich.spm"
    path.write_bytes(gzip.compress(xml.encode("utf-8")))
    return path


# ---- synthetic tests -----------------------------------------------------------------------------------------


def test_describe_minimal_fixture():
    info = spm.describe(FIXTURE)
    assert info["format"] == "speedtree"
    assert info["file"] == "minimal.spm"
    assert info["version"] == "8"
    assert info["version_string"] == "10.0.0"
    assert info["title"] == "Modeler 10.0.0"
    assert info["nodes"] == 27
    assert info["triangles"] == 1234
    assert info["bounds"] == {"min": [-5.0, -5.0, 0.0], "max": [5.0, 5.0, 35.0]}
    assert info["tree_info"]["Species"] == "synthetic_oak"
    assert info["materials"] == ["Synthetic Bark", "Synthetic Leaves"]
    assert {m["id"] for m in info["material_assets"]} == {"1", "2"}
    assert info["meshes"] == []

    gens = {g["name"]: g for g in info["generators"]}
    assert [g["name"] for g in info["generators"]] == ["Tree", "Trunk", "Branches", "Leaves", "Cap"]
    assert gens["Tree"]["parent"] is None and gens["Tree"]["instances"] == 1
    assert gens["Tree"]["children"] == 1 and gens["Tree"]["type"] == "Tree"
    assert gens["Trunk"]["parent"] == "Tree" and gens["Trunk"]["parent_type"] == "Tree"
    assert gens["Trunk"]["instances"] == 1 and gens["Trunk"]["children"] == 2
    assert gens["Branches"]["parent"] == "Trunk" and gens["Branches"]["instances"] == 8
    assert gens["Branches"]["children"] == 1
    assert gens["Leaves"]["parent"] == "Branches" and gens["Leaves"]["instances"] == 16
    assert gens["Cap"]["parent"] == "Trunk" and gens["Cap"]["instances"] == 1
    assert gens["Cap"]["children"] == 0


def test_load_and_property_parsing():
    model = spm.load(FIXTURE)
    assert model.source_path == FIXTURE
    assert model.root_name == "Tree"
    assert [g.name for g in model.generators.values()] == ["Tree", "Trunk", "Branches", "Leaves", "Cap"]
    assert set(model.materials) == {"1", "2"}
    assert model.materials["1"].name == "Synthetic Bark"
    assert model.materials["1"].maps == {}
    trunk = next(g for g in model.generators.values() if g.name == "Trunk")
    length = spm.prop(trunk, "Spine:Length:Absolute")
    assert isinstance(length, dict)
    assert length["value"] == 30.0 and length["variance"] == 3.0
    assert length["profile"] == []
    assert len(length["compound"]) == 1 and length["compound"][0][0] == [0.0, 1.0]
    radius = spm.prop(trunk, "Skin:Radius:Absolute")
    assert radius["profile"] == [[0.0, 1.0], [1.0, 0.74]]
    assert spm.scalar(trunk, "Spine:Length:Absolute") == 30.0
    assert spm.scalar(trunk, "Missing:Value", 7.5) == 7.5
    gens = {g.name: g.guid for g in model.generators.values()}
    assert model.parent_of[gens["Trunk"]] == gens["Tree"]
    assert model.parent_of[gens["Branches"]] == gens["Trunk"]
    assert model.parent_of[gens["Leaves"]] == gens["Branches"]
    assert model.parent_of[gens["Cap"]] == gens["Trunk"]
    assert model.instances[gens["Branches"]] == 8
    assert model.instances_by_parent[gens["Trunk"]][gens["Branches"]] == 8
    assert model.instances_by_parent[gens["Branches"]][gens["Leaves"]] == 16


def test_rich_spm_assets_out_dir_textures_meshes_and_build(tmp_path):
    path = _write_rich_fixture(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    doc, report = spm.convert(path, out_dir=str(out_dir))
    check = api.validate(doc)
    assert check["ok"], check["errors"]
    assert check["warnings"] == []

    # all generator types mapped / skipped for the right reasons
    by_name = {g["name"]: g for g in report["generators"]}
    assert by_name["Leaves"]["mapped_to"] is not None
    assert node(doc, by_name["Leaves"]["mapped_to"])["type"] == "leaves"
    assert node(doc, by_name["Frond"]["mapped_to"])["type"] == "fronds"
    assert node(doc, by_name["Fins"]["mapped_to"])["type"] == "fins"
    assert node(doc, by_name["Decals"]["mapped_to"])["type"] == "decals"
    assert node(doc, by_name["Cap"]["mapped_to"])["type"] == "cap"
    assert node(doc, by_name["Knot"]["mapped_to"])["type"] == "knots"
    assert node(doc, by_name["Detail"]["mapped_to"])["type"] == "leaves"
    assert node(doc, by_name["Zone Leaves"]["mapped_to"])["type"] == "leaves"
    skipped = {s["name"]: s["reason"] for s in report["skipped"]}
    assert skipped["ExternalDetail"] == "external mesh file"
    assert skipped["Zone"] == "zone region (placement helper)"
    assert "workflow helper" in skipped["Base"]
    assert "workflow helper" in skipped["Stitch"]
    assert "workflow helper" in skipped["Scan Mesh"]
    assert "workflow helper" in skipped["Target"]
    assert any("workflow helpers" in a for a in report["approximations"])
    assert any("Cap:Slope clamped" in a for a in report["approximations"])

    types = [n["type"] for n in doc["graph"]["nodes"]]
    assert types.count("cap") == 1 and types.count("knots") == 1
    assert types.count("fins") == 1
    assert types.count("decals") == 1
    assert types.count("fronds") == 1
    assert types.count("leaf_mesher") == 6  # leaves + frond + fin + decal + detail + zone leaves
    assert types.count("mesh_input") == 2

    # materials: bark + leaf (group resolves to the same concrete leaf material as the direct id)
    mats = [n for n in doc["graph"]["nodes"] if n["type"] == "pbr_material"]
    names = {m["params"]["name"] for m in mats}
    assert names == {"Bark Mat", "Leaf Group"}
    by_mat_name = {m["params"]["name"]: m for m in mats}
    leaf_mat = by_mat_name["Leaf Group"]["params"]
    bark_mat = by_mat_name["Bark Mat"]["params"]
    assert leaf_mat["base_color_factor"][0] == pytest.approx(1.1, abs=1e-4)
    assert leaf_mat["base_color"]["channel"] == "rgba"
    assert leaf_mat["base_color"]["color_space"] == "srgb"
    assert leaf_mat["normal"]["normal_convention"] == "opengl"
    assert leaf_mat["opacity"]["color_space"] == "linear"
    assert leaf_mat["roughness"]["invert"] is True  # Gloss is smoothness
    assert leaf_mat["translucency"]["color_space"] == "srgb"
    assert leaf_mat["translucency_factor"] == pytest.approx(0.5)
    assert leaf_mat["alpha_mode"] == "mask" and leaf_mat["double_sided"] is True
    assert leaf_mat["height"] is None  # disabled Height map ignored
    assert bark_mat["roughness"].get("invert", False) is False  # SpeedTree already inverted the roughness texture
    assert bark_mat["alpha_mode"] == "opaque" and bark_mat["double_sided"] is False
    assert bark_mat["base_color"]["channel"] == "rgb"
    for mat in (leaf_mat, bark_mat):
        for slot in ("base_color", "normal", "roughness", "opacity", "occlusion", "translucency"):
            tex = mat.get(slot)
            if tex is None:
                continue
            assert not os.path.isabs(tex["path"])
            assert "\\" not in tex["path"]
            assert (out_dir / tex["path"]).is_file()

    # textures copied under <name>_textures/<material>/<file>; disabled ones never copied
    tex_root = out_dir / "rich_textures"
    assert tex_root.is_dir()
    copied_names = {p.name for p in tex_root.rglob("*.png")}
    assert "leaf_col.png" in copied_names and "bark_rough.png" in copied_names
    assert "disabled_h.png" not in copied_names
    assert len(report["textures"]) == 10
    assert all(t["copied"] and t["path"] for t in report["textures"])
    assert report["stats"]["textures_copied"] == 10

    # embedded meshes written as OBJ with height 1; external skipped
    mesh_root = out_dir / "rich_meshes"
    assert mesh_root.is_dir()
    objs = sorted(mesh_root.glob("*.obj"))
    assert len(objs) == 2
    assert all(os.path.isfile(p) for p in objs)
    readers = {m["id"]: m for m in report["meshes"]}
    assert readers["10"]["obj"] is not None and readers["10"]["vertices"] == 4
    assert readers["11"]["obj"] is not None and readers["11"]["vertices"] == 3
    assert readers["12"]["obj"] is None and readers["12"]["note"] == "external mesh file"
    written = tg_io.read_mesh(str(out_dir / readers["10"]["obj"]))
    assert written.vertex_count == 4 and written.triangle_count == 2
    lo, hi = written.positions.min(0), written.positions.max(0)
    assert hi[1] - lo[1] == pytest.approx(1.0, abs=1e-4)

    # custom card meshes are wired through mesh_input -> leaf_mesher.custom_card
    meshers = [n for n in doc["graph"]["nodes"] if n["type"] == "leaf_mesher"]
    custom = [m for m in meshers if m["params"]["card"] == "custom"]
    assert len(custom) == 6  # leaves, frond, fin, decal, detail, zone leaves (all use embedded cutout meshes)
    edges = {(e["from"], e["to"]) for e in doc["graph"]["edges"]}
    for m in custom:
        assert any(to == f"{m['id']}.custom_card" and src.endswith(".mesh") for src, to in edges)
    for n in doc["graph"]["nodes"]:
        if n["type"] == "mesh_input":
            assert not os.path.isabs(n["params"]["path"])
            assert (out_dir / n["params"]["path"]).is_file()
    # all meshes feed the output
    mesh_nodes = [n for n in doc["graph"]["nodes"] if n["type"] in ("bark_mesher", "cap", "knots", "leaf_mesher")]
    assert all((f"{n['id']}.mesh", "out.meshes") in edges for n in mesh_nodes)

    # params of special nodes reflect SpeedTree properties
    cap = node(doc, by_name["Cap"]["mapped_to"])["params"]
    assert cap["select"] == "level_0"
    assert cap["size"] == pytest.approx(0.9) and cap["slope"] == pytest.approx(1.0)
    assert cap["lip_height"] == pytest.approx(0.5) and cap["lip_thickness"] == pytest.approx(0.2)
    knots = node(doc, by_name["Knot"]["mapped_to"])["params"]
    assert knots["count"] == 4 and knots["size"] == pytest.approx(0.8) and knots["height"] == pytest.approx(0.5)
    decals = node(doc, by_name["Decals"]["mapped_to"])["params"]
    assert decals["count"] == 2 and decals["select"] == "level_0"
    fins = node(doc, by_name["Fins"]["mapped_to"])["params"]
    assert fins["count"] == 3 and fins["select"] == "level_0"

    # report/settings/source metadata and write-back structure
    assert report["settings"]["tree_info"]["Species"] == "synthetic_rich"
    assert doc["source"]["spm"]["scale"] == pytest.approx(0.3048)
    spm_block = doc["source"]["spm"]
    assert os.path.isabs(spm_block["original"]) and spm_block["original"].endswith("rich.spm")
    for gen_guid, entry in spm_block["generators"].items():
        assert set(entry) == {"type", "name", "node", "props", "bindings"}
        for b in entry["bindings"].values():
            assert set(b) == {"prop", "inv", "was"}
    trunk_entry = spm_block["generators"]["trunk"]
    length_b = trunk_entry["bindings"]["length"]
    assert length_b["prop"] == "Spine:Length:Absolute"
    assert length_b["inv"]["op"] == "div" and length_b["inv"]["factor"] == pytest.approx(0.3048)
    assert length_b["was"] == pytest.approx(30.0)
    branches_entry = spm_block["generators"]["branches"]
    angle_b = branches_entry["bindings"]["angle"]
    assert angle_b["inv"]["op"] == "ang90"
    assert angle_b["inv"]["factor"] == pytest.approx(1.0)
    assert angle_b["was"] == pytest.approx(0.5)
    # ST = pi/2 - ask (degrees -> radians): Start angle 0.5 rad maps to 90 - 28.6479 degrees
    assert node(doc, "branches")["params"]["angle"] == pytest.approx(90.0 - math.degrees(0.5), abs=1e-3)
    assert math.pi / 2.0 - math.radians(node(doc, "branches")["params"]["angle"]) == pytest.approx(0.5, rel=1e-4)
    assert length_b["was"] * length_b["inv"]["factor"] == pytest.approx(
        node(doc, "trunk")["params"]["length"], rel=1e-4)
    cap_b = spm_block["generators"]["cap"]["bindings"]
    assert cap_b["slope"]["was"] == pytest.approx(2.5) and cap_b["slope"]["inv"] is None  # clamped -> not invertible
    assert cap_b["size"]["inv"] == {"op": "mul", "factor": 1.0}
    assert set(spm_block["materials"]) >= {"1", "2", "3"}
    assert spm_block["materials"]["1"] == spm_block["materials"]["3"]
    assert by_mat_name["Bark Mat"]["id"] == spm_block["materials"]["2"]

    # build works from out_dir with no warnings
    res = api.build(doc, base_dir=str(out_dir), lods=[0])
    assert res.stats["stems"] == 9  # 1 trunk + 8 branches
    assert res.stats["leaf_cards"] > 0 and res.lods[0].triangles > 0
    assert res.warnings == []

    # deterministic: same out_dir gives the same document and report
    doc2, report2 = spm.convert(path, out_dir=str(out_dir))
    assert doc2 == doc and report2 == report
    a = tmp_path / "a.treegen.json"
    b = tmp_path / "b.treegen.json"
    project.save(doc, a)
    project.save(doc2, b)
    assert a.read_bytes() == b.read_bytes()


def test_rich_spm_without_out_dir_emits_no_unavailable_assets(tmp_path):
    path = _write_rich_fixture(tmp_path)
    doc, report = spm.convert(path)
    assert api.validate(doc)["ok"]
    assert api.build(doc, base_dir=str(tmp_path), lods=[0]).warnings == []
    for n in doc["graph"]["nodes"]:
        if n["type"] == "pbr_material":
            for slot in ("base_color", "opacity", "normal", "roughness", "metallic", "occlusion", "height",
                         "translucency"):
                assert n["params"][slot] is None
        if n["type"] == "leaf_mesher":
            assert n["params"]["card"] != "custom"
        assert n["type"] != "mesh_input"
    assert report["textures"] and all(not t["copied"] and t["path"] is None for t in report["textures"])
    assert report["meshes"] and all(m["obj"] is None for m in report["meshes"])
    assert all(m["note"] == "not written (no out_dir)" for m in report["meshes"] if m["embedded"])
    assert next(m for m in report["meshes"] if m["id"] == "12")["note"] == "external mesh file"
    assert report["stats"]["textures_copied"] == 0 and report["stats"]["meshes_written"] == 0
    # factors/settings are still converted
    leaf = next(n for n in doc["graph"]["nodes"] if n["type"] == "pbr_material"
                and n["params"]["name"] == "Leaf Group")["params"]
    assert leaf["alpha_mode"] == "mask" and leaf["double_sided"] is True
    assert leaf["base_color_factor"][0] == pytest.approx(1.1, abs=1e-4)
    assert leaf["translucency_factor"] == pytest.approx(0.5)
    assert doc["source"]["spm"]["scale"] == pytest.approx(0.3048)
    assert all("bindings" in e for e in doc["source"]["spm"]["generators"].values())


def test_missing_texture_warns_and_is_skipped(tmp_path):
    spm_dir = tmp_path / "spm"
    spm_dir.mkdir()
    xml = (
        '<SpeedTree Version="8" VersionString="10.0.0"><TreeInfo />'
        '<Assets><Material_v8 ID="1" Name="Bark"><TwoSided>false</TwoSided><CutoutMeshID>-1</CutoutMeshID>'
        + _map_xml("Color", "Bark/missing.png")
        + '</Material_v8></Assets><Generators>'
        + _gen_xml("Tree", "Tree", "tree", 0, [])
        + _gen_xml("Branch", "Trunk", "trunk", 1, [_spline("Spine:Length:Absolute", 10),
                                                    _spline("Skin:Radius:Absolute", 0.5),
                                                    _prop("Materials:Branch:0:Material", 1)])
        + '</Generators><Nodes>'
        + _node_xml("Tree", "tree", "none", "n_tree")
        + _node_xml("Branch", "trunk", "n_tree", "n_trunk")
        + '</Nodes></SpeedTree>'
    )
    path = spm_dir / "missing.spm"
    path.write_bytes(gzip.compress(xml.encode("utf-8")))
    out_dir = tmp_path / "out"
    doc, report = spm.convert(path, out_dir=str(out_dir))
    assert any("not found: Bark/missing.png" in w for w in report["warnings"])
    assert any(t["missing"] and not t["copied"] for t in report["textures"])
    mat = next(n for n in doc["graph"]["nodes"] if n["type"] == "pbr_material")
    assert mat["params"]["base_color"] is None
    assert api.validate(doc)["ok"]
    assert api.build(doc, base_dir=str(out_dir), lods=[0]).warnings == []


def test_b64_decode_tolerant_and_embedded_layout(tmp_path):
    path = _write_rich_fixture(tmp_path)
    model = spm.load(path)
    mesh = model.meshes["10"]
    assert mesh.embedded and mesh.embedded_data["num_vertices"] == 4
    geom = spm.decode_mesh_geometry(mesh)
    assert geom is not None
    assert len(geom["positions"]) == 4 and len(geom["triangles"]) == 2
    assert geom["positions"][0] == pytest.approx((-0.5, 0.2, 0.0), abs=1e-5)
    assert geom["normals"][0] == pytest.approx((0.0, 0.0, 1.0), abs=1e-5)
    assert geom["uvs"][0] == pytest.approx((0.0, 0.2), abs=1e-5)
    assert geom["triangles"][0] == (0, 1, 2)
    # tolerant base64: whitespace, missing padding, one dropped trailing char
    raw = b"hello world, base64"
    enc = base64.b64encode(raw).decode()
    assert spm._decode_b64(enc) == raw
    assert spm._decode_b64(enc.rstrip("=") + "\n ") == raw
    assert spm._decode_b64(enc.replace("=", "")[:-1]) == raw[:-1] or len(spm._decode_b64(enc[:-1])) >= len(raw) - 2


def test_convert_minimal_fixture():
    doc, report = spm.convert(FIXTURE)
    check = api.validate(doc)
    assert check["ok"], check["errors"]
    assert check["warnings"] == []

    assert doc["name"] == "minimal"
    assert doc["seed"] == 1234
    assert doc["source"]["tool"] == "SpeedTree Modeler"
    assert doc["source"]["version"] == "10.0.0"
    assert doc["source"]["file"] == "minimal.spm"
    assert doc["source"]["generators"] == 5
    assert doc["source"]["materials"]["count"] == 2
    assert doc["source"]["spm"]["scale"] == pytest.approx(0.3048)
    assert set(doc["source"]["spm"]) >= {"original", "version", "scale", "generators", "materials"}
    spm_gens = doc["source"]["spm"]["generators"]
    assert set(spm_gens["dHJ1bms="]) >= {"type", "name", "node", "props", "bindings"}

    types = [n["type"] for n in doc["graph"]["nodes"]]
    assert types.count("trunk") == 1
    assert types.count("branches") == 1
    assert types.count("leaves") == 1
    assert types.count("cap") == 1
    assert types.count("radius_rule") == 1
    assert types.count("bark_mesher") == 1 and types.count("leaf_mesher") == 1
    assert types.count("pbr_material") == 2
    assert types.count("tree_output") == 1

    trunk = node(doc, "trunk")["params"]
    assert trunk["count"] == 1
    assert trunk["length"]["value"] == pytest.approx(30 * 0.3048, abs=1e-3)
    assert trunk["length"]["variance"] == pytest.approx(3 * 0.3048, abs=1e-3)
    assert trunk["base_radius"] == pytest.approx(1.5 * 0.3048, abs=1e-3)
    assert trunk["tip_radius_ratio"] == pytest.approx(0.74, abs=1e-3)
    assert trunk["segments"] == 10 and trunk["wobble"] == 0.06 and trunk["flare"] == 0.3

    branches = node(doc, "branches")["params"]
    assert branches["select"] == "level_0"
    assert branches["count"] == 8
    assert branches["range_start"] == pytest.approx(0.3)
    assert branches["range_end"] == pytest.approx(0.9)
    assert branches["angle"] == pytest.approx(61.3521, abs=1e-3)  # 90 deg - 0.5 rad
    assert branches["limit_to_parent_rest"] is False and branches["segments"] == 4
    assert branches["length"]["value"] == pytest.approx(6 * 0.3048, abs=1e-3)
    assert branches["length"]["variance"] == pytest.approx(0.5 * 0.3048, abs=1e-3)
    assert branches["length_of_parent"]["value"] == pytest.approx(0.4)
    assert branches["radius_ratio"] == pytest.approx(0.6)
    assert branches["gravity"] == pytest.approx(0.05 * 180 / 3.141592653589793, abs=1e-3)

    leaves = node(doc, "leaves")["params"]
    assert leaves["select"] == "level_1"
    assert leaves["count"] == 2  # 16 leaf instances / 8 branch parents
    assert leaves["placement"] == "random"
    assert leaves["orientation"] == "face_up"
    assert leaves["range_start"] == pytest.approx(0.4)
    assert leaves["range_end"] == pytest.approx(1.0)
    assert leaves["size"] == pytest.approx(6.87 * 0.3048, abs=1e-3)  # feet -> meters
    assert leaves["atlas_variants"] == [1.0]

    cap = node(doc, "cap")["params"]
    assert cap["select"] == "level_0" and cap["size"] == pytest.approx(1.0)
    assert cap["height"] == pytest.approx(0.8)
    assert cap["slope"] == pytest.approx(0.0)

    out = node(doc, "out")["params"]
    assert out["name"] == "minimal"
    assert out["species"] == "synthetic_oak"
    assert out["wind_data"] is True and out["collision"] is True

    # every node feeds the output (no detached warnings), layout is deterministic
    assert set(doc["editor"]["positions"]) == {n["id"] for n in doc["graph"]["nodes"]}
    assert doc["editor"]["viewport"] == {"x": 40, "y": 60, "zoom": 0.75}

    # report
    assert report["format"] == "speedtree"
    assert report["file"] == "minimal.spm"
    assert report["version"] == "10.0.0"
    assert report["stats"]["nodes_created"] == len(doc["graph"]["nodes"])
    assert report["stats"]["stems"] == 9
    assert report["stats"]["materials"] == 2
    by_name = {g["name"]: g for g in report["generators"]}
    assert by_name["Tree"]["mapped_to"] is None
    assert by_name["Trunk"]["mapped_to"] == "trunk"
    assert by_name["Branches"]["mapped_to"] == branches_node_id(doc)
    assert by_name["Leaves"]["mapped_to"] == "leaves"
    assert by_name["Cap"]["mapped_to"] == "cap"
    assert report["skipped"] == []
    assert any("not written without out_dir" in a for a in report["approximations"])
    assert report["warnings"] == []
    assert report["materials"] and report["textures"] == [] and report["meshes"] == []
    assert report["settings"]["tree_info"]["Species"] == "synthetic_oak"


def branches_node_id(doc):
    return next(n["id"] for n in doc["graph"]["nodes"] if n["type"] == "branches")


def test_convert_builds_with_expected_structure():
    doc, _ = spm.convert(FIXTURE)
    res = api.build(doc, lods=[0])
    assert res.stats["stems"] == 9  # 1 trunk + 8 branches
    assert res.stats["leaf_cards"] > 0
    assert res.lods[0].triangles > 0
    assert res.metadata["height_m"] > 30 * 0.3048 * 0.9
    assert res.warnings == []


def test_convert_is_deterministic(tmp_path):
    doc1, report1 = spm.convert(FIXTURE)
    doc2, report2 = spm.convert(FIXTURE)
    assert doc1 == doc2
    assert report1 == report2
    a = tmp_path / "a.treegen.json"
    b = tmp_path / "b.treegen.json"
    project.save(doc1, a)
    project.save(doc2, b)
    assert a.read_bytes() == b.read_bytes()


def test_scale_changes_height_and_api_hook(tmp_path):
    res = api.import_speedtree(FIXTURE)
    assert set(res) == {"doc", "report"}
    doc_small = res["doc"]
    assert node(doc_small, "trunk")["params"]["length"]["value"] == pytest.approx(30 * 0.3048, abs=1e-3)

    big = api.import_speedtree(FIXTURE, name="Custom Name", scale=1.0)
    doc_big = big["doc"]
    assert doc_big["name"] == "Custom Name"
    assert node(doc_big, "out")["params"]["name"] == "custom_name"
    assert node(doc_big, "trunk")["params"]["length"]["value"] == pytest.approx(30.0, abs=1e-3)
    assert node(doc_big, "trunk")["params"]["base_radius"] == pytest.approx(1.5, abs=1e-3)
    small_build = api.build(doc_small, lods=[0])
    big_build = api.build(doc_big, lods=[0])
    assert big_build.metadata["height_m"] > small_build.metadata["height_m"] * 2.5
    assert api.validate(doc_big)["ok"]

    # out_dir hook copies textures/meshes and keeps relative paths
    path = _write_rich_fixture(tmp_path)
    out = tmp_path / "api_out"
    out.mkdir()
    res2 = api.import_speedtree(path, name="Rich API", out_dir=str(out))
    assert set(res2) == {"doc", "report"}
    assert res2["doc"]["source"]["spm"]["scale"] == pytest.approx(0.3048)
    assert (out / "Rich API_textures").is_dir()
    assert (out / "Rich API_meshes").is_dir()
    assert api.validate(res2["doc"])["ok"]
    assert api.build(res2["doc"], base_dir=str(out), lods=[0]).warnings == []

    with pytest.raises(ValueError):
        spm.convert(FIXTURE, scale=0.0)


def test_plain_ungzipped_xml_loads(tmp_path):
    xml = gzip.decompress(open(FIXTURE, "rb").read())
    plain = tmp_path / "plain.spm"
    plain.write_bytes(xml)
    model = spm.load(plain)
    assert model.root_name == "Tree"
    info = spm.describe(plain)
    assert info["file"] == "plain.spm"
    assert info["nodes"] == 27
    doc, report = spm.convert(plain)
    assert api.validate(doc)["ok"]
    assert doc["name"] == "plain"
    assert report["file"] == "plain.spm"
    assert api.build(doc, lods=[0]).stats["stems"] == 9


def test_broken_files_raise_spm_error(tmp_path):
    garbage = tmp_path / "garbage.spm"
    garbage.write_bytes(b"this is not xml at all")
    with pytest.raises(spm.SpmError):
        spm.load(garbage)

    bad_gzip = tmp_path / "bad_gzip.spm"
    bad_gzip.write_bytes(b"\x1f\x8b\x08\x00not really gzip")
    with pytest.raises(spm.SpmError):
        spm.load(bad_gzip)

    other_xml = tmp_path / "other.spm"
    other_xml.write_bytes(gzip.compress(b"<Project><Generators/></Project>"))
    with pytest.raises(spm.SpmError, match="SpeedTree"):
        spm.load(other_xml)

    no_generators = tmp_path / "empty.spm"
    no_generators.write_bytes(gzip.compress(b"<SpeedTree Version='8'/>"))
    with pytest.raises(spm.SpmError, match="Generators"):
        spm.load(no_generators)

    not_xml_gz = tmp_path / "text.spm"
    not_xml_gz.write_bytes(gzip.compress(b"hello, not xml"))
    with pytest.raises(spm.SpmError):
        spm.load(not_xml_gz)


def test_stt_without_nodes_uses_branch_chain_fallback(tmp_path):
    xml = """<?xml version="1.0" encoding="utf-8"?>
<SpeedTree Version="5">
  <Generators>
    <Generator Type="Branch">
      <Level>0</Level><Name>Trunk</Name><GUID>dHJ1bms=</GUID><Hidden>false</Hidden>
      <Properties>
        <Property><Name>Spine:Length:Absolute</Name><Value>10</Value></Property>
        <Property><Name>Skin:Radius:Absolute</Name><Value>0.5</Value></Property>
        <Property><Name>Generation:Absolute:Number</Name><Value>1</Value></Property>
      </Properties>
    </Generator>
    <Generator Type="Branch">
      <Level>1</Level><Name>Branches</Name><GUID>YnJhbmNoZXM=</GUID><Hidden>false</Hidden>
      <Properties>
        <Property><Name>Spine:Length:+ % of parent</Name><Value>0.3</Value></Property>
        <Property><Name>Generation:Absolute:Number</Name><Value>4</Value></Property>
        <Property><Name>Generation:First</Name><Value>0.2</Value></Property>
        <Property><Name>Generation:Last</Name><Value>0.8</Value></Property>
      </Properties>
    </Generator>
    <Generator Type="Leaf Mesh">
      <Level>2</Level><Name>Leaves</Name><GUID>bGVhdmVz</GUID><Hidden>false</Hidden>
      <Properties>
        <Property><Name>Leaves:Size</Name><Value>4</Value></Property>
      </Properties>
    </Generator>
  </Generators>
</SpeedTree>
"""
    stt = tmp_path / "chain.stt"
    stt.write_bytes(gzip.compress(xml.encode("utf-8")))
    model = spm.load(stt)
    assert model.nodes == []
    gens = {g.name: g.guid for g in model.generators.values()}
    assert model.parent_of[gens["Branches"]] == gens["Trunk"]
    assert model.parent_of[gens["Leaves"]] == gens["Branches"]
    info = spm.describe(stt)
    assert info["version"] == "5"
    assert info["triangles"] is None and info["bounds"] is None

    doc, report = spm.convert(stt)
    check = api.validate(doc)
    assert check["ok"], check["errors"]
    assert check["warnings"] == []
    trunk = node(doc, "trunk")["params"]
    assert trunk["length"] == pytest.approx(10 * 0.3048, abs=1e-3)
    assert trunk["base_radius"] == pytest.approx(0.5 * 0.3048, abs=1e-3)
    branches = node(doc, "branches")["params"]
    assert branches["select"] == "level_0"
    assert branches["count"] == 4
    assert branches["range_start"] == pytest.approx(0.2)
    assert branches["range_end"] == pytest.approx(0.8)
    leaves = node(doc, "leaves")["params"]
    assert leaves["select"] == "level_1"
    assert leaves["count"] == 10
    assert leaves["size"] == pytest.approx(4 * 0.3048, abs=1e-4)
    assert api.build(doc, lods=[0]).stats["stems"] == 1 + 4
    assert report["stats"]["stems"] == 1 + 4
    assert report["stats"]["leaves"] == 4 * 10
    assert all(g["mapped_to"] is not None for g in report["generators"])
    assert report["skipped"] == []


def _write_branch_frond_fixture(tmp_path):
    """A minimal .spm with a branch at Start angle 0.472 rad and Leaves/Frond layers on it."""
    gens = [
        _gen_xml("Tree", "Tree", "tree", 0, []),
        _gen_xml("Branch", "Trunk", "trunk", 1, [_spline("Spine:Length:Absolute", 10),
                                                   _spline("Skin:Radius:Absolute", 0.5)]),
        _gen_xml("Branch", "Shoots", "shoots", 2, [
            _spline("Spine:Length:Absolute", 1.9), _spline("Spine:Length:+ % of parent", 0.35),
            _spline("Spine:Orientation:Start angle", 0.472, 0.06),
            _prop("Generation:Absolute:Number", 2)]),
        _gen_xml("Leaf Mesh", "Leaves", "leaves", 3, [
            _spline("Leaves:Size", 4, 0.5), _prop("Generation:Absolute:Number", 1),
            _spline("Generation:First", 0.2), _spline("Generation:Last", 0.8)]),
        _gen_xml("Frond", "Frond", "frond", 3, [
            _spline("Leaves:Size", 5, 0), _prop("Generation:Absolute:Number", 1),
            _spline("Generation:First", 0), _spline("Generation:Last", 1)]),
    ]
    links = [("tree", "trunk"), ("trunk", "shoots"), ("shoots", "leaves"), ("shoots", "frond")]
    xml = (
        '<SpeedTree Version="8" VersionString="10.0.0"><TreeInfo />'
        '<Assets><Material_v8 ID="1" Name="Leaf"><TwoSided>true</TwoSided>'
        '<CutoutMeshID>-1</CutoutMeshID></Material_v8></Assets>'
        '<Generators>' + "".join(gens) + '</Generators>'
        '<Links>' + "".join(f"<Link><SourceGUID>{a}</SourceGUID><TargetGUID>{b}</TargetGUID></Link>"
                            for a, b in links) + '</Links></SpeedTree>'
    )
    path = tmp_path / "angle.spm"
    path.write_bytes(gzip.compress(xml.encode("utf-8")))
    return path


def test_branch_angle_complement_limit_and_units(tmp_path):
    gen = spm.SpmGenerator(guid="g", type="Leaf Mesh", name="L", level=0, hidden=False,
                           properties={"Leaves:Size": {"value": 4.0, "variance": 0.5}})
    size, variance, source = spm._leaf_size(gen)
    assert source == "Leaves:Size"
    assert size == pytest.approx(1.2192, abs=1e-4)  # 4 ft -> 1.2192 m
    assert variance == pytest.approx(0.5 * 0.3048, abs=1e-4)
    scaled = spm.SpmGenerator(guid="s", type="Leaf Mesh", name="S", level=0, hidden=False,
                              properties={"Shape:Scale:Width": 1.5, "Shape:Scale:Height": 1.0})
    assert spm._leaf_size(scaled)[0] == pytest.approx(1.5)  # multiplier stays a plain unit scale
    assert spm._leaf_size(scaled)[2] == "Shape:Scale:Width/Height"

    path = _write_branch_frond_fixture(tmp_path)
    doc, report = spm.convert(path)
    assert api.validate(doc)["ok"]
    nodes = {n["id"]: n for n in doc["graph"]["nodes"]}
    trunk = nodes["trunk"]["params"]
    assert trunk["segments"] == 10

    branches = nodes["shoots"]["params"]
    assert branches["angle"] == pytest.approx(90.0 - math.degrees(0.472), abs=1e-3)  # 0.472 rad -> ~63 deg
    assert branches["angle"] == pytest.approx(62.956, abs=1e-2)
    assert branches["limit_to_parent_rest"] is False
    assert branches["segments"] == 4

    gen_meta = doc["source"]["spm"]["generators"]["shoots"]
    angle_b = gen_meta["bindings"]["angle"]
    assert angle_b["prop"] == "Spine:Orientation:Start angle"
    assert angle_b["inv"] == {"op": "ang90", "factor": 1.0}
    assert angle_b["was"] == pytest.approx(0.472)

    leaves = nodes["leaves"]["params"]
    assert leaves["size"]["value"] == pytest.approx(4 * 0.3048, abs=1e-4)
    assert leaves["size"]["variance"] == pytest.approx(0.5 * 0.3048, abs=1e-4)
    assert leaves["tip_cluster"] == 0
    assert leaves["source_node"] == "shoots"

    frond = nodes["frond"]["params"]
    assert frond["style"] == "spine" and frond["source_node"] == "shoots"
    assert frond["size"] == {"value": 1.0, "variance": 0.0}
    assert frond["range_start"] == 0.0 and frond["range_end"] == 1.0
    frond_bindings = doc["source"]["spm"]["generators"]["frond"]["bindings"]
    assert "pairs" not in frond_bindings and "size" not in frond_bindings
    assert "range_start" in frond_bindings
    mesher = next(n for n in doc["graph"]["nodes"] if n["type"] == "leaf_mesher"
                  and n["id"].startswith("foliage_frond"))
    assert mesher["params"]["bend_along_stem"] is True
    bark = next(n for n in doc["graph"]["nodes"] if n["type"] == "bark_mesher")
    assert bark["params"]["radial_segments_min"] == 3 and bark["params"]["radial_segments_max"] == 6
    assert bark["params"]["length_resolution"] == 0.5 and bark["params"]["caps"] is False
    assert report["stats"]["leaves"] == 10 * 2 + 2  # 10 leaves per shoot (2 shoots) + one frond card per shoot


def test_cli_import_speedtree(tmp_path, capsys):
    out = tmp_path / "converted.treegen.json"
    assert cli.main(["import", FIXTURE, "-o", str(out)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["path"] == str(out)
    assert printed["report"]["format"] == "speedtree"
    doc = project.load(out)
    assert api.validate(doc)["ok"]
    assert api.build(doc, lods=[0]).stats["stems"] == 9

    assert cli.main(["import", FIXTURE]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["format"] == "speedtree"
    assert info["converted"]["skipped"] == []
    assert any(g["mapped_to"] == "trunk" for g in info["converted"]["generators"])
    assert any(g["mapped_to"] == "cap" for g in info["converted"]["generators"])

    assert cli.main(["import", FIXTURE, "-o", str(tmp_path / "scaled.treegen.json"), "--scale", "1.0"]) == 0
    capsys.readouterr()
    scaled = project.load(tmp_path / "scaled.treegen.json")
    assert node(scaled, "trunk")["params"]["length"]["value"] == pytest.approx(30.0, abs=1e-3)

    bad = tmp_path / "bad.spm"
    bad.write_bytes(b"nope")
    assert cli.main(["import", str(bad)]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_import_speedtree_error_is_reported(tmp_path, capsys):
    bad = tmp_path / "bad.spm"
    bad.write_bytes(b"nope")
    assert cli.main(["import", str(bad), "-o", str(tmp_path / "x.treegen.json")]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_import_speedtree_with_out_copies_assets_and_names_from_file(tmp_path, capsys):
    path = _write_rich_fixture(tmp_path)
    out = tmp_path / "cli_import" / "my_oak.treegen.json"
    assert cli.main(["import", str(path), "-o", str(out)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["path"] == str(out)
    doc = project.load(out)
    assert doc["name"] == "my_oak"
    tex_root = out.parent / "my_oak_textures"
    mesh_root = out.parent / "my_oak_meshes"
    assert tex_root.is_dir() and any(tex_root.rglob("*.png"))
    assert mesh_root.is_dir() and any(mesh_root.glob("*.obj"))
    for n in doc["graph"]["nodes"]:
        for key, value in n["params"].items():
            if isinstance(value, dict) and isinstance(value.get("path"), str):
                assert not os.path.isabs(value["path"]) and (out.parent / value["path"]).is_file()
            if key == "path" and isinstance(value, str) and value:
                assert not os.path.isabs(value) and (out.parent / value).is_file()
    assert api.validate(doc)["ok"]
    res = api.build(doc, base_dir=str(out.parent), lods=[0])
    assert res.stats["stems"] == 9 and res.warnings == []


def _trunk_length_ft(path) -> float:
    model = spm.load(path)
    gens = {g.name: g for g in model.generators.values()}
    return spm.scalar(gens["Trunk"], "Spine:Length:Absolute")


def test_cli_export_spm_synthesize_and_combined(tmp_path, capsys):
    proj = tmp_path / "preset.treegen.json"
    assert cli.main(["new", str(proj), "--preset", "broadleaf"]) == 0
    capsys.readouterr()
    out = tmp_path / "spm_out"
    assert cli.main(["export", str(proj), "-f", "spm", "-o", str(out)]) == 0
    streams = capsys.readouterr()
    files = [ln.strip() for ln in streams.out.splitlines() if ln.strip().endswith(".spm")]
    assert len(files) == 1 and "1 files" in streams.out
    assert "experimental" in streams.err
    target = out / "broadleaf.spm"
    assert os.path.isfile(files[0]) and os.path.samefile(files[0], target)
    assert target.read_bytes()[:2] == b"\x1f\x8b" and spm.load(target).root_name == "Tree"
    # combined with a mesh format: both files
    out2 = tmp_path / "combo"
    assert cli.main(["export", str(proj), "-f", "glb,spm", "-o", str(out2)]) == 0
    streams = capsys.readouterr()
    assert any(ln.strip().endswith(".glb") for ln in streams.out.splitlines())
    assert any(ln.strip().endswith(".spm") for ln in streams.out.splitlines())
    assert (out2 / "broadleaf.glb").is_file() and (out2 / "broadleaf.spm").is_file()

    assert cli.main(["export", str(proj), "-f", "nope"]) == 1
    assert "error:" in capsys.readouterr().err
    assert cli.main(["export", str(proj), "-f", "glb", "--spm-write-back"]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_export_spm_patches_imported_project_and_can_write_back(tmp_path, capsys):
    src = tmp_path / "original.spm"
    shutil.copyfile(FIXTURE, src)
    before = src.read_bytes()
    proj = tmp_path / "conv" / "oak.treegen.json"
    assert cli.main(["import", str(src), "-o", str(proj)]) == 0
    capsys.readouterr()
    doc = project.load(proj)
    node(doc, "trunk")["params"]["length"] = {"value": 15.0, "variance": 0.5}
    project.save(doc, proj)

    out = tmp_path / "patched"
    assert cli.main(["export", str(proj), "-f", "spm", "-o", str(out)]) == 0
    streams = capsys.readouterr()
    assert "oak.spm" in streams.out and "1 files" in streams.out
    patched = out / "oak.spm"
    assert patched.is_file() and _trunk_length_ft(patched) == pytest.approx(15.0 / 0.3048, rel=1e-4)
    assert src.read_bytes() == before  # patched a copy; the original is untouched

    wb = tmp_path / "wb.spm"
    shutil.copyfile(FIXTURE, wb)
    wb_before = wb.read_bytes()
    wb_proj = tmp_path / "wbconv" / "wb.treegen.json"
    assert cli.main(["import", str(wb), "-o", str(wb_proj)]) == 0
    capsys.readouterr()
    wb_doc = project.load(wb_proj)
    node(wb_doc, "trunk")["params"]["length"] = {"value": 15.0, "variance": 0.5}
    project.save(wb_doc, wb_proj)
    assert cli.main(["export", str(wb_proj), "-f", "spm", "--spm-write-back"]) == 0
    streams = capsys.readouterr()
    assert "wb.spm" in streams.out and "1 files" in streams.out
    assert wb.read_bytes() != wb_before
    assert _trunk_length_ft(wb) == pytest.approx(15.0 / 0.3048, rel=1e-4)


def test_cli_spm_patch_command(tmp_path, capsys):
    src = tmp_path / "source.spm"
    shutil.copyfile(FIXTURE, src)
    before = src.read_bytes()
    proj = tmp_path / "work" / "oak.treegen.json"
    assert cli.main(["import", str(src), "-o", str(proj)]) == 0
    capsys.readouterr()
    doc = project.load(proj)
    node(doc, "trunk")["params"]["length"] = {"value": 15.0, "variance": 0.5}
    project.save(doc, proj)

    out = tmp_path / "patched_out.spm"
    assert cli.main(["spm-patch", str(src), str(proj), "-o", str(out)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["mode"] == "patch" and report["changed"] and report["out"] == os.path.abspath(out)
    assert src.read_bytes() == before
    assert _trunk_length_ft(out) == pytest.approx(15.0 / 0.3048, rel=1e-4)

    # default output: <project folder>/<project stem>_speedtree.spm
    assert cli.main(["spm-patch", str(src), str(proj)]) == 0
    report = json.loads(capsys.readouterr().out)
    default_out = proj.parent / "oak_speedtree.spm"
    assert report["out"] == os.path.abspath(default_out) and default_out.is_file()

    # --in-place overwrites the original file
    inplace = tmp_path / "inplace.spm"
    shutil.copyfile(FIXTURE, inplace)
    inplace_before = inplace.read_bytes()
    inplace_proj = tmp_path / "inplace_work" / "inplace_proj.treegen.json"
    assert cli.main(["import", str(inplace), "-o", str(inplace_proj)]) == 0
    capsys.readouterr()
    inplace_doc = project.load(inplace_proj)
    node(inplace_doc, "trunk")["params"]["length"] = {"value": 15.0, "variance": 0.5}
    project.save(inplace_doc, inplace_proj)
    assert cli.main(["spm-patch", str(inplace), str(inplace_proj), "--in-place"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["out"] == os.path.abspath(inplace) and inplace.read_bytes() != inplace_before
    assert _trunk_length_ft(inplace) == pytest.approx(15.0 / 0.3048, rel=1e-4)

    # clear errors: missing original or unreadable project/original
    assert cli.main(["spm-patch", str(tmp_path / "missing.spm"), str(proj)]) == 1
    assert "error:" in capsys.readouterr().err
    bad = tmp_path / "bad.spm"
    bad.write_bytes(b"nope")
    assert cli.main(["spm-patch", str(bad), str(proj), "-o", str(tmp_path / "never.spm")]) == 1
    assert "error:" in capsys.readouterr().err


# ---- real SpeedTree installation (optional; skipped when not installed) ------------------------------------------

needs_speedtree = pytest.mark.skipif(not os.path.isdir(ST_TEMPLATES), reason="SpeedTree not installed")


def _template(name: str) -> str:
    return os.path.join(ST_TEMPLATES, name)


@needs_speedtree
@pytest.mark.parametrize("filename", ["Blank.spm", "Broadleaf.spm", "Palm.spm", "Grass.spm", "Conifer.spm",
                                      "Plant.spm", "Vine.spm", "Stump.spm", "Cluster.spm"])
def test_real_template_convert_validate_and_build(filename):
    path = _template(filename)
    info = spm.describe(path)
    assert info["format"] == "speedtree" and info["generators"] and info["nodes"] > 0
    doc, report = spm.convert(path)
    check = api.validate(doc)
    assert check["ok"], check["errors"]
    assert check["warnings"] == []
    assert report["format"] == "speedtree"
    assert report["file"] == filename
    assert doc["source"]["tool"] == "SpeedTree Modeler"
    assert doc["source"]["file"] == filename
    assert doc["source"]["spm"]["scale"] == pytest.approx(0.3048)
    result = api.build(doc, lods=[0])
    assert result.stats["stems"] > 0
    assert result.stats["levels"] >= 1
    if filename == "Blank.spm":
        assert any("no branch generators" in w for w in report["warnings"])
        assert node(doc, "trunk")["params"]["length"] == 8.0
        assert all(n["type"] != "leaves" for n in doc["graph"]["nodes"])
        assert any(n["type"] == "bark_mesher" for n in doc["graph"]["nodes"])
    if filename == "Broadleaf.spm":
        assert node(doc, "trunk")["params"]["length"]["value"] == pytest.approx(45 * 0.3048, abs=1e-2)
        assert node(doc, "trunk")["params"]["base_radius"] == pytest.approx(1.8 * 0.3048, abs=1e-2)
        assert node(doc, "branch_1")["params"]["count"] == 16  # Branch 1: 16 nodes on one trunk
        assert any(g["type"] == "Leaf Mesh" and g["mapped_to"] for g in report["generators"])
        assert report["warnings"]
    if filename == "Palm.spm":
        by_name = {g["name"]: g for g in report["generators"]}
        assert by_name["Trunk"]["mapped_to"] == "trunk"
        assert node(doc, "trunk")["params"]["base_radius"] >= 0.005
        assert any(g["type"] == "Cap" and g["mapped_to"] for g in report["generators"])
        assert any(g["type"] == "Frond" and g["mapped_to"] for g in report["generators"])
        assert any(n["type"] == "fronds" for n in doc["graph"]["nodes"])
        assert any(n["type"] == "cap" for n in doc["graph"]["nodes"])
    if filename == "Grass.spm":
        assert node(doc, "trunk")["params"]["count"] == 6
        assert any(g["type"] == "Frond" and g["mapped_to"] for g in report["generators"])
        assert any(n["type"] == "fronds" for n in doc["graph"]["nodes"])


@needs_speedtree
def test_real_games_templates_smoke_convert_validate():
    files = sorted(f for f in os.listdir(ST_TEMPLATES) if f.lower().endswith(".spm"))
    assert len(files) >= 5
    for filename in files:
        doc, report = spm.convert(_template(filename))
        check = api.validate(doc)
        assert check["ok"], (filename, check["errors"])
        assert check["warnings"] == [], (filename, check["warnings"])
        assert report["stats"]["stems"] > 0, filename


@needs_speedtree
def test_real_sample_describe_is_fast_and_sapling_converts():
    sample = os.path.join(ST_SAMPLE_DIR, "Oak_Hero_Field.spm")
    if os.path.isfile(sample):
        t0 = time.perf_counter()
        info = spm.describe(sample)
        elapsed = time.perf_counter() - t0
        assert info["nodes"] > 10000
        assert len(info["generators"]) > 10
        assert info["material_assets"] and info["meshes"]
        assert elapsed < 5.0
    sapling = os.path.join(ST_SAMPLE_DIR, "Oak_Sapling.spm")
    if os.path.isfile(sapling):
        doc, report = spm.convert(sapling)
        check = api.validate(doc)
        assert check["ok"], check["errors"]
        assert check["warnings"] == []
        result = api.build(doc, lods=[0])
        assert result.stats["stems"] > 0
        assert any(g["type"] == "Cap" for g in report["generators"])


@needs_speedtree
@pytest.mark.parametrize("sample", [ST_PALM_SAMPLE, os.path.join(ST_SAMPLE_DIR, "Oak_Sapling.spm")])
def test_real_samples_convert_with_out_dir_and_build(tmp_path, sample):
    if not os.path.isfile(sample):
        pytest.skip("SpeedTree sample not installed")
    name = os.path.splitext(os.path.basename(sample))[0]
    out = tmp_path / name
    out.mkdir()
    doc, report = spm.convert(sample, name=name, out_dir=str(out))
    check = api.validate(doc)
    assert check["ok"], check["errors"]
    assert check["warnings"] == []
    assert report["stats"]["materials"] >= 2
    assert report["stats"]["textures_copied"] > 0
    assert report["stats"]["meshes_written"] > 0
    assert any((out / f"{name}_textures").rglob("*.png"))
    assert any((out / f"{name}_meshes").rglob("*.obj"))
    # no absolute paths in node params and every referenced file exists
    for n in doc["graph"]["nodes"]:
        for key, value in n["params"].items():
            if isinstance(value, dict) and isinstance(value.get("path"), str):
                assert not os.path.isabs(value["path"])
                assert (out / value["path"]).is_file()
            if key == "path" and isinstance(value, str):
                assert not os.path.isabs(value)
                assert (out / value).is_file()
    project.save(doc, out / f"{name}.treegen.json")
    res = api.build(doc, base_dir=str(out), lods=[0])
    assert res.stats["stems"] > 0 and len(res.lods[0].meshes) >= 1
    assert all("not found" not in w["message"] for w in res.warnings)


@pytest.mark.skipif(not os.path.isfile(ST_PALM_SAMPLE), reason="SpeedTree Palm sample not installed")
def test_palm_sample_matches_speedtree_scale(tmp_path):
    out = tmp_path / "palm"
    out.mkdir()
    doc, report = spm.convert(ST_PALM_SAMPLE, name="palm", out_dir=str(out))
    check = api.validate(doc)
    assert check["ok"], check["errors"]
    assert check["warnings"] == []
    assert report["stats"]["leaves"] == 25 + 14 + 119 + 78

    nodes = doc["graph"]["nodes"]
    frond_nodes = [n for n in nodes if n["type"] == "fronds"]
    leaf_nodes = [n for n in nodes if n["type"] == "leaves"]
    assert len(frond_nodes) == 2
    assert all(n["params"]["style"] == "spine" for n in frond_nodes)
    assert {n["params"]["source_node"] for n in frond_nodes} == {"frond_shoots", "frond_shoots_2"}
    assert all(n["params"]["source_node"] == "trunk" for n in leaf_nodes)
    assert all(n["params"]["tip_cluster"] == 0 for n in leaf_nodes)
    # both Frond Shoots branches are Skin:Type 3 (spine-only): no bark tube for level 1, trunk only remains
    bark = next(n for n in nodes if n["type"] == "bark_mesher")
    assert bark["params"]["levels"] == "0"
    assert bark["params"]["radial_segments_min"] == 3 and bark["params"]["radial_segments_max"] == 6
    assert bark["params"]["length_resolution"] == 0.5 and bark["params"]["caps"] is False
    for n in nodes:
        if n["type"] == "branches":
            assert n["params"]["limit_to_parent_rest"] is False
            assert n["params"]["segments"] == 4

    result = api.build(doc, base_dir=str(out), lods=[0])
    assert result.warnings == []
    assert 7800 <= result.lods[0].triangles <= 9600  # SpeedTree reports 8498
    assert result.lods[0].vertices < 14000
    assert 10.5 <= result.metadata["height_m"] <= 13.0
    bounds = result.metadata["bounds"]
    span_x = bounds["max"][0] - bounds["min"][0]
    span_z = bounds["max"][2] - bounds["min"][2]
    assert max(span_x, span_z) >= 6.0
    bark_tris = sum(m.triangle_count for m in result.lods[0].meshes if m.kind == "bark")
    assert bark_tris <= 400  # SpeedTree draws trunk only (312 branch triangles)

    res, _ = graph.evaluate(doc, base_dir=str(out), cache=None, options={"detail": 1.0})
    frond_counts = sorted(res[n["id"]]["foliage"].count for n in frond_nodes)
    assert frond_counts == [14, 25]  # one whole frond card per frond-shoot stem
    leaf_counts = sorted(res[n["id"]]["foliage"].count for n in leaf_nodes)
    assert leaf_counts == [78, 119]
    assert sum(leaf_counts) == 197  # Palmetto cards
