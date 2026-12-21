"""Make textures with PBRGenerator (treegen/pbrgen.py): locating it, running it, the routes, the CLI.

The suite does not depend on the sibling repository: a FAKE PBRGenerator (a tiny ``pbrgen`` package in a temp folder
that mimics the CLI contract: ``--version``, ``params --json``, ``generate INPUT --kind K --pack KIND -o DIR --set ...``)
is launched with the test interpreter. One optional test at the end runs the real sibling checkout when it exists."""

from __future__ import annotations

import http.client
import json
import os
import sys
import threading
import time

import numpy as np
import pytest

from treegen import api, cli, imageio, interop, pbrgen, project, server

FAKE_MAIN = '''
import argparse, json, os, shutil, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if argv[:1] == ["--version"]:
    print("pbrgen 9.9.9")
    sys.exit(0)
if argv[:1] == ["params"]:
    h = {"help_en": "english help", "help_pt": "ajuda", "tip_en": "tip", "tip_pt": "dica"}
    print(json.dumps({"resize": dict(default=0, choices=None, range=[0, 4096, 256], **h),
                      "seam_mode": dict(default="none", choices=["none", "periodic"], range=None, **h),
                      "tile_size_m": dict(default=0.0, choices=None, range=[0.0, 20.0, 0.1], **h),
                      "normal_strength": dict(default=4.0, choices=None, range=[0.0, 40.0, 0.25], **h)}))
    sys.exit(0)
ap = argparse.ArgumentParser(prog="pbrgen")
sub = ap.add_subparsers(dest="cmd", required=True)
g = sub.add_parser("generate")
g.add_argument("input")
g.add_argument("-p", "--preset")
g.add_argument("-o", "--out", required=True)
g.add_argument("--set", action="append", default=[])
g.add_argument("--kind")
if not os.environ.get("FAKE_NO_PACK"):
    g.add_argument("--pack", nargs="?", const="generic")
a = ap.parse_args(argv)
print("args:", json.dumps(argv))
stem = os.path.splitext(os.path.basename(a.input))[0]
if "fail" in stem:
    print("error: cannot process the photo: it is not an image", file=sys.stderr)
    sys.exit(1)
if "slow" in stem:  # waits for the test to create "release" (at most 60 s)
    for _ in range(600):
        if os.path.exists(os.path.join(HERE, "release")):
            break
        time.sleep(0.1)
sets = dict(s.split("=", 1) for s in a.set)
prefix = sets.get("output_prefix", stem)
os.makedirs(a.out, exist_ok=True)
rows = [("albedo", "Albedo", "RGB", "sRGB"), ("normal", "Normal", "RGB", "linear"), ("roughness", "Roughness", "gray", "linear"),
        ("ao", "AO", "gray", "linear"), ("height", "Height", "gray", "linear")]
files = []
for name, suffix, ch, cs in rows:
    f = f"{prefix}_{suffix}.png"
    shutil.copyfile(os.path.join(HERE, "tile.png"), os.path.join(a.out, f))
    files.append({"map": name, "file": f, "channels": ch, "bit_depth": 8, "color_space": cs,
                  **({"normal_convention": "opengl"} if name == "normal" else {})})
manifest = {"generator": "pbrgen 9.9.9", "output_prefix": prefix, "normal_convention": "opengl", "files": files}
mpath = os.path.join(a.out, f"{prefix}_manifest.json")
open(mpath, "w").write(json.dumps(manifest))
if getattr(a, "pack", None):
    desc = {"format": "pbrpack", "pack_version": 1, "generator": "pbrgen 9.9.9", "name": sets.get("texpack_name", prefix),
            "kind": a.pack, "manifest": os.path.basename(mpath)}
    tile = float(sets.get("tile_size_m", 0) or 0)
    if tile > 0:
        desc["material"] = {"tile_size_m": tile}
    with zipfile.ZipFile(os.path.join(a.out, prefix + ".pbrpack"), "w") as zf:
        zf.write(mpath, os.path.basename(mpath))
        for f in files:
            zf.write(os.path.join(a.out, f["file"]), f["file"])
        zf.writestr("pbrpack.json", json.dumps(desc))
'''


def make_fake(root, python=True):
    """A fake PBRGenerator checkout at ``root`` (its interpreter is the test's, see the ``fake`` fixture)."""
    pkg = root / "pbrgen"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text('__version__ = "9.9.9"\n')
    (pkg / "__main__.py").write_text(FAKE_MAIN)
    (pkg / "tile.png").write_bytes(imageio.encode_png(np.full((4, 4, 3), 0.5, np.float32)))
    (root / "presets").mkdir()
    (root / "presets" / "photo_rock.json").write_text("{}")
    return root


