"""Imported SpeedTree instances keep their saved places: parsing, placement and growth."""

import base64
import struct

import numpy as np
import pytest

from treegen import api, graph, project, spm, spm_write

from .test_spm import _embedded_mesh_xml

FT = spm.DEFAULT_SCALE


def _spline(name, value, variance=0.0, along_parent=(), profile=()):
    def points(pts):
        return "".join(f"<ControlPoint><X>{x}</X><Y>{y}</Y></ControlPoint>" for x, y in pts)

    curves = "".join(f"<Spline>{points(c)}</Spline>" for c in along_parent)
    return (f"<SplineProperty><Name>{name}</Name><Value>{value}</Value><Variance>{variance}</Variance>"
            f"<CompoundParentSpline>{curves}</CompoundParentSpline><ProfileSpline>{points(profile)}</ProfileSpline>"
            "</SplineProperty>")


def _generator(guid, kind, name, level, props):
    return (f"<Generator><GUID>{guid}</GUID><Type>{kind}</Type><Name>{name}</Name><Level>{level}</Level>"
            f"<Properties>{props}</Properties></Generator>")


def _node(guid, gen, parent, kind, name, pos, skin=True, valid=True):
    return (f"<Node><GUID>{guid}</GUID><GeneratorGUID>{gen}</GeneratorGUID><ParentGUID>{parent}</ParentGUID>"
            f"<Type>{kind}</Type><Name>{name}_node_(X:{pos[0]}, Y:{pos[1]}, Z:{pos[2]})</Name><Hidden>false</Hidden>"
            f"<Extra><m_bHasSkin>{str(skin).lower()}</m_bHasSkin>"
            f"<m_bValidPosition>{str(valid).lower()}</m_bValidPosition></Extra></Node>")


@pytest.fixture
def tree(tmp_path):
    """A 30 ft trunk, three limbs (one never placed), twigs on the first limb and leaves on a twig."""
    gens = [
        _generator("G0", "Tree", "Tree", 0, ""),
        _generator("G1", "Branch", "Trunk", 1, _spline("Spine:Length:Absolute", 30)
                   + _spline("Skin:Radius:Absolute", 1, profile=((0, 1), (0.5, 0.4), (1, 0.2)))),
        _generator("G2", "Branch", "Limbs", 2, _spline("Spine:Length:+ % of parent", 0.5, 0.1,
                                                       along_parent=[((0, 1), (1, 0.5))])
                   + _spline("Spine:Orientation:Start angle", 0.5, along_parent=[((0, 1), (1, 0.2))])
                   + _spline("Skin:Radius:+ % of parent", 0.5)),
        _generator("G3", "Branch", "Twigs", 3, _spline("Spine:Length:Absolute", 4)
                   + _spline("Skin:Radius:Absolute", 0.05) + _spline("Skin:Radius:+ % of parent", 0)
                   + _spline("Spine:Orientation:Start angle", 0.25)),
        _generator("G4", "Leaf Mesh", "Leaves", 4, _spline("Leaves:Size", 1)),
    ]
    nodes = [
        _node("T", "G0", "", "Tree", "Tree", (0, 0, 0), skin=False),
        _node("A", "G1", "T", "Branch", "Trunk", (0, 0, 0)),
        _node("B1", "G2", "A", "Branch", "Limbs", (0.3, 0, 15)),
        _node("B2", "G2", "A", "Branch", "Limbs", (-0.3, 0, 27)),
        _node("B3", "G2", "A", "Branch", "Limbs", (0, 0, 0)),
        _node("C1", "G3", "B1", "Branch", "Twigs", (4, 0, 16)),
        _node("C2", "G3", "B1", "Branch", "Twigs", (8, 0, 18)),
        _node("L1", "G4", "C2", "Leaf Mesh", "Leaves", (8, 1, 18.5)),
        _node("L2", "G4", "C2", "Leaf Mesh", "Leaves", (8, 2, 19)),
        _node("L3", "G4", "C2", "Leaf Mesh", "Leaves", (8, 3, 19), valid=False),
    ]
    links = "".join(f"<Link><SourceGUID>G{i}</SourceGUID><TargetGUID>G{i + 1}</TargetGUID></Link>" for i in range(4))
    path = tmp_path / "tree.spm"
    path.write_text('<SpeedTree Version="10"><Generators>' + "".join(gens) + "</Generators><Links>" + links
                    + "</Links><Nodes>" + "".join(nodes) + "</Nodes><View><m_sTimelineData.m_fSeason>0.4"
                    + "</m_sTimelineData.m_fSeason></View><Thumbnail>"
                    + base64.b64encode(b"\xff\xd8\xffpicture").decode() + "</Thumbnail></SpeedTree>", encoding="utf-8")
    return path


