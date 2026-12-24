"""Leaf cutouts: outlines found in the picture, their triangles, and the cards made of them (treegen/cutout.py)."""

import copy

import numpy as np
import pytest

from treegen import api, cutout, imageio, presets


def leaf_mask(size=256):
    y, x = np.mgrid[0:size, 0:size] / size
    y = 1 - y
    wide = 0.32 * np.sin(np.pi * np.clip(y, 0, 1)) ** 0.8
    return (np.abs(x - 0.5) < wide) & (y > 0.05) & (y < 0.95)


def inside(p, outline):
    x, y = p[:, 0], p[:, 1]
    hit = np.zeros(len(p), bool)
    for a, b in zip(outline, np.roll(outline, -1, axis=0)):
        cut = (a[1] > y) != (b[1] > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            hit ^= cut & (x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0])
    return hit


@pytest.mark.parametrize("vertices", [4, 6, 8, 12])
def test_the_outline_holds_the_whole_picture(vertices):
    mask = leaf_mask()
    outline = cutout.trace(mask, vertices)
    r, c = np.nonzero(mask)
    assert len(outline) <= vertices and cutout.is_simple(outline)
    assert inside(np.stack([(c + 0.5) / 256, 1 - (r + 0.5) / 256], 1), outline).all()


def test_more_corners_leave_less_empty_space():
    mask = leaf_mask()
    cover = [cutout.cover(mask, cutout.trace(mask, n)) for n in (4, 6, 8, 12)]
    assert cover == sorted(cover) and cover[2] > 0.8 and cover[0] < 0.72


def test_a_concave_picture_gets_a_concave_outline():
    mask = np.zeros((100, 100), bool)
    mask[:, 40:60] = mask[70:90, 5:95] = True  # an upside-down T
    convex = cutout.cover(mask, cutout.trace(mask, 6))
    assert cutout.cover(mask, cutout.trace(mask, 12)) > convex + 0.1


def triangles_fill(points, tris, outline):
    a, b, c = points[tris[:, 0]], points[tris[:, 1]], points[tris[:, 2]]
    each = ((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]) / 2
    return (each > 0).all() and each.sum() == pytest.approx(abs(cutout.area(outline)))


def test_triangles_fill_the_outline_once():
    star = np.array([[0.5 + r * np.cos(a), 0.5 + r * np.sin(a)] for a, r in
                     zip(np.linspace(0, 2 * np.pi, 14, endpoint=False), [0.45, 0.2] * 7)])
    for outline in (star, star[::-1]):
        points, tris = cutout.triangulate(outline, np.zeros((0, 2)))
        assert len(tris) == 12 and triangles_fill(points, tris, star)
        points, tris = cutout.triangulate(outline, [[0.5, 0.5], [0.55, 0.52], [0.99, 0.01]])  # the last one is outside
        assert len(points) == 16 and len(tris) == 12 + 4 and triangles_fill(points, tris, star)


def test_an_outline_that_crosses_itself_is_no_mesh():
    assert cutout.triangulate([[0, 0], [1, 1], [1, 0], [0, 1]], [])[1] is None
    assert cutout.read({"outline": [[0, 0], [1, 1], [1, 0], [0, 1]]}) is None
    assert cutout.read({"outline": [["a", 0], [1, 1], [1, 0]]}) is None
    assert cutout.read(None) is None


def test_base_and_tip_stand_the_leaf_up():
    row = {"outline": [[0, 0], [1, 0], [1, 1], [0, 1]], "base": [0, 0], "tip": [1, 1]}
    flat = cutout.read(row).aligned(1.0)
    assert np.allclose(flat[0], [0, 0]) and np.allclose(flat[2], [0, 1])  # base and tip corners
    assert flat[1][0] == pytest.approx(0.5) and flat[1][1] == pytest.approx(0.5)  # turned, not mirrored


FULL = {"outline": [[0, 0], [1, 0], [1, 1], [0, 1]]}


