"""SpeedTree .spm write-back (patch) and synthesis: synthetic fixtures, guarded real-install sample round-trip."""

from __future__ import annotations

import base64
import copy
import gzip
import hashlib
import math
import os
import shutil
import xml.etree.ElementTree as ET

import pytest

from treegen import api, spm, spm_write

ST_ROOT = r"G:\Tools\SpeedTree\SpeedTree Modeler v10.2.1"
ST_SAMPLE = os.path.join(ST_ROOT, "samples", "Games", "Palm", "Palm_Desktop.spm")


def _guid(seed: str) -> str:
    return base64.b64encode(hashlib.sha256(seed.encode("utf-8")).digest()[:16]).decode("ascii")


GUID_TREE = _guid("test-tree")
GUID_TRUNK = _guid("test-trunk")
GUID_BRANCHES = _guid("test-branches")
GUID_LEAVES = _guid("test-leaves")
GUID_LINK_1 = _guid("test-link-1")
GUID_LINK_2 = _guid("test-link-2")
NODE_GUID = _guid("test-node")


def _spline_property_xml(name: str, value: str, variance: str = "0", profile: list | None = None,
                         extra: str = "") -> str:
    lines = [
        "\t\t\t\t<SplineProperty>",
        f"\t\t\t\t\t<Name>{name}</Name>",
        f"\t\t\t\t\t<Value>{value}</Value>",
        f"\t\t\t\t\t<Variance>{variance}</Variance>",
        extra.rstrip("\n"),
        "\t\t\t\t\t<CohesionScale>1</CohesionScale>",
        "\t\t\t\t\t<CohesionOffset>0</CohesionOffset>",
        "\t\t\t\t\t<Distribution>0</Distribution>",
        "\t\t\t\t\t<ForceBehaviorID>-1</ForceBehaviorID>",
        "\t\t\t\t\t<CompoundParentSpline Count=\"1\">",
        "\t\t\t\t\t\t<Spline DrawMode=\"false\">",
    ]
    for x, y in ((0, 1), (1, 1)):
        lines += [
            "\t\t\t\t\t\t\t<ControlPoint>",
            f"\t\t\t\t\t\t\t\t<X>{x}</X>",
            f"\t\t\t\t\t\t\t\t<Y>{y}</Y>",
            "\t\t\t\t\t\t\t\t<TangentX>1</TangentX>",
            "\t\t\t\t\t\t\t\t<TangentY>0</TangentY>",
            "\t\t\t\t\t\t\t\t<Length>0</Length>",
            "\t\t\t\t\t\t\t</ControlPoint>",
        ]
    lines += [
        "\t\t\t\t\t\t</Spline>",
        "\t\t\t\t\t</CompoundParentSpline>",
    ]
    if profile:
        lines.append("\t\t\t\t\t<ProfileSpline DrawMode=\"false\">")
        for x, y in profile:
            lines += [
                "\t\t\t\t\t\t<ControlPoint>",
                f"\t\t\t\t\t\t\t<X>{x}</X>",
                f"\t\t\t\t\t\t\t<Y>{y}</Y>",
                "\t\t\t\t\t\t\t<TangentX>0</TangentX>",
                "\t\t\t\t\t\t\t<TangentY>0</TangentY>",
                "\t\t\t\t\t\t\t<Length>0</Length>",
                "\t\t\t\t\t\t</ControlPoint>",
            ]
        lines.append("\t\t\t\t\t</ProfileSpline>")
    lines.append("\t\t\t\t</SplineProperty>")
    return "\n".join(line for line in lines if line != "")


def _property_xml(name: str, value: str) -> str:
    return "\n".join([
        "\t\t\t\t<Property>",
        f"\t\t\t\t\t<Name>{name}</Name>",
        f"\t\t\t\t\t<Value>{value}</Value>",
        "\t\t\t\t</Property>",
    ])


