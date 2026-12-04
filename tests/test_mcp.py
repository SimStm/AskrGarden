"""The MCP server (treegen/mcp_server.py): JSON-RPC over the pipes of a real ``python -m treegen mcp`` subprocess."""

import base64
import json
import os
import subprocess
import sys

import pytest

from treegen import mcp_server
from tests.helpers import schema_errors

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


class Client:
    def __init__(self, cwd, *args):
        env = {**os.environ, "PYTHONPATH": ROOT, "ASKRGARDEN_CONFIG_DIR": os.path.join(cwd, ".config"),
               "PYTHONIOENCODING": "utf-8"}
        self.proc = subprocess.Popen([sys.executable, "-m", "treegen", "mcp", *args], cwd=cwd, env=env,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.n = 0

    def request(self, method, params=None, modern=True):
        self.n += 1
        params = dict(params or {})
        if modern:
            params["_meta"] = META
        self.proc.stdin.write((json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
                               + "\n").encode())
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        assert line, "server closed stdout: " + self.proc.stderr.read().decode(errors="replace")
        msg = json.loads(line)
        assert msg["id"] == self.n
        return msg

    def call(self, tool, /, **args):
        msg = self.request("tools/call", {"name": tool, "arguments": args})
        assert "result" in msg, msg
        return msg["result"]

    def ok(self, tool, /, **args):
        r = self.call(tool, **args)
        assert not r["isError"], r["content"][0]["text"]
        return r["structuredContent"]

    def fail(self, tool, /, **args):
        r = self.call(tool, **args)
        assert r["isError"], r
        return r["content"][0]["text"]

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=20)
        self.proc.stdout.close()
        self.proc.stderr.close()


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    base = tmp_path_factory.mktemp("mcp")
    work, lib, extra, outside = base / "work", base / "lib", base / "extra", base / "outside"
    for d in (work, lib, extra, outside):
        d.mkdir()
    c = Client(str(work), "--root", str(work), "--library", str(lib), "--allow", str(extra))
    yield c, work, lib, extra, outside
    c.close()


@pytest.fixture(scope="module")
def tools(env):
    return {t["name"]: t for t in env[0].request("tools/list")["result"]["tools"]}


