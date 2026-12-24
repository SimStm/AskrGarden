"""Slice 8: octahedral impostors (knowledge/product/impostors.md)."""

import json
import os
import time

import numpy as np
import pytest

from treegen import api, imageio
from treegen.impostor import (ROWS, encode_direction, frame_axes, grid_direction, nearest_seed, strip_bounds,
                              unpack_bounds)
from treegen.io import gltf

from .helpers import node, sample


def _doc(preset="broadleaf", **imp):
    doc = sample(preset)
    node(doc, "out")["params"]["impostor"] = {"enabled": True, "frame_px": 64, **imp}
    return doc


@pytest.fixture(scope="module")
def built():
    return api.build(_doc(), cache=None)


@pytest.mark.parametrize("layout", ["hemi", "full"])
@pytest.mark.parametrize("n", [6, 8, 12])
def test_grid_round_trip(n, layout):
    for j in range(n):
        for i in range(n):
            d = grid_direction(i, j, n, layout)
            assert abs(np.linalg.norm(d) - 1) < 1e-9
            if layout == "hemi":
                assert d[1] >= -1e-9  # never below the horizon
            ij = encode_direction(d, n, layout)
            if layout == "hemi":
                assert np.allclose(ij, [i, j], atol=1e-6), (i, j)
            else:  # the folded lower half maps edge points in pairs and the 4 corners to one direction
                assert np.allclose(grid_direction(*ij, n, layout), d, atol=1e-6), (i, j)


@pytest.mark.parametrize("n", [6, 8, 12])
def test_even_hemi_grid_has_no_straight_down_or_up_frame(n):
    ys = [grid_direction(i, j, n)[1] for j in range(n) for i in range(n)]
    assert max(ys) < 0.999  # even grid: the zenith falls between grid points, never on one
    assert min(ys) > -1e-9
    corners = [grid_direction(i, j, n) for i, j in ((0, 0), (n - 1, 0), (0, n - 1), (n - 1, n - 1))]
    assert all(abs(c[1]) < 1e-9 for c in corners)  # corners sit on the horizon


def test_frame_axes_are_orthonormal():
    for d in (grid_direction(2, 3, 8), np.array([0.0, 1.0, 0.0]), np.array([1.0, 0.0, 0.0])):
        r, u = frame_axes(d)
        m = np.array([r, u, d])
        assert np.allclose(m @ m.T, np.eye(3), atol=1e-9)
        assert np.dot(np.cross(r, u), d) > 0  # right-handed: right x up = towards the camera


def test_strip_bounds_pack_and_unpack():
    a = np.zeros((64, 64), np.float32)
    a[8:40, 16:48] = 1  # rows 1-4 covered from x=16 to 48
    words, rows, rad = strip_bounds(a)
    got = unpack_bounds(words)
    assert got[0] == (15, 17) and got[-1] == (15, 17)  # empty rows use the marker
    for r in range(1, 5):
        assert got[r][0] <= 8 and got[r][1] >= 24, got[r]  # 16/64*32 = 8, 48/64*32 = 24 (conservative)
    assert all(0 <= w < 2 ** 32 for w in words)
    assert 0 < rad <= 1
    empty_words, _, empty_rad = strip_bounds(np.zeros((64, 64), np.float32))
    assert unpack_bounds(empty_words) == [(15, 17)] * ROWS and empty_rad == 0


def test_nearest_seed_reaches_and_stops():
    solid = np.zeros((1, 160, 160), bool)
    solid[0, 10, 10] = True
    seed = nearest_seed(solid, reach=32)
    assert tuple(seed[0, 12, 13]) == (10, 10)
    assert tuple(seed[0, 50, 50]) == (10, 10)
    assert seed[0, 159, 159][0] < 0  # beyond the jumps (32+16+...+1 per axis): no seed, takes the frame mean


