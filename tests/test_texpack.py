"""Texture packs (treegen/texpack.py): .pbrpack / .zip import, defensive reading, the CLI and POST /api/texpack."""

from __future__ import annotations

import io
import json
import os
import shutil
import zipfile

import numpy as np
import pytest

from treegen import api, cli, imageio, project, texpack
from treegen.material import read_manifest

from .test_server import PROJ, req, srv  # noqa: F401  (srv is a fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BARK = os.path.join(ROOT, "samples", "textures", "bark", "bark_ropes_manifest.json")


def _zip(entries: dict, mode=zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", mode) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def _bark_pack(tmp_path, **kw) -> str:
    return texpack.write_pack(BARK, str(tmp_path / "bark.pbrpack"), kind="bark", **kw)


def _png_bytes():
    return imageio.encode_png(np.zeros((4, 4, 3), np.float32))


def _mini_manifest(**extra):
    return json.dumps({"generator": "pbrgen 2.0.0", "output_prefix": "mini", "normal_convention": "opengl",
                       "files": [{"map": "albedo", "file": "mini_Albedo.png", "channels": "RGBA", "bit_depth": 8,
                                  "color_space": "sRGB"}], **extra})


# ---- writer and reader -----------------------------------------------------------------------------------------------


def test_write_pack_is_deterministic_and_reads_back(tmp_path):
    a = texpack.write_pack(BARK, str(tmp_path / "a.pbrpack"), kind="bark", material={"tile_size_m": 0.8})
    b = texpack.write_pack(BARK, str(tmp_path / "b.pbrpack"), kind="bark", material={"tile_size_m": 0.8})
    assert open(a, "rb").read() == open(b, "rb").read()
    with zipfile.ZipFile(a) as zf:
        names = zf.namelist()
        assert names == sorted(names) and texpack.DESCRIPTOR in names and "bark_ropes_manifest.json" in names
        assert {i.date_time for i in zf.infolist()} == {(1980, 1, 1, 0, 0, 0)}
    info = texpack.describe_pack(a)
    assert info["kind"] == "bark" and info["name"] == "bark_ropes" and info["pack_version"] == 1
    assert info["params"] == {"name": "bark_ropes", "alpha_mode": "opaque", "double_sided": False, "tile_size_m": 0.8,
                              "tile_size_from_manifest": False}
    assert {"normal", "height", "occlusion", "roughness"} <= set(info["slots"])
    assert info["slots"]["normal"]["normal_convention"] == "opengl"


def test_import_extracts_and_matches_the_manifest_reader(tmp_path):
    pack = _bark_pack(tmp_path)
    base = tmp_path / "proj"
    base.mkdir()
    out = texpack.import_pack(open(pack, "rb").read(), str(base / "textures"), str(base))
    assert out["manifest"] == "textures/bark_ropes/bark_ropes_manifest.json" and not out["reused"]
    assert out["folder"] == "textures/bark_ropes" and out["kind"] == "bark"
    assert all(os.path.isfile(base / f) for f in out["files"])
    slots, extras, _ = read_manifest(str(base / out["manifest"]), str(base))
    assert slots["normal"]["path"] == "textures/bark_ropes/bark_ropes_Normal.png"
    # the sample manifest has no physical scale and the pack no tile size: nothing is forced
    assert "tile_size_m" not in out["params"]
    again = texpack.import_pack(open(pack, "rb").read(), str(base / "textures"), str(base))
    assert again["reused"] and again["manifest"] == out["manifest"]
    other = texpack.write_pack(BARK, str(tmp_path / "o.pbrpack"), kind="bark", material={"tile_size_m": 2.0})
    third = texpack.import_pack(open(other, "rb").read(), str(base / "textures"), str(base))
    assert third["folder"] == "textures/bark_ropes_2" and third["params"]["tile_size_m"] == 2.0


def test_plain_zip_and_name_override_and_wrapping_folder(tmp_path):
    folder = os.path.dirname(BARK)
    entries = {"bark_set/" + f: open(os.path.join(folder, f), "rb").read()
               for f in os.listdir(folder) if f.endswith((".png", ".json"))}
    entries["bark_set/bark_ropes_IMPORT_NOTES.md"] = b"notes"
    entries["__MACOSX/bark_set/._x.png"] = b"junk"
    out = texpack.import_pack(_zip(entries), str(tmp_path / "t"), str(tmp_path), name="My Bark!")
    assert out["pack_version"] == 0 and out["kind"] == "generic"
    assert out["folder"] == "t/My_Bark" and out["name"] == "My_Bark"  # a plain zip takes the given name
    pack = texpack.write_pack(BARK, str(tmp_path / "named.pbrpack"), kind="bark")
    named = texpack.import_pack(open(pack, "rb").read(), str(tmp_path / "t2"), str(tmp_path), name="Other")
    assert named["folder"] == "t2/bark_ropes"  # a pack names itself
    assert sorted(out["skipped"]) == ["__MACOSX/bark_set/._x.png", "bark_set/bark_ropes_IMPORT_NOTES.md"]


def test_kind_defaults_and_manifest_tile_size(tmp_path):
    man = json.loads(open(BARK, encoding="utf-8").read())
    man["physical_scale"] = {"tile_size_m": 0.6}
    folder = tmp_path / "set"
    shutil.copytree(os.path.dirname(BARK), folder)
    (folder / "bark_ropes_manifest.json").write_text(json.dumps(man), encoding="utf-8")
    leaf = texpack.write_pack(str(folder / "bark_ropes_manifest.json"), str(tmp_path / "l.pbrpack"), kind="leaf",
                              material={"atlas": [[0, 0, 0.5, 0.5], [0.5, 0, 1, 0.5]], "alpha_cutoff": 0.4})
    p = texpack.describe_pack(leaf)["params"]
    assert p["alpha_mode"] == "mask" and p["double_sided"] is True and p["alpha_cutoff"] == 0.4
    assert p["atlas"] == [[0.0, 0.0, 0.5, 0.5], [0.5, 0.0, 1.0, 0.5]]
    assert p["tile_size_m"] == 0.6 and p["tile_size_from_manifest"] is True  # from the manifest's physical_scale
    own = texpack.write_pack(str(folder / "bark_ropes_manifest.json"), str(tmp_path / "w.pbrpack"), kind="bark",
                             material={"tile_size_m": 1.5})
    p = texpack.describe_pack(own)["params"]
    assert p["tile_size_m"] == 1.5 and p["tile_size_from_manifest"] is False  # the descriptor wins


def test_pack_params_apply_to_a_material_node_and_build(tmp_path):
    pack = _bark_pack(tmp_path, material={"tile_size_m": 0.7})
    base = tmp_path / "p"
    base.mkdir()
    out = texpack.import_pack(open(pack, "rb").read(), str(base / "textures"), str(base))
    doc = api.new_project("broadleaf")
    node = next(n for n in doc["graph"]["nodes"] if n["id"] == "bark_mat")
    node["params"].update(pbrgen_manifest=out["manifest"], **out["params"])
    project.save(doc, base / "t.treegen.json")
    res = api.build(project.load(base / "t.treegen.json"), base_dir=str(base), lods=[0])
    mat = res.materials["bark_ropes"]
    assert mat.tile_size_m == 0.7 and set(mat.textures) >= {"normal", "roughness", "height"}
    assert not [w for w in res.warnings if "not found" in w["message"]]


# ---- defensive reading ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("entries,needle", [
    ({"../evil.png": b"x"}, "unsafe"),
    ({"/abs.png": b"x"}, "unsafe"),
    ({"C:/x.png": b"x"}, "unsafe"),
    ({"a/../../b.png": b"x"}, "unsafe"),
    ({"mini_manifest.json": _mini_manifest(), "mini.exe": b"MZ"}, "only PNG"),
    ({"mini_manifest.json": _mini_manifest(), "mini_Albedo.png": b"GIF89a"}, "not a PNG"),
    ({"mini_Albedo.png": _png_bytes()}, "exactly one"),
    ({"a_manifest.json": _mini_manifest(), "b_manifest.json": _mini_manifest()}, "2 manifests"),
    ({"mini_manifest.json": "{not json"}, "not valid JSON"),
    ({"mini_manifest.json": json.dumps({"files": []})}, "lists no files"),
    ({"mini_manifest.json": _mini_manifest(), "sub/dir/x.png": _png_bytes(), "other.png": _png_bytes()}, "flat"),
    ({"pbrpack.json": json.dumps({"format": "other"}), "mini_manifest.json": _mini_manifest()}, "format"),
    ({"pbrpack.json": json.dumps({"format": "pbrpack", "pack_version": 9}), "mini_manifest.json": _mini_manifest()},
     "version 9"),
    ({"pbrpack.json": json.dumps({"format": "pbrpack", "pack_version": 1, "kind": "rock"}),
      "mini_manifest.json": _mini_manifest()}, "kind"),
    ({"pbrpack.json": json.dumps({"format": "pbrpack", "pack_version": 1, "material": {"tile_size_m": 0}}),
      "mini_manifest.json": _mini_manifest()}, "tile_size_m"),
    ({"pbrpack.json": json.dumps({"format": "pbrpack", "pack_version": 1, "material": {"atlas": [[0, 0, 0, 1]]}}),
      "mini_manifest.json": _mini_manifest()}, "atlas"),
])
def test_bad_packs_are_refused(entries, needle):
    with pytest.raises(texpack.PackError) as e:
        texpack.read_pack(_zip(entries))
    assert needle in str(e.value)