def synthetic_spm_xml() -> str:
    props_tree = "\n".join([
        "\t\t\t<Properties>",
        _property_xml("Generation:Mode", "0"),
        "\t\t\t</Properties>",
    ])
    props_trunk = "\n".join([
        "\t\t\t<Properties>",
        _property_xml("Generation:Mode", "3"),
        _property_xml("Materials:Branch:0:Material", "1"),
        _spline_property_xml("Spine:Length:Absolute", "30", "3", extra="\t\t\t\t\t<Relative>true</Relative>"),
        _spline_property_xml("Spine:Orientation:Start angle", "0.5", "0"),
        _spline_property_xml("Skin:Radius:Absolute", "1.5", "0", profile=[(0, 1), (1, 0.75)]),
        _property_xml("Extra:Keep", "keep me"),
        "\t\t\t</Properties>",
    ])
    props_branches = "\n".join([
        "\t\t\t<Properties>",
        _property_xml("Generation:Mode", "3"),
        _spline_property_xml("Generation:Absolute:Number", "12", "0"),
        _spline_property_xml("Spine:Length:+ % of parent", "0.4", "0"),
        _spline_property_xml("Spine:Orientation:Start angle", "0.6", "0"),
        "\t\t\t</Properties>",
    ])
    return "\n".join([
        '<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
        '<SpeedTree Version="8" VersionString="10.0.0 " Title=" Modeler 10.0.0 " BuildInfo="" OS="Windows">',
        "\t<SceneUnitScale>6</SceneUnitScale>",
        "\t<Statistics>",
        "\t\t<TotalTriangles>1234</TotalTriangles>",
        "\t</Statistics>",
        "\t<TreeInfo>",
        '\t\t<Item Key="Modeler" Value=" Modeler 10.0.0" />',
        '\t\t<Item Key="Species" Value="synthetic_oak" />',
        "\t</TreeInfo>",
        "\t<Assets>",
        '\t\t<Material_v8 ID="1" Name="Synthetic Bark">',
        "\t\t\t<TwoSided>false</TwoSided>",
        "\t\t</Material_v8>",
        "\t</Assets>",
        "\t<Generators>",
        '\t\t<Generator Type="Tree">',
        "\t\t\t<Level>0</Level>",
        "\t\t\t<Name>Tree</Name>",
        f"\t\t\t<GUID>{GUID_TREE}</GUID>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t\t<Extra />",
        props_tree,
        "\t\t</Generator>",
        '\t\t<Generator Type="Branch">',
        "\t\t\t<Level>1</Level>",
        "\t\t\t<Name>Trunk</Name>",
        f"\t\t\t<GUID>{GUID_TRUNK}</GUID>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t\t<Extra />",
        props_trunk,
        "\t\t</Generator>",
        '\t\t<Generator Type="Branch">',
        "\t\t\t<Level>2</Level>",
        "\t\t\t<Name>Branches</Name>",
        f"\t\t\t<GUID>{GUID_BRANCHES}</GUID>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t\t<Extra />",
        props_branches,
        "\t\t</Generator>",
        '\t\t<Generator Type="Leaf Mesh">',
        "\t\t\t<Level>2</Level>",
        "\t\t\t<Name>Leaves</Name>",
        f"\t\t\t<GUID>{GUID_LEAVES}</GUID>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t\t<Extra />",
        "\t\t</Generator>",
        "\t</Generators>",
        "\t<Links>",
        "\t\t<Link>",
        f"\t\t\t<SourceGUID>{GUID_TREE}</SourceGUID>",
        f"\t\t\t<TargetGUID>{GUID_TRUNK}</TargetGUID>",
        "\t\t\t<Name>Tree-&gt;Trunk</Name>",
        f"\t\t\t<GUID>{GUID_LINK_1}</GUID>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t\t<Extra />",
        "\t\t\t<Properties />",
        "\t\t</Link>",
        "\t\t<Link>",
        f"\t\t\t<SourceGUID>{GUID_TRUNK}</SourceGUID>",
        f"\t\t\t<TargetGUID>{GUID_BRANCHES}</TargetGUID>",
        "\t\t\t<Name>Trunk-&gt;Branches</Name>",
        f"\t\t\t<GUID>{GUID_LINK_2}</GUID>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t\t<Extra />",
        "\t\t\t<Properties />",
        "\t\t</Link>",
        "\t</Links>",
        "\t<Nodes>",
        "\t\t<Node>",
        f"\t\t\t<GUID>{NODE_GUID}</GUID>",
        f"\t\t\t<GeneratorGUID>{GUID_TRUNK}</GeneratorGUID>",
        "\t\t\t<ParentGUID></ParentGUID>",
        "\t\t\t<Type>Branch</Type>",
        "\t\t\t<Name>Trunk node</Name>",
        "\t\t\t<Hidden>false</Hidden>",
        "\t\t</Node>",
        "\t</Nodes>",
        "</SpeedTree>",
        "",
    ])


def write_spm(path, text: str | None = None) -> str:
    path = str(path)
    text = synthetic_spm_xml() if text is None else text
    with open(path, "wb") as fh:
        fh.write(gzip.compress(text.encode("utf-8"), mtime=0))
    return path


