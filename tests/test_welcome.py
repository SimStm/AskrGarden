"""What the welcome window and Preferences > Forge apps ask the server: the automatic draft and the other apps."""
from __future__ import annotations

import json
import sys
import threading
import urllib.error
import urllib.request

import pytest

from treegen import draft, interop, server


@pytest.fixture
def srv(tmp_path):
    s = server.make_server("127.0.0.1", 0, str(tmp_path), library=str(tmp_path), config_dir=str(tmp_path / "config"))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1], tmp_path
    s.shutdown()
    s.server_close()


def call(port, method, path, body=None):
    rq = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                data=None if body is None else json.dumps(body).encode(),
                                headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(rq) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def fake_app(folder, manifest=True):
    """A source checkout of another Forge app whose command line answers the contract (or only ``--version``)."""
    pkg = folder / "runework"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    answer = {"format": "forge-app-manifest", "slug": "runework", "name": "RuneWork", "app_version": "1.2.3",
              "features": [{"name": "carve"}]}
    (pkg / "__main__.py").write_text(
        "import sys, json\n"
        f"if sys.argv[1] == 'manifest' and {manifest}: print(json.dumps({answer!r}))\n"
        "elif sys.argv[1] == '--version': print('runework 0.9.0')\n"
        "else: sys.exit(2)\n")
    return folder


def test_draft_is_kept_beside_the_settings_and_cleared(srv):
    port, tmp = srv
    assert call(port, "GET", "/api/draft") == (200, {"exists": False})
    doc = call(port, "POST", "/api/new", {"preset": "bush"})[1]["doc"]
    code, info = call(port, "POST", "/api/draft", {"doc": doc, "path": "trees/a.askrgarden", "example": False})
    assert code == 200 and info["exists"] and info["path"] == "trees/a.askrgarden" and info["saved"] > 0
    assert "doc" not in call(port, "GET", "/api/draft")[1]
    assert call(port, "GET", "/api/draft?doc=1")[1]["doc"] == doc
    assert not call(port, "GET", "/api/gallery")[1]["projects"]  # a draft is not a project
    assert call(port, "POST", "/api/draft", {"clear": True}) == (200, {"exists": False})
    assert not (tmp / "config" / draft.FILE).exists()


def test_a_broken_draft_is_ignored_and_a_bad_one_refused(srv):
    port, tmp = srv
    (tmp / "config").mkdir(exist_ok=True)
    (tmp / "config" / draft.FILE).write_text("{ not json")
    assert call(port, "GET", "/api/draft?doc=1") == (200, {"exists": False})
    assert call(port, "POST", "/api/draft", {"doc": {"name": "x"}})[0] == 400


def test_link_and_unlink_a_forge_app(srv, monkeypatch):
    port, tmp = srv
    monkeypatch.setattr(interop, "VENV_PYTHONS", (sys.executable,))
    monkeypatch.setattr(interop, "search", lambda slug: None)  # only what the user links
    monkeypatch.delenv("TREEGEN_PBRGEN", raising=False)
    assert call(port, "GET", "/api/apps")[1]["apps"] == []
    folder = fake_app(tmp / "RuneWork")
    code, r = call(port, "POST", "/api/apps", {"link": str(folder)})
    assert code == 200 and r["added"]["name"] == "RuneWork" and r["added"]["features"] == ["carve"], r
    assert [(a["slug"], a["found_by"]) for a in r["apps"]] == [("runework", "linked")]
    probed = call(port, "GET", "/api/apps?probe=1")[1]["apps"][0]
    assert probed["version"] == "1.2.3" and probed["contract"] is True
    (folder / "runework" / "__main__.py").unlink()  # moved away: the choice is shown with what is wrong
    broken = call(port, "GET", "/api/apps")[1]["apps"][0]
    assert broken["slug"] == "runework" and "holds no Forge app" in broken["problem"]
    assert call(port, "POST", "/api/apps", {"unlink": "runework"})[1]["linked"] == {}
    assert call(port, "POST", "/api/apps", {"link": str(tmp / "nothing")})[0] == 404
    assert call(port, "POST", "/api/apps", {})[0] == 400


def test_pbrokkr_link_is_its_own_setting(srv, monkeypatch):
    port, tmp = srv
    monkeypatch.setattr(interop, "VENV_PYTHONS", (sys.executable,))
    monkeypatch.setattr(interop, "search", lambda slug: None)
    monkeypatch.delenv("TREEGEN_PBRGEN", raising=False)
    folder = fake_app(tmp / "PBR", manifest=False)
    (folder / "runework").rename(folder / "pbrgen")
    r = call(port, "POST", "/api/apps", {"link": str(folder)})[1]
    assert r["added"]["slug"] == "pbrokkr" and r["added"]["version"] == "0.9.0" and r["added"]["contract"] is False
    assert call(port, "GET", "/api/settings")[1]["pbrgen"] == folder.as_posix()
    call(port, "POST", "/api/apps", {"unlink": "pbrokkr"})
    assert call(port, "GET", "/api/settings")[1]["pbrgen"] == ""
