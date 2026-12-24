"""How a tree answers the wind (tree_output, group "wind"): metadata, defaults, and what it must not change."""

import re
from pathlib import Path

from treegen import api, presets
from treegen.nodes import REGISTRY
from treegen.nodes.base import UNITS, unit_of
from treegen.nodes.output import WIND_PROFILE
from treegen.server import impostor_key


def _doc(**wind):
    doc = presets.bush()
    out = next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")
    out["params"].update(wind)
    return doc


def test_profile_is_exported_and_defaults_to_the_numbers_the_engines_always_used():
    p = api.build(_doc()).metadata["wind"]["profile"]
    assert (p["sway_deg"], p["branch_deg"], p["flutter_m"], p["branch_hz"]) == (3.0, 12.0, 0.03, 0.6)
    assert set(p) == set(WIND_PROFILE)
    assert api.build(_doc(wind_sway=9.5)).metadata["wind"]["profile"]["sway_deg"] == 9.5
    assert api.build(_doc(wind_data=False)).metadata["wind"] is None


def test_the_wind_changes_neither_the_mesh_nor_the_impostor():
    a, b = _doc(), _doc(wind_sway=20, wind_twist=0.1)
    ma, mb = (api.build(d).lods[0].meshes for d in (a, b))
    assert all((x.positions == y.positions).all() for x, y in zip(ma, mb))
    assert impostor_key(a, ".") == impostor_key(b, ".")


def test_units_name_params_that_exist():
    names = {p.name for s in REGISTRY.values() for p in s.params}
    full = {f"{t}.{p.name}" for t, s in REGISTRY.items() for p in s.params}
    assert not [u for u in UNITS if u not in names | full]
    trunk = REGISTRY["trunk"]
    assert unit_of("trunk", trunk.param("length")) == "m" and unit_of("trunk", trunk.param("lean_angle")) == "°"


ENGINE = Path(__file__).resolve().parent.parent / "engine"


def test_every_engine_port_reads_the_whole_profile():
    """The three importers name each key of the profile, and the shader beside them declares the property it sets."""
    unity = r'\("(_\w+)", "(\w+)"\)'
    ports = [
        ("unity/Editor/AskrTreeSetup.cs", unity, "unity/Shaders/AskrVegetation.shader"),
        ("unity/Editor/AskrTreeSetup.cs", unity, "unity/Shaders/Graph/Vegetation.shadergraph"),
        ("unreal/askr_build_materials.py", r'"(\w+)": "(\w+_(?:deg|hz|m)|branch_independence)"', "unreal/AskrVegetation.ush"),
    ]
    for importer, pattern, shader in ports:
        pairs = {k: p for p, k in re.findall(pattern, (ENGINE / importer).read_text("utf-8")) if k in WIND_PROFILE}
        assert set(pairs) == set(WIND_PROFILE), importer
        source = (ENGINE / shader).read_text("utf-8")
        assert not [p for p in pairs.values() if p not in source], shader
    addon = ENGINE / "godot" / "addons" / "askrgarden"
    pairs = dict(re.findall(r'"(\w+)": "(\w+)"', (addon / "askr_builder.gd").read_text("utf-8")))
    body = (addon / "askr_vegetation_body.gdshaderinc").read_text("utf-8")
    assert not [k for k in WIND_PROFILE if f"uniform float {pairs[k]} " not in body]