def patch_doc(original: str) -> dict:
    return {
        "format": "treegen",
        "schema_version": 1,
        "name": "patched",
        "units": "meters",
        "up_axis": "+Y",
        "seed": 7,
        "graph": {
            "nodes": [
                {"id": "trunk", "type": "trunk", "params": {
                    "count": 1,
                    "length": {"value": 12.192, "variance": 0.6},
                    "base_radius": 0.4572,
                    "tip_radius_ratio": 0.2,
                }},
                {"id": "boughs", "type": "branches", "params": {
                    "count": 12,
                    "angle": 45.0,
                    "gravity": 10.0,
                    "length_of_parent": {"curve": [[0.0, 0.5], [1.0, 0.2]]},
                }},
                {"id": "leaves", "type": "leaves", "params": {"count": {"value": 7, "variance": 0}}},
            ],
            "edges": [],
        },
        "source": {
            "tool": "SpeedTree Modeler",
            "spm": {
                "original": original,
                "version": "8",
                "scale": 0.3048,
                "generators": {
                    GUID_TREE: {"type": "Tree", "name": "Tree", "node": None, "bindings": {}},
                    GUID_TRUNK: {
                        "type": "Branch", "name": "Trunk", "node": "trunk",
                        "bindings": {
                            "length": {"prop": "Spine:Length:Absolute",
                                       "inv": {"op": "div", "factor": 0.3048}, "was": 30.0},
                            "base_radius": {"prop": "Skin:Radius:Absolute",
                                            "inv": {"op": "div", "factor": 0.3048}, "was": 1.5},
                            "tip_radius_ratio": {"prop": "Skin:Radius:Absolute", "inv": None, "was": 1.5},
                        },
                    },
                    GUID_BRANCHES: {
                        "type": "Branch", "name": "Branches", "node": "boughs",
                        "bindings": {
                            "count": {"prop": "Generation:Absolute:Number",
                                      "inv": {"op": "mul", "factor": 1.0}, "was": 12},
                            "angle": {"prop": "Spine:Orientation:Start angle",
                                      "inv": {"op": "mul", "factor": math.pi / 180.0}, "was": 0.6},
                            "gravity": {"prop": "Spine:Shape:Gravity",
                                        "inv": {"op": "mul", "factor": math.pi / 180.0}, "was": 0.0},
                            "length_of_parent": {"prop": "Spine:Length:+ % of parent",
                                                 "inv": {"op": "mul", "factor": 1.0}, "was": 0.4},
                        },
                    },
                },
                "materials": {"1": "trunk"},
            },
        },
    }


def _find_prop_xml(root: ET.Element, gen_name: str, prop_name: str) -> ET.Element | None:
    for g in root.find("Generators"):
        if g.findtext("Name") == gen_name:
            props = g.find("Properties")
            if props is None:
                return None
            for pr in props:
                if pr.findtext("Name") == prop_name:
                    return pr
    return None


# ---- patch ---------------------------------------------------------------------------------------------------------


def test_patch_updates_bound_properties(tmp_path):
    src = write_spm(tmp_path / "original.spm")
    doc = patch_doc(src)
    out = tmp_path / "patched.spm"
    report = spm_write.patch(doc, out)

    assert report["mode"] == "patch"
    assert report["original"] == os.path.abspath(src)
    assert report["out"] == os.path.abspath(out)
    assert report["unchanged"] == 2
    assert len(report["changed"]) == 3

    by_param = {(c["node"], c["param"]): c for c in report["changed"]}
    assert by_param[("trunk", "length")]["property"] == "Spine:Length:Absolute"
    assert by_param[("trunk", "length")]["from"] == 30.0
    assert by_param[("trunk", "length")]["to"] == pytest.approx(40.0)
    assert by_param[("boughs", "angle")]["property"] == "Spine:Orientation:Start angle"
    assert by_param[("boughs", "angle")]["to"] == pytest.approx(math.radians(45.0), abs=1e-8)
    assert by_param[("boughs", "gravity")]["property"] == "Spine:Shape:Gravity"
    assert by_param[("boughs", "gravity")]["to"] == pytest.approx(math.radians(10.0), abs=1e-8)

    skipped = {(s["node"], s["param"]): s["reason"] for s in report["skipped"]}
    assert skipped[("trunk", "tip_radius_ratio")] == "not invertible"
    assert skipped[("boughs", "length_of_parent")] == "curve"

    any_warn = " ".join(report["warnings"])
    assert "Spine:Shape:Gravity" in any_warn and "added" in any_warn

    # the file loads again with the public reader
    model = spm.load(out)
    gens = {g.name: g for g in model.generators.values()}
    assert set(gens) == {"Tree", "Trunk", "Branches", "Leaves"}
    assert spm.scalar(gens["Trunk"], "Spine:Length:Absolute") == pytest.approx(40.0)
    assert spm.scalar(gens["Trunk"], "Spine:Length:Absolute") == 40.0
    length_prop = spm.prop(gens["Trunk"], "Spine:Length:Absolute")
    assert length_prop["variance"] == pytest.approx(0.6 / 0.3048, rel=1e-6)
    assert length_prop["compound"] == [[[0.0, 1.0], [1.0, 1.0]]]
    assert gen_curve_xml_untouched(out, "Trunk", "Spine:Length:Absolute")
    assert spm.prop(gens["Trunk"], "Skin:Radius:Absolute")["value"] == pytest.approx(1.5)
    assert spm.prop(gens["Trunk"], "Skin:Radius:Absolute")["profile"] == [[0.0, 1.0], [1.0, 0.75]]
    assert spm.prop(gens["Trunk"], "Extra:Keep") == "keep me"
    assert spm.prop(gens["Trunk"], "Generation:Mode") == 3
    assert gens["Branches"].properties["Generation:Absolute:Number"]["value"] == 12.0
    assert gens["Branches"].properties["Generation:Absolute:Number"]["variance"] == 0.0
    assert spm.scalar(gens["Branches"], "Spine:Orientation:Start angle") == pytest.approx(
        math.radians(45.0), abs=1e-8)
    assert spm.prop(gens["Branches"], "Spine:Shape:Gravity") == pytest.approx(math.radians(10.0), abs=1e-8)

    # structure preserved: links, nodes, assets, statistics, tree generator, declaration, root attributes
    out_text = gzip.decompress(open(out, "rb").read()).decode("utf-8")
    assert out_text.startswith('<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n<SpeedTree ')
    root = ET.fromstring(out_text)
    assert root.attrib["Version"] == "8"
    assert root.find("Statistics") is not None
    assert root.find("Statistics").findtext("TotalTriangles") == "1234"
    assert root.find("Assets") is not None and root.find("Assets")[0].attrib["Name"] == "Synthetic Bark"
    assert [l.findtext("Name") for l in root.findall("Links/Link")] == ["Tree->Trunk", "Trunk->Branches"]
    assert root.find("Nodes") is not None and len(root.find("Nodes")) == 1
    tree = next(g for g in root.find("Generators") if g.findtext("Name") == "Tree")
    assert tree.findtext("GUID") == GUID_TREE
    assert tree.find("Properties").findtext("Property/Value") == "0"
    # new property appended as a plain Property with formatted text
    gravity = _find_prop_xml(root, "Branches", "Spine:Shape:Gravity")
    assert gravity is not None and gravity.tag == "Property"
    assert gravity.findtext("Value") == "0.174532925"
    length = _find_prop_xml(root, "Trunk", "Spine:Length:Absolute")
    assert length.findtext("Value") == "40"
    assert length.findtext("Variance") == "1.96850394"
    assert _find_prop_xml(root, "Trunk", "Skin:Radius:Absolute").findtext("Value") == "1.5"


