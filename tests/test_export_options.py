"""Export options: texture atlas (one material, one texture set) and vegetation cards
(knowledge/product/export-options.md)."""

import dataclasses
import json
import os
import re

import numpy as np
import pytest

from treegen import api, atlas, cli, imageio
from treegen.impostor import render_view
from treegen.io import gltf
from treegen.vegcards import normalize_options

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")
CACHE = os.path.join(ROOT, ".cache", "test_export_options")


def _doc(name):
    with open(os.path.join(SAMPLES, f"{name}.askrgarden"), encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture(scope="module")
def tex_build():
    return api.build(_doc("broadleaf_textured"), base_dir=SAMPLES, impostor=False, cache=None)


def _out(*parts):
    p = os.path.join(CACHE, *parts)
    os.makedirs(p, exist_ok=True)
    return p


def _manifest(folder, name):
    with open(os.path.join(folder, f"{name}_export.json"), encoding="utf-8") as fh:
        return json.load(fh)


# ---- atlas ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["broadleaf_textured", "broadleaf", "birch"])
def test_atlas_export_glb_one_material_one_mesh_per_lod(name):
    doc = _doc(name)
    res = api.build(doc, base_dir=SAMPLES, impostor=False, cache=None)
    out = _out("atlas", name)
    api.export(doc, ["glb", "obj"], out, base_dir=SAMPLES, result=res, atlas=True)
    man = _manifest(out, res.name)
    info = man["atlas"]
    w, h = info["size"]
    assert w & (w - 1) == 0 and h & (h - 1) == 0 and max(w, h) <= 4096
    assert len(man["materials"]) == 1 and list(man["materials"]) == [info["material"]]
    d, bufs = gltf.load(os.path.join(out, f"{res.name}.glb"))
    assert len(d["materials"]) == 1
    lod_nodes = [n for n in d["nodes"] if n.get("name", "").startswith(f"{res.name}_LOD") and "Shadow" not in n["name"]]
    assert len(lod_nodes) == len(res.lods)
    for n in lod_nodes:
        assert len(d["meshes"][n["mesh"]]["primitives"]) == 1
    for lod_meta, lod in zip(man["lods"], res.lods):
        assert lod_meta["triangles"] == lod.triangles  # merging loses no triangle
        assert len(lod_meta["meshes"]) == 1
    if d.get("images"):
        smp = d["samplers"][d["textures"][0]["sampler"]]
        assert smp["wrapS"] == gltf.REPEAT and smp["wrapT"] == gltf.REPEAT
    mtl = open(os.path.join(out, f"{res.name}.mtl"), encoding="utf-8").read()
    assert mtl.count("newmtl") == 1
    for f in man["atlas"]["maps"]:
        assert os.path.isfile(os.path.join(out, f))
        img = imageio.read_png(os.path.join(out, f))
        assert img.shape[:2] == (h, w)


def test_atlas_manifest_regions_and_texture_files(tex_build):
    new, info, warns = atlas.build_atlas(tex_build)
    assert info is not None and not [x for x in warns if "downscaled" in x["message"] or "cannot" in x["message"]]
    assert set(info["regions"]) == {"bark", "leaves"}
    assert info["wrap"] == "repeat" and info["padding_px"] >= 4
    bark = info["regions"]["bark"]
    assert bark[1] == 0.0 and bark[3] == 1.0  # full-height column
    assert any("base_color" in f for f in info["maps"]) and any("normal" in f for f in info["maps"])
    mat = new.lods[0].meshes[0].material
    assert mat.alpha_mode == "mask" and mat.wrap == "repeat"
    base = imageio.decode_png(mat.textures["base_color"].data)
    x0, x1 = int(bark[0] * info["size"][0]), int(bark[2] * info["size"][0])
    assert np.allclose(base[:, x0:x1, 3], 1.0)  # bark is opaque


def test_atlas_leaf_uvs_stay_inside_their_region(tex_build):
    new, info, _ = atlas.build_atlas(tex_build)
    r = info["regions"]["leaves"]
    eps = 1e-5
    for lod_old, lod_new in zip(tex_build.lods, new.lods):
        leaves = [m for m in lod_old.meshes if m.material.name == "leaves"][0]
        got = lod_new.meshes[0].uv0[-leaves.vertex_count:]  # merge keeps order: the leaf part is last, unchanged
        assert got[:, 0].min() >= r[0] - eps and got[:, 0].max() <= r[2] + eps
        assert got[:, 1].min() >= r[1] - eps and got[:, 1].max() <= r[3] + eps
        # same texel positions: linear remap of the original UVs
        exp_u = r[0] + leaves.uv0[:, 0] * (r[2] - r[0])
        assert np.allclose(got[:, 0], exp_u, atol=1e-5)


@pytest.mark.parametrize("u_scale", [1.0, 3.0])
def test_atlas_bark_remap_is_exact_modulo_whole_repeats(tex_build, u_scale):
    info = atlas.build_atlas(tex_build)[1]
    W, H = info["size"]
    t = info["tiling"]["bark"]
    tw, n_v = t["tile_px"][0], t["v_repeats_per_atlas"]
    x0 = info["regions"]["bark"][0] * W - atlas.PAD
    bark = [m for m in tex_build.lods[0].meshes if m.kind == "bark"][0]
    bark = dataclasses.replace(bark, uv0=bark.uv0 * np.array([u_scale, 1.0], np.float32))  # more repeats around
    assert bark.uv0[:, 0].max() > 1.5 and bark.uv0[:, 1].min() < -2  # really tiles
    new, bad = atlas._remap_tiling(bark, x0, tw, n_v, W)
    assert len(new.indices) == len(bark.indices)
    ou = bark.uv0[bark.indices][..., 0].astype(np.float64)
    wide = (np.floor(ou.min(1) + 1e-7) + atlas.K_REPEATS - 1e-3 < ou.max(1)) |         ((ou.min(1) - np.floor(ou.min(1) + 1e-7)) + np.ptp(ou, axis=1) > atlas.K_REPEATS - 1e-3)
    assert bad == int(wide.sum()) and (bad == 0 or u_scale > 1)  # only triangles wider than one repeat are altered
    ok = ~wide
    assert np.array_equal(new.positions[new.indices], bark.positions[bark.indices])  # geometry untouched
    xs = new.uv0[new.indices][..., 0] * W
    assert xs.min() >= x0 and xs.max() <= x0 + 2 * tw + 2 * atlas.PAD
    rel = (xs - x0 - atlas.PAD) / tw
    d = (rel[ok] - ou[ok]) % 1.0
    assert np.all((d < 2e-3) | (d > 1 - 2e-3))  # same texel column of the tile
    assert np.allclose(new.uv0[new.indices][..., 1] * n_v, bark.uv0[bark.indices][..., 1], atol=1e-3)
    assert np.allclose(np.diff(rel[ok], axis=1), np.diff(ou[ok], axis=1), atol=2e-3)  # no distortion inside a triangle
    assert ok.mean() > 0.95


@pytest.mark.parametrize("name", ["broadleaf_textured", "broadleaf"])
def test_atlas_renders_like_the_original(name):
    res = api.build(_doc(name), base_dir=SAMPLES, impostor=False, cache=None)
    new, info, _ = atlas.build_atlas(res)
    for direction in ((0.6, 0.3, 0.7), (0.0, 0.0, 1.0)):
        a = imageio.decode_png(render_view(res.lods[0].meshes, direction, 160))
        b = imageio.decode_png(render_view(new.lods[0].meshes, direction, 160))
        assert np.abs(a - b).mean() < 0.01


def test_atlas_export_is_deterministic():
    doc = _doc("broadleaf_textured")
    res = api.build(doc, base_dir=SAMPLES, impostor=False, cache=None)
    a, b = _out("atlas_det", "a"), _out("atlas_det", "b")
    for folder in (a, b):
        api.export(doc, ["glb", "obj"], folder, base_dir=SAMPLES, result=res, atlas=True)
    names = sorted(os.listdir(a))
    assert names == sorted(os.listdir(b))
    for n in names:
        with open(os.path.join(a, n), "rb") as fa, open(os.path.join(b, n), "rb") as fb:
            assert fa.read() == fb.read(), n


def test_obj_leaves_are_cut_out():
    """map_d is always there for cut-out leaves, and its alpha holds the opacity (Blender reads the alpha)."""
    doc = _doc("broadleaf_textured")
    out = _out("obj_cut", "a")
    info = api.export(doc, ["obj"], out, base_dir=SAMPLES)
    folder = os.path.dirname(info["files"][0]) if isinstance(info, dict) and "files" in info else out
    mtl = [n for n in os.listdir(folder) if n.endswith(".mtl")][0]
    with open(os.path.join(folder, mtl), encoding="utf-8") as fh:
        blocks = fh.read().split("newmtl ")[1:]
    cut = {b.split()[0]: re.findall(r"^map_d (.+)$", b, re.M) for b in blocks}
    assert [k for k, v in cut.items() if v] == ["leaves"]
    img = imageio.read_png(os.path.join(folder, cut["leaves"][0]))
    assert img.shape[2] in (2, 4) and img[..., -1].min() < 0.1 and img[..., -1].max() > 0.9


def test_atlas_false_is_the_plain_export():
    doc = _doc("broadleaf_textured")
    res = api.build(doc, base_dir=SAMPLES, impostor=False, cache=None)
    a, b = _out("plain", "default"), _out("plain", "explicit")
    api.export(doc, "glb", a, base_dir=SAMPLES, result=res)
    api.export(doc, "glb", b, base_dir=SAMPLES, result=res, atlas=False)
    for n in sorted(os.listdir(a)):
        with open(os.path.join(a, n), "rb") as fa, open(os.path.join(b, n), "rb") as fb:
            assert fa.read() == fb.read(), n
    man = _manifest(a, res.name)
    assert "atlas" not in man and "cards" not in man and len(man["materials"]) == 2
    d, _ = gltf.load(os.path.join(a, f"{res.name}.glb"))
    assert len(d["materials"]) == 2


def test_atlas_with_textures_off_is_skipped_with_a_warning():
    doc = _doc("broadleaf_textured")
    info = api.export(doc, "glb", _out("atlas_notex"), base_dir=SAMPLES, textures=False, atlas=True)
    assert any("atlas" in w["message"] for w in info["warnings"])


def test_atlas_flat_materials_get_small_regions():
    res = api.build(api.new_project("broadleaf"), impostor=False, cache=None)  # a preset is colours only
    new, info, _ = atlas.build_atlas(res)
    assert info["size"][0] * info["size"][1] <= 64 * 64
    for r in info["regions"].values():
        assert 0 <= r[0] < r[2] <= 1 and 0 <= r[1] < r[3] <= 1
    uv = new.lods[0].meshes[0].uv0
    assert len(np.unique(uv, axis=0)) <= 2  # one point per flat material


def test_atlas_pbr_slot_values_follow_the_factors(tex_build):
    new, info, _ = atlas.build_atlas(tex_build)
    mat = new.lods[0].meshes[0].material
    assert mat.base_color_factor == (1.0, 1.0, 1.0, 1.0) and mat.normal_scale == 1.0
    n = imageio.decode_png(mat.textures["normal"].data)
    assert np.allclose(np.linalg.norm(n[..., :3] * 2 - 1, axis=2).mean(), 1.0, atol=0.03)


# ---- vegetation cards -----------------------------------------------------------------------------------------------


def test_card_options_are_validated():
    assert normalize_options({"planes": 2}) == {"planes": 2, "px": 512, "only": False, "back": "mirror"}
    assert normalize_options({"planes": 2, "back": "render"})["back"] == "render"
    with pytest.raises(ValueError):
        normalize_options({"planes": 2, "back": "flip"})
    for bad in ({"planes": 0}, {"planes": 5}, {"planes": 2, "px": 64}, {"planes": 2, "px": 4096},
                {"planes": "2"}, {"nope": 1}):
        with pytest.raises(ValueError):
            normalize_options(bad)
    with pytest.raises(ValueError):
        api.export(_doc("bush"), "glb", _out("cards_bad"), base_dir=SAMPLES, cards={"planes": 9})


@pytest.mark.parametrize("planes", [1, 2, 3, 4])
def test_cards_files_sizes_and_mesh(planes):
    doc = _doc("bush")
    out = _out("cards", f"p{planes}")
    info = api.export(doc, ["glb", "obj"], out, base_dir=SAMPLES, cards={"planes": planes, "px": 256, "only": True})
    man = _manifest(out, "bush")
    c = man["cards"]
    assert c["planes"] == planes and c["px"] == 256
    fw, fh = c["frame_px"]
    assert max(fw, fh) == 256
    base = imageio.read_png(os.path.join(out, "bush_Card_BaseColor.png"))
    norm = imageio.read_png(os.path.join(out, "bush_Card_Normal.png"))
    assert base.shape == (fh, planes * fw + (planes - 1) * c["gutter_px"], 4) == tuple(c["atlas_px"][::-1]) + (4,)
    assert norm.shape[:2] == base.shape[:2] and norm.shape[2] == 3
    assert (base[..., 3] > 0.99).any() and (base[..., 3] < 0.01).any()
    assert "opengl" in c["normal_convention"]
    frames = c["uv_frames"]
    assert len(frames) == planes and frames[0][0] == 0.0 and frames[-1][2] == 1.0
    for a, b in zip(frames, frames[1:]):
        assert a[2] < b[0]
    d, bufs = gltf.load(os.path.join(out, "bush_Card.glb"))
    prim = d["meshes"][0]["primitives"][0]
    idx = gltf.read_accessor(d, bufs, prim["indices"])
    assert len(idx) // 3 == planes * 2
    uv = gltf.read_accessor(d, bufs, prim["attributes"]["TEXCOORD_0"]).reshape(planes, 4, 2)
    for i in range(planes):
        assert np.isclose(uv[i, :, 0].min(), frames[i][0], atol=1e-5) and np.isclose(uv[i, :, 0].max(), frames[i][2],
                                                                                      atol=1e-5)
        assert uv[i, :, 1].min() == 0.0 and uv[i, :, 1].max() == 1.0
    pos = gltf.read_accessor(d, bufs, prim["attributes"]["POSITION"]).reshape(planes, 4, 3)
    wf, hf = c["frame_size_m"]
    for i in range(planes):
        assert np.isclose(pos[i, :, 1].max() - pos[i, :, 1].min(), hf, atol=1e-3)
        assert np.isclose(np.ptp(pos[i, :, 0]) ** 2 + np.ptp(pos[i, :, 2]) ** 2, wf ** 2, rtol=1e-3)
        assert np.allclose(pos[i, :, 0].mean(), 0, atol=1e-5) and np.allclose(pos[i, :, 2].mean(), 0, atol=1e-5)
    col = gltf.read_accessor(d, bufs, prim["attributes"]["COLOR_0"]).reshape(planes, 4, 4)
    assert np.all(col[:, :2, 0] == 0) and np.all(col[:, 2:, 0] == 1)  # flutter 0 at the ground, 1 at the top
    nrm = gltf.read_accessor(d, bufs, prim["attributes"]["NORMAL"])
    assert np.all(nrm[:, 1] > 0.5)  # blended toward +Y
    mat = d["materials"][0]
    assert mat["alphaMode"] == "MASK" and mat["doubleSided"] is True
    assert os.path.isfile(os.path.join(out, "bush_Card.obj"))
    assert any(f.endswith("bush_Card.glb") for f in info["files"])


def test_cards_only_writes_no_tree_files_and_plus_cards_keeps_them():
    doc = _doc("bush")
    only = _out("cards_only")
    api.export(doc, "glb", only, base_dir=SAMPLES, cards={"planes": 2, "px": 128, "only": True})
    assert sorted(os.listdir(only)) == ["bush_Card.glb", "bush_Card_BaseColor.png", "bush_Card_Normal.png",
                                        "bush_export.json"]
    both = _out("cards_both")
    api.export(doc, "glb", both, base_dir=SAMPLES, cards={"planes": 2, "px": 128})
    names = os.listdir(both)
    assert "bush.glb" in names and "bush_Card.glb" in names
    man = _manifest(both, "bush")
    assert "bush.glb" in man["files"] and "bush_Card.glb" in man["files"]


def test_cards_are_deterministic_and_atlas_composes():
    doc = _doc("broadleaf_textured")
    a, b = _out("cards_det", "a"), _out("cards_det", "b")
    for folder in (a, b):
        api.export(doc, "glb", folder, base_dir=SAMPLES, atlas=True, cards={"planes": 3, "px": 128})
    for n in sorted(os.listdir(a)):
        with open(os.path.join(a, n), "rb") as fa, open(os.path.join(b, n), "rb") as fb:
            assert fa.read() == fb.read(), n
    man = _manifest(a, "broadleaf_textured")
    assert "atlas" in man and "cards" in man


def test_cards_with_textures_off_are_skipped_with_a_warning():
    info = api.export(_doc("bush"), "glb", _out("cards_notex"), base_dir=SAMPLES, textures=False,
                      cards={"planes": 1, "px": 128})
    assert any("cards" in w["message"] for w in info["warnings"])
    assert not os.path.exists(os.path.join(CACHE, "cards_notex", "bush_Card_BaseColor.png"))


@pytest.mark.parametrize("planes", [1, 3])
def test_cards_back_render_has_its_own_frames_and_quads(planes):
    doc = _doc("bush")
    mir, ren = _out("cards_back", f"m{planes}"), _out("cards_back", f"r{planes}")
    api.export(doc, "glb", mir, base_dir=SAMPLES, cards={"planes": planes, "px": 128, "only": True})
    api.export(doc, "glb", ren, base_dir=SAMPLES, cards={"planes": planes, "px": 128, "only": True, "back": "render"})
    m, c = _manifest(mir, "bush")["cards"], _manifest(ren, "bush")["cards"]
    assert "back" not in m and m["material"]["double_sided"] is True  # the default is unchanged
    assert c["back"] == "render" and c["frames"] == 2 * planes and c["back_frames"] == list(range(planes, 2 * planes))
    assert c["planes"] == planes and len(c["uv_frames"]) == 2 * planes and len(c["azimuths_deg"]) == planes
    assert c["material"]["double_sided"] is False
    fw, fh = c["frame_px"]
    base = imageio.read_png(os.path.join(ren, "bush_Card_BaseColor.png"))
    norm = imageio.read_png(os.path.join(ren, "bush_Card_Normal.png"))
    assert base.shape == (fh, 2 * planes * fw + (2 * planes - 1) * c["gutter_px"], 4) == tuple(c["atlas_px"][::-1]) + (4,)
    assert norm.shape[:2] == base.shape[:2]
    # the front frames are the same pictures as in the mirror mode (same rasteriser, same frame size)
    base_m = imageio.read_png(os.path.join(mir, "bush_Card_BaseColor.png"))
    width_m = base_m.shape[1]
    assert np.array_equal(base[:, :width_m], base_m)
    # the back frame is the plant seen from behind: the silhouette mirrors, the visible surfaces do not
    x0 = int(round(c["uv_frames"][planes][0] * base.shape[1]))
    back0 = base[:, x0:x0 + fw]
    front0 = base[:, :fw]
    assert (back0[..., 3] > 0.5).any()
    both = (back0[..., 3] > 0.5) & (front0[:, ::-1, 3] > 0.5)
    assert np.abs(back0[..., :3] - front0[:, ::-1, :3])[both].max() > 0.02
    d, bufs = gltf.load(os.path.join(ren, "bush_Card.glb"))
    prim = d["meshes"][0]["primitives"][0]
    idx = gltf.read_accessor(d, bufs, prim["indices"])
    assert len(idx) // 3 == planes * 4
    pos = gltf.read_accessor(d, bufs, prim["attributes"]["POSITION"]).reshape(planes, 2, 4, 3)
    nrm = gltf.read_accessor(d, bufs, prim["attributes"]["NORMAL"]).reshape(planes, 2, 4, 3)
    uv = gltf.read_accessor(d, bufs, prim["attributes"]["TEXCOORD_0"]).reshape(planes, 2, 4, 2)
    assert np.allclose(pos[:, 0], pos[:, 1])
    for i in range(planes):
        assert np.allclose(nrm[i, 0, :, 0], -nrm[i, 1, :, 0], atol=1e-5)  # the horizontal normal flips
        assert np.isclose(uv[i, 1, :, 0].min(), c["uv_frames"][planes + i][0], atol=1e-5)
        assert np.isclose(uv[i, 1, :, 0].max(), c["uv_frames"][planes + i][2], atol=1e-5)
    assert d["materials"][0].get("doubleSided", False) is False
    # winding: the back triangles face -normal
    tri = idx.reshape(-1, 3).reshape(planes, 4, 3)
    verts = pos.reshape(planes, 8, 3)
    for i in range(planes):
        for t, sign in ((0, 1), (2, -1)):
            a, b, cc = (verts[i][k] for k in tri[i, t] - 8 * i)
            face = np.cross(b - a, cc - a)
            assert np.sign(np.dot(face, nrm[i, t // 2, 0])) == 1, (i, t)


def test_cards_back_render_is_deterministic():
    doc = _doc("bush")
    a, b = _out("cards_backdet", "a"), _out("cards_backdet", "b")
    for out in (a, b):
        api.export(doc, "glb", out, base_dir=SAMPLES, cards={"planes": 2, "px": 128, "only": True, "back": "render"})
    for f in ("bush_Card_BaseColor.png", "bush_Card_Normal.png", "bush_Card.glb"):
        with open(os.path.join(a, f), "rb") as x, open(os.path.join(b, f), "rb") as y:
            assert x.read() == y.read()


# ---- CLI ------------------------------------------------------------------------------------------------------------


def test_cli_atlas_and_cards_flags():
    out = _out("cli")
    path = os.path.join(SAMPLES, "bush.askrgarden")
    assert cli.main(["export", path, "-f", "glb", "-o", out, "--atlas", "--cards", "2", "--card-px", "128"]) == 0
    man = _manifest(out, "bush")
    assert "atlas" in man and man["cards"]["planes"] == 2
    assert cli.main(["export", path, "-f", "glb", "-o", _out("cli2"), "--cards", "1", "--cards-only",
                     "--card-px", "128"]) == 0
    assert not os.path.exists(os.path.join(CACHE, "cli2", "bush.glb"))
    assert cli.main(["export", path, "-f", "glb", "-o", _out("cli4"), "--cards", "1", "--cards-only", "--card-px", "128",
                     "--card-back", "render"]) == 0
    assert _manifest(_out("cli4"), "bush")["cards"]["back"] == "render"
    assert cli.main(["export", path, "-f", "glb", "-o", _out("cli3"), "--cards-only"]) == 1
    assert cli.main(["export", path, "-f", "glb", "-o", _out("cli3"), "--cards", "2", "--card-px", "64"]) == 1
