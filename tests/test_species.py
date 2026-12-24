"""The species library (treegen/species.py): every species validates, builds, has about its researched height and
is deterministic; the presets and their categories cover it; samples/library matches the code.

A representative subset is built by default (one or more per category, ~30 s). Set TREEGEN_FULL_SPECIES=1 to build
all species (~60 s more).
"""

from __future__ import annotations

import os
import re

import pytest

from treegen import api, presets, project, species

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIBRARY = os.path.join(ROOT, "samples", "library")
FULL = os.environ.get("TREEGEN_FULL_SPECIES") == "1"
SUBSET = ("baobab", "yellow_ipe", "lombardy_poplar", "italian_cypress", "araucaria", "coconut_palm", "royal_palm",
          "mangrove", "dead_snag", "cone_topiary", "dragon_tree", "joshua_tree")
BUILD = tuple(species.SPECIES) if FULL else SUBSET
HEIGHT_TOLERANCE = 0.2  # fraction of the researched height


def test_library_size_and_categories():
    assert len(species.SPECIES) >= 36
    assert set(species.SPECIES_CATEGORIES.values()) <= set(species.CATEGORY_LABELS)
    for cat, label in species.CATEGORY_LABELS.items():
        assert label["en"] and label["pt"], cat
    for sid, spec in species.SPECIES.items():
        assert spec["label"]["en"] and spec["label"]["pt"], sid
        assert spec["bark"].startswith("bark_") and (spec["leaf"] is None or spec["leaf"].startswith(("leaf_", *species.TWIGS))), sid


def test_every_preset_has_a_category():
    assert set(presets.PRESET_CATEGORIES) == set(presets.PRESETS) == set(api.presets())
    assert set(api.preset_categories().values()) <= set(species.CATEGORY_LABELS)
    for sid in species.SPECIES:
        assert api.preset_categories()[sid] == species.SPECIES[sid]["category"]


@pytest.mark.parametrize("sid", list(species.SPECIES))
def test_species_document_validates(sid):
    doc = api.new_project(sid)
    check = api.validate(doc)
    assert check["ok"], check["errors"][:3]
    assert check["warnings"] == []
    out = next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")
    assert out["params"]["species"] == sid
    assert api.new_project(sid, "Mine")["name"] == "Mine"


@pytest.mark.parametrize("sid", BUILD)
def test_species_builds_to_its_height(sid):
    r = api.build(species.species_document(sid), lods=[0], cache=None)
    want = species.SPECIES[sid]["height_m"]
    assert r.stats["stems"] > 0
    assert r.lods[0].triangles > 0
    assert abs(r.metadata["height_m"] - want) <= HEIGHT_TOLERANCE * want, (r.metadata["height_m"], want)
    assert r.lods[0].triangles < 150_000
    assert not [w for w in r.warnings if "not found" not in w["message"]]


@pytest.mark.parametrize("sid", ("dead_snag", "royal_palm", "yellow_ipe"))
def test_species_build_is_deterministic(sid):
    a, _ = api.build_preview_glb(species.species_document(sid), cache=None)
    b, _ = api.build_preview_glb(species.species_document(sid), cache=None)
    assert a == b


def test_textures_binding():
    doc = species.species_document("english_oak", textures_dir="../textures")
    nodes = {n["id"]: n["params"] for n in doc["graph"]["nodes"]}
    assert nodes["bark_mat"]["pbrgen_manifest"] == "../textures/bark_oak/bark_oak_manifest.json"
    assert nodes["leaf_mat"]["base_color"] == {"path": "../textures/twig_oak/twig_oak_basecolor.png",
                                               "color_space": "srgb", "channel": "rgba"}
    assert nodes["leaf_mat"]["normal"]["path"] == "../textures/twig_oak/twig_oak_normal.png"
    assert nodes["leaf_mat"]["normal"]["normal_convention"] == "opengl"
    assert nodes["leaf_mat"]["alpha_mode"] == "mask" and nodes["leaf_mat"]["base_color_factor"] == [1, 1, 1, 1]
    assert api.validate(doc)["ok"]
    tinted = species.species_document("dragon_tree", textures_dir="../textures")
    mat = next(n["params"] for n in tinted["graph"]["nodes"] if n["id"] == "leaf_mat")
    assert mat["base_color_factor"] == species.LEAF_TINT["dragon_tree"]
    snag = species.species_document("dead_snag", textures_dir="../textures")
    assert not any(n["type"] == "leaves" for n in snag["graph"]["nodes"])


def test_library_files_match_the_code():
    """samples/library is written by scripts/make_library.py; rerun it after changing treegen/species.py.
    The "generator" line is left out: a release raises the version without rewriting the samples."""
    stamp = re.compile(r'"generator": "treegen [^"]*"')
    for sid, spec in species.SPECIES.items():
        path = os.path.join(LIBRARY, spec["category"], f"{sid}.askrgarden")
        assert os.path.isfile(path), path
        want = project.dumps(species.species_document(sid, textures_dir="../textures"))
        with open(path, encoding="utf-8") as f:
            got = f.read()
        got = project.dumps(project.loads(got))  # the picture is left out too
        assert stamp.sub("", got) == stamp.sub("", want), f"{path} is stale: run scripts/make_library.py"


def test_every_sample_and_preset_has_its_picture():
    """Drawn by scripts/sample_pictures.py; without them the gallery draws dozens of trees when it opens."""
    samples = os.path.dirname(LIBRARY)
    for dirpath, _, names in os.walk(samples):
        for name in names:
            if name.endswith(".askrgarden"):
                path = os.path.join(dirpath, name)
                assert project.picture(path, project.load(path)), f"{path}: run scripts/sample_pictures.py"
    for name in api.presets():
        file = f"{name}-{project.content_key(api.new_project(name))}.png"
        assert os.path.isfile(os.path.join(samples, "pictures", file)), f"{file}: run scripts/sample_pictures.py"


def test_library_project_finds_its_textures():
    if not os.path.isdir(os.path.join(LIBRARY, "textures", "leaf_boxwood")):
        pytest.skip("library textures not generated")
    path = os.path.join(LIBRARY, "shrub", "cone_topiary.askrgarden")
    r = api.build(project.load(path), base_dir=os.path.dirname(path), lods=[0], cache=None)
    assert not [w for w in r.warnings if "not found" in w["message"]]
    mats = {m.material.name: m.material for m in r.lods[0].meshes}
    assert {"base_color", "normal"} <= set(mats["leaves"].textures)
    assert "base_color" in mats["bark"].textures
