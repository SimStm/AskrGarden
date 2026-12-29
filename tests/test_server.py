"""Slice 5: the local editor server (routes, path confinement, local-only host)."""

import gzip
import http.client
import io
import json
import os
import shutil
import struct
import threading
import time
import zipfile
from pathlib import Path
from urllib.parse import quote

import pytest

from treegen import nativepick, project, server, spm as speedtree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def srv(tmp_path_factory):
    work = tmp_path_factory.mktemp("work")
    # the species library (tens of MB of textures) is not needed here
    shutil.copytree(os.path.join(ROOT, "samples"), work / "samples", ignore=shutil.ignore_patterns("library"))
    # library = the work folder: paths stay relative, as when the editor is pointed at one folder for everything
    s = server.make_server("127.0.0.1", 0, str(work), library=str(work), config_dir=str(work / ".config"))
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield s.server_address[1], work
    s.shutdown()
    s.server_close()


def call(port, method, path, body=None, host="127.0.0.1"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    data = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=data, headers={"Host": f"{host}:{port}", "Content-Type": "application/json"})
    r = c.getresponse()
    raw = r.read()
    ctype = r.getheader("Content-Type", "")
    return r.status, (json.loads(raw) if "json" in ctype else raw)


def test_nodes_and_presets(srv):
    port, _ = srv
    st, cat = call(port, "GET", "/api/nodes")
    assert st == 200 and "trunk" in {n["type"] for n in cat["nodes"]}
    st, pre = call(port, "GET", "/api/presets")
    assert st == 200 and "broadleaf" in pre["presets"]


def test_open_build_and_fetch_glb(srv):
    port, _ = srv
    st, listing = call(port, "GET", "/api/projects")
    assert "samples/broadleaf_textured.askrgarden" in listing["projects"]
    st, opened = call(port, "GET", "/api/project?path=samples/broadleaf_textured.askrgarden")
    assert st == 200 and opened["doc"]["name"] == "Broadleaf textured"
    st, info = call(port, "POST", "/api/build", {"doc": opened["doc"], "path": opened["path"], "lod": 0})
    assert st == 200 and info["ok"], info
    assert info["stats"]["lods"][0]["triangles"] > 1000 and info["skeleton"]
    assert not [w for w in info["warnings"] if "not found" in w["message"]]
    st, glb = call(port, "GET", f"/api/glb/{info['glb']}")
    assert st == 200 and glb[:4] == b"glTF" and len(glb) == info["bytes"]


def test_build_reports_graph_errors(srv):
    port, _ = srv
    _, new = call(port, "POST", "/api/new", {"preset": "conifer"})
    doc = new["doc"]
    doc["graph"]["edges"] = [e for e in doc["graph"]["edges"] if e["to"] != "bark.skeleton"]
    st, info = call(port, "POST", "/api/build", {"doc": doc})
    assert st == 200 and not info["ok"] and info["errors"][0]["node"] == "bark"


def test_a_node_not_yet_wired_does_not_block_the_build(srv):
    port, _ = srv
    _, new = call(port, "POST", "/api/new", {"preset": "conifer"})
    doc = new["doc"]
    doc["graph"]["nodes"].append({"id": "loose", "type": "wobble", "params": {}})
    st, info = call(port, "POST", "/api/build", {"doc": doc})
    assert st == 200 and info["ok"]
    assert any(w["node"] == "loose" and "not connected" in w["message"] for w in info["warnings"])


def test_save_reopen_round_trip_and_export(srv):
    port, work = srv
    _, new = call(port, "POST", "/api/new", {"preset": "broadleaf", "name": "Saved"})
    st, res = call(port, "POST", "/api/project", {"path": "projects/saved.askrgarden", "doc": new["doc"]})
    assert st == 200 and res["saved"]
    _, back = call(port, "GET", "/api/project?path=projects/saved.askrgarden")
    assert back["doc"] == new["doc"]
    st, ex = call(port, "POST", "/api/export", {"doc": back["doc"], "path": back["path"], "formats": ["glb"]})
    assert st == 200 and any(f.endswith(".glb") for f in ex["files"])
    assert all(not os.path.isabs(f) for f in ex["files"]) and (work / ex["out_dir"]).is_dir()


def test_paths_are_confined_to_the_working_folder(srv):
    port, _ = srv
    st, err = call(port, "GET", "/api/project?path=../../etc/passwd")
    assert st == 403
    st, _ = call(port, "GET", "/api/file?path=../secret.txt")
    assert st == 403
    _, new = call(port, "POST", "/api/new", {})
    st, _ = call(port, "POST", "/api/project", {"path": "../escape.askrgarden", "doc": new["doc"]})
    assert st == 403


def test_save_as_into_another_folder_rewrites_relative_paths(srv):
    port, work = srv
    _, new = call(port, "POST", "/api/new", {"preset": "broadleaf"})
    doc = new["doc"]
    mat = {"id": "m", "type": "pbr_material", "params": {"base_color": {"path": "textures/bark.png"}}}
    doc["graph"]["nodes"].append(mat)
    st, res = call(port, "POST", "/api/project", {"path": "a/one.askrgarden", "doc": doc, "from": None})
    assert st == 200 and res["rewritten"] == 1
    saved = next(n for n in res["doc"]["graph"]["nodes"] if n["id"] == "m")
    assert saved["params"]["base_color"]["path"] == "../textures/bark.png"
    # same folder: untouched, and no document is sent back
    st, res = call(port, "POST", "/api/project", {"path": "a/two.askrgarden", "doc": res["doc"], "from": "a/one.askrgarden"})
    assert st == 200 and res["rewritten"] == 0 and "doc" not in res
    # without "from" (older clients, the CLI) nothing is rewritten
    st, res = call(port, "POST", "/api/project", {"path": "b/c/three.askrgarden", "doc": doc})
    assert st == 200 and res["rewritten"] == 0


def test_non_local_host_is_refused(srv):
    port, _ = srv
    st, err = call(port, "GET", "/api/nodes", host="evil.example")
    assert st == 403


def test_import_manifest_and_files_listing(srv):
    port, _ = srv
    proj = "samples/broadleaf_textured.askrgarden"
    st, info = call(port, "POST", "/api/import", {"path": "textures/bark/bark_ropes_manifest.json", "project": proj})
    assert st == 200 and info["kind"] == "manifest" and "normal" in info["slots"]
    st, files = call(port, "GET", "/api/files?ext=.png&project=" + proj)
    assert "textures/leaves/leaf_atlas_BaseColor.png" in files["files"]
    st, png = call(port, "GET", "/api/file?path=samples/textures/leaves/leaf_atlas_BaseColor.png")
    assert st == 200 and png[:4] == b"\x89PNG"


def test_impostor_preview_route(srv):
    port, _ = srv
    st, opened = call(port, "GET", "/api/project?path=samples/broadleaf_textured.askrgarden")
    doc = opened["doc"]
    out = next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")
    out.setdefault("params", {})["impostor"] = {"enabled": False, "frame_px": 64}  # the preview bakes even when off
    st, info = call(port, "POST", "/api/impostor", {"doc": doc, "path": opened["path"]})
    assert st == 200 and info["ok"], info
    meta = info["metadata"]
    assert meta["grid"] == 8 and meta["frame_px"] == 64 and len(meta["strip_bounds"]) == 64
    st, png = call(port, "GET", f"/api/blob/{info['base_color']}")
    assert st == 200 and png[:8] == b"\x89PNG\r\n\x1a\n"
    st, png = call(port, "GET", f"/api/blob/{info['normal_depth']}")
    assert st == 200 and png[:4] == b"\x89PNG"


# ---- gallery, thumbnails, uploads, file operations, downloads ------------------------------------------------------

PROJ = "samples/broadleaf_textured.askrgarden"