def isolate(monkeypatch, tmp_path, repo):
    """Nothing of this computer is found: no registry entry, nothing on the PATH, empty install folders, and this
    repository sits at ``repo`` (its siblings are the only checkouts searched)."""
    monkeypatch.setattr(interop, "source_root", lambda: repo)
    monkeypatch.setattr(interop.shutil, "which", lambda *a, **k: None)
    monkeypatch.setenv("FORGE_APPS_DIR", str(tmp_path / "registry"))
    for var in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
        monkeypatch.setenv(var, str(tmp_path / "no-programs"))


@pytest.fixture
def fake(tmp_path, monkeypatch):
    """The fake checkout, found through ``TREEGEN_PBRGEN``; no sibling is found, the test interpreter runs it."""
    isolate(monkeypatch, tmp_path, tmp_path / "nowhere" / "TreeGenerator")
    monkeypatch.setattr(interop, "VENV_PYTHONS", (sys.executable,))  # an absolute path replaces the checkout's .venv
    monkeypatch.delenv("FAKE_NO_PACK", raising=False)
    root = make_fake(tmp_path / "fake_pbrgen")
    monkeypatch.setenv(pbrgen.ENV, str(root))
    return root


def photo(tmp_path, name="rock.png"):
    p = tmp_path / name
    p.write_bytes(imageio.encode_png(np.random.default_rng(1).random((8, 8, 3)).astype(np.float32)))
    return p


# ---- locating --------------------------------------------------------------------------------------------------------


def test_not_found_when_nothing_is_set_and_no_sibling(tmp_path, monkeypatch):
    isolate(monkeypatch, tmp_path, tmp_path / "TreeGenerator")
    monkeypatch.delenv(pbrgen.ENV, raising=False)
    st = pbrgen.status()
    assert st["found"] is False and st["path"] is None and st["source"] is None and st["error"] is None
    assert pbrgen.find() is None
    with pytest.raises(pbrgen.PbrgenError, match="not found"):
        pbrgen.run(str(photo(tmp_path)), str(tmp_path / "t"), str(tmp_path))


def test_find_by_env_setting_launcher_and_sibling(tmp_path, monkeypatch, fake):
    st = pbrgen.status()
    assert st["found"] and st["source"] == "env" and st["version"] == "9.9.9" and st["path"] == fake.resolve().as_posix()
    assert st["kind"] == "source" and st["command"].endswith("-m pbrgen")
    # the explicit setting wins over the variable; a launcher file names its folder
    other = make_fake(tmp_path / "other_pbrgen")
    (other / "pbrgen.cmd").write_text("@echo off\n")
    st = pbrgen.status(str(other / "pbrgen.cmd"))
    assert st["source"] == "setting" and st["path"] == other.resolve().as_posix()
    # a sibling checkout is found when nothing is set
    monkeypatch.delenv(pbrgen.ENV)
    repo = tmp_path / "work" / "TreeGenerator"
    repo.mkdir(parents=True)
    make_fake(tmp_path / "work" / "PBRGenerator")
    monkeypatch.setattr(interop, "source_root", lambda: repo)
    st = pbrgen.status()
    assert st["found"] and st["source"] == "sibling" and st["path"].endswith("/work/PBRGenerator")


def test_a_wrong_explicit_path_is_an_error_not_a_fallback(tmp_path, fake):
    st = pbrgen.status(str(tmp_path / "missing"))
    assert not st["found"] and st["source"] == "setting" and "saved PBrokkR location" in st["error"]
    (tmp_path / "empty").mkdir()
    assert "holds no Forge app" in pbrgen.status(str(tmp_path / "empty"))["error"]


def test_a_checkout_without_a_venv_says_so(tmp_path, monkeypatch, fake):
    monkeypatch.setattr(interop, "VENV_PYTHONS", (".venv/Scripts/python.exe", ".venv/bin/python"))
    st = pbrgen.status()
    assert not st["found"] and ".venv" in st["error"]


def test_options_help_comes_from_the_cli(fake):
    h = pbrgen.options_help()
    assert [o["key"] for o in h["options"]] == ["resize", "seam_mode", "tile_size_m", "normal_strength"]
    assert h["options"][0]["help_pt"] == "ajuda" and h["options"][2]["range"] == [0.0, 20.0, 0.1]
    assert h["presets"] == ["photo_rock"]


