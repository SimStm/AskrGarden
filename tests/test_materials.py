"""Slice 4: PBR materials, PBRGenerator manifests, texture preparation, PNG codec."""

import json
import os

import numpy as np
import pytest

from treegen import api, imageio, project
from treegen.io import gltf
from treegen.material import Material, TextureRef, read_manifest, texture_ref
from treegen.textures import TextureExporter

from .helpers import node, sample

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def _png(path, img, bits=8):
    imageio.write_png(path, img, bits)
    return str(path)


def _ramp(h=8, w=8):
    return np.tile(np.linspace(0, 1, w, dtype=np.float32), (h, 1))


# ---- PNG codec ----------------------------------------------------------------------------------------------------


def test_png_round_trip_8_and_16_bit(tmp_path):
    rng = np.random.default_rng(0)
    for c in (1, 2, 3, 4):
        img = rng.random((13, 7, c)).astype(np.float32)
        for bits in (8, 16):
            back = imageio.read_png(_png(tmp_path / f"x{c}_{bits}.png", img, bits))
            assert back.shape == img.shape
            assert np.abs(back - img).max() <= 0.5 / (255 if bits == 8 else 65535) + 1e-6


def test_png_keeps_rgb_under_zero_alpha(tmp_path):
    img = np.zeros((4, 4, 4), np.float32)
    img[..., 0] = 0.8
    img[..., 1] = 0.4  # alpha stays 0 everywhere
    back = imageio.read_png(_png(tmp_path / "a.png", img))
    assert np.allclose(back[..., 0], 0.8, atol=1 / 255) and np.allclose(back[..., 3], 0)


def test_png_encoder_is_deterministic_and_nan_safe():
    img = _ramp()
    img[0, 0] = np.nan
    assert imageio.encode_png(img) == imageio.encode_png(img)


# ---- manifest import ------------------------------------------------------------------------------------------------


def test_sample_manifest_fills_slots():
    folder = os.path.join(SAMPLES, "textures", "bark")
    slots, extras, notes = read_manifest(os.path.join(folder, "bark_ropes_manifest.json"), SAMPLES)
    assert slots["normal"]["path"] == "textures/bark/bark_ropes_Normal.png"
    assert slots["normal"]["normal_convention"] == "opengl"
    assert slots["height"]["color_space"] == "linear"
    assert slots["occlusion"]["path"].endswith("_AO.png")
    # the standalone roughness row wins over the packed MaskMap's "1-roughness" channel
    assert slots["roughness"]["path"].endswith("_Roughness.png") and "invert" not in slots["roughness"]
    assert notes == []  # curvature and cavity are known maps with no tree slot: skipped quietly


def test_engine_profile_packed_map_and_directx_normal(tmp_path):
    manifest = {
        "profile": "unity_hdrp", "normal_convention": "directx",
        "physical_scale": {"tile_size_m": 1.5},
        "files": [
            {"map": "albedo", "file": "t_Albedo.png", "channels": "RGBA", "color_space": "sRGB"},
            {"map": "normal", "file": "t_Normal.png", "channels": "RGB", "color_space": "linear"},
            {"map": "packed", "file": "t_MaskMap.png", "color_space": "linear",
             "channels": {"R": "metallic", "G": "ao", "B": "1", "A": "smoothness"}},
        ],
    }
    path = tmp_path / "t_manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    slots, extras, _ = read_manifest(str(path), str(tmp_path))
    assert slots["base_color"] == {"path": "t_Albedo.png", "color_space": "srgb", "channel": "rgba"}
    assert slots["normal"]["normal_convention"] == "directx"
    assert slots["metallic"]["channel"] == "r" and slots["occlusion"]["channel"] == "g"
    assert slots["roughness"] == {"path": "t_MaskMap.png", "color_space": "linear", "channel": "a", "invert": True}
    assert extras == {"tile_size_m": 1.5}