def test_protocol_handshakes(env):
    c = env[0]
    d = c.request("server/discover")["result"]
    assert d["resultType"] == "complete" and d["supportedVersions"][0] == "2026-07-28"
    assert {"tools", "resources", "prompts"} <= set(d["capabilities"])
    assert d["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "treegen"
    err = c.request("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "1900-01-01"}}, modern=False)
    assert err["error"]["code"] == -32022 and "2026-07-28" in err["error"]["data"]["supported"]
    assert c.request("tools/list", modern=False)["error"]["code"] == -32602  # neither _meta nor initialize
    assert c.request("nope/nothing")["error"]["code"] == -32601


def test_legacy_initialize_echoes_supported_version(tmp_path):
    c = Client(str(tmp_path), "--root", str(tmp_path), "--library", str(tmp_path / "lib"))
    try:
        r = c.request("initialize", {"protocolVersion": "2025-03-26", "capabilities": {},
                                     "clientInfo": {"name": "t", "version": "1"}}, modern=False)["result"]
        assert r["protocolVersion"] == "2025-03-26" and "resultType" not in r and r["instructions"]
        c.proc.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')  # no answer expected
        tl = c.request("tools/list", modern=False)["result"]
        assert len(tl["tools"]) > 20 and "resultType" not in tl
        r = c.request("initialize", {"protocolVersion": "2099-01-01"}, modern=False)["result"]
        assert r["protocolVersion"] == "2025-11-25"  # an unknown version gets the newest legacy one
        assert c.request("ping", modern=False)["result"] == {}
    finally:
        c.close()


def test_garbage_line_gets_a_parse_error(tmp_path):
    c = Client(str(tmp_path), "--root", str(tmp_path), "--library", str(tmp_path / "lib"))
    try:
        c.proc.stdin.write(b"this is not json\n")
        c.proc.stdin.flush()
        assert json.loads(c.proc.stdout.readline())["error"]["code"] == -32700
        assert c.request("ping")["result"] == {"resultType": "complete", "_meta": {
            "io.modelcontextprotocol/serverInfo": mcp_server.SERVER_INFO}}
    finally:
        c.close()


def test_every_tool_is_documented(tools):
    assert len(tools) >= 24
    expected = {"list_nodes", "describe_node", "list_presets", "new_project", "read_project", "validate_project",
                "set_params", "add_node", "connect", "disconnect", "remove_node", "apply_patch", "build_project",
                "render_preview", "export_project", "import_info", "pack_textures", "list_library", "list_samples",
                "save_project"}
    assert expected <= set(tools)
    for name, t in tools.items():
        assert name == name.lower() and len(t["description"]) > 120, name
        s = t["inputSchema"]
        assert s["type"] == "object" and "properties" in s, name
        for pname, prop in s["properties"].items():
            assert prop.get("description"), f"{name}.{pname} has no description"
            if prop.get("type") == "object" and "properties" in prop:
                for k, v in prop["properties"].items():
                    assert v.get("description"), f"{name}.{pname}.{k} has no description"
        assert set(s.get("required", [])) <= set(s["properties"]), name
        assert t["outputSchema"]["type"] == "object", name
        ann = t["annotations"]
        assert isinstance(ann["readOnlyHint"], bool) and ann["openWorldHint"] is False, name
        if not ann["readOnlyHint"]:
            assert "destructiveHint" in ann and "idempotentHint" in ann, name
    for name in ("list_nodes", "describe_node", "validate_project", "build_project", "list_library"):
        assert tools[name]["annotations"]["readOnlyHint"] is True
    for name in ("new_project", "export_project", "set_params"):
        assert tools[name]["annotations"]["readOnlyHint"] is False


def test_catalog_tools_match_the_registry(env):
    c = env[0]
    nodes = c.ok("list_nodes")
    assert {n["type"] for n in nodes["nodes"]} >= {"trunk", "branches", "tree_output", "pbr_material"}
    assert c.ok("list_nodes", category="meshers")["nodes"][0]["category"] == "meshers"
    d = c.ok("describe_node", type="trunk", language="both")
    length = next(p for p in d["params"] if p["name"] == "length")
    assert length["varying"] and set(length["help"]) == {"en", "pt"}
    assert set(c.ok("describe_node", type="trunk")["params"][0]["help"]) == {"en"}
    assert "did you mean" in c.fail("describe_node", type="trunc")
    pre = c.ok("list_presets", kind="species", category="conifer")
    assert pre["presets"] and all(p["kind"] == "species" and p["category"] == "conifer" for p in pre["presets"])
    assert "broadleaf" in {p["name"] for p in c.ok("list_presets", kind="base")["presets"]}


def test_full_flow_new_edit_validate_build_preview_export(env, tools):
    c, work, lib, extra, outside = env
    made = c.ok("new_project", path="trees/oak.treegen.json", preset="broadleaf", name="Test oak", seed=7)
    assert made["path"] == "trees/oak.treegen.json" and made["validation"]["ok"] and made["seed"] == 7
    assert (work / "trees" / "oak.treegen.json").is_file()
    assert "already exists" in c.fail("new_project", path="trees/oak.treegen.json")
    summary = c.ok("read_project", path="trees/oak.treegen.json")
    assert {n["id"] for n in summary["nodes"]} >= {"trunk", "out"} and any("trunk.skeleton" in e for e in summary["edges"])

    before = c.ok("build_project", path="trees/oak.treegen.json")
    edit = c.ok("set_params", path="trees/oak.treegen.json", node="trunk", params={"length": {"value": 11.0, "variance": 0.5}})
    assert edit["saved"] and edit["validation"]["ok"] and edit["set"]["length"]["value"] == 11.0
    node = c.ok("read_project", path="trees/oak.treegen.json", node="trunk")["node"]
    assert node["params"]["length"]["value"] == 11.0 and node["effective_params"]["segments"] == 16
    assert c.ok("validate_project", path="trees/oak.treegen.json")["ok"]

    after = c.ok("build_project", path="trees/oak.treegen.json")
    assert after["height_m"] > before["height_m"] and after["lods"][0]["triangles"] > 0 and after["units"] == "meters"
    assert schema_errors(after, tools["build_project"]["outputSchema"]) == []

    prev = c.call("render_preview", path="trees/oak.treegen.json", size=96, save_to="previews/oak.png")
    assert not prev["isError"]
    img = next(x for x in prev["content"] if x["type"] == "image")
    png = base64.b64decode(img["data"])
    assert img["mimeType"] == "image/png" and png.startswith(b"\x89PNG") and (work / "previews" / "oak.png").read_bytes() == png

    exp = c.ok("export_project", path="trees/oak.treegen.json", formats=["glb"])
    assert exp["out_dir"] == "out/exports/oak" and schema_errors(exp, tools["export_project"]["outputSchema"]) == []
    glb = work / "out" / "exports" / "oak" / "Test oak.glb"
    glbs = [f for f in exp["files"] if f["path"].endswith(".glb")]
    assert glbs and (work / glbs[0]["path"]).is_file() and (work / glbs[0]["path"]).read_bytes()[:4] == b"glTF"
    assert any(f["path"].endswith("_export.json") for f in exp["files"])
    del glb
    # same bytes as the CLI
    out = work / "cli"
    subprocess.run([sys.executable, "-m", "treegen", "export", str(work / "trees" / "oak.treegen.json"), "-f", "glb",
                    "-o", str(out)], cwd=str(work), env={**os.environ, "PYTHONPATH": ROOT}, check=True,
                   capture_output=True)
    assert (out / os.path.basename(glbs[0]["path"])).read_bytes() == (work / glbs[0]["path"]).read_bytes()


def test_edit_tools_check_before_writing(env):
    c, work, *_ = env
    c.ok("new_project", path="edit.treegen.json", preset="broadleaf")
    path = work / "edit.treegen.json"
    saved = path.read_bytes()
    assert "no param 'lenght'" in c.fail("set_params", path="edit.treegen.json", node="trunk", params={"lenght": 3})
    assert "above the maximum" in c.fail("set_params", path="edit.treegen.json", node="trunk", params={"segments": 999})
    assert "no node with id 'trunc'" in c.fail("set_params", path="edit.treegen.json", node="trunc", params={"x": 1})
    assert "invalid arguments" in c.fail("set_params", path="edit.treegen.json", node="trunk")  # params missing
    assert path.read_bytes() == saved

    added = c.ok("add_node", path="edit.treegen.json", type="wobble", id="shake", params={"amount": 0.1})
    assert added["node"] == "shake" and any(p["name"] == "skeleton" for p in added["inputs"])
    assert any(w["node"] == "shake" for w in added["validation"]["warnings"]) and added["validation"]["ok"]
    assert "type mismatch" in c.fail("connect", path="edit.treegen.json", **{"from": "bark_mat.material", "to": "shake.skeleton"})
    assert "has no input" in c.fail("connect", path="edit.treegen.json", **{"from": "trunk.skeleton", "to": "shake.nope"})
    first = c.ok("connect", path="edit.treegen.json", **{"from": "trunk.skeleton", "to": "shake.skeleton"})
    assert first["connected"] == "trunk.skeleton -> shake.skeleton"
    assert "takes one connection" in c.fail("connect", path="edit.treegen.json",
                                            **{"from": "boughs.skeleton", "to": "shake.skeleton"})
    swapped = c.ok("connect", path="edit.treegen.json", replace=True,
                   **{"from": "boughs.skeleton", "to": "shake.skeleton"})
    assert swapped["replaced"] == ["trunk.skeleton"]
    assert c.ok("disconnect", path="edit.treegen.json", to="shake.skeleton")["removed"] == ["boughs.skeleton -> shake.skeleton"]
    gone = c.ok("remove_node", path="edit.treegen.json", node="shake")
    assert gone["removed_node"] == "shake" and gone["validation"]["ok"]
    assert "force" in c.fail("remove_node", path="edit.treegen.json", node="out")
    s = c.ok("set_project_settings", path="edit.treegen.json", name="Renamed", seed=3, export={"default_format": "obj"})
    assert s["name"] == "Renamed" and s["seed"] == 3
    doc = c.ok("read_project", path="edit.treegen.json", view="full")["document"]
    assert doc["name"] == "Renamed" and doc["seed"] == 3 and doc["export"]["default_format"] == "obj"


def test_object_params_merge_and_null_resets(env):
    c = env[0]
    c.ok("new_project", path="obj.treegen.json")
    c.ok("set_params", path="obj.treegen.json", node="out", params={"impostor": {"enabled": True, "grid": 6}})
    out = c.ok("read_project", path="obj.treegen.json", node="out")["node"]
    assert out["params"]["impostor"]["grid"] == 6 and out["params"]["impostor"]["enabled"] is True
    bad = c.ok("set_params", path="obj.treegen.json", node="out", params={"impostor": {"grid": 7}})
    assert not bad["validation"]["ok"] and "grid" in bad["validation"]["errors"][0]["message"]
    fixed = c.ok("set_params", path="obj.treegen.json", node="out", params={"impostor": None})
    assert fixed["reset_to_default"] == ["impostor"] and fixed["validation"]["ok"]


def test_apply_patch(env):
    c, work, *_ = env
    c.ok("new_project", path="patch.treegen.json")
    r = c.ok("apply_patch", path="patch.treegen.json", operations=[
        {"op": "test", "path": "/graph/nodes/0/id", "value": "trunk"},
        {"op": "replace", "path": "/seed", "value": 42},
        {"op": "add", "path": "/graph/nodes/-", "value": {"id": "extra", "type": "wobble", "params": {}}}])
    assert r["saved"] and r["operations"] == 3
    assert json.loads((work / "patch.treegen.json").read_text())["seed"] == 42
    before = (work / "patch.treegen.json").read_bytes()
    assert "test failed" in c.fail("apply_patch", path="patch.treegen.json", operations=[
        {"op": "replace", "path": "/seed", "value": 1}, {"op": "test", "path": "/seed", "value": 2}])
    assert "nothing at" in c.fail("apply_patch", path="patch.treegen.json",
                                  operations=[{"op": "remove", "path": "/graph/nodes/99"}])
    assert "not a treegen project" in c.fail("apply_patch", path="patch.treegen.json",
                                             operations=[{"op": "replace", "path": "/graph", "value": 5}])
    dry = c.ok("apply_patch", path="patch.treegen.json", dry_run=True,
               operations=[{"op": "replace", "path": "/seed", "value": 5}])
    assert dry["saved"] is False
    assert (work / "patch.treegen.json").read_bytes() == before


def test_paths_outside_the_roots_are_refused(env):
    c, work, lib, extra, outside = env
    (outside / "secret.treegen.json").write_text("{}")
    for tool, args in (("read_project", {"path": str(outside / "secret.treegen.json")}),
                       ("new_project", {"path": str(outside / "new.treegen.json")}),
                       ("new_project", {"path": "../outside/new.treegen.json"}),
                       ("export_project", {"path": "trees/oak.treegen.json", "out_dir": str(outside / "o")}),
                       ("render_preview", {"path": "trees/oak.treegen.json", "save_to": str(outside / "p.png")}),
                       ("import_info", {"path": str(outside / "m.glb")}),
                       ("pack_textures", {"manifest": str(outside / "x_manifest.json")})):
        msg = c.fail(tool, **args)
        assert "outside the allowed folders" in msg, (tool, msg)
    assert not (outside / "new.treegen.json").exists()
    # the library and --allow folders are fine
    assert c.ok("new_project", path=str(extra / "a.treegen.json"))["validation"]["ok"]
    assert c.ok("new_project", path=str(lib / "trees" / "b.treegen.json"))["validation"]["ok"]
    listed = c.ok("list_library")
    assert [p["name"] for p in listed["projects"]] == ["Broadleaf"] and listed["total"] == 1
    assert c.ok("list_library", query="nothing-like-this")["total"] == 0
    info = c.ok("workspace_info")
    assert info["workspace_root"] == work.as_posix() and len(info["writable_folders"]) == 3


def test_project_with_texture_outside_the_roots_is_refused(env):
    c, work, lib, extra, outside = env
    c.ok("new_project", path="tex.treegen.json")
    r = c.ok("apply_patch", path="tex.treegen.json", operations=[
        {"op": "replace", "path": "/graph/nodes/0/params/length", "value": 5}])
    assert r["saved"]
    doc = json.loads((work / "tex.treegen.json").read_text())
    mat = next(n for n in doc["graph"]["nodes"] if n["type"] == "pbr_material")
    r = c.call("apply_patch", path="tex.treegen.json", operations=[{"op": "add", "path": f"/graph/nodes/{doc['graph']['nodes'].index(mat)}/params/base_color",
                                                                   "value": {"path": "../outside/bark.png"}}])
    assert r["isError"] and "outside the allowed folders" in r["content"][0]["text"]


def test_samples_and_copy(env):
    c, work, *_ = env
    samples = c.ok("list_samples", query="broadleaf_textured")
    assert samples["total"] >= 1
    src = samples["projects"][0]["path"]
    assert "read-only" in c.fail("new_project", path=src, overwrite=True)
    assert "outside the allowed folders" in c.fail("set_params", path=src, node="trunk", params={"segments": 8})
    copy = c.ok("save_project", path="mine/textured.treegen.json", copy_from=src)
    assert copy["validation"]["ok"] and any("rewritten" in n for n in copy["notes"])
    assert not any("not found" in n for n in copy["notes"])
    built = c.ok("build_project", path="mine/textured.treegen.json")
    assert built["height_m"] > 1
    assert "exactly one" in c.fail("save_project", path="mine/x.treegen.json")
    assert "already exists" in c.fail("save_project", path="mine/textured.treegen.json", copy_from=src)
    doc = c.ok("read_project", path="mine/textured.treegen.json", view="full")["document"]
    doc["name"] = "inline"
    assert c.ok("save_project", path="mine/inline.treegen.json", doc=doc)["validation"]["ok"]
    bad = dict(doc, graph={"nodes": [], "edges": []})
    assert "tree_output" in c.fail("save_project", path="mine/bad.treegen.json", doc=bad)
    assert not (work / "mine" / "bad.treegen.json").exists()


def test_import_and_pack_tools(env):
    c, work, *_ = env
    (work / "t").mkdir(exist_ok=True)
    assert "file not found" in c.fail("import_info", path="t/none.glb")
    (work / "t" / "junk.glb").write_bytes(b"not a glb")
    assert "cannot read" in c.fail("import_info", path="t/junk.glb")
    assert "_manifest.json" in c.fail("pack_textures", manifest="t/nothing.json")


def test_resources_and_prompts(env):
    c = env[0]
    res = c.request("resources/list")["result"]["resources"]
    uris = {r["uri"] for r in res}
    assert {"treegen://nodes/catalog", "treegen://schema/project", "treegen://guide"} <= uris
    cat = json.loads(c.request("resources/read", {"uri": "treegen://nodes/catalog"})["result"]["contents"][0]["text"])
    assert any(n["type"] == "trunk" for n in cat["nodes"])
    schema = json.loads(c.request("resources/read", {"uri": "treegen://schema/project"})["result"]["contents"][0]["text"])
    assert schema["required"][0] == "format"
    sample = next(u for u in uris if u.startswith("treegen://samples/"))
    assert json.loads(c.request("resources/read", {"uri": sample})["result"]["contents"][0]["text"])["format"] == "treegen"
    node = c.request("resources/read", {"uri": "treegen://nodes/trunk"})["result"]["contents"][0]
    assert json.loads(node["text"])["type"] == "trunk"
    assert c.request("resources/read", {"uri": "treegen://samples/../secrets"})["error"]["code"] == -32602
    assert c.request("resources/templates/list")["result"]["resourceTemplates"][0]["uriTemplate"].startswith("treegen://")
    p = c.request("prompts/get", {"name": "build_tree_from_description",
                                  "arguments": {"description": "a tall oak", "path": "oak.treegen.json"}})["result"]
    assert "a tall oak" in p["messages"][0]["content"]["text"]
    assert len(c.request("prompts/list")["result"]["prompts"]) == 2


def test_invalid_calls(env):
    c = env[0]
    err = c.request("tools/call", {"name": "does_not_exist", "arguments": {}})["error"]
    assert err["code"] == -32602 and "Unknown tool" in err["message"]
    assert c.request("tools/call", {"arguments": {}})["error"]["code"] == -32602
    assert c.request("tools/call", {"name": "list_nodes", "arguments": []})["error"]["code"] == -32602
    msg = c.fail("new_project", path="a.treegen.json", preset=5, bogus=1)
    assert "preset" in msg and "bogus" in msg
    assert "unknown preset" in c.fail("new_project", path="zz.treegen.json", preset="no_such_tree")
    assert ".treegen.json" in c.fail("new_project", path="zz.json")
    assert "not found" in c.fail("read_project", path="missing.treegen.json")
    (env[1] / "broken.treegen.json").write_text("{nope")
    assert "not a usable treegen project" in c.fail("read_project", path="broken.treegen.json")
    assert c.ok("validate_project", path="trees/oak.treegen.json")["ok"] is True
    (env[1] / "half.treegen.json").write_text(json.dumps({"format": "treegen", "schema_version": 1, "graph": {
        "nodes": [{"id": "out", "type": "tree_output", "params": {}}], "edges": []}}))
    v = c.ok("validate_project", path="half.treegen.json")
    assert v["ok"] is False and v["errors"][0]["node"] == "out"
    assert "blocking validation errors" in c.fail("build_project", path="half.treegen.json")


def test_schema_checker_unit():
    s = {"type": "object", "properties": {"n": {"type": "integer", "minimum": 1}, "e": {"enum": ["a"]},
                                          "l": {"type": "array", "items": {"type": "string"}, "minItems": 1}},
         "required": ["n"], "additionalProperties": False}
    assert mcp_server.schema_problems({"n": 2, "e": "a", "l": ["x"]}, s) == []
    probs = mcp_server.schema_problems({"n": True, "e": "b", "l": [], "z": 1}, s)
    assert len(probs) == 4
    assert mcp_server.schema_problems({}, s) == ["n: required"]


def test_pbrgen_tools(env, monkeypatch):
    c, work, lib, extra, outside = env
    st = c.ok("pbrgen_status")
    assert isinstance(st["found"], bool) and "kinds" in st
    (work / "bark.png").write_bytes(b"not an image")
    if not st["found"]:
        assert "PBRGenerator" in c.fail("make_textures", image="bark.png")
    assert "outside the allowed folders" in c.fail("make_textures", image=str(outside / "bark.png"))
    assert "outside the allowed folders" in c.fail("make_textures", image="bark.png", out=str(outside))


def test_install_engine_package_tool(env):
    from treegen import engines

    c, work, lib, extra, outside = env
    assert "outside the allowed folders" in c.fail("install_engine_package", engine="unity", dest=str(outside))
    (work / "Game" / "Assets").mkdir(parents=True)
    (work / "Game" / "Packages").mkdir()
    if (engines.engine_root() / "unity").is_dir():
        r = c.ok("install_engine_package", engine="unity", dest="Game")
        assert r["mode"] == "project" and r["detected_project"] is True and r["files"] > 0
        assert (work / "Game" / "Packages" / "com.askrgarden.unity" / "package.json").is_file()
        z = c.ok("install_engine_package", engine="unity", dest=str(extra), zip=True)
        assert z["mode"] == "zip" and (extra / os.path.basename(z["path"])).is_file()
        assert "already exists" in c.fail("install_engine_package", engine="unity", dest=str(extra), zip=True,
                                          overwrite=False)
    assert "does not exist" in c.fail("install_engine_package", engine="godot", dest="nope")