def test_bake_outputs_and_metadata(built, tmp_path_factory):
    imp = built.impostor
    assert imp is not None and imp.grid == 8 and imp.frame_px == 64 and imp.normal_px == 32
    assert imp.lod_index == len(built.lods)
    meta = built.metadata["impostor"]
    assert meta["mesh"] == f"{built.name}_LOD{len(built.lods)}_Impostor"
    assert len(meta["strip_bounds"]) == len(meta["silhouette_radius"]) == 64
    assert all(0 < r <= 1 for r in meta["silhouette_radius"])
    assert 2 <= meta["card_triangles"] <= 2 * ROWS
    d = tmp_path_factory.mktemp("imp")
    imp.write(str(d))
    color = imageio.read_png(d / imp.base_color_file())
    nd = imageio.read_png(d / f"{built.name}_Impostor_NormalDepth.png")
    assert color.shape == (512, 512, 4) and nd.shape == (256, 256, 4)
    alpha = color[..., 3]
    assert 0.05 < (alpha > 0.5).mean() < 0.9
    # empty texels keep a filled colour (no black halo under bilinear filtering) and a filled depth
    empty = alpha == 0
    assert empty.any()
    assert color[..., :3][empty].mean() > 0.05
    n = nd[..., :3] * 2 - 1
    assert np.allclose(np.linalg.norm(n, axis=-1), 1, atol=0.03)


def test_card_mesh_faces_frame_zero(built):
    imp = built.impostor
    m = imp.card_mesh()
    d0 = grid_direction(0, 0, imp.grid, imp.layout)
    tri = m.positions[m.indices]
    normals = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    assert np.all(normals @ d0 > 0)
    assert m.uv0.min() >= 0 and m.uv0.max() <= 1 / imp.grid + 1e-6  # atlas cell (0, 0) only
    assert np.all(np.linalg.norm(m.positions - imp.centre, axis=1) <= imp.radius * 1.5)


def test_bake_is_deterministic():
    a = api.build(_doc(), cache=None).impostor
    b = api.build(_doc(), cache=None).impostor
    assert a.files == b.files and a.strips == b.strips


def test_odd_grid_is_rejected_by_validation():
    doc = _doc(grid=7)
    assert any("grid" in e["path"] for e in api.validate(doc)["errors"])


@pytest.mark.parametrize("preset", ["broadleaf", "conifer"])
def test_bake_time_budget(preset):
    doc = sample(preset)
    node(doc, "out")["params"]["impostor"] = {"enabled": True}  # default 8x8, 256 px
    t = time.perf_counter()
    r = api.build(doc, cache=None)
    assert time.perf_counter() - t < 60, "impostor bake over budget"
    assert r.impostor.files


def test_export_includes_impostor(tmp_path, built):
    info = api.export(_doc(), ["glb", "fbx"], str(tmp_path), result=built)
    names = {os.path.basename(f) for f in info["files"]}
    assert f"{built.name}_Impostor_BaseColor.png" in names
    assert f"{built.name}_Impostor_NormalDepth.png" in names
    assert f"{built.name}_Impostor_Strips.png" in names
    d, _ = gltf.load(next(f for f in info["files"] if f.endswith(".glb")))
    card = [m for m in d["meshes"] if m["name"].endswith("_Impostor")]
    assert len(card) == 1
    mat = d["materials"][card[0]["primitives"][0]["material"]]
    assert mat["alphaMode"] == "MASK" and mat.get("doubleSided")
    exp = json.loads(open(next(f for f in info["files"] if f.endswith("_export.json")), encoding="utf-8").read())
    assert exp["impostor"]["grid"] == 8 and exp["impostor"]["files"]
    assert exp["impostor"]["mesh"] == card[0]["name"]


def test_fewer_strips_make_a_cheaper_card(built):
    imp = built.impostor
    full = imp.card_mesh().triangle_count
    imp.card_strips = 1
    try:
        one = imp.card_mesh()
        assert one.triangle_count == 2 < full
        assert imp.metadata()["card_triangles"] == 2
        # one strip covers every row's bounds
        u = one.uv1[:, 0]
        lefts = [r[0] for r in imp.union_rows if tuple(r) != (15, 17)]
        assert abs(u.min() - min(lefts) / 32) < 1e-6
    finally:
        imp.card_strips = 8