def gen_curve_xml_untouched(path, gen_name: str, prop_name: str) -> bool:
    root = ET.fromstring(gzip.decompress(open(path, "rb").read()).decode("utf-8"))
    prop = _find_prop_xml(root, gen_name, prop_name)
    if prop is None:
        return False
    cps = prop.findall("CompoundParentSpline/Spline/ControlPoint")
    if len(cps) != 2:
        return False
    coords = [(cp.findtext("X"), cp.findtext("Y"), cp.findtext("TangentX"), cp.findtext("TangentY"),
               cp.findtext("Length")) for cp in cps]
    return coords == [("0", "1", "1", "0", "0"), ("1", "1", "1", "0", "0")]


def test_patch_is_deterministic(tmp_path):
    src = write_spm(tmp_path / "original.spm")
    doc = patch_doc(src)
    out1, out2 = tmp_path / "a.spm", tmp_path / "b.spm"
    spm_write.patch(doc, out1)
    spm_write.patch(doc, out2)
    assert open(out1, "rb").read() == open(out2, "rb").read()
    first = open(out1, "rb").read()
    spm_write.patch(doc, out1)
    assert open(out1, "rb").read() == first


def test_patch_refuses_overwrite_without_flag(tmp_path):
    src = write_spm(tmp_path / "original.spm")
    before = open(src, "rb").read()
    doc = patch_doc(src)
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.patch(doc, src)
    assert open(src, "rb").read() == before

    copy_path = tmp_path / "copy.spm"
    shutil.copyfile(src, copy_path)
    doc2 = patch_doc(copy_path)
    report = spm_write.patch(doc2, copy_path, allow_overwrite=True)
    assert report["mode"] == "patch"
    assert spm.load(copy_path).root_name == "Tree"


def test_patch_missing_original_raises(tmp_path):
    doc = patch_doc(str(tmp_path / "does_not_exist.spm"))
    with pytest.raises(spm_write.SpmWriteError) as excinfo:
        spm_write.patch(doc, tmp_path / "out.spm")
    msg = str(excinfo.value).lower()
    assert "missing" in msg and ".spm" in msg

    no_source = {"format": "treegen", "schema_version": 1, "graph": {"nodes": [], "edges": []}}
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.patch(no_source, tmp_path / "out.spm")
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.write(no_source, tmp_path / "out.spm", write_back=True)