def build(cutouts, **leaf):
    doc = presets.broadleaf()
    for n in doc["graph"]["nodes"]:
        if n["type"] == "pbr_material" and n["params"].get("alpha_mode") == "mask":
            n["params"]["cutouts"] = cutouts
        if n["type"] == "leaf_mesher":
            n["params"].update(leaf)
    r = api.build(copy.deepcopy(doc))
    return r, next(m for m in r.lods[0].meshes if m.kind == "leaves")


def test_a_full_rectangle_is_the_plain_card():
    plain, cut = build([])[1], build([FULL])[1]
    assert np.allclose(plain.positions, cut.positions, atol=1e-5) and np.allclose(plain.uv0, cut.uv0, atol=1e-6)
    assert np.allclose(plain.normals, cut.normals, atol=1e-5) and plain.triangle_count == cut.triangle_count


def test_cards_take_the_mesh_of_the_cutout():
    plain = build([])[1]
    six = {"outline": [[0.4, 0], [0.6, 0], [0.9, 0.5], [0.6, 1], [0.4, 1], [0.1, 0.5]], "inner": [[0.5, 0.5]]}
    r, cut = build([six], fold=0.5)
    assert cut.triangle_count == plain.triangle_count // 2 * 6 and not r.warnings
    assert np.ptp(cut.uv0[:, 0]) == pytest.approx(0.8, abs=1e-4)
    r, bad = build([{"outline": [[0, 0], [1, 1], [1, 0], [0, 1]]}])
    assert bad.triangle_count == plain.triangle_count and any("crosses itself" in w["message"] for w in r.warnings)


def test_the_picture_is_read_from_the_material(tmp_path):
    from treegen.material import Material, texture_ref

    img = np.ones((256, 256, 4), np.float32)
    img[..., 3] = leaf_mask()
    imageio.write_png(tmp_path / "leaf.png", img)
    mat = Material("leaf", {"base_color": texture_ref("base_color", {"path": "leaf.png"}, str(tmp_path))}, alpha_mode="mask")
    mask = cutout.shape_of(mat, (0, 0, 1, 1))
    assert mask.shape == (160, 160) and mask.mean() == pytest.approx(leaf_mask().mean(), abs=0.03)
    assert cutout.shape_of(Material("none"), (0, 0, 1, 1)) is None


def test_the_editor_asks_the_server(tmp_path):
    import json
    import threading
    import urllib.request

    from treegen import server

    img = np.ones((128, 128, 4), np.float32)
    img[..., 3] = leaf_mask(128)
    imageio.write_png(tmp_path / "leaf.png", img)
    doc = presets.broadleaf()
    node = next(n for n in doc["graph"]["nodes"] if n["type"] == "pbr_material" and n["params"].get("alpha_mode") == "mask")
    node["params"]["base_color"] = {"path": "leaf.png"}
    s = server.make_server("127.0.0.1", 0, str(tmp_path), library=str(tmp_path), config_dir=str(tmp_path / "config"))
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def ask(**body):
        rq = urllib.request.Request(f"http://127.0.0.1:{s.server_address[1]}/api/cutout", method="POST",
                                    data=json.dumps({"doc": doc, "path": str(tmp_path / "t.askrgarden"), "node": node["id"], **body}).encode(),
                                    headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(rq).read())

    try:
        none = ask(row=None)
        assert none == {"ok": False, "reason": "none", "row": {}, "picture": True}
        found = ask(row={}, trace=8, middle=2)
        assert found["ok"] and len(found["row"]["outline"]) <= 8 and len(found["row"]["inner"]) == 2 and found["cover"] > 0.8
        assert cutout.read(found["row"]).triangles.tolist() == found["triangles"]
        crossed = ask(row={"outline": [[0, 0], [1, 1], [1, 0], [0, 1]]})
        assert not crossed["ok"] and crossed["reason"] == "crossed"
    finally:
        s.shutdown()
        s.server_close()