def test_material_node_reads_manifest_and_explicit_slot_wins():
    doc = project.load(os.path.join(SAMPLES, "broadleaf_textured.askrgarden"))
    r = api.build(doc, base_dir=SAMPLES, lods=[0], cache=None)
    bark = next(m for m in r.lods[0].meshes if m.kind == "bark").material
    leaves = next(m for m in r.lods[0].meshes if m.kind == "leaves").material
    assert bark.textures["base_color"].path == "textures/bark/bark_ropes_BaseColor.png"
    assert {"normal", "roughness", "occlusion", "height"} <= set(bark.textures)
    assert leaves.textures["base_color"].channel == "rgba" and len(leaves.atlas) == 4
    assert not [w for w in r.warnings if "not found" in w["message"]]


def test_missing_manifest_is_a_warning_not_an_error():
    doc = sample()
    node(doc, "bark_mat")["params"]["pbrgen_manifest"] = "nope/missing_manifest.json"
    r = api.build(doc, lods=[0], cache=None)
    assert any("manifest not found" in w["message"] for w in r.warnings)


# ---- texture preparation ----------------------------------------------------------------------------------------------


def _mat(tmp_path, **slots):
    m = Material("m", alpha_mode=slots.pop("alpha_mode", "opaque"))
    for slot, value in slots.items():
        m.textures[slot] = texture_ref(slot, value, str(tmp_path))
    return m


def test_directx_normal_is_flipped_for_gltf(tmp_path):
    n = np.zeros((4, 4, 3), np.float32)
    n[..., 0], n[..., 1], n[..., 2] = 0.5, 0.2, 1.0
    _png(tmp_path / "n.png", n)
    m = _mat(tmp_path, normal={"path": "n.png", "normal_convention": "directx"})
    tex = TextureExporter("p", "gltf")
    name = tex.normal(m, "opengl")
    (tmp_path / name).write_bytes(tex.files[name])
    back = imageio.read_png(tmp_path / name)
    assert np.allclose(back[..., 1], 0.8, atol=1 / 255)
    assert tex.listing[-1]["converted_from"] == "directx"
    # an OpenGL map is copied byte for byte
    m2 = _mat(tmp_path, normal={"path": "n.png", "normal_convention": "opengl"})
    t2 = TextureExporter("p", "gltf")
    assert t2.files[t2.normal(m2)] == (tmp_path / "n.png").read_bytes()


def test_metallic_roughness_packing_from_smoothness_alpha(tmp_path):
    mask = np.zeros((4, 8, 4), np.float32)
    mask[..., 0] = 1.0  # metallic
    mask[..., 3] = _ramp(4, 8)  # smoothness
    _png(tmp_path / "mask.png", mask)
    m = _mat(tmp_path, roughness={"path": "mask.png", "channel": "a", "invert": True},
             metallic={"path": "mask.png", "channel": "r"})
    tex = TextureExporter("p", "gltf")
    name = tex.metallic_roughness(m)
    (tmp_path / name).write_bytes(tex.files[name])
    back = imageio.read_png(tmp_path / name)
    assert np.allclose(back[..., 0], 1)
    assert np.allclose(back[..., 1], 1 - _ramp(4, 8), atol=1 / 255)  # G = roughness
    assert np.allclose(back[..., 2], 1)  # B = metallic


def test_opacity_goes_into_base_colour_alpha(tmp_path):
    _png(tmp_path / "c.png", np.full((4, 4, 3), 0.5, np.float32))
    _png(tmp_path / "o.png", _ramp(4, 4))
    m = _mat(tmp_path, base_color={"path": "c.png"}, opacity={"path": "o.png", "channel": "r"}, alpha_mode="mask")
    tex = TextureExporter("p", "gltf")
    name = tex.base_color(m)
    (tmp_path / name).write_bytes(tex.files[name])
    back = imageio.read_png(tmp_path / name)
    assert back.shape[2] == 4 and np.allclose(back[..., 3], _ramp(4, 4), atol=1 / 255)
    # opaque material: opacity is ignored and the colour copied as is
    m.alpha_mode = "opaque"
    t2 = TextureExporter("p", "gltf")
    assert t2.files[t2.base_color(m)] == (tmp_path / "c.png").read_bytes()