def test_not_a_zip_and_limits(monkeypatch):
    with pytest.raises(texpack.PackError):
        texpack.read_pack(b"not a zip")
    monkeypatch.setattr(texpack, "MAX_MEMBERS", 2)
    with pytest.raises(texpack.PackError, match="too many"):
        texpack.read_pack(_zip({"a.png": _png_bytes(), "b.png": _png_bytes(), "c.png": _png_bytes()}))
    monkeypatch.setattr(texpack, "MAX_MEMBER_BYTES", 10)
    with pytest.raises(texpack.PackError, match="too large"):
        texpack.read_pack(_zip({"mini_manifest.json": _mini_manifest()}))
    monkeypatch.setattr(texpack, "MAX_MEMBER_BYTES", 64 * 1024 * 1024)
    monkeypatch.setattr(texpack, "MAX_TOTAL_BYTES", 10)
    with pytest.raises(texpack.PackError, match="too large"):
        texpack.read_pack(_zip({"mini_manifest.json": _mini_manifest()}))


def test_a_listed_file_that_is_missing_is_a_note_not_an_error():
    pack = texpack.read_pack(_zip({"mini_manifest.json": _mini_manifest()}))
    assert any("mini_Albedo.png" in n for n in pack["notes"])


# ---- CLI ------------------------------------------------------------------------------------------------------------