def test_strip_texture_matches_metadata():
    """The strip bounds a shader samples are the same numbers the metadata carries."""
    from treegen.impostor import ROWS, STEPS, strips_image, unpack_bounds

    strips = [[0x10F32100, 0xF0E1D2C3], [0x0F0F0F0F, 0x00000000]]
    img = imageio.decode_png(imageio.encode_png(strips_image(strips, [0.5, 1.0])))
    assert img.shape[:2] == (2, ROWS)
    for k, words in enumerate(strips):
        got = [(int(round(float(img[k, r, 0]) * STEPS)), int(round(float(img[k, r, 1]) * STEPS))) for r in range(ROWS)]
        assert got == unpack_bounds(words)
    assert abs(float(img[0, 0, 2]) - 0.5) < 1 / 255 and float(img[1, 0, 2]) == 1.0


def test_padded_frames_and_legacy_fallback(built):
    assert built.metadata["impostor"]["max_mip"] == 0
    result = api.build(_doc(grid=2, frame_px=256), cache=None)
    meta = result.metadata["impostor"]
    assert (meta["padding_px"], meta["max_mip"], meta["normal_px"]) == (8, 3, 128)
    rgba = imageio.decode_png(result.impostor.files[result.name + "_Impostor_BaseColor.png"])
    alpha = rgba[:, :, 3].reshape(2, 256, 2, 256)
    assert alpha.max() > 0
    for axis in (1, 3):
        assert not np.take(alpha, [*range(8), *range(248, 256)], axis=axis).any()


def test_frames_drawn_by_other_processes_are_the_same_bytes(built, monkeypatch):
    from treegen import frames
    from treegen.impostor import bake_impostor

    started = []
    real = frames.subprocess.Popen
    monkeypatch.setattr(frames, "WORTH_IT", 0.0)
    monkeypatch.setattr(frames.subprocess, "Popen", lambda cmd, **k: started.append(cmd) or real(cmd, **k))
    cfg = {"grid": 4, "frame_px": 32}
    files = {}
    for n in ("1", "3"):
        monkeypatch.setenv("TREEGEN_PROCESSES", n)
        files[n] = bake_impostor(built, cfg).files
    assert len(started) == 3 and files["1"] == files["3"]
    # a helper that cannot draw is made up for here
    monkeypatch.setattr(frames, "_program", lambda: [frames.sys.executable, "-c", "raise SystemExit(1)"])
    assert bake_impostor(built, cfg).files == files["1"]


def test_the_graphics_card_draws_the_same_pictures(built, monkeypatch):
    from treegen import gpu, imageio
    from treegen.impostor import bake_impostor

    if gpu.find()[0] is None:
        pytest.skip(gpu.find()[1])
    cfg = {"grid": 4, "frame_px": 64}
    monkeypatch.setenv("TREEGEN_GPU", "0")
    cpu = bake_impostor(built, cfg)
    monkeypatch.setenv("TREEGEN_GPU", "1")
    asked = []
    real = gpu.draw
    monkeypatch.setattr(gpu, "draw", lambda job, n: asked.append(real(job, n)) or asked[-1])
    card = bake_impostor(built, cfg)
    assert asked[0] is not None, gpu._failed
    assert list(cpu.files) == list(card.files)
    for name in cpu.files:
        if "Strips" in name:
            continue
        a, b = (imageio.decode_png(f[name]).astype(float) for f in (cpu.files, card.files))
        a, b = (x / 255 if x.max() > 1 else x for x in (a, b))
        assert a.shape == b.shape
        assert np.abs(a - b).mean() < 0.01 and (np.abs(a - b).max(-1) > 0.02).mean() < 0.05, name


def test_without_a_graphics_card_the_cores_draw(built, monkeypatch):
    from treegen import gpu
    from treegen.impostor import bake_impostor

    cfg = {"grid": 4, "frame_px": 32}
    monkeypatch.setenv("TREEGEN_GPU", "0")
    files = bake_impostor(built, cfg).files
    monkeypatch.setenv("TREEGEN_GPU", "1")
    monkeypatch.setattr(gpu, "_found", [None, "no graphics card was found"])
    assert bake_impostor(built, cfg).files == files

    class Lost:
        def __getattr__(self, name):
            raise RuntimeError("the driver went away")

    monkeypatch.setattr(gpu, "_found", [Lost(), "a card"])
    assert bake_impostor(built, cfg).files == files and gpu._found is None
