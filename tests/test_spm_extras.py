"""What a SpeedTree file says besides its shape: seasons, wind, LODs and capsules. And fronds turned to meet their leaves."""

import base64
import struct

import numpy as np
import pytest

from treegen import api, bundle, graph, project, spm, spm_draw

from .test_spm import _embedded_mesh_xml, _map_xml, _png_bytes
from .test_spm_saved import FT, _generator, _node, _spline

ALWAYS, SUMMER, AUTUMN = ((0, 1), (1, 1)), ((0, 1), (0.5, 1), (0.55, 0), (1, 0)), ((0, 0), (0.5, 0), (0.6, 1), (1, 1))


def _prop(name, value):
    return f"<Property><Name>{name}</Name><Value>{value}</Value></Property>"


def _material(mid, name, year):
    points = "".join(f"<ControlPoint><X>{x}</X><Y>{y}</Y></ControlPoint>" for x, y in year)
    return (f'<Material_v8 ID="{mid}" Name="{name}"><TwoSided>true</TwoSided><SeasonCurve>{points}</SeasonCurve>'
            + _map_xml("Color", f"{name}.png") + "</Material_v8>")


def _write(path, gens, up, nodes, assets="", more=""):
    links = "".join(f"<Link><SourceGUID>{a}</SourceGUID><TargetGUID>{b}</TargetGUID></Link>" for b, a in up.items())
    path.write_text(f'<SpeedTree Version="10">{more}<Assets>{assets}</Assets><Generators>{"".join(gens)}</Generators><Links>'
                    f"{links}</Links><Nodes>{''.join(nodes)}</Nodes></SpeedTree>", encoding="utf-8")
    return path


@pytest.fixture
def yearly(tmp_path):
    """A trunk with leaves of two materials that follow each other in the year, and settings for wind, LODs, capsules."""
    for name in ("Green", "Gold"):
        (tmp_path / f"{name}.png").write_bytes(_png_bytes())
    lod = "".join(_spline(f"Dynamic LOD:{k}", 1, profile=((0, 1), (1, v))) for k, v in (("Branches", 1), ("Leaves", 0.5)))
    gens = [_generator("G0", "Tree", "Tree", 0, _prop("Dynamic LOD:Enabled", "true") + _prop("Dynamic LOD:Number", 3) + lod),
            _generator("G1", "Branch", "Trunk", 1, _spline("Spine:Length:Absolute", 30) + _spline("Skin:Radius:Absolute", 1)),
            _generator("G2", "Leaf Mesh", "Leaves", 2, _spline("Leaves:Size", 1) + _spline("Season:Drop time", 0.75, 0.2)
                       + _prop("Leaves:Type:0:Material", 1) + _prop("Leaves:Type:1:Material", 2))]
    nodes = [_node("T", "G0", "", "Tree", "Tree", (0, 0, 0), skin=False), _node("A", "G1", "T", "Branch", "Trunk", (0, 0, 0))]
    nodes += [_node(f"L{i}", "G2", "A", "Leaf Mesh", "Leaves", (1, 0, 10 + i)) for i in range(4)]
    more = ("<Fan><Properties>" + _prop("SDK Shared Motion:Bend", 30) + _prop("SDK Shared Motion:Speed", 0.5)
            + _prop("SDK Branch Motion:Level 1:Enabled", "false") + _prop("SDK Branch Motion:Level 1:Bend", 5)
            + "</Properties></Fan><CoreCollisionObjects><Capsule><Position X='0' Y='0' Z='0'/><Position2 X='0' Y='-1' Z='10'/>"
            "<Radius>2</Radius></Capsule></CoreCollisionObjects><View><m_sTimelineData.m_fSeason>0.3</m_sTimelineData.m_fSeason>"
            "</View>")
    return _write(tmp_path / "yearly.spm", gens, {"G1": "G0", "G2": "G1"}, nodes,
                  _material(1, "Green", SUMMER) + _material(2, "Gold", AUTUMN), more)


def _params(doc, kind):
    return [n["params"] for n in doc["graph"]["nodes"] if n["type"] == kind]


