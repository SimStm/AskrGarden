"""Checks that use Node tools in web/node_modules when present (Khronos glTF-Validator, three.js loaders)."""

import json
import os
import shutil
import subprocess

import pytest

from treegen import api, project

from .helpers import sample

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
NODE = shutil.which("node")


def _need(pkg: str):
    if not NODE or not os.path.isdir(os.path.join(WEB, "node_modules", pkg)):
        pytest.skip(f"node or web/node_modules/{pkg} missing (run npm install in web/)")


def _run(script: str, *files: str) -> list:
    out = subprocess.run([NODE, os.path.join(WEB, "scripts", script), *files], capture_output=True, text=True,
                         cwd=WEB, timeout=300)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    d = tmp_path_factory.mktemp("exp")
    info = api.export(sample(), list(api.EXPORT_FORMATS), str(d))
    return info["files"]


@pytest.fixture(scope="module")
def gltf_files(tmp_path_factory):
    d = tmp_path_factory.mktemp("gl")
    files = api.export(sample(), ["glb", "gltf"], str(d))["files"]
    textured = project.load(os.path.join(ROOT, "samples", "broadleaf_textured.treegen.json"))
    files += api.export(textured, ["glb", "gltf"], str(d / "tex"), base_dir=os.path.join(ROOT, "samples"))["files"]
    imp = sample()
    next(n for n in imp["graph"]["nodes"] if n["type"] == "tree_output")["params"]["impostor"] = {
        "enabled": True, "frame_px": 64}
    files += api.export(imp, ["glb", "gltf"], str(d / "imp"))["files"]
    return [f for f in files if f.endswith((".glb", ".gltf"))]


def test_gltf_validator_has_no_errors(gltf_files):
    _need("gltf-validator")
    files = gltf_files
    for rep in _run("validate-gltf.mjs", *files):
        assert rep["errors"] == 0, rep
        assert rep["warnings"] == 0, rep


def test_three_loaders_read_every_format(request):
    _need("three")
    exported = request.getfixturevalue("exported")
    # LOD0 files only: LOD1+ OBJ/USDA files are separate and small
    files = [f for f in exported if f.endswith((".glb", ".gltf", ".fbx", ".obj", ".usda")) and "_LOD" not in f]
    reps = _run("load-three.mjs", *files)
    assert len(reps) == len(files)
    for rep in reps:
        assert rep["ok"], rep
        assert rep["meshes"] >= 2 and rep["triangles"] > 1000, rep
        assert 3 < rep["height"] < 30, rep
    by_ext = {os.path.splitext(r["file"])[1]: r for r in reps}
    # all LODs in one file for glTF and FBX; same triangle total and vertex data channels
    assert by_ext[".fbx"]["triangles"] == by_ext[".glb"]["triangles"] == by_ext[".gltf"]["triangles"]
    assert by_ext[".fbx"]["uvSets"] == by_ext[".glb"]["uvSets"] == 3
    assert by_ext[".fbx"]["colors"] and by_ext[".glb"]["colors"]
    assert by_ext[".obj"]["triangles"] == by_ext[".usda"]["triangles"]
