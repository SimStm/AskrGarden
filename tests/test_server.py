"""Slice 5: the local editor server (routes, path confinement, local-only host)."""

import http.client
import json
import os
import shutil
import threading

import pytest

from treegen import server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def srv(tmp_path_factory):
    work = tmp_path_factory.mktemp("work")
    shutil.copytree(os.path.join(ROOT, "samples"), work / "samples")
    s = server.make_server("127.0.0.1", 0, str(work))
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
    assert "samples/broadleaf_textured.treegen.json" in listing["projects"]
    st, opened = call(port, "GET", "/api/project?path=samples/broadleaf_textured.treegen.json")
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
    st, res = call(port, "POST", "/api/project", {"path": "projects/saved.treegen.json", "doc": new["doc"]})
    assert st == 200 and res["saved"]
    _, back = call(port, "GET", "/api/project?path=projects/saved.treegen.json")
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
    st, _ = call(port, "POST", "/api/project", {"path": "../escape.treegen.json", "doc": new["doc"]})
    assert st == 403


def test_non_local_host_is_refused(srv):
    port, _ = srv
    st, err = call(port, "GET", "/api/nodes", host="evil.example")
    assert st == 403


def test_import_manifest_and_files_listing(srv):
    port, _ = srv
    proj = "samples/broadleaf_textured.treegen.json"
    st, info = call(port, "POST", "/api/import", {"path": "textures/bark/bark_ropes_manifest.json", "project": proj})
    assert st == 200 and info["kind"] == "manifest" and "normal" in info["slots"]
    st, files = call(port, "GET", "/api/files?ext=.png&project=" + proj)
    assert "textures/leaves/leaf_atlas_BaseColor.png" in files["files"]
    st, png = call(port, "GET", "/api/file?path=samples/textures/leaves/leaf_atlas_BaseColor.png")
    assert st == 200 and png[:4] == b"\x89PNG"


def test_impostor_preview_route(srv):
    port, _ = srv
    st, opened = call(port, "GET", "/api/project?path=samples/broadleaf_textured.treegen.json")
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