def test_patch_defensive_missing_keys(tmp_path):
    src = write_spm(tmp_path / "original.spm")
    out = tmp_path / "unchanged.spm"

    # source.spm without generators: unchanged copy, no crash
    doc = patch_doc(src)
    del doc["source"]["spm"]["generators"]
    report = spm_write.patch(doc, out)
    assert report["changed"] == [] and report["skipped"] == []
    assert any("bindings" in w for w in report["warnings"])
    assert spm.load(out).root_name == "Tree"

    # document without any source metadata but an explicit original
    doc = {"format": "treegen", "schema_version": 1, "graph": {"nodes": [], "edges": []}}
    out2 = tmp_path / "unchanged2.spm"
    report = spm_write.patch(doc, out2, original=src)
    assert report["changed"] == [] and report["unchanged"] == 0
    assert spm.load(out2).root_name == "Tree"

    # malformed generators container and malformed entries never crash
    doc = patch_doc(src)
    doc["source"]["spm"]["generators"] = ["not", "a", "dict"]
    out3 = tmp_path / "unchanged3.spm"
    report = spm_write.patch(doc, out3)
    assert report["changed"] == [] and report["warnings"]
    assert spm.load(out3).root_name == "Tree"

    # per-binding problems are reported in skipped; missing Properties/Property are created
    doc = patch_doc(src)
    gens = doc["source"]["spm"]["generators"]
    gens["not-a-real-guid"] = {"type": "Branch", "name": "Ghost", "node": "trunk",
                               "bindings": {"length": {"prop": "Spine:Length:Absolute",
                                                       "inv": {"op": "mul", "factor": 1.0}, "was": 1}}}
    gens[GUID_BRANCHES]["node"] = "missing_node"
    gens["bad-meta"] = "oops"
    gens[GUID_LEAVES] = {
        "type": "Leaf Mesh", "name": "Leaves", "node": "leaves",
        "bindings": {
            "count": {"prop": "Generation:Absolute:Number", "inv": {"op": "mul", "factor": 1.0}, "was": 3},
            "bad": {"prop": "Generation:Mode", "inv": {"op": "mul", "factor": 1.0}, "was": 0},
            "no_prop": {"prop": "", "inv": {"op": "mul", "factor": 1.0}, "was": 0},
            "bad_inv": {"prop": "Generation:Mode", "inv": {"op": "pow", "factor": 2}, "was": 0},
            "missing_param": {"prop": "Generation:Mode", "inv": {"op": "mul", "factor": 1.0}, "was": 0},
            "bad_factor": {"prop": "Generation:Mode", "inv": {"op": "div", "factor": 0}, "was": 0},
            "not_dict": 5,
        },
    }
    doc["graph"]["nodes"][2]["params"]["bad"] = "abc"
    out4 = tmp_path / "defensive.spm"
    report = spm_write.patch(doc, out4)
    reasons = {(s["node"], s["param"]): s["reason"] for s in report["skipped"]}
    assert reasons[("trunk", "length")] == "generator not found in original file"
    assert reasons[("missing_node", "count")] == "node missing in document"
    assert reasons[("leaves", "bad")] == "non-numeric"
    assert reasons[("leaves", "no_prop")] == "binding has no property"
    assert reasons[("leaves", "bad_inv")] == "invalid inverse"
    assert reasons[("leaves", "missing_param")] == "param missing"
    assert reasons[("leaves", "bad_factor")] == "invalid inverse"
    assert reasons[("leaves", "not_dict")] == "invalid binding"
    changed = {(c["node"], c["param"]): c for c in report["changed"]}
    assert changed[("leaves", "count")]["property"] == "Generation:Absolute:Number"
    assert changed[("leaves", "count")]["to"] == 7
    any_warn = " ".join(report["warnings"])
    assert "Ghost" in any_warn and "Leaves" in any_warn
    model = spm.load(out4)
    leaves = next(g for g in model.generators.values() if g.name == "Leaves")
    assert spm.prop(leaves, "Generation:Absolute:Number") == 7
    root = ET.fromstring(gzip.decompress(open(out4, "rb").read()).decode("utf-8"))
    leaves_xml = next(g for g in root.find("Generators") if g.findtext("Name") == "Leaves")
    assert leaves_xml.find("Properties") is not None


def test_import_angle_ang90_binding_round_trip(tmp_path):
    fixture = os.path.join(os.path.dirname(__file__), "fixtures", "spm", "minimal.spm")
    src = tmp_path / "minimal.spm"
    shutil.copyfile(fixture, src)
    doc, _report = spm.convert(str(src))
    branches = next(n for n in doc["graph"]["nodes"] if n["type"] == "branches")
    branch_meta = next(g for g in doc["source"]["spm"]["generators"].values()
                       if g.get("node") == branches["id"])
    angle_b = branch_meta["bindings"]["angle"]
    assert angle_b["inv"] == {"op": "ang90", "factor": 1.0}
    assert branches["params"]["angle"] == pytest.approx(90.0 - math.degrees(0.5), abs=1e-3)

    # an unedited document patches cleanly: the recorded angle reproduces the original start angle
    out_same = tmp_path / "same.spm"
    rep_same = spm_write.patch(doc, out_same)
    assert not any(c["param"] == "angle" for c in rep_same["changed"])

    branches["params"]["angle"] = 30.0
    out = tmp_path / "patched.spm"
    report = spm_write.patch(doc, out)
    changed = {(c["node"], c["param"]): c for c in report["changed"]}
    assert (branches["id"], "angle") in changed
    expected = math.pi / 2.0 - math.radians(30.0)
    assert changed[(branches["id"], "angle")]["to"] == pytest.approx(expected, abs=1e-6)
    model = spm.load(out)
    gens = {g.name: g for g in model.generators.values()}
    assert spm.scalar(gens["Branches"], "Spine:Orientation:Start angle") == pytest.approx(expected, abs=1e-6)


