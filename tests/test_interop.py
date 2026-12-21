"""The Forge app contract (treegen/interop.py, `askrgarden-cli manifest` / `call`): what other Forge apps rely on."""

from __future__ import annotations

import json
import sys

from treegen import __version__, cli, interop, mcp_server


def _run(capsys, argv):
    code = cli.main(argv)
    return code, json.loads(capsys.readouterr().out)


def test_manifest_lists_every_tool_as_a_feature(capsys):
    code, m = _run(capsys, ["manifest"])
    assert code == 0 and m["format"] == "forge-app-manifest" and m["version"] == 1
    assert m["slug"] == "askrgarden" and m["name"] == "AskrGarden" and m["app_version"] == __version__
    names = [f["name"] for f in m["features"]]
    assert names == [t.name for t in mcp_server.TOOLS] and "make_textures" in names and "pbrgen_status" in names
    f = next(f for f in m["features"] if f["name"] == "list_presets")
    assert f["input_schema"]["type"] == "object" and f["read_only"] is True and f["summary"]["en"]


def test_call_runs_a_tool_and_reports_errors(capsys, tmp_path):
    code, out = _run(capsys, ["call", "list_presets"])
    assert code == 0 and out["presets"]
    path = (tmp_path / "oak.treegen.json").as_posix()  # outside the current folder: the CLI is not confined
    code, out = _run(capsys, ["call", "new_project", "--args", json.dumps({"path": path, "preset": "broadleaf"})])
    assert code == 0 and (tmp_path / "oak.treegen.json").is_file(), out
    args = tmp_path / "args.json"
    args.write_text(json.dumps({"path": path}))
    code, out = _run(capsys, ["call", "validate_project", "--args", f"@{args}"])
    assert code == 0 and out["ok"] is True
    code, out = _run(capsys, ["call", "list_presetz"])
    assert code == 1 and out["status"] == 404 and "list_presets" in out["error"]
    code, out = _run(capsys, ["call", "validate_project", "--args", '{"nope": 1}'])
    assert code == 1 and out["status"] == 400 and "invalid arguments" in out["error"]
    code, out = _run(capsys, ["call", "validate_project", "--args", "[1]"])
    assert code == 1 and "JSON object" in out["error"]


def test_every_cli_run_registers_this_app(capsys, tmp_path, monkeypatch):
    reg = tmp_path / "registry"
    monkeypatch.setenv("FORGE_APPS_DIR", str(reg))
    _run(capsys, ["manifest"])
    entry = json.loads((reg / "askrgarden.json").read_text(encoding="utf-8"))
    assert entry["format"] == "forge-app-registration" and entry["slug"] == "askrgarden" and entry["contract"] is True
    assert entry["kind"] == "source" and entry["cli"][1:] == ["-m", "treegen"] and entry["app_version"] == __version__
    stamp = entry["updated"]
    _run(capsys, ["manifest"])  # unchanged: not rewritten
    assert json.loads((reg / "askrgarden.json").read_text(encoding="utf-8"))["updated"] == stamp


def test_recognise_a_checkout_and_call_it(tmp_path, monkeypatch):
    """This very checkout, seen by another app: recognised as source, probed through `manifest`, called."""
    monkeypatch.setattr(interop, "VENV_PYTHONS", (sys.executable,))
    app = interop.recognise(interop.source_root())
    assert app.slug == "askrgarden" and app.kind == "source" and app.cli[1:] == ["-m", "treegen"]
    interop.probe(app)
    assert app.contract is True and app.version == __version__ and "list_presets" in [f["name"] for f in app.features]
    out = interop.call(app, "list_presets", {})
    assert out["presets"]
