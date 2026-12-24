"""Latest-wins async preview builds, draft detail scaling and cached PNG encoding."""

import http.client
import json
import os
import shutil
import threading

import numpy as np
import pytest

from treegen import api, graph, imageio, project, server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


def test_build_preview_glb_cancel_raises():
    doc = api.new_project("broadleaf")
    with pytest.raises(graph.BuildCancelled):
        api.build_preview_glb(doc, detail_scale=0.25, cancel=lambda: True)


def test_draft_build_has_fewer_triangles():
    doc = api.new_project("broadleaf")
    cache = graph.Cache()
    full_bytes, full = api.build_preview_glb(doc, cache=cache)
    draft_bytes, draft = api.build_preview_glb(doc, cache=cache, detail_scale=0.25)
    assert full_bytes[:4] == b"glTF" and draft_bytes[:4] == b"glTF"
    assert full["draft"] is False and draft["draft"] is True
    assert draft["stats"]["lods"][0]["triangles"] < full["stats"]["lods"][0]["triangles"]


def test_preview_glb_is_deterministic_with_shared_cache():
    doc = api.new_project("broadleaf")
    cache = graph.Cache()
    a, _ = api.build_preview_glb(doc, cache=cache)
    b, _ = api.build_preview_glb(doc, cache=cache)
    assert a == b


def test_textured_preview_glb_is_deterministic_with_encode_cache():
    doc = project.load(os.path.join(SAMPLES, "broadleaf_textured.askrgarden"))
    cache = graph.Cache()
    a, _ = api.build_preview_glb(doc, base_dir=SAMPLES, cache=cache)
    b, _ = api.build_preview_glb(doc, base_dir=SAMPLES, cache=cache)
    assert a[:4] == b"glTF" and a == b


def test_preview_carries_a_small_map_of_the_light_through_the_leaf(tmp_path):
    pic = np.full((1024, 1024, 3), 90, np.uint8)
    (tmp_path / "leaf.png").write_bytes(imageio.encode_png(pic))
    doc = api.new_project("broadleaf")
    leaf = next(n for n in doc["graph"]["nodes"] if n["id"] == "leaf_mat")
    leaf["params"].update(base_color={"path": "leaf.png"}, translucency={"path": "leaf.png"})

    def through(data):
        size = int.from_bytes(data[12:16], "little")
        doc, blob = json.loads(data[20:20 + size]), data[28 + size:]
        found = [m["extras"]["treegen"]["through_texture"] for m in doc["materials"]
                 if "through_texture" in m["extras"]["treegen"]]
        views = [doc["bufferViews"][doc["images"][doc["textures"][i]["source"]]["bufferView"]] for i in found]
        return [imageio.decode_png(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]) for v in views]

    data, _ = api.build_preview_glb(doc, base_dir=str(tmp_path), cache=None, detail_scale=0.25)
    assert [p.shape[:2] for p in through(data)] == [(512, 512)]
    api.export(doc, "glb", str(tmp_path / "out"), base_dir=str(tmp_path))
    assert through(next((tmp_path / "out").glob("*.glb")).read_bytes()) == []


def test_preview_builds_cancels_running_for_same_client():
    builds = server.PreviewBuilds()
    started, release = threading.Event(), threading.Event()
    ran = []

    def slow(cancel):
        ran.append("slow")
        started.set()
        release.wait(2.0)
        if cancel():
            raise graph.BuildCancelled()
        return "slow"

    def latest(cancel):
        ran.append("latest")
        return "latest"

    first = builds.submit("a", slow)
    assert started.wait(2.0)
    second = builds.submit("a", latest)
    assert first.cancel.is_set()
    release.set()
    assert first.wait() is None and first.cancelled
    assert second.wait() == "latest" and not second.cancelled and second.error is None
    assert ran == ["slow", "latest"]


def test_preview_builds_drops_stale_pending_for_same_client():
    builds = server.PreviewBuilds()
    started, release = threading.Event(), threading.Event()
    ran = []

    def blocker(cancel):
        ran.append("b")
        started.set()
        release.wait(2.0)
        return "b"

    def job_a1(cancel):
        ran.append("a1")
        return "a1"

    def job_a2(cancel):
        ran.append("a2")
        return "a2"

    b = builds.submit("b", blocker)
    assert started.wait(2.0)
    a1 = builds.submit("a", job_a1)
    a2 = builds.submit("a", job_a2)
    assert a1.cancelled and a1.done.is_set() and a1.wait() is None
    release.set()
    assert b.wait() == "b"
    assert a2.wait() == "a2"
    assert ran == ["b", "a2"]


@pytest.fixture(scope="module")
def srv(tmp_path_factory):
    work = tmp_path_factory.mktemp("work")
    shutil.copytree(SAMPLES, work / "samples", ignore=shutil.ignore_patterns("library"))
    s = server.make_server("127.0.0.1", 0, str(work), library=str(work), config_dir=str(work / ".config"))
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield s.server_address[1], work
    s.shutdown()
    s.server_close()


def call(port, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
    data = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}", "Content-Type": "application/json"})
    r = c.getresponse()
    raw = r.read()
    ctype = r.getheader("Content-Type", "")
    return r.status, (json.loads(raw) if "json" in ctype else raw)


def test_server_build_draft_and_full(srv):
    port, _ = srv
    st, new = call(port, "POST", "/api/new", {"preset": "broadleaf"})
    assert st == 200
    doc = new["doc"]
    st, full = call(port, "POST", "/api/build", {"doc": doc, "lod": 0})
    assert st == 200 and full["ok"] and full["draft"] is False
    st, draft = call(port, "POST", "/api/build", {"doc": doc, "lod": 0, "draft": True, "client": "editor-1"})
    assert st == 200 and draft["ok"] and draft["draft"] is True
    assert draft["stats"]["lods"][0]["triangles"] < full["stats"]["lods"][0]["triangles"]
    st, glb = call(port, "GET", f"/api/glb/{draft['glb']}")
    assert st == 200 and glb[:4] == b"glTF" and len(glb) == draft["bytes"]