def test_patch_ang90_converts_variance_to_radians(tmp_path):
    src = write_spm(tmp_path / "original.spm")
    doc = patch_doc(src)
    gens = doc["source"]["spm"]["generators"]
    gens[GUID_BRANCHES]["bindings"]["angle"] = {
        "prop": "Spine:Orientation:Start angle", "inv": {"op": "ang90", "factor": 1.0}, "was": 0.6}
    doc["graph"]["nodes"][1]["params"]["angle"] = {"value": 60.0, "variance": 5.0}
    out = tmp_path / "patched.spm"
    report = spm_write.patch(doc, out)
    changed = {(c["node"], c["param"]): c for c in report["changed"]}
    expected = math.pi / 2.0 - math.radians(60.0)
    assert changed[("boughs", "angle")]["to"] == pytest.approx(expected, abs=1e-8)
    model = spm.load(out)
    boughs = next(g for g in model.generators.values() if g.name == "Branches")
    assert spm.prop(boughs, "Spine:Orientation:Start angle")["variance"] == pytest.approx(
        math.radians(5.0), abs=1e-6)


# ---- guarded real-install round trip -------------------------------------------------------------------------------


@pytest.mark.skipif(not os.path.isfile(ST_SAMPLE), reason="SpeedTree Modeler install not present")
def test_patch_real_install_sample_roundtrip(tmp_path):
    src = tmp_path / "Palm_Desktop.spm"
    shutil.copyfile(ST_SAMPLE, src)
    try:
        doc, _report = spm.convert(str(src), out_dir=str(tmp_path / "converted"))
    except TypeError:
        doc, _report = spm.convert(str(src))

    mutated = None
    meta = doc.get("source", {}).get("spm") if isinstance(doc.get("source"), dict) else None
    if isinstance(meta, dict) and isinstance(meta.get("generators"), dict):
        nodes = {n["id"]: n for n in doc["graph"]["nodes"]}
        for _guid_key, gmeta in meta["generators"].items():
            if not isinstance(gmeta, dict) or gmeta.get("node") not in nodes:
                continue
            node = nodes[gmeta["node"]]
            bindings = gmeta.get("bindings")
            if not isinstance(bindings, dict):
                continue
            for ask_param, binding in bindings.items():
                if not isinstance(binding, dict) or not isinstance(binding.get("inv"), dict):
                    continue
                inv = binding["inv"]
                op, factor = inv.get("op"), inv.get("factor")
                was = binding.get("was")
                if op not in ("mul", "div") or isinstance(factor, bool) or not isinstance(factor, (int, float)) \
                        or factor == 0 or isinstance(was, bool) or not isinstance(was, (int, float)):
                    continue
                current = node.get("params", {}).get(ask_param)
                if isinstance(current, dict) and current.get("curve") is not None:
                    continue
                new_st = float(was) * 1.25 if abs(float(was)) > 0.05 else float(was) + 0.5
                new_ask = new_st / factor if op == "mul" else new_st * factor
                params = node.setdefault("params", {})
                if isinstance(current, dict):
                    params[ask_param] = {**current, "value": new_ask}
                else:
                    params[ask_param] = new_ask
                mutated = (gmeta.get("node"), ask_param)
                break
            if mutated is not None:
                break

    out = tmp_path / "patched.spm"
    report = spm_write.patch(doc, str(out))
    assert report["mode"] == "patch"
    source_model = spm.load(str(src))
    out_model = spm.load(str(out))
    assert len(out_model.generators) == len(source_model.generators)
    assert len(out_model.nodes) == len(source_model.nodes)
    if mutated is not None:
        assert any(c["node"] == mutated[0] and c["param"] == mutated[1] for c in report["changed"]), report
    else:
        assert report["changed"] == []


# ---- synthesize ----------------------------------------------------------------------------------------------------


def _generators_by_name(root: ET.Element) -> dict:
    return {g.findtext("Name"): g for g in root.find("Generators")}


def _links_pairs(root: ET.Element) -> list:
    gens = {g.findtext("GUID"): g.findtext("Name") for g in root.find("Generators")}
    return [(gens.get(link.findtext("SourceGUID")), gens.get(link.findtext("TargetGUID")))
            for link in root.findall("Links/Link")]


