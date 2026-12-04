"""The impostor card in the FBX, OBJ and USDA writers (knowledge/product/impostors.md, "Card mesh")."""

import json
import os

import pytest

from treegen import api
from treegen.io import fbx

from .helpers import node, sample


def _doc(enabled=True):
    doc = sample("broadleaf")
    node(doc, "out")["params"]["impostor"] = {"enabled": enabled, "grid": 6, "frame_px": 128}
    return doc


@pytest.fixture(scope="module")
def built():
    return api.build(_doc(), cache=None)


@pytest.fixture(scope="module")
def plain():
    return api.build(_doc(False), cache=None, impostor=False)


def _fbx_models(path):
    top = {n.name: n for n in fbx.parse(open(path, "rb").read())}
    return [n.props[1].split("\x00")[0] for n in top["Objects"].children if n.name == "Model"]


def _manifest(info):
    return json.loads(open(next(f for f in info["files"] if f.endswith("_export.json")), encoding="utf-8").read())


def test_fbx_card_is_the_last_lod_level(tmp_path, built):
    info = api.export(_doc(), ["fbx"], str(tmp_path), result=built)
    n = len(built.lods)
    names = _fbx_models(next(f for f in info["files"] if f.endswith(".fbx")))
    assert f"{built.name}_LOD{n}" in names
    assert not any(x.endswith("_Impostor") for x in names)
    assert all(f"{built.name}_LOD{i}" in names for i in range(n + 1))
    assert not any("no card mesh" in w["message"] for w in info["warnings"])
    exp = _manifest(info)
    assert exp["impostor"]["format_meshes"]["fbx"] == f"{built.name}_LOD{n}"
    assert exp["impostor"]["mesh"] == f"{built.name}_LOD{n}_Impostor"
    assert any(f.endswith("_Impostor_BaseColor.png") for f in info["files"])
    # the card material links the BaseColor atlas as diffuse and transparency
    top = {x.name: x for x in fbx.parse(open(next(f for f in info["files"] if f.endswith(".fbx")), "rb").read())}
    tex_slots = [c.props[3] for c in top["Connections"].children if len(c.props) > 3 and c.props[0] == "OP"]
    assert "TransparentColor" in tex_slots


def test_obj_and_usda_have_the_card_file(tmp_path, built):
    info = api.export(_doc(), ["obj", "usda"], str(tmp_path), result=built)
    n = len(built.lods)
    base = os.path.join(str(tmp_path), built.name)
    obj = base + f"_LOD{n}_Impostor.obj"
    usd = base + f"_LOD{n}_Impostor.usda"
    assert obj in info["files"] and usd in info["files"]
    text = open(obj, encoding="utf-8").read()
    assert f"o {built.name}_LOD{n}_Impostor" in text and f"usemtl {built.name}_impostor" in text
    assert f"newmtl {built.name}_impostor" in open(base + ".mtl", encoding="utf-8").read()
    assert f"map_Kd {built.name}_Impostor_BaseColor.png" in open(base + ".mtl", encoding="utf-8").read()
    u = open(usd, encoding="utf-8").read()
    assert f'def Xform "LOD{n}_Impostor"' in u and "primvars:st1" in u and "_Impostor_BaseColor.png" in u
    assert not any("no card mesh" in w["message"] for w in info["warnings"])
    fm = _manifest(info)["impostor"]["format_meshes"]
    assert fm["obj"] == fm["usda"] == f"{built.name}_LOD{n}_Impostor"


def test_formats_read_back_the_card(tmp_path, built):
    """The card is the same geometry in every format: OBJ vertex count equals the card mesh."""
    api.export(_doc(), ["obj"], str(tmp_path), result=built)
    card = built.impostor.card_mesh()
    f = os.path.join(str(tmp_path), f"{built.name}_LOD{len(built.lods)}_Impostor.obj")
    assert sum(1 for line in open(f, encoding="utf-8") if line.startswith("v ")) == card.vertex_count


def test_no_card_without_impostor(tmp_path, plain):
    info = api.export(_doc(False), ["fbx", "obj", "usda"], str(tmp_path), result=plain)
    assert not any("Impostor" in f for f in info["files"])
    n = len(plain.lods)
    names = _fbx_models(next(f for f in info["files"] if f.endswith(".fbx")))
    assert f"{plain.name}_LOD{n}" not in names
    assert "impostor" not in _manifest(info)


def test_deterministic(tmp_path, built):
    a, b = tmp_path / "a", tmp_path / "b"
    for d in (a, b):
        api.export(_doc(), ["fbx", "obj", "usda"], str(d), result=built)
    for name in sorted(os.listdir(a)):
        assert (a / name).read_bytes() == (b / name).read_bytes(), name
