"""Engine support packages: install into projects, folders and zips (treegen/engines.py)."""

import hashlib
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from treegen import __version__, api, engines

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def fake_engine(tmp_path, monkeypatch):
    """A small engine/ tree so the tests do not depend on what ships in the repo."""
    root = tmp_path / "engine"
    (root / "unity" / "Runtime").mkdir(parents=True)
    (root / "unity" / "package.json").write_text('{"name": "br.dev.sims.askrgarden.forest"}')
    (root / "unity" / "package.json.meta").write_text("fileFormatVersion: 2\nguid: abc\n")
    (root / "unity" / "Runtime" / "AskrWind.cs").write_text("// wind")
    (root / "unity" / "Runtime.meta").write_text("fileFormatVersion: 2\nguid: def\n")
    (root / "unity" / "Runtime" / "__pycache__").mkdir()
    (root / "unity" / "Runtime" / "__pycache__" / "x.pyc").write_bytes(b"x")
    (root / "godot" / "addons" / "askrgarden").mkdir(parents=True)
    (root / "godot" / "addons" / "askrgarden" / "plugin.cfg").write_text("[plugin]")
    (root / "godot" / "README.md").write_text("not part of the addon")
    monkeypatch.setattr(engines, "ENGINE_ROOT", root)
    return root


def _tree(p: Path) -> set[str]:
    return {f.relative_to(p).as_posix() for f in p.rglob("*") if f.is_file()}


def test_list_engines(fake_engine):
    rows = {e["id"]: e for e in engines.list_engines()}
    assert set(rows) == {"unity", "godot", "unreal"}
    assert rows["unity"]["available"] and rows["godot"]["available"]
    assert not rows["unreal"]["available"] and "not present" in rows["unreal"]["reason"]


def test_unity_project_gets_the_package_with_meta_files(fake_engine, tmp_path):
    proj = tmp_path / "Game"
    (proj / "Assets").mkdir(parents=True)
    (proj / "ProjectSettings").mkdir()
    r = api.install_engine_package("unity", str(proj))
    assert r["mode"] == "project" and r["detected_project"] is True and r["files"] == 4
    target = proj / "Packages" / "br.dev.sims.askrgarden.forest"
    assert r["path"] == target.as_posix()
    assert _tree(target) == {"package.json", "package.json.meta", "Runtime.meta", "Runtime/AskrWind.cs"}
    assert "gets focus" in r["hint"]


def test_godot_project_and_plain_folder(fake_engine, tmp_path):
    proj = tmp_path / "g"
    proj.mkdir()
    (proj / "project.godot").write_text("config_version=5")
    r = engines.install_engine_package("godot", proj)
    assert r["mode"] == "project" and (proj / "addons" / "askrgarden" / "plugin.cfg").is_file()
    assert not (proj / "addons" / "askrgarden" / "README.md").exists()
    plain = tmp_path / "plain"
    plain.mkdir()
    r = engines.install_engine_package("godot", plain)
    assert r["mode"] == "folder" and r["detected_project"] is False
    assert (plain / "askrgarden" / "plugin.cfg").is_file()
    # Unity needs Assets AND Packages/ProjectSettings
    half = tmp_path / "half"
    (half / "Assets").mkdir(parents=True)
    assert engines.install_engine_package("unity", half)["mode"] == "folder"


def test_unreal_project_detected_by_uproject(fake_engine, tmp_path, monkeypatch):
    (fake_engine / "unreal").mkdir()
    (fake_engine / "unreal" / "askr_build_materials.py").write_text("# x")
    proj = tmp_path / "ue"
    proj.mkdir()
    (proj / "My.uproject").write_text("{}")
    r = engines.install_engine_package("unreal", proj)
    assert r["mode"] == "project" and (proj / "Plugins" / "AskrGarden" / "askr_build_materials.py").is_file()


def test_reinstall_removes_stale_files_and_keeps_outside(fake_engine, tmp_path):
    proj = tmp_path / "Game"
    (proj / "Assets").mkdir(parents=True)
    (proj / "Packages").mkdir()
    (proj / "Packages" / "manifest.json").write_text("{}")
    target = proj / "Packages" / "br.dev.sims.askrgarden.forest"
    (target / "Old" / "Deep").mkdir(parents=True)
    (target / "Old" / "Deep" / "gone.cs").write_text("old")
    (target / "Runtime").mkdir(exist_ok=True)
    (target / "Runtime" / "AskrWind.cs").write_text("// stale content")
    engines.install_engine_package("unity", proj)
    assert not (target / "Old").exists()
    assert (target / "Runtime" / "AskrWind.cs").read_text() == "// wind"
    assert (proj / "Packages" / "manifest.json").read_text() == "{}"
    assert (proj / "Assets").is_dir()