def test_synthesize_broadleaf_roundtrip(tmp_path):
    doc = api.new_project("broadleaf")
    out = tmp_path / "broadleaf.spm"
    report = spm_write.synthesize(doc, out)

    assert report["mode"] == "new"
    assert report["out"] == os.path.abspath(out)
    assert report["skipped"] == []
    assert any("experimental" in w for w in report["warnings"])
    assert any(g["node"] == "trunk" and g["type"] == "Branch" and g["name"] == "Trunk"
               for g in report["generators"])
    assert [g["type"] for g in report["generators"]] == ["Tree", "Branch", "Branch", "Branch", "Leaf Mesh"]
    assert [g["node"] for g in report["generators"]] == [None, "trunk", "boughs", "twigs", "leaves"]

    raw = open(out, "rb").read()
    assert raw[:2] == b"\x1f\x8b"
    text = gzip.decompress(raw).decode("utf-8")
    assert text.startswith('<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n')
    root = ET.fromstring(text)
    assert root.tag == "SpeedTree" and root.attrib["Version"] == "8"
    assert root.findtext("SceneUnitScale") == "6"
    assert root.find("TreeInfo") is not None
    gens = _generators_by_name(root)
    assert list(gens) == ["Tree", "Trunk", "boughs", "twigs", "leaves"]
    assert gens["Tree"].attrib["Type"] == "Tree" and gens["Tree"].findtext("Level") == "0"
    assert gens["Trunk"].attrib["Type"] == "Branch" and gens["Trunk"].findtext("Level") == "1"
    assert gens["boughs"].findtext("Level") == "2" and gens["twigs"].findtext("Level") == "3"
    assert gens["leaves"].attrib["Type"] == "Leaf Mesh" and gens["leaves"].findtext("Level") == "4"
    assert _links_pairs(root) == [("Tree", "Trunk"), ("Trunk", "boughs"), ("boughs", "twigs"),
                                  ("twigs", "leaves")]
    # material assets exist and are referenced from the generators
    mats = root.find("Assets").findall("Material_v8")
    assert len(mats) == 2 and [m.attrib["ID"] for m in mats] == ["1", "2"]
    assert any(m.attrib["Name"] == "bark" for m in mats) and any(m.attrib["Name"] == "leaves" for m in mats)
    leaf_mat_id = next(m.attrib["ID"] for m in mats if m.attrib["Name"] == "leaves")
    assert _find_prop_xml(root, "leaves", "Leaves:Type:0:Material").findtext("Value") == leaf_mat_id
    # spline vs plain property kinds match the real samples
    length = _find_prop_xml(root, "Trunk", "Spine:Length:Absolute")
    assert length.tag == "SplineProperty" and length.find("CompoundParentSpline") is not None
    assert _find_prop_xml(root, "Trunk", "Generation:Mode").tag == "Property"
    # GUIDs are unique
    guids = [g.findtext("GUID") for g in root.find("Generators")]
    assert len(set(guids)) == len(guids)

    # reading the synthesized file back with the public loader and converter
    model = spm.load(out)
    gens_model = {g.name: g for g in model.generators.values()}
    assert gens_model["Tree"].level == 0 and gens_model["Trunk"].level == 1
    assert model.root_name == "Tree"
    tree_guid = gens_model["Tree"].guid
    assert model.parent_of[gens_model["Trunk"].guid] == tree_guid
    assert model.parent_of[gens_model["boughs"].guid] == gens_model["Trunk"].guid
    assert model.parent_of[gens_model["leaves"].guid] == gens_model["twigs"].guid
    assert spm.scalar(gens_model["Trunk"], "Spine:Length:Absolute") == pytest.approx(7.5 / 0.3048, rel=1e-5)

    converted, _conv_report = spm.convert(out)
    check = api.validate(converted)
    assert check["ok"], check["errors"]
    result = api.build(converted)
    assert result.lods and result.lods[0].triangles > 0
    trunk_out = next(n for n in converted["graph"]["nodes"] if n["type"] == "trunk")
    length_out = trunk_out["params"]["length"]
    length_val = length_out["value"] if isinstance(length_out, dict) else length_out
    assert length_val == pytest.approx(7.5, abs=0.01)
    assert trunk_out["params"]["base_radius"] == pytest.approx(0.28, abs=0.005)
    assert trunk_out["params"]["tip_radius_ratio"] == pytest.approx(0.15, abs=0.01)


def test_synthesize_is_deterministic(tmp_path):
    doc = api.new_project("broadleaf")
    out1, out2 = tmp_path / "a.spm", tmp_path / "b.spm"
    spm_write.synthesize(doc, out1)
    spm_write.synthesize(copy.deepcopy(doc), out2)
    assert open(out1, "rb").read() == open(out2, "rb").read()


def test_synthesize_lsystem_preset_reports_skipped(tmp_path):
    doc = api.new_project("fern")
    out = tmp_path / "fern.spm"
    report = spm_write.synthesize(doc, out)
    assert report["mode"] == "new"
    skipped = {(s["node"], s["type"]) for s in report["skipped"]}
    assert ("lsys", "lsystem") in skipped
    assert any("lsystem" in w for w in report["warnings"])
    assert any("experimental" in w for w in report["warnings"])
    assert [g["type"] for g in report["generators"]] == ["Tree"]
    model = spm.load(out)
    assert list(model.generators.values())[0].type == "Tree"
    converted, _report = spm.convert(out)
    assert api.validate(converted)["ok"]


def test_synthesize_frond_and_foliage_types(tmp_path):
    doc = api.new_project("grass_tuft")
    out = tmp_path / "grass.spm"
    report = spm_write.synthesize(doc, out)
    types = [g["type"] for g in report["generators"]]
    assert types == ["Tree", "Branch", "Frond"]
    root = ET.fromstring(gzip.decompress(open(out, "rb").read()).decode("utf-8"))
    gens = _generators_by_name(root)
    assert gens["Trunk"].attrib["Type"] == "Branch"
    assert gens["fronds"].attrib["Type"] == "Frond"
    assert _find_prop_xml(root, "fronds", "Material:Frond:0:Material") is not None
    assert _links_pairs(root) == [("Tree", "Trunk"), ("Trunk", "fronds")]
    model = spm.load(out)
    assert len(model.generators) == 3
    converted, _report = spm.convert(out)
    assert api.validate(converted)["ok"]