def _stems(doc, node_id):
    results, _ = graph.evaluate(project.migrate(doc))
    skel = next(v for v in results["radius"].values())
    return [s for s in skel.stems if s.node == node_id], results


def test_nodes_carry_position_and_state(tree):
    model = spm.load(tree)
    by = {n.guid: n for n in model.nodes}
    assert by["B1"].position == (0.3, 0.0, 15.0) and by["B1"].visible
    assert not by["T"].visible and not by["L3"].visible
    assert model.season == pytest.approx(0.4)


def test_import_keeps_saved_places(tree):
    doc, _ = spm.convert(tree)
    assert api.validate(doc)["ok"], api.validate(doc)["errors"]
    limbs, results = _stems(doc, "limbs")
    assert len(limbs) == 2  # the one still at the origin was never placed
    assert np.allclose(limbs[0].points[0], np.array([0.3, 15, 0]) * FT, atol=1e-3)
    twigs, _ = _stems(doc, "twigs")
    gaps = [np.linalg.norm(limbs[0].points - t.points[0], axis=1).min() for t in twigs]
    assert max(gaps) < 0.25  # the limb passes by what it carries
    leaves = results["leaves"]["foliage"]
    assert np.allclose(leaves.positions, np.array([[8, 18.5, -1], [8, 19, -2]]) * FT, atol=1e-3)