def test_textured_glb_embeds_images_with_right_samplers(tmp_path):
    doc = project.load(os.path.join(SAMPLES, "broadleaf_textured.askrgarden"))
    info = api.export(doc, "glb", str(tmp_path), base_dir=SAMPLES)
    d, _ = gltf.load(next(f for f in info["files"] if f.endswith(".glb")))
    assert len(d["images"]) >= 5 and all("bufferView" in im for im in d["images"])
    mats = {m["name"]: m for m in d["materials"]}
    bark, leaves = mats["bark"], mats["leaves"]
    assert "metallicRoughnessTexture" in bark["pbrMetallicRoughness"]
    assert "normalTexture" in bark and "occlusionTexture" in bark
    samp = lambda m, k: d["textures"][m["pbrMetallicRoughness"][k]["index"]].get("sampler")  # noqa: E731
    assert d["samplers"][samp(bark, "baseColorTexture")]["wrapS"] == 10497  # repeat
    assert d["samplers"][samp(leaves, "baseColorTexture")]["wrapS"] == 33071  # clamp
    assert leaves["alphaMode"] == "MASK"


def test_png_filters_match_the_format_definition():
    """Every row filter, alone and mixed, against the scalar rule of the PNG specification."""
    def slow(raw, h, stride, bpp):
        out = np.zeros((h, stride), int)
        for y in range(h):
            kind, *line = raw[y * (stride + 1):(y + 1) * (stride + 1)]
            for i, v in enumerate(line):
                a = out[y, i - bpp] if i >= bpp else 0
                b = out[y - 1, i] if y else 0
                c = out[y - 1, i - bpp] if y and i >= bpp else 0
                paeth = min((abs(b - c), 0, a), (abs(a - c), 1, b), (abs(a + b - 2 * c), 2, c))[2]
                out[y, i] = (v + (0, a, b, (a + b) // 2, paeth)[kind]) % 256
        return out

    rng = np.random.default_rng(3)
    for h, w, bpp in ((1, 1, 1), (1, 7, 3), (9, 1, 4), (13, 17, 1), (12, 5, 4), (6, 9, 8)):
        for kinds in ([0] * h, [1] * h, [2] * h, [3] * h, [4] * h, rng.integers(0, 3, h), rng.integers(0, 5, h)):
            raw = np.column_stack([kinds, rng.integers(0, 256, (h, w * bpp))]).astype(np.uint8).tobytes()
            assert np.array_equal(imageio._unfilter(raw, h, w * bpp, bpp), slow(raw, h, w * bpp, bpp))
    with pytest.raises(imageio.ImageError, match="truncated"):
        imageio._unfilter(b"\0\0", 4, 8, 4)


def test_maps_are_remembered_between_builds_and_follow_the_file(tmp_path, monkeypatch):
    path = tmp_path / "n.png"
    imageio.write_png(path, np.full((4, 4, 3), 0.25))
    mat = Material(name="m", textures={"normal": TextureRef(slot="normal", path="n.png", abs_path=str(path),
                                                            color_space="linear", normal_convention="directx")})

    def made():
        tex = TextureExporter("p", "gltf")
        return tex.files[tex.normal(mat, "opengl")]

    first = made()
    encode = imageio.encode_png
    monkeypatch.setattr(imageio, "encode_png", lambda *a, **k: pytest.fail("encoded again"))
    assert made() == first
    monkeypatch.setattr(imageio, "encode_png", encode)
    imageio.write_png(path, np.full((8, 4, 3), 0.75))
    later = path.stat().st_mtime_ns + 1_000_000_000  # both writes can land on the same clock tick
    os.utime(path, ns=(later, later))
    assert imageio.decode_png(made()).shape == (8, 4, 3)