def test_other_seasons_take_the_material_of_their_time(yearly, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    doc, _ = spm.convert(yearly, out_dir=str(out))
    looks = next(p["seasons"] for p in _params(doc, "pbr_material") if p.get("seasons"))
    assert set(looks) == {"autumn", "winter"}  # spring and summer look like the saved season
    assert looks["autumn"]["base_color"]["path"].endswith("Gold.png") and (out / looks["autumn"]["base_color"]["path"]).is_file()
    assert looks["autumn"]["keep"] == pytest.approx((0.95 - 0.666) / 0.4, abs=1e-3) and looks["winter"]["keep"] == 0
    assert api.validate(doc)["ok"], api.validate(doc)["errors"]


def test_a_material_seen_all_year_has_no_other_picture(tmp_path):
    (tmp_path / "Green.png").write_bytes(_png_bytes())
    gens = [_generator("G0", "Tree", "Tree", 0, ""), _generator("G1", "Branch", "Trunk", 1, _spline("Spine:Length:Absolute", 30)),
            _generator("G2", "Leaf Mesh", "Leaves", 2, _spline("Leaves:Size", 1) + _prop("Leaves:Type:0:Material", 1))]
    nodes = [_node("T", "G0", "", "Tree", "Tree", (0, 0, 0), skin=False), _node("A", "G1", "T", "Branch", "Trunk", (0, 0, 0)),
             _node("L", "G2", "A", "Leaf Mesh", "Leaves", (1, 0, 10))]
    doc, _ = spm.convert(_write(tmp_path / "a.spm", gens, {"G1": "G0", "G2": "G1"}, nodes, _material(1, "Green", ALWAYS)),
                         out_dir=str(tmp_path))
    assert not any(p.get("seasons") for p in _params(doc, "pbr_material"))


def test_season_pictures_travel_in_a_bundle(yearly, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    doc, _ = spm.convert(yearly, out_dir=str(out))
    project.save(doc, str(out / "yearly.askrgarden"))
    packed = bundle.pack(str(out / "yearly.askrgarden"))
    import zipfile

    assert any(n.endswith("Gold.png") for n in zipfile.ZipFile(packed).namelist())


def test_wind_lods_and_capsules_of_the_file(yearly):
    doc, _ = spm.convert(yearly)
    p = _params(doc, "tree_output")[0]
    assert p["wind_sway"] == 30.0 and p["wind_sway_speed"] == 0.5 and p["wind_branch"] == 0.0  # level 1 is switched off
    assert p["lods"] == [1.0, 0.8, 0.6]  # one stem that stays and four leaves that halve
    assert np.allclose(p["collision_saved"], [np.array([0, 0, 0, 0, 10, 1, 2]) * FT], atol=1e-3)
    assert api.build(doc).metadata["collision_capsules"] == [
        {"stem": 0, "a": [0.0, 0.0, 0.0], "b": [0.0, 3.048, 0.3048], "radius": 0.6096}]


def _frond_file(path, places):
    """A bare stem on a trunk, with one frond along it and leaves on the five anchors of its card."""
    corners = [((-0.4, 0, 0), (0, 0), (0, 0, 1)), ((0.4, 0, 0), (1, 0), (0, 0, 1)), ((0.4, 1, 0), (1, 1), (0, 0, 1)),
               ((-0.4, 1, 0), (0, 1), (0, 0, 1))]
    spots = b"".join(struct.pack("<i7f2i", 0, 0, a, b, 0, a, b, 0, 1, 0)
                     for a, b in ((0.1, 0.1), (0.5, 0.4), (0.2, 0.2), (0.1, 0.5), (0.3, 0.6)))
    card = (_embedded_mesh_xml("10", "A", "1", corners, [0, 1, 2, 0, 2, 3]).replace('NumAnchors="0"', 'NumAnchors="5"')
            .replace("<Anchors></Anchors>", f"<Anchors>{base64.b64encode(spots).decode()}</Anchors>"))
    assets = ('<Material_v8 ID="1" Name="M1"><TwoSided>true</TwoSided><CutoutMeshID>10</CutoutMeshID></Material_v8>' + card)
    gens = [_generator("G0", "Tree", "Tree", 0, ""),
            _generator("G1", "Branch", "Trunk", 1, _spline("Spine:Length:Absolute", 30) + _spline("Skin:Radius:Absolute", 1)),
            _generator("G2", "Branch", "Bare", 2, _spline("Spine:Length:Absolute", 10) + _prop("Skin:Type", 3)),
            _generator("G3", "Frond", "Frond", 3, _prop("Material:Frond:0:Material", 1) + _prop("Material:Frond:0:Mesh", -10)
                       + _spline("Shape:Fold", 0.3)),
            _generator("G4", "Leaf Mesh", "Kids", 4, _spline("Leaves:Size", 1) + _prop("Generation:Anchors", 1))]
    nodes = [_node("T", "G0", "", "Tree", "Tree", (0, 0, 0), skin=False), _node("A", "G1", "T", "Branch", "Trunk", (0, 0, 0)),
             _node("B", "G2", "A", "Branch", "Bare", (1, 0, 10)), _node("F", "G3", "B", "Frond", "Frond", (1, 0, 10))]
    nodes += [_node(f"K{i}", "G4", "F", "Leaf Mesh", "Kids", tuple(round(float(v), 6) for v in p)) for i, p in enumerate(places)]
    return _write(path, gens, {"G1": "G0", "G2": "G1", "G3": "G2", "G4": "G3"}, nodes, assets)


def _kids(doc, folder):
    out, _ = graph.evaluate(project.migrate(doc), base_dir=str(folder))
    return out["kids"]["foliage"].positions


@pytest.mark.parametrize("flip", [1.0, -1.0])
def test_a_frond_turns_to_meet_its_leaves(tmp_path, flip):
    some = np.array([[3 + i, 0.5 * i, 10 + i] for i in range(5)], float)
    doc, _ = spm.convert(_frond_file(tmp_path / "a.spm", some), out_dir=str(tmp_path))
    ours = _kids(doc, tmp_path)
    base = np.array([1, 10, 0]) * FT
    a = np.radians(40)
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    want = ((ours - base) * [1, 1, flip]) @ turn.T + base
    doc, _ = spm.convert(_frond_file(tmp_path / "b.spm", want[:, [0, 2, 1]] * [1, -1, 1] / FT), out_dir=str(tmp_path))
    assert np.linalg.norm(_kids(doc, tmp_path) - want, axis=1).max() < 0.05


def test_draws_repeat_and_depend_on_the_part():
    a, b = spm_draw.Draws(747150336, 5, 4), spm_draw.Draws(747150336, 5, 4)
    assert [a.part_seed(i) for i in range(4)] == [b.part_seed(i) for i in range(4)]
    assert len({a.part_seed(i) for i in range(4)}) == 4