def test_synthesize_cap_knots_fins_decals(tmp_path):
    from treegen.nodes.base import REGISTRY

    def node(nid, ntype, **params):
        return {"id": nid, "type": ntype, "params": REGISTRY[ntype].full_params(params)}

    doc = api.new_project("broadleaf")
    nodes = doc["graph"]["nodes"]
    nodes += [
        node("cap", "cap", select="level_0", size=1.0, height=0.8),
        node("knots", "knots", select="level_0", count=3),
        node("fins", "fins", select="level_1", count=4),
        node("decals", "decals", select="level_1", count=2),
    ]
    edges = doc["graph"]["edges"]
    edges += [
        {"from": "trunk.skeleton", "to": "cap.skeleton"},
        {"from": "bark_mat.material", "to": "cap.material"},
        {"from": "cap.mesh", "to": "out.meshes"},
        {"from": "trunk.skeleton", "to": "knots.skeleton"},
        {"from": "bark_mat.material", "to": "knots.material"},
        {"from": "knots.mesh", "to": "out.meshes"},
        {"from": "twigs.skeleton", "to": "fins.skeleton"},
        {"from": "leaves.foliage", "to": "fins.foliage"},
        {"from": "twigs.skeleton", "to": "decals.skeleton"},
        {"from": "fins.foliage", "to": "decals.foliage"},
        {"from": "decals.foliage", "to": "foliage.foliage"},
    ]
    # replace the old leaves -> foliage edge with the chained tail above
    edges[:] = [e for e in edges if e != {"from": "leaves.foliage", "to": "foliage.foliage"}]
    check = api.validate(doc)
    assert check["ok"], check["errors"]

    out = tmp_path / "decorated.spm"
    report = spm_write.synthesize(doc, out)
    types = [g["type"] for g in report["generators"]]
    for expected in ("Cap", "Knot", "Fin", "Decal", "Leaf Mesh"):
        assert expected in types
    root = ET.fromstring(gzip.decompress(open(out, "rb").read()).decode("utf-8"))
    gens = _generators_by_name(root)
    assert gens["cap"].findtext("Level") == "2"  # parent Trunk (level 1) + 1
    assert gens["knots"].findtext("Level") == "2"
    assert gens["fins"].findtext("Level") == "3"  # select level_1 = boughs (level 2) + 1
    assert gens["decals"].findtext("Level") == "3"
    model = spm.load(out)
    assert len(model.generators) == len(list(root.find("Generators")))
    converted, _report = spm.convert(out)
    assert api.validate(converted)["ok"]


# ---- write() dispatcher --------------------------------------------------------------------------------------------


def test_write_selects_patch_or_synthesize(tmp_path):
    src = write_spm(tmp_path / "original.spm")
    doc = patch_doc(src)

    out_patch = tmp_path / "patched.spm"
    report = spm_write.write(doc, out_patch, write_back=True)
    assert report["mode"] == "patch"
    assert spm.load(out_patch).root_name == "Tree"

    out_explicit = tmp_path / "patched2.spm"
    report = spm_write.write(doc, out_explicit, original=src)
    assert report["mode"] == "patch"
    assert report["changed"]

    out_new = tmp_path / "new.spm"
    report = spm_write.write(api.new_project("broadleaf"), out_new)
    assert report["mode"] == "new"
    assert spm.load(out_new).root_name == "Tree"

    # write back onto the original path: allowed when write_back is requested (allow_overwrite None), refused when
    # explicitly disabled
    copy_path = tmp_path / "copy.spm"
    shutil.copyfile(src, copy_path)
    doc_copy = patch_doc(copy_path)
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.write(doc_copy, copy_path, write_back=True, allow_overwrite=False)
    report = spm_write.write(doc_copy, copy_path, write_back=True)
    assert report["mode"] == "patch"
    assert spm.load(copy_path).root_name == "Tree"

    # write_back with a missing source raises instead of synthesizing quietly
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.write({"format": "treegen", "schema_version": 1, "graph": {"nodes": [], "edges": []}},
                        tmp_path / "x.spm", write_back=True)
    bad_doc = patch_doc(str(tmp_path / "gone.spm"))
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.write(bad_doc, tmp_path / "y.spm", write_back=True)


def test_synthesize_rejects_bad_documents(tmp_path):
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.synthesize("not a document", tmp_path / "a.spm")
    doc = api.new_project("broadleaf")
    doc["graph"]["nodes"] = [n for n in doc["graph"]["nodes"] if n["type"] != "tree_output"]
    with pytest.raises(spm_write.SpmWriteError):
        spm_write.synthesize(doc, tmp_path / "b.spm")
    assert not os.path.exists(tmp_path / "b.spm")