def req(port, method, path, data=None, body=None, host="127.0.0.1"):
    """Like ``call`` but raw bytes in (``data``) and (status, headers, parsed body) out."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
    if body is not None:
        data = json.dumps(body).encode()
    c.request(method, path, body=data, headers={"Host": f"{host}:{port}", "Content-Type": "application/octet-stream"})
    r = c.getresponse()
    raw = r.read()
    headers = {k.lower(): v for k, v in r.getheaders()}
    return r.status, headers, (json.loads(raw) if "json" in headers.get("content-type", "") else raw)


def png_size(data: bytes) -> tuple[int, int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    w, h = struct.unpack(">II", data[16:24])
    return w, h, data[25]


def test_presets_report_categories(srv):
    port, _ = srv
    st, pre = call(port, "GET", "/api/presets")
    assert st == 200 and isinstance(pre["categories"], dict)


def test_gallery_lists_projects_folders_and_broken_files(srv):
    port, work = srv
    (work / "gallery" / "bad").mkdir(parents=True)
    (work / "gallery" / "bad" / "broken.askrgarden").write_text("{not json", encoding="utf-8")
    (work / "out" / "hidden").mkdir(parents=True)
    (work / "out" / "hidden" / "x.askrgarden").write_text("{}", encoding="utf-8")
    st, res = call(port, "POST", "/api/fs", {"op": "mkdir", "path": "gallery/empty"})
    assert st == 200 and res == {"ok": True, "path": "gallery/empty", "created": True}
    st, g = call(port, "GET", "/api/gallery")
    assert st == 200 and g["root"] == work.resolve().as_posix() and g["examples"] == []
    cards = {p["path"]: p for p in g["projects"]}
    card = cards[PROJ]
    assert card["name"] == "Broadleaf textured" and card["file"] == "broadleaf_textured.askrgarden"
    assert card["folder"] == "samples" and card["nodes"] > 3 and card["bytes"] > 1000
    assert isinstance(card["modified"], float) and isinstance(card["species"], str) and "error" not in card
    broken = cards["gallery/bad/broken.askrgarden"]
    assert broken["error"] and broken["folder"] == "gallery/bad"
    assert not any(p.startswith("out/") for p in cards)
    assert {"samples", "gallery", "gallery/bad", "gallery/empty"} <= set(g["folders"])
    assert "samples/textures" not in g["folders"] and g["folders"] == sorted(g["folders"])


def wait_picture(path):
    """The picture the server adds to a project file a moment after a save."""
    path = Path(path)
    for _ in range(300):
        png = project.picture(path, project.load(path))
        if png:
            return png
        time.sleep(0.1)
    raise AssertionError(f"no picture in {path}")


def test_thumbnail_is_kept_in_the_project_and_presets_use_the_disk_cache(srv):
    port, work = srv
    url = f"/api/thumb?path={PROJ}&size=128"
    file = work / PROJ
    before = file.stat().st_mtime_ns
    doc = project.load(file)
    st, h, png = req(port, "GET", url)
    assert st == 200 and h["content-type"] == "image/png" and h["cache-control"] == "private, max-age=3600"
    assert png_size(png) == (256, 256, 6)  # RGBA; a saved tree keeps one 256 px picture
    assert project.picture(file, doc) == png and project.load(file) == {**doc, "generator": project.load(file)["generator"]}
    assert file.stat().st_mtime_ns == before  # the tree did not change
    marker = png + b"kept"  # a marked copy proves the second answer is the kept picture, not a new render
    project.save(doc, file, marker)
    st, h, again = req(port, "GET", url)
    assert st == 200 and again == marker
    st, opened = call(port, "GET", f"/api/project?path={PROJ}")
    assert "preview" not in opened["doc"]
    changed = {**doc, "seed": doc["seed"] + 1}
    project.save(changed, file)  # another tree: the old picture stays in the file, but it is not served
    assert project.picture(file) == marker and project.picture(file, changed) is None
    st, h, fresh = req(port, "GET", url)
    assert st == 200 and fresh not in (marker, png) and project.picture(file, changed) == fresh
    project.save(doc, file)
    shipped = next((work / "samples" / "pictures").glob("conifer-*.png"))
    st, h, ready = req(port, "GET", "/api/thumb?preset=conifer&size=64")
    assert st == 200 and ready == shipped.read_bytes()
    shipped.unlink()  # a preset without its picture is drawn once
    st, h, p64 = req(port, "GET", "/api/thumb?preset=conifer&size=64")
    assert st == 200 and png_size(p64)[:2] == (64, 64)
    assert list((work / ".cache" / "thumbs").glob("*.png"))
    st, h, _ = req(port, "GET", "/api/thumb?preset=nope")
    assert st == 404
    st, h, _ = req(port, "GET", "/api/thumb?path=../outside.askrgarden")
    assert st == 403


def test_thumbnail_time_budget(srv):
    port, work = srv
    for p in (work / ".cache" / "thumbs").glob("*.png"):
        p.unlink()
    t0 = time.perf_counter()
    st, h, png = req(port, "GET", f"/api/thumb?path={PROJ}&size=256")
    assert time.perf_counter() - t0 < 3.0
    assert st == 200 and png_size(png)[:2] == (256, 256)


def test_thumbnail_of_a_broken_project_is_a_blank_png_with_the_error(srv):
    port, work = srv
    (work / "thumbbad").mkdir(exist_ok=True)
    (work / "thumbbad" / "b.askrgarden").write_text('{"format": "nope"}', encoding="utf-8")
    st, h, png = req(port, "GET", "/api/thumb?path=thumbbad/b.askrgarden")
    assert st == 200 and png_size(png)[:2] == (1, 1) and h["x-treegen-error"]
    h["x-treegen-error"].encode("ascii")


def test_upload_texture_mesh_and_manifest(srv):
    port, work = srv
    png = (work / "samples/textures/leaves/leaf_atlas_Normal.png").read_bytes()
    st, _, res = req(port, "POST", f"/api/upload?name=my%20leaf.png&project={PROJ}&kind=texture", png)
    assert st == 200 and res == {"path": "textures/my_leaf.png", "root_path": "samples/textures/my_leaf.png",
                                 "bytes": len(png), "reused": False}
    assert (work / "samples/textures/my_leaf.png").read_bytes() == png
    st, _, res = req(port, "POST", f"/api/upload?name=my%20leaf.png&project={PROJ}&kind=texture", png)
    assert res["reused"] and res["path"] == "textures/my_leaf.png"
    other = (work / "samples/textures/leaves/leaf_atlas_BaseColor.png").read_bytes()
    st, _, res = req(port, "POST", f"/api/upload?name=my%20leaf.png&project={PROJ}&kind=texture", other)
    assert st == 200 and res["path"] == "textures/my_leaf_2.png" and not res["reused"]
    st, _, res = req(port, "POST", "/api/upload?name=..%2F..%2F.evil.obj&project=&kind=mesh", b"v 0 0 0\n")
    assert st == 200 and res["root_path"] == "uploads/meshes/evil.obj" and res["path"] == "uploads/meshes/evil.obj"
    st, _, res = req(port, "POST", "/api/upload?name=bark_manifest.json&kind=manifest", b"{}")
    assert st == 200 and res["root_path"] == "uploads/textures/bark_manifest.json"
    st, _, err = req(port, "POST", "/api/upload?name=fake.png&kind=texture", b"GIF89a....")
    assert st == 400 and "PNG" in err["error"]
    st, _, err = req(port, "POST", "/api/upload?name=leaf.jpg&kind=texture", png)
    assert st == 400
    st, _, err = req(port, "POST", "/api/upload?name=x.png&kind=mesh", png)
    assert st == 400
    st, _, err = req(port, "POST", "/api/upload?name=x.png&project=../../evil.askrgarden&kind=texture", png)
    assert st == 403
    assert not (work.parent / "textures" / "x.png").exists()
    long = "a" * 150 + ".png"
    st, _, res = req(port, "POST", f"/api/upload?name={long}&kind=texture", png)
    assert st == 200 and len(res["path"].rsplit("/", 1)[-1]) == 100 and res["path"].endswith(".png")


def test_file_route_resolves_against_the_project_folder(srv):
    port, _ = srv
    st, png = call(port, "GET", f"/api/file?path=textures/leaves/leaf_atlas_BaseColor.png&project={PROJ}")
    assert st == 200 and png[:4] == b"\x89PNG"
    st, _ = call(port, "GET", f"/api/file?path=../../../secret.txt&project={PROJ}")
    assert st == 403
    st, _ = call(port, "GET", "/api/file?path=x.png&project=../../p.askrgarden")
    assert st == 403


def _texture_paths(doc):
    out = []
    for n in doc["graph"]["nodes"]:
        for k, v in (n.get("params") or {}).items():
            if isinstance(v, dict) and isinstance(v.get("path"), str):
                out.append(v["path"])
            elif k in ("pbrgen_manifest", "path") and isinstance(v, str) and v:
                out.append(v)
    return out


def test_fs_move_duplicate_rename_rewrite_texture_paths(srv):
    port, work = srv
    st, res = call(port, "POST", "/api/fs", {"op": "duplicate", "path": PROJ, "to": "fs/dup/tree.askrgarden"})
    assert st == 200 and res["ok"] and res["path"] == "fs/dup/tree.askrgarden" and res["rewritten_paths"] > 0
    assert (work / PROJ).is_file()
    _, opened = call(port, "GET", "/api/project?path=fs/dup/tree.askrgarden")
    paths = _texture_paths(opened["doc"])
    assert paths and all(p.startswith("../../samples/textures/") for p in paths)
    st, info = call(port, "POST", "/api/build", {"doc": opened["doc"], "path": opened["path"], "lod": 2})
    assert info["ok"] and not [w for w in info["warnings"] if "not found" in w["message"]]
    st, res = call(port, "POST", "/api/fs", {"op": "move", "path": "fs/dup/tree.askrgarden",
                                             "to": "fs/moved/deeper/tree2.askrgarden"})
    assert st == 200 and res["path"] == "fs/moved/deeper/tree2.askrgarden"
    assert not (work / "fs/dup/tree.askrgarden").exists()
    _, opened = call(port, "GET", "/api/project?path=fs/moved/deeper/tree2.askrgarden")
    assert all(p.startswith("../../../samples/textures/") for p in _texture_paths(opened["doc"]))
    before = (work / "fs/moved/deeper/tree2.askrgarden").read_bytes()
    st, res = call(port, "POST", "/api/fs", {"op": "rename", "path": "fs/moved/deeper/tree2.askrgarden",
                                             "to": "fs/moved/deeper/tree3.askrgarden"})
    assert st == 200 and res["rewritten_paths"] == 0
    assert (work / "fs/moved/deeper/tree3.askrgarden").read_bytes() == before
    # back next to the textures: paths return to their original form
    st, res = call(port, "POST", "/api/fs", {"op": "move", "path": "fs/moved/deeper/tree3.askrgarden",
                                             "to": "samples/back.askrgarden"})
    _, opened = call(port, "GET", "/api/project?path=samples/back.askrgarden")
    _, orig = call(port, "GET", f"/api/project?path={PROJ}")
    assert _texture_paths(opened["doc"]) == _texture_paths(orig["doc"])


def test_fs_refusals_and_trash(srv):
    port, work = srv
    call(port, "POST", "/api/fs", {"op": "duplicate", "path": PROJ, "to": "fs2/a.askrgarden"})
    st, _ = call(port, "POST", "/api/fs", {"op": "duplicate", "path": PROJ, "to": "fs2/a.askrgarden"})
    assert st == 409
    st, _ = call(port, "POST", "/api/fs", {"op": "move", "path": "fs2/a.askrgarden", "to": "fs2/a.txt"})
    assert st == 400
    st, _ = call(port, "POST", "/api/fs", {"op": "delete", "path": "samples/textures/bark/bark_ropes_manifest.json"})
    assert st == 400
    st, _ = call(port, "POST", "/api/fs", {"op": "move", "path": "fs2/a.askrgarden", "to": "../a.askrgarden"})
    assert st == 403
    st, _ = call(port, "POST", "/api/fs", {"op": "delete", "path": "../../x.askrgarden"})
    assert st == 403
    st, _ = call(port, "POST", "/api/fs", {"op": "mkdir", "path": "../outside"})
    assert st == 403
    for bad in (".hidden", "fs2/node_modules", "fs2/.git/x"):
        st, _ = call(port, "POST", "/api/fs", {"op": "mkdir", "path": bad})
        assert st == 400, bad
    st, _ = call(port, "POST", "/api/fs", {"op": "chmod", "path": "fs2/a.askrgarden"})
    assert st == 400
    st, res = call(port, "POST", "/api/fs", {"op": "delete", "path": "fs2/a.askrgarden"})
    assert st == 200 and res["ok"] and res["trashed"].startswith(".trash/") and res["path"] == res["trashed"]
    assert res["trashed"].endswith("_a.askrgarden")
    assert not (work / "fs2/a.askrgarden").exists() and (work / res["trashed"]).is_file()


def test_export_download_single_file_and_deterministic_zip(srv):
    port, work = srv
    _, new = call(port, "POST", "/api/new", {"preset": "bush", "name": "Dl Bush"})
    st, ex = call(port, "POST", "/api/export", {"doc": new["doc"], "formats": ["glb"], "delivery": "download"})
    assert st == 200 and ex["delivery"] == "download" and len(ex["files"]) == 1
    assert ex["filename"] == ex["files"][0] and ex["filename"].endswith(".glb")
    st, h, glb = req(port, "GET", f"/api/blob/{ex['download']}?name=my%20tree.glb")
    assert st == 200 and glb[:4] == b"glTF" and len(glb) == ex["bytes"]
    assert h["content-disposition"] == 'attachment; filename="my_tree.glb"'
    _, opened = call(port, "GET", f"/api/project?path={PROJ}")
    blobs = []
    for _ in range(2):
        st, ex = call(port, "POST", "/api/export", {"doc": opened["doc"], "path": PROJ, "formats": ["obj", "glb"],
                                                    "delivery": "download"})
        assert st == 200 and ex["filename"] == "broadleaf_textured.zip", ex
        st, h, z = req(port, "GET", f"/api/blob/{ex['download']}")
        assert st == 200 and len(z) == ex["bytes"] and "content-disposition" not in h
        blobs.append(z)
    assert blobs[0] == blobs[1]
    with zipfile.ZipFile(io.BytesIO(blobs[0])) as zf:
        names = zf.namelist()
        assert names == sorted(names) and any(n.endswith("_export.json") for n in names)
        assert all(i.date_time == (1980, 1, 1, 0, 0, 0) and i.compress_type == zipfile.ZIP_DEFLATED
                   for i in zf.infolist())
        assert sorted(ex["files"]) == sorted(names)
    st, ex = call(port, "POST", "/api/export", {"doc": new["doc"], "formats": ["glb"], "delivery": "download",
                                                "archive": "zip"})
    assert ex["filename"] == "dl_bush.zip" and len(ex["files"]) == 2
    assert any(f.endswith("_export.json") for f in ex["files"]) and any(f.endswith(".glb") for f in ex["files"])
    assert not [p for p in (work / ".cache" / "tmp").iterdir()]
    st, ex = call(port, "POST", "/api/export", {"doc": new["doc"], "formats": ["glb"], "delivery": "download",
                                               "variants": {"sapling": 1, "mature": 1}})
    assert st == 200 and ex["filename"].endswith(".zip") and sum(f.endswith(".glb") for f in ex["files"]) == 2
    assert any(f.endswith("_variants.json") for f in ex["files"])
    for bad in ({"variants": {"oak": 1}}, {"variants": {"mature": 1}, "formats": ["spm"]}):
        assert call(port, "POST", "/api/export", {"doc": new["doc"], "delivery": "download", **bad})[0] == 400
    st, _ = call(port, "POST", "/api/export", {"doc": new["doc"], "delivery": "email"})
    assert st == 400


def test_export_without_textures(srv):
    port, work = srv
    _, opened = call(port, "GET", f"/api/project?path={PROJ}")
    doc = opened["doc"]
    next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")["params"]["impostor"]["enabled"] = True
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["gltf", "obj", "usda", "fbx"],
                                                "out_dir": "out/notex", "textures": False})
    assert st == 200 and ex["delivery"] == "folder" and ex["out_dir"] == "out/notex"
    files = os.listdir(work / "out" / "notex")
    assert files and not [f for f in files if f.lower().endswith((".png", ".jpg", ".jpeg"))]
    gltf = json.loads((work / "out" / "notex" / "broadleaf_textured.gltf").read_text(encoding="utf-8"))
    assert "images" not in gltf and "textures" not in gltf
    assert all("Texture" not in json.dumps(m) for m in gltf["materials"])
    mtl = (work / "out" / "notex" / "broadleaf_textured.mtl").read_text(encoding="utf-8")
    assert "map_" not in mtl
    manifest = json.loads((work / "out" / "notex" / "broadleaf_textured_export.json").read_text(encoding="utf-8"))
    assert manifest["textures"] == [] and all(not m["textures"] for m in manifest["materials"].values())
    assert "impostor" not in manifest
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb"], "textures": False,
                                                "delivery": "download"})
    assert st == 200 and ex["files"] == ["broadleaf_textured.glb"]


def test_open_editor_prefers_an_app_window_and_falls_back(monkeypatch):
    found = server.find_app_browser()  # whatever this machine has; never installs anything
    assert found is None or os.path.isfile(found)
    opened, spawned = [], []
    monkeypatch.setattr(server.webbrowser, "open", lambda url: opened.append(url))
    monkeypatch.setattr(server.subprocess, "Popen", lambda args, **kw: spawned.append(args))
    monkeypatch.setattr(server, "find_app_browser", lambda: "/fake/msedge")
    assert server.open_editor("http://127.0.0.1:1/", app=True) == "app"
    assert spawned == [["/fake/msedge", "--app=http://127.0.0.1:1/"]] and not opened
    monkeypatch.setattr(server, "find_app_browser", lambda: None)
    assert server.open_editor("http://127.0.0.1:1/", app=True) == "browser" and opened


def test_cli_serve_passes_app(monkeypatch):
    from treegen import cli

    got = {}
    monkeypatch.setattr(server, "serve", lambda *a, **kw: got.update(args=a, kw=kw))
    assert cli.main(["serve", "--app", "--port", "0"]) == 0
    assert got["kw"] == {"app": True, "library": None, "exit_when_closed": False}


# ---- the user's library: saving on the computer, outside the app folder ------------------------------------------


@pytest.fixture(scope="module")
def lib_srv(tmp_path_factory):
    """An app folder with the samples and a separate library folder, as in a normal run."""
    app = tmp_path_factory.mktemp("app")
    lib = tmp_path_factory.mktemp("library")
    shutil.copytree(os.path.join(ROOT, "samples"), app / "samples", ignore=shutil.ignore_patterns("library"))
    s = server.make_server("127.0.0.1", 0, str(app), library=str(lib), config_dir=str(app / ".config"))
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield s.server_address[1], app, lib
    s.shutdown()
    s.server_close()


def test_saving_an_example_into_the_library_copies_its_textures_and_keeps_a_picture(lib_srv):
    port, app, lib = lib_srv
    st, opened = call(port, "GET", f"/api/project?path={PROJ}")
    assert st == 200 and opened["example"] is True
    dest = (lib / "oaks" / "mine.askrgarden").as_posix()
    st, res = call(port, "POST", "/api/project", {"path": dest, "doc": opened["doc"], "from": opened["path"]})
    assert st == 200 and res["path"] == dest and res["copied"], res
    for rel in res["copied"]:
        assert not rel.startswith("..") and (lib / "oaks" / rel).is_file()
    # the saved copy builds with its own textures and is not an example
    st, back = call(port, "GET", "/api/project?path=" + dest)
    assert st == 200 and back["example"] is False
    # saving stamps the running version in "generator"; an example may have been written by an older one
    assert {**back["doc"], "generator": None} == {**res["doc"], "generator": None}
    st, info = call(port, "POST", "/api/build", {"doc": back["doc"], "path": dest, "lod": 0})
    assert st == 200 and info["ok"] and not [w for w in info["warnings"] if "not found" in w["message"]]
    # saving again in place copies nothing more
    st, res2 = call(port, "POST", "/api/project", {"path": dest, "doc": back["doc"], "from": dest})
    assert st == 200 and res2["copied"] == [] and "doc" not in res2
    png = wait_picture(dest)
    assert not (lib / "thumbnails").exists()
    st, g = call(port, "GET", "/api/gallery")
    assert st == 200 and g["root"] == lib.resolve().as_posix()
    assert [(c["path"], c["folder"]) for c in g["projects"]] == [(dest, "oaks")] and g["folders"] == ["oaks"]
    assert any(c["path"] == PROJ and c["example"] for c in g["examples"])
    # export goes to the library by default; a duplicate carries the picture
    st, ex = call(port, "POST", "/api/export", {"doc": back["doc"], "path": dest, "formats": ["glb"], "delivery": "folder"})
    assert st == 200 and ex["out_dir"].startswith(lib.resolve().as_posix() + "/exports/")
    copy = (lib / "oaks" / "copy.askrgarden").as_posix()
    st, _ = call(port, "POST", "/api/fs", {"op": "duplicate", "path": dest, "to": copy})
    assert st == 200 and project.picture(copy, project.load(copy)) == png
    st, res = call(port, "POST", "/api/fs", {"op": "delete", "path": copy})
    assert st == 200 and (lib / ".trash").is_dir()


def test_library_layout_gallery_skips_support_folders_and_thumbnails_migrate(lib_srv):
    port, app, lib = lib_srv
    st, doc = call(port, "GET", f"/api/project?path={PROJ}")
    dest = (lib / "trees" / "conifer" / "pine.askrgarden").as_posix()
    st, res = call(port, "POST", "/api/project", {"path": dest, "doc": doc["doc"], "from": doc["path"]})
    assert st == 200, res
    st, ly = call(port, "GET", "/api/library")
    assert st == 200 and ly["root"] == lib.resolve().as_posix() and list(ly["kinds"]) == ["trees", "bushes", "grass"]
    trees = ly["kinds"]["trees"]
    assert {"name": "conifer", "files": ["pine"]} in trees["categories"] and "broadleaf" in trees["suggestions"]
    assert ly["kinds"]["bushes"]["categories"] == [] and ly["kinds"]["grass"]["files"] == []
    # support folders and dot folders hold no trees; a tree in some other folder is still listed
    for rel in ("textures/x", "exports/x", "layouts", "thumbnails/y", ".cache/z"):
        (lib / rel).mkdir(parents=True, exist_ok=True)
        (lib / rel / "hidden.askrgarden").write_text("{}", encoding="utf-8")
    (lib / "loose.askrgarden").write_text("{}", encoding="utf-8")
    st, g = call(port, "GET", "/api/gallery")
    paths = {c["path"] for c in g["projects"]}
    assert dest in paths and (lib / "loose.askrgarden").resolve().as_posix() in paths
    assert not [p for p in paths if "hidden" in p]
    assert {"trees", "trees/conifer"} <= set(g["folders"])
    # a thumbnail kept by an older version moves into the project on first read, and its file goes away
    png = wait_picture(dest)
    old = lib / "thumbnails" / "trees" / "conifer" / "pine.png"
    for kept in (old, lib / "trees" / "conifer" / "pine.treegen.png"):
        doc_now = project.load(dest)
        Path(dest).write_text(project.dumps(doc_now), encoding="utf-8")
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(png + b"old")
        st, h, got = req(port, "GET", f"/api/thumb?path={dest}")
        assert st == 200 and got == png + b"old" and not kept.exists()
        assert project.picture(dest, doc_now) == got
    # a move to another folder rewrites the texture paths and keeps the picture
    moved = (lib / "trees" / "palms" / "tall" / "pine.askrgarden").as_posix()
    st, _ = call(port, "POST", "/api/fs", {"op": "move", "path": dest, "to": moved})
    assert st == 200 and project.picture(moved, project.load(moved)) == png + b"old"
    # a tree saved outside the library is one file too
    outside = app.parent / "elsewhere" / "far.askrgarden"
    st, res = call(port, "POST", "/api/project", {"path": outside.as_posix(), "doc": doc["doc"], "from": doc["path"]})
    assert st == 200
    wait_picture(outside)
    assert not outside.with_name("far.treegen.png").exists()


def test_a_late_picture_never_undoes_a_newer_save(tmp_path):
    from treegen import api

    file = tmp_path / "t.askrgarden"
    first = api.new_project("bush")
    project.save(first, file, b"\x89PNG first")
    newer = {**first, "seed": first["seed"] + 1}
    project.save(newer, file)
    text = file.read_text(encoding="utf-8")
    assert project.set_picture(file, first, b"\x89PNG late") is False and file.read_text(encoding="utf-8") == text
    assert project.set_picture(file, newer, b"\x89PNG new") and project.picture(file, newer) == b"\x89PNG new"
    assert project.load(file)["seed"] == newer["seed"] and list(tmp_path.iterdir()) == [file]
    head = file.read_text(encoding="utf-8")[:200]
    assert '"preview"' in head  # near the start: a file manager reads only the beginning
    moved = json.loads(file.read_text(encoding="utf-8"))
    moved["editor"] = {"viewport": {"x": 5}}
    assert project.picture(file, project.loads(json.dumps(moved)))  # moving nodes around keeps the picture


def test_texture_picker_groups_and_adopt_for_a_tree_outside_the_app_folder(lib_srv):
    port, app, lib = lib_srv
    st, doc = call(port, "GET", f"/api/project?path={PROJ}")
    png = (app / "samples/textures/leaves/leaf_atlas_BaseColor.png").read_bytes()
    (lib / "textures" / "shared").mkdir(parents=True, exist_ok=True)
    (lib / "textures" / "shared" / "moss.png").write_bytes(png)
    proj = (lib / "trees" / "oak" / "mine.askrgarden").as_posix()
    st, res = call(port, "POST", "/api/project", {"path": proj, "doc": doc["doc"], "from": doc["path"]})
    assert st == 200
    st, f = call(port, "GET", "/api/files?ext=.png&project=" + proj)
    groups = {g["id"]: g["files"] for g in f["groups"]}
    assert list(groups) == ["project", "library", "app"]
    mine = [e for e in groups["project"] if e["abs"].endswith("leaf_atlas_BaseColor.png")]
    assert mine and not mine[0]["path"].startswith("..")
    # the library's texture is reachable by a relative path, the app's bundled ones are not
    assert [e["path"] for e in groups["library"]] == ["../../textures/shared/moss.png"]
    bundled = next(e for e in groups["app"] if e["abs"].endswith("samples/textures/leaves/leaf_atlas_BaseColor.png"))
    assert bundled["path"] is None
    assert "../../textures/shared/moss.png" in f["files"] and all(p is not None for p in f["files"])
    st, ad = call(port, "POST", "/api/adopt", {"project": proj, "source": bundled["abs"]})
    assert st == 200 and ad["copied"] and not ad["path"].startswith("..")
    assert (lib / "trees" / "oak" / ad["path"]).is_file()
    st, ad2 = call(port, "POST", "/api/adopt", {"project": proj, "source": groups["library"][0]["abs"]})
    assert st == 200 and ad2 == {"path": "../../textures/shared/moss.png", "copied": False}
    man = app / "samples/textures/bark/bark_ropes_manifest.json"
    st, ad3 = call(port, "POST", "/api/adopt", {"project": proj, "source": man.as_posix()})
    assert st == 200 and ad3["copied"] and ad3["path"].endswith("_manifest.json")
    assert [p for p in (lib / "trees" / "oak" / ad3["path"]).parent.iterdir() if p.suffix == ".png"]
    st, err = call(port, "POST", "/api/adopt", {"project": proj, "source": (app.parent / "x.png").as_posix()})
    assert st == 404 or st == 403
    st, err = call(port, "POST", "/api/adopt", {"project": proj, "source": (app / ".config" / "settings.json").as_posix()})
    assert st in (400, 404)


def test_browse_settings_and_what_the_server_refuses(lib_srv):
    port, app, lib = lib_srv
    st, b = call(port, "GET", "/api/browse")
    assert st == 200 and b["dir"] == lib.resolve().as_posix() and b["places"][0]["id"] == "library"
    (lib / "sub").mkdir(exist_ok=True)
    (lib / "sub" / "a.askrgarden").write_text("{}", encoding="utf-8")
    (lib / "sub" / "notes.txt").write_text("x", encoding="utf-8")
    from urllib.parse import quote
    st, b = call(port, "GET", "/api/browse?ext=.askrgarden&dir=" + quote((lib / "sub").as_posix()))
    assert st == 200 and [f["name"] for f in b["files"]] == ["a.askrgarden"] and b["parent"] == lib.resolve().as_posix()
    st, b = call(port, "GET", "/api/browse?dir=" + quote((lib / "nope" / "deeper").as_posix()))
    assert st == 200 and b["dir"] == lib.resolve().as_posix() and b["missing"]
    st, _ = call(port, "GET", "/api/browse?dir=relative/path")
    assert st == 400
    st, cfg = call(port, "GET", "/api/settings")
    assert st == 200 and cfg["library"] == lib.resolve().as_posix() and cfg["library_fixed"] is True
    assert cfg["library_default"].endswith("/AskrGarden")
    other = lib.parent / "other-library"
    st, cfg = call(port, "POST", "/api/settings", {"library": other.as_posix()})
    assert st == 200 and cfg["library"] == other.resolve().as_posix() and other.is_dir()
    assert json.loads((app / ".config" / "settings.json").read_text(encoding="utf-8"))["library"] == cfg["library"]
    st, _ = call(port, "POST", "/api/settings", {"library": "relative"})
    assert st == 400
    st, cfg = call(port, "POST", "/api/settings", {"library": lib.as_posix()})
    assert st == 200 and cfg["library"] == lib.resolve().as_posix()
    # only textures and meshes are served as files, wherever they are
    (lib / "secret.txt").write_text("x", encoding="utf-8")
    st, _ = call(port, "GET", "/api/file?path=" + quote((lib / "secret.txt").as_posix()))
    assert st == 403
    # a request from another web page (its Origin is not local) is refused
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("GET", "/api/nodes", headers={"Host": f"127.0.0.1:{port}", "Origin": "https://evil.example"})
    assert c.getresponse().status == 403
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("GET", "/api/nodes", headers={"Host": f"127.0.0.1:{port}", "Origin": f"http://127.0.0.1:{port}"})
    assert c.getresponse().status == 200


def test_documents_folder_exists():
    d = server.documents_dir()
    assert d.is_dir()


def test_layouts_save_list_rename_delete(srv):
    port, work = srv
    doc = {"format": "treegen-layout", "version": 1, "name": "Mine", "layout": {"kind": "tabs", "id": "g1", "tabs": ["graph"], "active": "graph"}}
    st, res = call(port, "POST", "/api/layouts", {"name": "Mine", "layout": doc})
    assert st == 200 and res["name"] == "Mine" and res["created"] is True
    assert (work / "layouts" / "Mine.json").is_file()
    st, res = call(port, "POST", "/api/layouts", {"name": "Mine", "layout": doc})
    assert st == 200 and res["created"] is False  # saving again overwrites
    st, res = call(port, "GET", "/api/layouts")
    assert st == 200 and [x["name"] for x in res["layouts"]] == ["Mine"] and res["layouts"][0]["data"] == doc
    # names are cleaned: no path parts, no reserved characters
    st, res = call(port, "POST", "/api/layouts", {"name": "../x:y*", "layout": doc})
    assert st == 200 and res["name"] == "xy"
    for bad in ("", "   ", "...", "CON"):
        st, _ = call(port, "POST", "/api/layouts", {"name": bad, "layout": doc})
        assert st == 400
    st, _ = call(port, "POST", "/api/layouts", {"name": "ok", "layout": [1]})
    assert st == 400
    st, res = call(port, "POST", "/api/layouts/rename", {"name": "Mine", "to": "Other"})
    assert st == 200 and res["name"] == "Other"
    st, res = call(port, "POST", "/api/layouts/rename", {"name": "Other", "to": "xy"})
    assert st == 409
    st, res = call(port, "GET", "/api/layouts")
    other = next(x for x in res["layouts"] if x["name"] == "Other")
    assert other["data"]["name"] == "Other"
    for name in ("Other", "xy"):
        st, _ = call(port, "POST", "/api/layouts/delete", {"name": name})
        assert st == 200
    st, _ = call(port, "POST", "/api/layouts/delete", {"name": "Other"})
    assert st == 404
    st, res = call(port, "GET", "/api/layouts")
    assert res["layouts"] == []


def test_export_impostor_flag(srv):
    """`impostor` on /api/export: left out = as the output node says (with a warning when that is off), true = bake."""
    port, work = srv
    _, opened = call(port, "GET", f"/api/project?path={PROJ}")
    doc = opened["doc"]
    imp = next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")["params"].setdefault("impostor", {})
    imp.update({"enabled": False, "grid": 6, "frame_px": 128})
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb"], "out_dir": "out/imp0"})
    assert st == 200 and not [f for f in ex["files"] if "Impostor" in f]
    assert any("impostor not exported" in w["message"] for w in ex["warnings"])
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb", "obj"],
                                                "out_dir": "out/imp1", "impostor": True})
    assert st == 200 and [f for f in ex["files"] if "Impostor" in f]
    assert not any("no card mesh" in w["message"] for w in ex["warnings"])
    assert [f for f in ex["files"] if f.endswith("_Impostor.obj")]
    assert "impostor" in json.loads((work / "out" / "imp1" / "broadleaf_textured_export.json").read_text(encoding="utf-8"))
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb"], "out_dir": "out/imp2",
                                                "impostor": False})
    assert st == 200 and not any("impostor" in w["message"] for w in ex["warnings"])
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb"], "impostor": True, "delivery": "folder",
                                                "out_dir": "out/imp2", "impostor_quality": "light"})
    made = json.loads((work / "out" / "imp2" / "broadleaf_textured_export.json").read_text(encoding="utf-8"))["impostor"]
    assert st == 200 and (made["grid"], made["frame_px"], made["normal_px"]) == (8, 128, 64)
    st, _ = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb"], "impostor_quality": "best"})
    assert st == 400
    st, _ = call(port, "POST", "/api/export", {"doc": doc, "path": PROJ, "formats": ["glb"], "impostor": "yes"})
    assert st == 400


def test_engine_package_routes(srv, tmp_path):
    port, work = srv
    st, out = call(port, "GET", "/api/engines")
    assert st == 200 and {e["id"] for e in out["engines"]} == {"unity", "godot", "unreal"}
    assert all({"available", "title", "reason"} <= set(e) for e in out["engines"])
    avail = [e["id"] for e in out["engines"] if e["available"]]
    dest = tmp_path / "ue_dest"
    dest.mkdir()
    st, err = call(port, "POST", "/api/engine-package", {"engine": "nope", "dest": str(dest)})
    assert st == 400 and "unknown engine" in err["error"]
    st, err = call(port, "POST", "/api/engine-package", {"engine": "unity"})
    assert st == 400 and "destination" in err["error"]
    st, err = call(port, "POST", "/api/engine-package", {"engine": "unity", "dest": str(tmp_path / "missing")})
    assert st == 400 and "does not exist" in err["error"]
    if "unity" in avail:
        (dest / "Assets").mkdir()
        (dest / "Packages").mkdir()
        st, res = call(port, "POST", "/api/engine-package", {"engine": "unity", "dest": str(dest)})
        assert st == 200 and res["mode"] == "project" and res["detected_project"] is True
        assert (dest / "Packages" / "br.dev.sims.askrgarden.forest" / "package.json").is_file()
        assert "gets focus" in res["hint"]
        st, res = call(port, "POST", "/api/engine-package", {"engine": "unity", "dest": str(dest), "zip": True})
        assert st == 200 and res["mode"] == "zip" and res["path"].endswith(".zip")
        assert os.path.isfile(res["path"])
    for e in out["engines"]:
        if not e["available"]:
            st, err = call(port, "POST", "/api/engine-package", {"engine": e["id"], "dest": str(dest)})
            assert st == 404 and "not present" in err["error"]


SPEEDTREE_SPM = (
    '<SpeedTree Version="8" VersionString="10.0.0" Title="test">'
    "<Generators>"
    '<Generator Type="Tree"><Name>Tree</Name><GUID>gt</GUID><Properties/></Generator>'
    '<Generator Type="Branch"><Name>Trunk</Name><GUID>gt0</GUID><Properties>'
    '<SplineProperty><Name>Spine:Length:Absolute</Name><Value>20</Value><Variance>0</Variance></SplineProperty>'
    '<Property><Name>Skin:Radius:Absolute</Name><Value>1</Value></Property>'
    "</Properties></Generator>"
    "</Generators>"
    "<Nodes>"
    '<Node Type="Tree"><GeneratorGUID>gt</GeneratorGUID><ParentGUID>root</ParentGUID><GUID>n0</GUID></Node>'
    '<Node Type="Branch"><GeneratorGUID>gt0</GeneratorGUID><ParentGUID>n0</ParentGUID><GUID>n1</GUID></Node>'
    "</Nodes>"
    "</SpeedTree>"
)

SPEEDTREE_TEXTURED_SPM = (
    '<SpeedTree Version="8" VersionString="10.0.0" Title="test">'
    "<Assets>"
    '<Material_v8 ID="1" Name="Bark"><TwoSided>false</TwoSided><CutoutMeshID>-1</CutoutMeshID>'
    '<Map Name="Color"><TexFilename>Bark/bark.png</TexFilename><TexEnabled>true</TexEnabled>'
    "<ColorX>1</ColorX><ColorY>1</ColorY><ColorZ>1</ColorZ></Map>"
    "</Material_v8></Assets>"
    "<Generators>"
    '<Generator Type="Tree"><Name>Tree</Name><GUID>gt</GUID><Properties/></Generator>'
    '<Generator Type="Branch"><Name>Trunk</Name><GUID>gt0</GUID><Properties>'
    '<SplineProperty><Name>Spine:Length:Absolute</Name><Value>20</Value><Variance>0</Variance></SplineProperty>'
    '<Property><Name>Skin:Radius:Absolute</Name><Value>1</Value></Property>'
    '<Property><Name>Materials:Branch:0:Material</Name><Value>1</Value></Property>'
    "</Properties></Generator>"
    "</Generators>"
    "<Nodes>"
    '<Node Type="Tree"><GeneratorGUID>gt</GeneratorGUID><ParentGUID>root</ParentGUID><GUID>n0</GUID></Node>'
    '<Node Type="Branch"><GeneratorGUID>gt0</GeneratorGUID><ParentGUID>n0</ParentGUID><GUID>n1</GUID></Node>'
    "</Nodes>"
    "</SpeedTree>"
)


def test_speedtree_import_project_browse_and_broken_file(srv):
    port, work = srv
    folder = work / "speedtree"
    folder.mkdir(exist_ok=True)
    spm = folder / "simple.spm"
    spm.write_bytes(gzip.compress(SPEEDTREE_SPM.encode("utf-8")))
    st, body = call(port, "GET", "/api/project?path=" + quote(spm.as_posix()))
    assert st == 200, body
    assert body["path"] == "Imported/simple/simple.askrgarden" and body["example"] is False
    stage = work / "Imported" / "simple"
    assert (stage / "simple.askrgarden").is_file() and project.load(stage / "simple.askrgarden")["format"] == "treegen"
    assert body["imported"]["kind"] == "speedtree" and body["imported"]["source"] == "simple.spm"
    report = body["imported"]["report"]
    assert report["format"] == "speedtree" and report["generators"]
    assert body["doc"]["format"] == "treegen"
    st, reopened = call(port, "GET", "/api/project?path=" + quote(body["path"]))
    assert st == 200 and reopened["example"] is False
    assert Path(reopened["doc"]["source"]["spm"]["original"]) == spm.resolve()
    st, v = call(port, "POST", "/api/validate", {"doc": body["doc"]})
    assert st == 200 and v["ok"] is True, v
    st, listing = call(port, "GET", "/api/browse?dir=" + quote(folder.as_posix()) + "&ext=.spm,.stt")
    assert st == 200 and [f["name"] for f in listing["files"]] == ["simple.spm"]
    broken = folder / "broken.spm"
    broken.write_bytes(b"not a speedtree file")
    st, err = call(port, "GET", "/api/project?path=" + quote(broken.as_posix()))
    assert st == 400 and "error" in err


def test_speedtree_import_stages_textures_with_the_project(srv):
    port, work = srv
    folder = work / "speedtree_assets"
    (folder / "Bark").mkdir(parents=True, exist_ok=True)
    (folder / "Bark" / "bark.png").write_bytes(server.EMPTY_PNG)
    spm = folder / "leafy.spm"
    spm.write_bytes(gzip.compress(SPEEDTREE_TEXTURED_SPM.encode("utf-8")))
    st, body = call(port, "GET", "/api/project?path=" + quote(spm.as_posix()))
    assert st == 200, body
    assert body["path"] == "Imported/leafy/leafy.askrgarden"
    stage = work / "Imported" / "leafy"
    assert (stage / "leafy.askrgarden").is_file()
    copied = sorted((stage / "leafy_textures").rglob("*.png"))
    assert copied and copied[0].name == "bark.png" and copied[0].read_bytes() == server.EMPTY_PNG
    doc = project.load(stage / "leafy.askrgarden")
    assert doc["name"] == body["doc"]["name"] and len(doc["graph"]["nodes"]) == len(body["doc"]["graph"]["nodes"])
    mat = next(n for n in doc["graph"]["nodes"] if n["type"] == "pbr_material")
    rel = mat["params"]["base_color"]["path"]
    assert not os.path.isabs(rel) and (stage / rel).is_file()
    # opening the same file again replaces the staged folder, keeping the same path
    st, again = call(port, "GET", "/api/project?path=" + quote(spm.as_posix()))
    assert st == 200 and again["path"] == body["path"] and (stage / "leafy.askrgarden").is_file()


def test_speedtree_import_reports_an_unwritable_library(tmp_path):
    app = tmp_path / "app"
    app.mkdir()
    blocker = tmp_path / "blocked.txt"
    blocker.write_text("x", encoding="utf-8")
    st = server.State(str(app), library=str(blocker), config_dir=str(tmp_path / "cfg"))
    spm = tmp_path / "tree.spm"
    spm.write_bytes(gzip.compress(SPEEDTREE_SPM.encode("utf-8")))
    with pytest.raises(server.ApiError) as exc:
        server.r_project_get(st, {"path": spm.as_posix()}, {})
    assert exc.value.status == 400 and "library folder" in str(exc.value)


def test_pick_route_uses_the_native_dialog(srv, monkeypatch):
    port, _ = srv
    calls = []

    def fake_pick(mode, title="", dir=None, name=None, ext=""):
        calls.append({"mode": mode, "title": title, "dir": dir, "name": name, "ext": ext})
        return "C:/trees/oak.askrgarden"

    monkeypatch.setattr(nativepick, "pick", fake_pick)
    st, res = call(port, "POST", "/api/pick", {"mode": "open", "title": "Open tree", "dir": "C:/trees",
                                               "ext": ".askrgarden"})
    assert st == 200 and res == {"path": "C:/trees/oak.askrgarden"}
    assert calls == [{"mode": "open", "title": "Open tree", "dir": "C:/trees", "name": None, "ext": ".askrgarden"}]
    monkeypatch.setattr(nativepick, "pick", lambda *a, **k: None)
    st, res = call(port, "POST", "/api/pick", {"mode": "folder", "title": "Choose"})
    assert st == 200 and res == {"path": None}
    st, err = call(port, "POST", "/api/pick", {"mode": "browse", "title": "x"})
    assert st == 400 and "mode" in err["error"]
    st, err = call(port, "POST", "/api/pick", {"mode": "open", "title": 5})
    assert st == 400

    def boom(*a, **k):
        raise RuntimeError("dialog crashed")

    monkeypatch.setattr(nativepick, "pick", boom)
    st, err = call(port, "POST", "/api/pick", {"mode": "save"})
    assert st == 500 and "dialog crashed" in err["error"]

    def bad_mode(*a, **k):
        raise ValueError("unknown pick mode 'x'")

    monkeypatch.setattr(nativepick, "pick", bad_mode)
    st, err = call(port, "POST", "/api/pick", {"mode": "open"})
    assert st == 400 and "unknown pick mode" in err["error"]


def test_pick_route_returns_501_when_native_dialogs_are_disabled(srv, monkeypatch):
    port, _ = srv
    monkeypatch.setenv(nativepick.ENV_NO_PICK, "1")
    st, err = call(port, "POST", "/api/pick", {"mode": "open", "title": "Open"})
    assert st == 501 and "disables native dialogs" in err["error"]


def test_export_spm_folder_and_download_for_a_preset(srv):
    port, work = srv
    _, new = call(port, "POST", "/api/new", {"preset": "broadleaf", "name": "Spm Export"})
    doc = new["doc"]
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "formats": ["spm"], "out_dir": "out/spm_only"})
    assert st == 200 and ex["delivery"] == "folder" and ex["out_dir"] == "out/spm_only"
    assert ex["files"] == ["out/spm_only/spm_export.spm", "out/spm_only/spm_export_leaves.obj"]
    spm_file = work / ex["files"][0]
    assert spm_file.is_file() and ex["spm"]["mode"] == "new"
    assert speedtree.load(spm_file).root_name == "Tree"
    assert any("its own draws" in w["message"] for w in ex["warnings"])
    assert not list((work / "out" / "spm_only").glob("*.glb"))
    # download: the leaf card goes with the .spm, so it is a zip
    st, dl = call(port, "POST", "/api/export", {"doc": doc, "formats": ["spm"], "delivery": "download"})
    assert st == 200 and dl["delivery"] == "download" and dl["filename"] == "spm_export.zip"
    assert dl["files"] == ["spm_export.spm", "spm_export_leaves.obj"] and dl["spm"]["mode"] == "new"
    st, h, raw = req(port, "GET", f"/api/blob/{dl['download']}")
    assert st == 200 and raw[:2] == b"PK" and len(raw) == dl["bytes"]
    # combined with a mesh format: the .spm sits beside the mesh files (and in the download zip)
    st, combo = call(port, "POST", "/api/export", {"doc": doc, "formats": ["glb", "spm"], "out_dir": "out/spm_combo"})
    assert st == 200 and "out/spm_combo/spm_export.spm" in combo["files"]
    assert any(f.endswith(".glb") for f in combo["files"]) and combo["spm"]["mode"] == "new"
    assert (work / "out" / "spm_combo" / "spm_export.spm").is_file()
    st, z = call(port, "POST", "/api/export", {"doc": doc, "formats": ["glb", "spm"], "delivery": "download"})
    assert st == 200 and z["filename"] == "spm_export.zip" and "spm_export.spm" in z["files"]


def test_export_spm_patches_a_copy_of_an_imported_project(srv):
    port, work = srv
    folder = work / "speedtree_patch"
    folder.mkdir(exist_ok=True)
    src = folder / "roundtrip.spm"
    src.write_bytes(gzip.compress(SPEEDTREE_SPM.encode("utf-8")))
    before = src.read_bytes()
    st, body = call(port, "GET", "/api/project?path=" + quote(src.as_posix()))
    assert st == 200 and body["path"] == "Imported/roundtrip/roundtrip.askrgarden"
    doc = body["doc"]
    trunk = next(n for n in doc["graph"]["nodes"] if n["type"] == "trunk")
    trunk["params"]["length"] = {"value": 15.0, "variance": 0.5}
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": body["path"], "formats": ["spm"],
                                                "out_dir": "out/spm_patched"})
    assert st == 200 and ex["files"] == ["out/spm_patched/roundtrip.spm"]
    assert ex["spm"]["mode"] == "patch" and ex["spm"]["changed"]
    patched = work / "out" / "spm_patched" / "roundtrip.spm"
    model = speedtree.load(patched)
    gens = {g.name: g for g in model.generators.values()}
    assert speedtree.scalar(gens["Trunk"], "Spine:Length:Absolute") == pytest.approx(15.0 / 0.3048, rel=1e-4)
    assert src.read_bytes() == before  # the original is untouched when writing a copy
    # write-back needs a source original, and needs spm in formats
    _, new = call(port, "POST", "/api/new", {"preset": "bush"})
    st, err = call(port, "POST", "/api/export", {"doc": new["doc"], "formats": ["spm"], "spm_write_back": True})
    assert st == 400 and "source.spm" in err["error"]
    st, err = call(port, "POST", "/api/export", {"doc": new["doc"], "formats": ["glb"], "spm_write_back": True})
    assert st == 400 and "spm" in err["error"]
    st, err = call(port, "POST", "/api/export", {"doc": new["doc"], "formats": ["spm"], "spm_write_back": "yes"})
    assert st == 400


def test_export_spm_write_back_overwrites_the_temporary_original(srv):
    port, work = srv
    folder = work / "speedtree_wb"
    folder.mkdir(exist_ok=True)
    src = folder / "wb.spm"
    src.write_bytes(gzip.compress(SPEEDTREE_SPM.encode("utf-8")))
    before = src.read_bytes()
    st, body = call(port, "GET", "/api/project?path=" + quote(src.as_posix()))
    assert st == 200
    doc = body["doc"]
    trunk = next(n for n in doc["graph"]["nodes"] if n["type"] == "trunk")
    trunk["params"]["length"] = {"value": 15.0, "variance": 0.5}
    st, ex = call(port, "POST", "/api/export", {"doc": doc, "path": body["path"], "formats": ["spm"],
                                                "spm_write_back": True})
    assert st == 200 and ex["delivery"] == "folder"
    assert ex["out_dir"] == "speedtree_wb" and ex["files"] == ["speedtree_wb/wb.spm"]
    assert ex["spm"]["mode"] == "patch"
    assert src.read_bytes() != before
    model = speedtree.load(src)
    gens = {g.name: g for g in model.generators.values()}
    assert speedtree.scalar(gens["Trunk"], "Spine:Length:Absolute") == pytest.approx(15.0 / 0.3048, rel=1e-4)


def test_files_of_older_versions_open_list_and_save_in_place(srv):
    port, work = srv
    old = work / "trees" / "legacy.treegen.json"
    old.parent.mkdir(exist_ok=True)
    shutil.copyfile(work / "samples" / "bush.askrgarden", old)
    st, opened = call(port, "GET", "/api/project?path=trees/legacy.treegen.json")
    assert st == 200
    listed = {p["file"] for p in call(port, "GET", "/api/gallery")[1]["projects"]}
    assert "legacy.treegen.json" in listed
    st, saved = call(port, "POST", "/api/project", {"path": opened["path"], "doc": opened["doc"], "from": opened["path"]})
    assert st == 200 and saved["path"] == "trees/legacy.treegen.json"
    assert not (work / "trees" / "legacy.askrgarden").exists()
    assert call(port, "POST", "/api/project", {"path": "trees/legacy.json", "doc": opened["doc"]})[0] == 400
    url = f"http://127.0.0.1:{port}/"
    assert server.project_url(url, str(old)).endswith("/trees/legacy.treegen.json")
    assert server.project_url(url, str(old) + ".missing") == server.project_url(url, None) == url


def test_the_person_says_how_many_cores_draw(lib_srv, monkeypatch):
    from treegen import frames

    port, app, lib = lib_srv
    monkeypatch.setattr(frames, "chosen", None)
    monkeypatch.delenv("TREEGEN_PROCESSES", raising=False)
    monkeypatch.setattr(frames.os, "cpu_count", lambda: 16)
    st, cfg = call(port, "GET", "/api/settings")
    assert st == 200 and (cfg["cores"], cfg["cores_used"], cfg["cores_all"]) == (0, 8, 16)
    st, cfg = call(port, "POST", "/api/settings", {"cores": 3})
    assert (cfg["cores"], cfg["cores_used"]) == (3, 3) and frames.limit() == 3
    assert call(port, "POST", "/api/settings", {"cores": 64})[1]["cores_used"] == 16  # never more than there are
    assert call(port, "POST", "/api/settings", {"cores": -1})[0] == 400
    assert call(port, "POST", "/api/settings", {"cores": 0})[1]["cores_used"] == 8


def test_the_person_says_whether_the_graphics_card_draws(lib_srv, monkeypatch):
    from treegen import gpu

    port, app, lib = lib_srv
    assert call(port, "GET", "/api/settings")[1]["gpu"] is True  # on until something says otherwise
    monkeypatch.setattr(gpu, "chosen", False)
    monkeypatch.setattr(gpu, "_found", [None, "no graphics card was found"])
    st, answer = call(port, "POST", "/api/settings", {"gpu": True})
    assert st == 400 and "no graphics card was found" in json.dumps(answer) and not gpu.chosen
    monkeypatch.setattr(gpu, "_found", [object(), "a card"])
    st, cfg = call(port, "POST", "/api/settings", {"gpu": True})
    assert st == 200 and cfg["gpu"] is True and gpu.chosen
    assert call(port, "POST", "/api/settings", {"gpu": "yes"})[0] == 400
    assert call(port, "POST", "/api/settings", {"gpu": False})[1]["gpu"] is False and not gpu.chosen


def test_a_computer_without_a_card_goes_back_to_the_cores_and_says_so(lib_srv, monkeypatch):
    from treegen import gpu

    port, app, lib = lib_srv
    saved = app / ".config" / "settings.json"
    doc = call(port, "POST", "/api/new", {"preset": "conifer"})[1]["doc"]
    for n in doc["graph"]["nodes"]:
        if n["type"] == "tree_output":
            n.setdefault("params", {})["impostor"] = {"enabled": True, "frame_px": 64}
    doc["seed"] = time.time_ns() % 10**9  # new in every run: a tree baked before is on disk and needs no card
    monkeypatch.delenv("TREEGEN_GPU")
    monkeypatch.setattr(gpu, "chosen", True)
    monkeypatch.setattr(gpu, "_found", [None, "no graphics card was found"])
    st, answer = call(port, "POST", "/api/impostor", {"doc": doc, "bake": True})
    assert st == 200 and answer["ok"] and answer["gpu_notice"] == {"kind": "missing", "reason": "no graphics card was found"}
    assert not gpu.chosen and json.loads(saved.read_text(encoding="utf-8"))["gpu"] is False
    # said again until the page answers that it was read, then never more
    assert "gpu_notice" in call(port, "POST", "/api/impostor", {"doc": doc})[1]
    assert call(port, "POST", "/api/settings", {"gpu_notice_read": True})[1]["gpu"] is False
    assert "gpu_notice" not in call(port, "POST", "/api/impostor", {"doc": doc, "bake": True})[1]
    # a card that stops half way is another reason
    class Lost:
        def __getattr__(self, name):
            raise RuntimeError("the driver went away")

    monkeypatch.setattr(gpu, "_found", [Lost(), "a card"])
    assert call(port, "POST", "/api/settings", {"gpu": True})[1]["gpu"] is True
    doc["seed"] += 1  # another tree
    answer = call(port, "POST", "/api/impostor", {"doc": doc, "bake": True})[1]
    assert answer["ok"] and answer["gpu_notice"]["kind"] == "failed" and not gpu.chosen