# ---- running ---------------------------------------------------------------------------------------------------------


def test_run_success_binds_like_a_pack_and_builds(tmp_path, fake):
    base = tmp_path / "proj"
    base.mkdir()
    lines = []
    res = pbrgen.run(str(photo(tmp_path)), str(base / "textures"), str(base), kind="bark", name="Old Oak!",
                     preset="photo_rock", options={"tile_size_m": "0.8", "resize": 128}, on_line=lines.append)
    assert res["name"] == "Old_Oak" and res["kind"] == "bark" and res["folder"] == "textures/Old_Oak"
    assert res["manifest"] == "textures/Old_Oak/Old_Oak_manifest.json" and res["reused"] is False
    assert res["params"] == {"name": "Old_Oak", "alpha_mode": "opaque", "double_sided": False, "tile_size_m": 0.8,
                             "tile_size_from_manifest": False}
    assert (base / res["manifest"]).is_file() and all((base / f).is_file() for f in res["files"])
    assert res["pbrgen"]["version"] == "9.9.9" and res["seconds"] >= 0
    # what was passed on the command line
    assert "args:" in res["log"] and any(ln.startswith("args:") for ln in lines)
    argv = json.loads(next(ln for ln in lines if ln.startswith("args:"))[len("args:"):])
    assert argv[0] == "generate" and ["--kind", "photo"] == argv[2:4] and ["--pack", "bark"] == argv[argv.index("--pack"):][:2]
    assert ["-p", "photo_rock"] == argv[argv.index("-p"):][:2]
    sets = [argv[i + 1] for i, x in enumerate(argv) if x == "--set"]
    assert {"output_prefix=Old_Oak", "albedo_enabled=true", "seam_mode=periodic", "tile_size_m=0.8", "resize=128",
            "texpack_name=Old_Oak"} <= set(sets)
    # the same bytes again reuse the folder; the scratch folder is gone
    again = pbrgen.run(str(photo(tmp_path)), str(base / "textures"), str(base), kind="bark", name="Old Oak!",
                       preset="photo_rock", options={"tile_size_m": "0.8", "resize": 128})
    assert again["reused"] and again["manifest"] == res["manifest"]
    # a node filled with the answer builds
    doc = api.new_project("broadleaf")
    node = next(n for n in doc["graph"]["nodes"] if n["id"] == "bark_mat")
    node["params"].update(pbrgen_manifest=res["manifest"], **res["params"])
    project.save(doc, base / "t.treegen.json")
    built = api.build(project.load(base / "t.treegen.json"), base_dir=str(base), lods=[0])
    mat = built.materials["Old_Oak"]
    assert mat.tile_size_m == 0.8 and set(mat.textures) >= {"base_color", "normal", "roughness", "occlusion", "height"}
    assert not [w for w in built.warnings if "not found" in w["message"]]


def test_leaf_kind_has_no_seam_default_and_leaf_material_defaults(tmp_path, fake):
    res = pbrgen.run(str(photo(tmp_path)), str(tmp_path / "t"), str(tmp_path), kind="leaf", name="maple")
    assert "seam_mode" not in res["log"]
    assert res["params"]["alpha_mode"] == "mask" and res["params"]["double_sided"] is True


def test_an_older_pbrgenerator_without_pack_still_works(tmp_path, monkeypatch, fake):
    monkeypatch.setenv("FAKE_NO_PACK", "1")
    res = pbrgen.run(str(photo(tmp_path)), str(tmp_path / "t"), str(tmp_path), kind="bark", name="old",
                     options={"tile_size_m": 0.5})
    assert "unrecognized arguments" in res["log"] or res["files"]
    assert res["kind"] == "bark" and res["params"]["tile_size_m"] == 0.5
    assert (tmp_path / res["manifest"]).is_file()


def test_run_failure_keeps_the_log(tmp_path, fake):
    with pytest.raises(pbrgen.PbrgenError) as e:
        pbrgen.run(str(photo(tmp_path, "fail.png")), str(tmp_path / "t"), str(tmp_path), kind="bark")
    assert e.value.code == 1 and not e.value.bad_input
    assert "cannot process the photo" in str(e.value) and "args:" in e.value.log
    assert not (tmp_path / "t").exists()


def test_run_timeout_stops_the_process(tmp_path, fake):
    t0 = time.monotonic()
    with pytest.raises(pbrgen.PbrgenError, match="did not finish within 2 s") as e:
        pbrgen.run(str(photo(tmp_path, "slow.png")), str(tmp_path / "t"), str(tmp_path), kind="bark", timeout=2)
    assert time.monotonic() - t0 < 30
    assert "args:" in e.value.log