def test_cli_pack_textures_import_and_extract(tmp_path, capsys):
    out = str(tmp_path / "x.pbrpack")
    assert cli.main(["pack-textures", BARK, "-o", out, "--kind", "bark", "--tile-size", "0.9"]) == 0
    capsys.readouterr()
    assert cli.main(["import", out]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["kind"] == "bark" and info["params"]["tile_size_m"] == 0.9 and "normal" in info["slots"]
    assert cli.main(["import", out, "--extract", str(tmp_path / "ex")]) == 0
    got = json.loads(capsys.readouterr().out)
    assert os.path.isfile(tmp_path / "ex" / got["manifest"])
    bad = tmp_path / "bad.pbrpack"
    bad.write_bytes(b"nope")
    assert cli.main(["import", str(bad)]) == 1
    assert cli.main(["pack-textures", BARK, "-o", out, "--tile-size", "0"]) == 1


# ---- server ---------------------------------------------------------------------------------------------------------


def test_texpack_route_saved_project_and_unsaved(srv, tmp_path):  # noqa: F811
    port, work = srv
    pack = _bark_pack(tmp_path, material={"tile_size_m": 0.8})
    data = open(pack, "rb").read()
    st, _, res = req(port, "POST", f"/api/texpack?name=my%20bark.pbrpack&project={PROJ}", data)
    assert st == 200, res
    assert res["manifest"] == "textures/bark_ropes/bark_ropes_manifest.json" and res["kind"] == "bark"
    assert res["params"]["tile_size_m"] == 0.8 and res["reused"] is False
    assert (work / "samples" / res["manifest"]).is_file() and all((work / "samples" / f).is_file() for f in res["files"])
    st, _, again = req(port, "POST", f"/api/texpack?name=my%20bark.pbrpack&project={PROJ}", data)
    assert again["reused"] and again["manifest"] == res["manifest"]
    st, _, res = req(port, "POST", "/api/texpack?name=fresh.pbrpack", data)  # a document that was never saved
    assert st == 200 and res["manifest"] == "uploads/textures/bark_ropes/bark_ropes_manifest.json"
    assert (work / res["manifest"]).is_file()
    st, _, err = req(port, "POST", "/api/texpack?name=x.pbrpack", b"")
    assert st == 400
    st, _, err = req(port, "POST", "/api/texpack?name=x.pbrpack", b"PK not really")
    assert st == 400 and "zip" in err["error"]
    st, _, err = req(port, "POST", "/api/texpack?name=x.pbrpack", _zip({"../evil.png": b"x"}))
    assert st == 400 and "unsafe" in err["error"]
    st, _, err = req(port, "POST", "/api/texpack?name=x.pbrpack&project=../../evil.treegen.json", data)
    assert st == 403
    assert not (work.parent / "textures").exists()