def test_an_install_takes_the_place_of_the_old_package_name(fake_engine, tmp_path):
    proj = tmp_path / "Game"
    for name in ("Assets", "Packages/com.askrgarden.unity", "Packages/com.other"):
        (proj / name).mkdir(parents=True)
    old = proj / "Packages" / "com.askrgarden.unity"
    (old / "package.json").write_text('{"name": "com.askrgarden.unity"}')
    with pytest.raises(engines.EngineError, match="already exists"):
        engines.install_engine_package("unity", proj, overwrite=False)
    assert old.is_dir()
    engines.install_engine_package("unity", proj)
    assert not old.exists() and (proj / "Packages" / "com.other").is_dir()
    assert (proj / "Packages" / "br.dev.sims.askrgarden.forest" / "package.json").is_file()
    # A folder with that name that is something else stays.
    old.mkdir()
    (old / "package.json").write_text('{"name": "mine"}')
    engines.install_engine_package("unity", proj)
    assert (old / "package.json").is_file()


def test_zip_is_deterministic_and_rooted_at_the_folder(fake_engine, tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    ra = engines.install_engine_package("unity", a, as_zip=True)
    os.utime(fake_engine / "unity" / "package.json", (1_000_000_000, 1_000_000_000))
    rb = engines.install_engine_package("unity", b, as_zip=True)
    assert ra["mode"] == "zip" and ra["detected_project"] is False
    assert Path(ra["path"]).name == f"AskrGarden-Unity-{__version__}.zip"
    assert hashlib.sha256(Path(ra["path"]).read_bytes()).digest() == hashlib.sha256(Path(rb["path"]).read_bytes()).digest()
    with zipfile.ZipFile(ra["path"]) as z:
        names = z.namelist()
        assert names == sorted(names) and all(n.startswith("br.dev.sims.askrgarden.forest/") for n in names)
        assert "br.dev.sims.askrgarden.forest/package.json.meta" in names
        assert {i.date_time for i in z.infolist()} == {(1980, 1, 1, 0, 0, 0)}
    named = engines.install_engine_package("godot", tmp_path / "x" / ".." / "out.zip", as_zip=True)
    assert Path(named["path"]).name == "out.zip" and zipfile.is_zipfile(named["path"])


def test_refusals(fake_engine, tmp_path):
    with pytest.raises(engines.EngineError, match="unknown engine"):
        engines.install_engine_package("cryengine", tmp_path)
    with pytest.raises(engines.EngineError, match="not present in this build") as ei:
        engines.install_engine_package("unreal", tmp_path)
    assert ei.value.kind == "unavailable"
    with pytest.raises(engines.EngineError, match="does not exist"):
        engines.install_engine_package("unity", tmp_path / "missing")
    with pytest.raises(engines.EngineError, match="missing destination"):
        engines.install_engine_package("unity", "")
    with pytest.raises(engines.EngineError, match="inside the source"):
        engines.install_engine_package("unity", fake_engine / "unity" / "Runtime")
    with pytest.raises(engines.EngineError, match="inside the source"):
        engines.install_engine_package("unity", fake_engine / "unity", as_zip=True)
    d = tmp_path / "d"
    d.mkdir()
    engines.install_engine_package("godot", d)
    with pytest.raises(engines.EngineError) as ei:
        engines.install_engine_package("godot", d, overwrite=False)
    assert ei.value.kind == "conflict"
    (tmp_path / "file.txt").write_text("x")
    with pytest.raises(engines.EngineError, match="does not exist"):
        engines.install_engine_package("godot", tmp_path / "file.txt" / "sub")


def test_shipped_unity_package_installs_with_meta(tmp_path):
    if not (ROOT / "engine" / "unity").is_dir():
        pytest.skip("no engine/unity in this checkout")
    r = engines.install_engine_package("unity", tmp_path)
    metas = [f for f in _tree(Path(r["path"])) if f.endswith(".meta")]
    assert metas and (Path(r["path"]) / "package.json").is_file()


def test_cli(tmp_path):
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-m", "treegen", "engine-package", "--list"], capture_output=True, text=True,
                       env=env, cwd=str(tmp_path))
    assert r.returncode == 0 and "unity" in r.stdout and "godot" in r.stdout and "unreal" in r.stdout
    if (ROOT / "engine" / "unity").is_dir():
        r = subprocess.run([sys.executable, "-m", "treegen", "engine-package", "unity", str(tmp_path), "--zip"],
                           capture_output=True, text=True, env=env, cwd=str(tmp_path))
        assert r.returncode == 0, r.stderr
        assert (tmp_path / f"AskrGarden-Unity-{__version__}.zip").is_file()
    r = subprocess.run([sys.executable, "-m", "treegen", "engine-package", "unity", str(tmp_path / "nope")],
                       capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert r.returncode == 1 and "does not exist" in r.stderr