@pytest.mark.parametrize("kw,needle", [
    ({"kind": "rock"}, "kind must be"),
    ({"input_kind": "video"}, "input_kind must be"),
    ({"options": {"bogus": 1}}, "unknown option"),
    ({"options": {"resize": "big"}}, "option resize"),
    ({"options": {"seam_mode": "a b; rm"}}, "option seam_mode"),
    ({"preset": "../x"}, "bad preset"),
])
def test_bad_input_is_refused_before_running(tmp_path, fake, kw, needle):
    with pytest.raises(pbrgen.PbrgenError, match=needle) as e:
        pbrgen.run(str(photo(tmp_path)), str(tmp_path / "t"), str(tmp_path), **kw)
    assert e.value.bad_input
    with pytest.raises(pbrgen.PbrgenError, match="must be an image"):
        pbrgen.run(str(tmp_path / "x.exe"), str(tmp_path / "t"), str(tmp_path))
    with pytest.raises(pbrgen.PbrgenError, match="image not found"):
        pbrgen.run(str(tmp_path / "gone.png"), str(tmp_path / "t"), str(tmp_path))


# ---- routes ----------------------------------------------------------------------------------------------------------


@pytest.fixture
def web(tmp_path, fake):
    work = tmp_path / "work"
    work.mkdir()
    (work / "samples").mkdir()
    s = server.make_server("127.0.0.1", 0, str(work), library=str(work), config_dir=str(tmp_path / "cfg"))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1], work, s.state
    s.shutdown()
    s.server_close()