def test_import_follows_the_file_for_length_angle_and_radius(tree):
    doc, _ = spm.convert(tree)
    p = {n["id"]: n["params"] for n in doc["graph"]["nodes"]}
    assert p["limbs"]["angle"] == {"value": 90.0, "curve": [[0.0, 1.0], [1.0, 0.2]], "domain": "along_parent"}
    assert p["limbs"]["length_of_parent"]["value"] == 0.5
    assert p["limbs"]["length_of_parent"]["curve"] == [[0.0, 1.0], [1.0, 0.5]]
    assert p["twigs"]["radius"] == pytest.approx(0.05 * FT, abs=1e-4) and p["twigs"]["radius_ratio"] == 0.0
    assert p["trunk"]["radius_profile"] == [[0.0, 1.0], [0.5, 0.4], [1.0, 0.2]]
    assert p["radius"]["method"] == "keep"
    trunk, _ = _stems(doc, "trunk")
    assert trunk[0].radii[0] == pytest.approx(FT, rel=0.01)
    assert trunk[0].radii[len(trunk[0].radii) // 2] == pytest.approx(0.4 * FT, rel=0.1)
    limbs, _ = _stems(doc, "limbs")
    assert limbs[1].length == pytest.approx(30 * FT * 0.5 * 0.55, rel=0.35)  # nothing on it: grown by its rules


@pytest.mark.parametrize("spread, together", [(0, True), (0.5, False)])
def test_stems_of_an_interval_step_share_their_place(tree, spread, together):
    """Two stems of one step meet the bark at different heights and one was never placed: without Spread they still read
    the curves along the parent at one place, and the one at the origin does not count."""
    text = tree.read_text(encoding="utf-8").replace(
        "<Properties>" + _spline("Spine:Length:+ % of parent", 0.5, 0.1, along_parent=[((0, 1), (1, 0.5))]),
        "<Properties>" + "".join(_spline("Generation:" + k, v) for k, v in (
            ("Mode", 6), ("Interval:Count", 3), ("Interval:Spread", spread)))
        + "<Property><Name>Skin:Welding:Enabled</Name><Value>true</Value></Property>"
        + _spline("Spine:Length:+ % of parent", 0.5, 0.1, along_parent=[((0, 1), (1, 0.5))]))
    tree.write_text(text, encoding="utf-8")
    seen = {}
    amount = spm._Conversion._amount

    def spy(self, gen, name, where, *rest, **more):
        node = more.get("node") or (rest[1] if len(rest) > 1 else None)
        if name == "Spine:Orientation:Start angle" and node is not None and node.guid in ("B1", "B2"):
            seen[node.guid] = where[0]
        return amount(self, gen, name, where, *rest, **more)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(spm._Conversion, "_amount", spy)
        spm.convert(tree)
    assert 0.7 < seen["B1"] < 0.85 if together else seen["B2"] - seen["B1"] > 0.3
    assert (seen["B1"] == seen["B2"]) == together


def test_stems_edited_by_hand_keep_their_change(tree):
    """SpeedTree writes what was changed on one instance as the bits of a float, listed apart from what it is for."""
    before, _ = _stems(spm.convert(tree)[0], "limbs")
    edits = ('<Edits><Edit offset="-1124744561" /><Edit offset="1034147593" /></Edits><Indices><rotation index="0" />'
             '<derived which_name="Spine:Orientation:Start angle" index="1" /><derived which_name="Lost" index="7" /></Indices>')
    head, rest = tree.read_text(encoding="utf-8").split("<GUID>B2</GUID>", 1)
    tree.write_text(head + "<GUID>B2</GUID>" + rest.replace("<Extra>", "<Extra>" + edits, 1), encoding="utf-8")
    node = {n.guid: n for n in spm.load(tree).nodes}["B2"]
    assert node.turned == pytest.approx(-0.03) and node.edits == {"Spine:Orientation:Start angle": pytest.approx(0.08)}
    after, _ = _stems(spm.convert(tree)[0], "limbs")

    def start(s):
        d = s.points[1] - s.points[0]
        return np.degrees(np.arccos(d[1] / np.linalg.norm(d)))

    assert start(after[0]) == pytest.approx(start(before[0]), abs=0.1)
    assert start(after[1]) - start(before[1]) == pytest.approx(0.08 * 180, abs=3)


def test_saved_import_is_deterministic(tree):
    a, b = (project.dumps(spm.convert(tree)[0]) for _ in "ab")
    assert a == b


def test_bad_saved_rows_are_skipped_with_a_warning(tree):
    doc, _ = spm.convert(tree)
    for n in doc["graph"]["nodes"]:
        if n["id"] == "limbs":
            n["params"]["saved"] += [[9, 0, 0, 0], [0, 1, 2], ["x"], [0, float("nan"), 0, 0]]
    limbs, _ = _stems(doc, "limbs")
    assert len(limbs) == 2
    warnings = api.build(doc, lods=[0], impostor=False).warnings
    assert any("4 saved positions were skipped" in str(w) for w in warnings), warnings


def test_written_file_reads_back_with_the_same_curves(tmp_path):
    doc = project.migrate(spm.convert(_curved(tmp_path))[0])
    out = tmp_path / "out.spm"
    spm_write.synthesize(doc, out)
    limb = next(g for g in spm.load(out).generators.values() if spm.scalar(g, "Skin:Radius:+ % of parent") == 0.5)
    assert spm.scalar(limb, "Spine:Orientation:Start angle") == pytest.approx(0.5)
    assert spm._curves(limb, "Spine:Orientation:Start angle")[0] == [(0.0, 1.0), (1.0, pytest.approx(0.2))]


def _curved(tmp_path):
    path = tmp_path / "in.spm"
    path.write_text('<SpeedTree Version="10"><Generators>' + _generator("G0", "Tree", "Tree", 0, "")
                    + _generator("G1", "Branch", "Trunk", 1, _spline("Spine:Length:Absolute", 30))
                    + _generator("G2", "Branch", "Limbs", 2, _spline(
                        "Spine:Orientation:Start angle", 0.5, along_parent=[((0, 1), (1, 0.2))])
                        + _spline("Generation:First", 0.2) + _spline("Generation:Last", 0.8)
                        + _spline("Skin:Radius:+ % of parent", 0.5))
                    + "</Generators><Links><Link><SourceGUID>G0</SourceGUID><TargetGUID>G1</TargetGUID></Link>"
                    "<Link><SourceGUID>G1</SourceGUID><TargetGUID>G2</TargetGUID></Link></Links></SpeedTree>",
                    encoding="utf-8")
    return path


def _carriers(tmp_path):
    """A trunk with leaves that carry leaves. Two cards share the carriers evenly and only the first has anchors (two of
    kind 1). C1 and C2 carry leaves on them, C3 and C4 do not. A third generator stands on a carrier without anchors.
    Limb B1 is capped, B2 is not, and one knot stands on the trunk."""
    def material(mid, mesh):
        return (f'<Material_v8 ID="{mid}" Name="M{mid}"><TwoSided>true</TwoSided>'
                f"<CutoutMeshID>{mesh}</CutoutMeshID></Material_v8>")

    corners = [((-0.5, 0, 0), (0, 0), (0, 0, 1)), ((0.5, 0, 0), (1, 0), (0, 0, 1)), ((0, 1, 0), (0.5, 1), (0, 0, 1))]
    plain = _embedded_mesh_xml("20", "B", "2", corners, [0, 1, 2])
    spots = b"".join(struct.pack("<i7f2i", 0, 0, 0.3, 0.3, 0, 0.2, 0.2, 0, kind, 0) for kind in (1, 1, 2))
    rich = (_embedded_mesh_xml("10", "A", "1", corners, [0, 1, 2]).replace('NumAnchors="0"', 'NumAnchors="3"')
            .replace("<Anchors></Anchors>", f"<Anchors>{base64.b64encode(spots).decode()}</Anchors>"))

    def prop(name, value):
        return f"<Property><Name>{name}</Name><Value>{value}</Value></Property>"

    gens = [
        _generator("G0", "Tree", "Tree", 0, ""),
        _generator("G1", "Branch", "Trunk", 1, _spline("Spine:Length:Absolute", 30) + _spline("Skin:Radius:Absolute", 1)),
        _generator("G2", "Branch", "Limbs", 2, _spline("Spine:Length:Absolute", 10) + _spline("Skin:Radius:Absolute", 0.3)),
        _generator("G3", "Leaf Mesh", "Carrier", 3, _spline("Leaves:Size", 1) + prop("Leaves:Type:0:Material", 1)
                   + prop("Leaves:Type:0:Mesh", -10) + prop("Leaves:Type:1:Material", 2) + prop("Leaves:Type:1:Mesh", -10)),
        _generator("G4", "Leaf Mesh", "On anchors", 4, _spline("Leaves:Size", 1) + prop("Generation:Anchors", 1)),
        _generator("G5", "Leaf Mesh", "On the stem", 4, _spline("Leaves:Size", 1) + prop("Generation:Anchors", 0)),
        _generator("G6", "Cap", "Cap", 3, prop("Cap:Material:0:Material", 1) + _spline("Segments:Rings", 1)),
        _generator("G7", "Knot", "Knot", 2, ""),
    ]
    up = {"G1": "G0", "G2": "G1", "G3": "G2", "G4": "G3", "G5": "G3", "G6": "G2", "G7": "G1"}
    nodes = [_node("T", "G0", "", "Tree", "Tree", (0, 0, 0), skin=False), _node("A", "G1", "T", "Branch", "Trunk", (0, 0, 0)),
             _node("B1", "G2", "A", "Branch", "Limbs", (1, 0, 10)), _node("B2", "G2", "A", "Branch", "Limbs", (-1, 0, 20)),
             _node("P", "G6", "B1", "Cap", "Cap", (0, 0, 0)), _node("K", "G7", "A", "Knot", "Knot", (0, 1, 15))]
    for i in range(1, 5):
        nodes.append(_node(f"C{i}", "G3", "B1", "Leaf Mesh", "Carrier", (1 + i, 0, 10)))
    for i in (1, 2):
        nodes += [_node(f"D{i}{k}", "G4", f"C{i}", "Leaf Mesh", "On anchors", (1 + i, 0, 10.5 + k)) for k in (0, 1)]
    nodes += [_node("E3", "G5", "C3", "Leaf Mesh", "On the stem", (4, 0.5, 10)),
              _node("E0", "G5", "C4", "Leaf Mesh", "On the stem", (0, 0, 0))]  # never placed
    path = tmp_path / "carriers.spm"
    path.write_text('<SpeedTree Version="10"><Assets>' + material(1, 10) + material(2, 20) + rich + plain + "</Assets><Generators>"
                    + "".join(gens) + "</Generators><Links>"
                    + "".join(f"<Link><SourceGUID>{a}</SourceGUID><TargetGUID>{b}</TargetGUID></Link>" for b, a in up.items())
                    + "</Links><Nodes>" + "".join(nodes) + "</Nodes></SpeedTree>", encoding="utf-8")
    return path


def test_what_a_leaf_carries_tells_its_card(tmp_path):
    doc, report = spm.convert(_carriers(tmp_path), out_dir=str(tmp_path / "out"))
    leaves = {n["id"]: n["params"] for n in doc["graph"]["nodes"] if n["type"] == "leaves"}
    first, second = (p for k, p in leaves.items() if k.startswith("carrier"))
    x = lambda p: sorted(round(r[1] / FT) for r in p["saved"])  # noqa: E731
    assert (x(first), x(second)) == ([2, 3], [4, 5])  # the card with anchors is worn by the two that use them
    on = leaves["on_anchors"]
    assert on["placement"] == "on_leaves" and sorted(on["saved"]) == [[0, 0], [0, 1], [1, 0], [1, 1]]
    assert len(on["anchors"]) == 3  # every anchor of the mesh, because the file counts them all
    beside = leaves["on_the_stem"]  # off the anchors: where the file has it; the one left at the origin is not drawn
    assert beside["placement"] == "on_leaves" and [r[1:4] for r in beside["saved"]] == [
        pytest.approx([4 * FT, 10 * FT, -0.5 * FT], abs=1e-3)]
    assert report["skipped"] == []


def test_leaves_on_leaves_survive_without_an_output_folder(tmp_path):
    doc, report = spm.convert(_carriers(tmp_path))  # no meshes are written, so there are no anchors
    leaves = {n["id"]: n["params"] for n in doc["graph"]["nodes"] if n["type"] == "leaves"}
    assert leaves["on_anchors"]["placement"] == "saved" and len(leaves["on_anchors"]["saved"]) == 4
    assert report["skipped"] == []


def test_caps_and_knots_stay_on_their_own_stems(tmp_path):
    doc, _ = spm.convert(_carriers(tmp_path), out_dir=str(tmp_path / "out"))
    results, warnings = graph.evaluate(project.migrate(doc), base_dir=str(tmp_path / "out"))
    assert warnings == []
    by_id = {n["id"]: n["params"] for n in doc["graph"]["nodes"]}
    assert (by_id["cap"]["source_node"], by_id["cap"]["saved"], by_id["cap"]["rings"]) == ("limbs", [0], 1)
    cap = results["cap"]["mesh"]
    assert cap.triangle_count == by_id["cap"]["segments"]  # one cone, open below
    limb, *_ = [s for s in next(iter(results["radius"].values())).stems if s.node == "limbs"]
    assert np.linalg.norm(cap.positions - limb.points[-1], axis=1).max() < 1.5 * FT
    knot = results["knot"]["mesh"].positions
    assert np.linalg.norm(knot.mean(0) - np.array([0, 15, -1]) * FT) < 1.0 * FT
