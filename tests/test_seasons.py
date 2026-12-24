"""Leaves by season: repainted pictures, other pictures and fallen leaves (treegen/seasons.py)."""

import copy
import json

import numpy as np
import pytest

from treegen import api, cli, imageio, presets, seasons
from treegen.textures import decoded

ORANGE = [0.6, 0.15, 0.01]


@pytest.fixture
def leafy(tmp_path):
    img = np.zeros((64, 64, 4), np.float32)
    img[8:56, 8:56] = [0.2, 0.5, 0.15, 1.0]
    img[20:30, 20:30, :3] = [0.4, 0.8, 0.3]
    imageio.write_png(tmp_path / "leaf.png", img)

    def build(season="none", rows=None, **more):
        doc = copy.deepcopy(presets.broadleaf())
        for n in doc["graph"]["nodes"]:
            if n["type"] == "pbr_material" and n["params"].get("alpha_mode") == "mask":
                n["params"].update(base_color={"path": "leaf.png"}, seasons=rows or {}, **more)
            if n["type"] == "tree_output":
                n["params"]["season"] = season
        r = api.build(doc, base_dir=str(tmp_path), lods=[0])
        return r, next((m for m in r.lods[0].meshes if m.kind == "leaves"), None)

    return build


def test_repaint_keeps_light_and_shade():
    img = np.zeros((4, 4, 4), np.float32)
    img[...] = [0.2, 0.5, 0.15, 1.0]
    img[0, 0, :3] = [0.4, 0.8, 0.3]
    img[3, 3] = 0
    out = seasons.repaint(img, np.array(ORANGE, np.float32), 1.0)
    assert out[1, 1, 0] > 3 * out[1, 1, 2] and out[1, 1, 0] > out[1, 1, 1]
    assert out[0, 0, 0] > out[1, 1, 0] and np.array_equal(out[..., 3], img[..., 3])
    assert np.allclose(seasons.repaint(img, np.array(ORANGE, np.float32), 0.0), img, atol=1e-3)


def test_a_season_changes_only_what_it_says(leafy):
    plain, leaves = leafy()
    rows = {"autumn": {"color": ORANGE, "amount": 1.0, "keep": 0.5}, "winter": {"keep": 0}}
    same, still = leafy("spring", rows)
    assert np.array_equal(leaves.positions, still.positions) and same.metadata["season"] == "spring"
    autumn, fewer = leafy("autumn", rows)
    assert 0.4 < fewer.cards / leaves.cards < 0.6
    ref = fewer.material.textures["base_color"]
    middle = decoded(ref)[40, 40]
    assert ref.path == "leaf_autumn.png" and middle[0] > middle[1] > middle[2] and not autumn.warnings
    bare, none = leafy("winter", rows)
    assert none is None and bare.stats["leaf_cards"] == 0
    bark = [next(m for m in r.lods[0].meshes if m.kind == "bark") for r in (plain, bare)]
    assert np.array_equal(bark[0].positions, bark[1].positions)
    assert "season" not in plain.metadata


def test_another_picture_and_a_missing_one(leafy, tmp_path):
    imageio.write_png(tmp_path / "bloom.png", np.ones((8, 8, 4), np.float32))
    _, m = leafy("spring", {"spring": {"base_color": {"path": "bloom.png"}}})
    assert m.material.textures["base_color"].path == "bloom.png"
    r, m = leafy("spring", {"spring": {"base_color": {"path": "gone.png"}}})
    assert m.material.textures["base_color"].path == "leaf.png" and "gone.png" in r.warnings[0]["message"]


def test_the_repainted_picture_is_exported(leafy, tmp_path):
    r, _ = leafy("autumn", {"autumn": {"color": ORANGE}})
    info = api.export(None, ["glb", "obj"], str(tmp_path / "out"), base_dir=str(tmp_path), result=r)
    assert any(str(f).endswith("leaf_autumn.png") for f in info["files"])


def test_cli_writes_one_folder_per_season(tmp_path):
    doc = presets.broadleaf()
    path = tmp_path / "tree.askrgarden"
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert cli.main(["export", str(path), "-f", "glb", "-o", str(tmp_path / "out"), "--season", "all"]) == 0
    size = {s: (tmp_path / "out" / s / f"{doc['name']}.glb").stat().st_size for s in seasons.SEASONS}
    assert size["winter"] < size["autumn"] < size["summer"]