def call(port, method, path, body=None, raw=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    c.request(method, path, body=data, headers={"Host": f"127.0.0.1:{port}"})
    r = c.getresponse()
    out = json.loads(r.read() or b"{}")
    return r.status, out


def test_routes_status_settings_and_options(web, tmp_path):
    port, work, st = web
    code, s = call(port, "GET", "/api/pbrgen")
    assert code == 200 and s["found"] and s["version"] == "9.9.9" and s["busy"] is False and s["job"] is None
    code, o = call(port, "GET", "/api/pbrgen/options")
    assert code == 200 and o["options"][0]["key"] == "resize" and o["presets"] == ["photo_rock"]
    # the setting is saved with the other settings and wins over the variable
    other = make_fake(tmp_path / "other_pbrgen")
    code, cfg = call(port, "POST", "/api/settings", {"pbrgen": str(other)})
    assert code == 200 and cfg["pbrgen"] == other.as_posix() and cfg["pbrgen_status"]["source"] == "setting"
    saved = json.loads((tmp_path / "cfg" / "settings.json").read_text())
    assert saved["pbrgen"] == other.as_posix()
    code, cfg = call(port, "POST", "/api/settings", {"pbrgen": ""})
    assert cfg["pbrgen"] == "" and cfg["pbrgen_status"]["source"] == "env"
    code, cfg = call(port, "POST", "/api/settings", {"pbrgen": str(tmp_path / "nope")})
    assert cfg["pbrgen_status"]["found"] is False
    code, err = call(port, "POST", "/api/pbrgen/run", {"source": "x.png"})
    assert code == 404 and "saved PBrokkR location" in err["error"]


def test_route_run_saved_project_unsaved_and_errors(web, tmp_path):
    port, work, st = web
    shot = photo(tmp_path, "bark photo.png").read_bytes()
    code, up = call(port, "POST", "/api/upload?name=bark%20photo.png&project=samples/t.treegen.json&kind=photo", raw=shot)
    assert code == 200 and up["path"] == "textures/source/bark_photo.png"
    body = {"project": "samples/t.treegen.json", "source": up["path"], "kind": "bark", "name": "bark1",
            "options": {"tile_size_m": 0.6}}
    code, res = call(port, "POST", "/api/pbrgen/run", body)
    assert code == 200, res
    assert res["manifest"] == "textures/bark1/bark1_manifest.json" and res["params"]["tile_size_m"] == 0.6
    assert (work / "samples" / res["manifest"]).is_file() and "log" in res
    assert st.pbrgen_job is None and not st.pbrgen_lock.locked()
    # a document that was never saved: the same folder rule as /api/texpack
    code, up = call(port, "POST", "/api/upload?name=p.png&kind=photo", raw=shot)
    assert up["path"] == "uploads/textures/source/p.png"
    code, res = call(port, "POST", "/api/pbrgen/run", {"source": "uploads/textures/source/p.png", "kind": "leaf"})
    assert code == 200 and res["manifest"] == "uploads/textures/p/p_manifest.json" and res["kind"] == "leaf"
    assert (work / res["manifest"]).is_file()
    # errors: bad input is 400, a failed run is 502 with the log, a missing project path is confined
    code, err = call(port, "POST", "/api/pbrgen/run", {"source": "nothing.png"})
    assert code == 400 and "image not found" in err["error"]
    code, err = call(port, "POST", "/api/pbrgen/run", {"source": "x.png", "kind": "rock"})
    assert code == 400
    code, err = call(port, "POST", "/api/pbrgen/run", {})
    assert code == 400 and "missing source" in err["error"]
    (work / "fail.png").write_bytes(shot)
    code, err = call(port, "POST", "/api/pbrgen/run", {"source": str(work / "fail.png")})
    assert code == 502 and "cannot process" in err["error"] and "args:" in err["log"]
    assert not st.pbrgen_lock.locked()
    code, err = call(port, "POST", "/api/pbrgen/run", {"source": "x.png", "project": "../../evil.treegen.json"})
    assert code == 403
    code, err = call(port, "POST", "/api/upload?name=x.exe&kind=photo", raw=shot)
    assert code == 400


def test_route_refuses_two_runs_at_once_and_reports_progress(web, tmp_path, fake):
    port, work, st = web
    shot = photo(tmp_path, "slow.png").read_bytes()
    (work / "slow.png").write_bytes(shot)
    result = {}

    def long_run():
        result["r"] = call(port, "POST", "/api/pbrgen/run", {"source": "slow.png", "name": "slowpoke"})

    t = threading.Thread(target=long_run, daemon=True)
    t.start()
    for _ in range(100):  # wait for the run to start
        _, s = call(port, "GET", "/api/pbrgen")
        if s["busy"]:
            break
        time.sleep(0.1)
    assert s["busy"] and s["job"]["name"] == "slowpoke"
    for _ in range(100):  # the fake prints its args line first
        _, s = call(port, "GET", "/api/pbrgen")
        if "args:" in s["job"]["tail"]:
            break
        time.sleep(0.1)
    assert "args:" in s["job"]["tail"]
    code, err = call(port, "POST", "/api/pbrgen/run", {"source": "slow.png"})
    assert code == 409 and "already in progress" in err["error"]
    (fake / "pbrgen" / "release").write_text("go")  # let the fake finish
    t.join(60)
    assert result["r"][0] == 200 and not st.pbrgen_lock.locked() and st.pbrgen_job is None


# ---- CLI -------------------------------------------------------------------------------------------------------------


def test_cli_status_and_make_textures(tmp_path, fake, capsys):
    assert cli.main(["pbrgen"]) == 0
    assert json.loads(capsys.readouterr().out)["version"] == "9.9.9"
    proj = tmp_path / "p" / "t.treegen.json"
    proj.parent.mkdir()
    img = photo(tmp_path)
    assert cli.main(["make-textures", str(img), "--kind", "bark", "--name", "cli_bark", "--project", str(proj),
                     "--tile-size", "0.9", "--size", "64"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["manifest"] == "textures/cli_bark/cli_bark_manifest.json" and out["params"]["tile_size_m"] == 0.9
    assert (proj.parent / out["manifest"]).is_file()
    assert cli.main(["make-textures", str(photo(tmp_path, "fail.png")), "--project", str(proj)]) == 1
    assert "cannot process" in capsys.readouterr().err


def test_cli_status_not_found_exits_1(tmp_path, monkeypatch, capsys):
    isolate(monkeypatch, tmp_path, tmp_path / "TreeGenerator")
    monkeypatch.delenv(pbrgen.ENV, raising=False)
    assert cli.main(["pbrgen"]) == 1
    assert json.loads(capsys.readouterr().out)["found"] is False


def _fake_program(folder):
    """An installed PBrokkR folder (``pbrokkr.exe`` + ``pbrokkr-cli.exe``): the files are never run."""
    folder.mkdir(parents=True)
    ext = ".exe" if sys.platform == "win32" else ""
    for name in ("pbrokkr", "pbrokkr-cli"):
        f = folder / f"{name}{ext}"
        f.write_bytes(b"")
        f.chmod(0o755)
    (folder / "_internal" / "presets").mkdir(parents=True)
    (folder / "_internal" / "presets" / "photo_bark.json").write_text("{}")
    return folder


def test_the_installed_program_folder_is_accepted(tmp_path, monkeypatch, fake):
    """The owner's case: only the installed programs, no checkout. The folder, or pbrokkr-cli itself, is accepted."""
    monkeypatch.setattr(pbrgen, "version", lambda c: "1.2.3")
    prog = _fake_program(tmp_path / "Programs" / "PBrokkR")
    ext = ".exe" if sys.platform == "win32" else ""
    for value in (prog, prog / f"pbrokkr-cli{ext}", prog / f"pbrokkr{ext}"):
        st = pbrgen.status(str(value))
        assert st["found"] and st["kind"] == "installed" and st["source"] == "setting", st
        assert st["path"] == prog.resolve().as_posix() and st["command"].lower().endswith(f"pbrokkr-cli{ext}")
    checkout = pbrgen.find(str(prog))
    assert checkout.command("--version")[1:] == ["--version"] and pbrgen._presets(checkout) == ["photo_bark"]
    # found by itself in the install folder when nothing is set
    monkeypatch.delenv(pbrgen.ENV)
    monkeypatch.setenv("LOCALAPPDATA" if sys.platform == "win32" else "HOME", str(tmp_path))
    if sys.platform == "win32":
        st = pbrgen.status()
        assert st["found"] and st["source"] == "installed" and st["kind"] == "installed"


def test_the_registry_and_the_path_find_pbrokkr(tmp_path, monkeypatch, fake):
    monkeypatch.setattr(pbrgen, "version", lambda c: "1.2.3")
    monkeypatch.delenv(pbrgen.ENV)
    prog = _fake_program(tmp_path / "Elsewhere" / "PBrokkR")
    ext = ".exe" if sys.platform == "win32" else ""
    monkeypatch.setattr(interop.shutil, "which", lambda name, *a, **k: str(prog / f"{name}{ext}")
                        if name == "pbrokkr-cli" else None)
    assert pbrgen.status()["source"] == "path"
    reg = tmp_path / "registry"
    reg.mkdir()
    (reg / "pbrokkr.json").write_text(json.dumps({
        "format": "forge-app-registration", "version": 1, "slug": "pbrokkr", "name": "PBrokkR",
        "app_version": "1.2.3", "kind": "source", "root": fake.as_posix(), "cli": [sys.executable, "-m", "pbrgen"],
        "contract": True}))
    st = pbrgen.status()
    assert st["found"] and st["source"] == "registry" and st["kind"] == "source" and st["path"] == fake.resolve().as_posix()
    # an entry whose program is gone is skipped
    (reg / "pbrokkr.json").write_text((reg / "pbrokkr.json").read_text().replace(sys.executable.replace("\\", "\\\\"),
                                                                                 "C:/gone/python.exe"))
    assert pbrgen.status()["source"] == "path"


def test_another_app_in_the_setting_is_an_error(tmp_path, fake, monkeypatch):
    other = tmp_path / "Programs" / "AskrGarden"
    other.mkdir(parents=True)
    ext = ".exe" if sys.platform == "win32" else ""
    (other / f"askrgarden-cli{ext}").write_bytes(b"")
    (other / f"askrgarden-cli{ext}").chmod(0o755)
    st = pbrgen.status(str(other))
    assert not st["found"] and "holds AskrGarden, not PBrokkR" in st["error"]


# ---- the real PBRGenerator (optional) --------------------------------------------------------------------------------


@pytest.mark.skipif(pbrgen.find() is None or not pbrgen.status()["found"],
                    reason="OPTIONAL: no PBRGenerator checkout (set TREEGEN_PBRGEN or put it at ../PBRGenerator)")
def test_real_pbrgenerator_makes_a_bark_set(tmp_path):
    """Runs the real sibling checkout on a 64 px noise image (about a second); skipped when it is not there."""
    img = photo(tmp_path, "noise.png")
    t0 = time.monotonic()
    res = pbrgen.run(str(img), str(tmp_path / "textures"), str(tmp_path), kind="bark", name="real_bark",
                     options={"resize": 64, "tile_size_m": 0.8}, timeout=25)
    assert time.monotonic() - t0 < 30
    assert res["manifest"] == "textures/real_bark/real_bark_manifest.json" and res["kind"] == "bark"
    assert res["params"]["tile_size_m"] == 0.8 and res["pbrgen"]["version"]
    assert {"real_bark_Albedo.png", "real_bark_Normal.png"} <= {os.path.basename(f) for f in res["files"]}
