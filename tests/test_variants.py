import json

import numpy as np
import pytest

from treegen import api, cli, presets, variants
from treegen.io import gltf


def height(path):
    return float(np.ptp(gltf.read(str(path)).positions[:, 1]))


def test_what_can_be_asked_for():
    assert variants.parse("dead:1, sapling:2,mature") == {"sapling": 2, "mature": 1, "dead": 1}
    assert variants.parse("4") == {"mature": 4} == variants.parse({"mature": 4, "dead": 0})
    for bad in ("oak:1", "young:x", "", "mature:33", {"young": -1}, {"young": True}, 3):
        with pytest.raises(ValueError):
            variants.parse(bad)


def test_weights_add_up_and_the_project_tree_is_one_of_them():
    doc = presets.broadleaf()
    rows = variants.plan(doc, "sapling:2,young:1,mature:3,dead:1")
    assert abs(sum(r["weight"] for r in rows) - 1) < 1e-3 and abs(sum(r["edge_weight"] for r in rows) - 1) < 1e-3
    assert len({r["seed"] for r in rows}) == len({r["name"] for r in rows}) == 7
    first = next(r for r in rows if r["class"] == "mature")
    assert first["seed"] == doc["seed"] and [r["name"] for r in variants.plan(doc, "2")] == ["broadleaf_A", "broadleaf_B"]
    a, b = api.build(doc, lods=[0]), api.build(variants.document(doc, first)[0], lods=[0])
    assert np.array_equal(a.lods[0].meshes[0].positions, b.lods[0].meshes[0].positions)
    small, old = (sum(r[k] for r in rows if r["class"] == "sapling") for k in ("weight", "edge_weight"))
    assert old > small  # young trees at the border


def test_every_class_is_what_it_says(tmp_path):
    doc = presets.broadleaf()
    before = json.dumps(doc, sort_keys=True)
    info = api.export_variants(doc, "glb", str(tmp_path), "sapling:1,young:1,mature:1,dead:1", impostor=False)
    assert json.dumps(doc, sort_keys=True) == before and not info["warnings"]
    listing = json.loads((tmp_path / "broadleaf_variants.json").read_text(encoding="utf-8"))
    assert listing["format"] == "treegen-variants" and [v["class"] for v in listing["variants"]] == list(variants.CLASSES)
    tall = {v["class"]: v["height_m"] for v in listing["variants"]}
    assert tall["sapling"] < 0.4 * tall["mature"] < tall["young"] < tall["mature"]
    for v in listing["variants"]:
        made = json.loads((tmp_path / v["export"]).read_text(encoding="utf-8"))
        assert made["variant"]["class"] == v["class"] and made["variant"]["of"] == "broadleaf"
        assert ("leaves" in made["materials"]) == (v["class"] != "dead")
        assert all((tmp_path / f).is_file() for f in v["files"])
        assert height(tmp_path / f"{v['name']}.glb") == pytest.approx(v["height_m"], abs=0.6)


@pytest.mark.parametrize("name", ["coconut_palm", "grass_tuft", "conifer", "mangrove", "strangler_fig"])
def test_every_kind_of_plant_can_be_young_and_dead(name):
    doc = api.new_project(name)
    mature, sapling, dead = (api.build(variants.document(doc, r)[0], lods=[0], impostor=False)
                             for c in ("mature", "sapling", "dead") for r in variants.plan(doc, {c: 1}))
    assert sapling.metadata["height_m"] < mature.metadata["height_m"]
    assert dead.stats["leaf_cards"] < mature.stats["leaf_cards"] and dead.stats["lods"][0]["triangles"] > 0


def test_an_age_already_in_the_project_is_its_grown_tree():
    doc = presets.broadleaf()
    variants._on_last_skeleton(doc, "age", {"age": 0.8})
    one, notes = variants.document(doc, {"name": "x", "class": "young", "seed": 1, "age": 0.5})
    ages = [n["params"]["age"] for n in one["graph"]["nodes"] if n["type"] == "age"]
    assert ages == [pytest.approx(0.4)] and not notes


def test_the_trees_share_their_textures(leafy_project, tmp_path):
    doc, base = leafy_project
    info = api.export_variants(doc, "fbx", str(tmp_path / "out"), "3", base_dir=base, impostor=False)
    pictures = [f for f in info["files"] if f.endswith(".png")]
    assert len(pictures) == len(set(pictures)) and sum("base_color" in f.lower() for f in pictures) == 1


@pytest.fixture
def leafy_project(tmp_path):
    from treegen import imageio

    imageio.write_png(tmp_path / "leaf.png", np.ones((16, 16, 4), np.float32) * 0.5)
    doc = presets.broadleaf()
    for n in doc["graph"]["nodes"]:
        if n["type"] == "pbr_material" and n["params"].get("alpha_mode") == "mask":
            n["params"]["base_color"] = {"path": "leaf.png"}
    return doc, str(tmp_path)


def test_cli(tmp_path, capsys):
    path = tmp_path / "tree.askrgarden"
    path.write_text(json.dumps(presets.broadleaf()), encoding="utf-8")
    out = str(tmp_path / "out")
    assert cli.main(["export", str(path), "-f", "glb", "-o", out, "--variants", "young:1,mature:1"]) == 0
    assert "broadleaf_young_A: young" in capsys.readouterr().out
    assert cli.main(["export", str(path), "-f", "glb", "-o", out, "--variants", "oak:1"]) == 1
    assert cli.main(["export", str(path), "-f", "spm", "-o", out, "--variants", "2"]) == 1
