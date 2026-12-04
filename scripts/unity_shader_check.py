"""Compile the AskrGarden Unity package (engine/unity) in a real Unity editor, in batch mode.

Usage: .venv/Scripts/python scripts/unity_shader_check.py [--unity PATH] [--method AskrCheck.Run] [--tree DIR]
                                                          [--fresh] [--nographics]

Finds Unity through ``--unity``, ``TREEGEN_UNITY`` or the newest editor under the Unity Hub folder. The check project
lives in ``.cache/unity-askr-check`` and is kept between runs (the first run imports URP and takes minutes; later
ones are quick); ``--fresh`` deletes it first. The package is referenced in place (``file:`` dependency), so Unity
also writes the ``.meta`` files of new package files into ``engine/unity``: those are committed. ``--tree DIR`` copies
an export folder into ``Assets/Tree`` for the methods that import and render one. The report is ``askr_check.txt``.

``--method AskrGraphGen.Run`` regenerates ``engine/unity/Shaders/Graph/*.shadergraph`` (URP Lit + HDRP Lit targets)
from ``scripts/unity/graphgen``; that run adds HDRP to the check project (a long first import).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unity_fbx_check import ROOT, find_unity  # noqa: E402

MANIFEST = {
    "dependencies": {
        "com.unity.render-pipelines.universal": "17.6.0",
        "com.unity.modules.imageconversion": "1.0.0",
        "com.unity.modules.jsonserialize": "1.0.0",
        "com.unity.modules.wind": "1.0.0",
    }
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--unity")
    ap.add_argument("--method", default="AskrCheck.Run")
    ap.add_argument("--tree", help="export folder copied to Assets/Tree")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--nographics", action="store_true", help="no GPU device (compile only, no pictures)")
    ap.add_argument("--package", action="append", default=[], help="extra dependency name=version (repeatable)")
    a = ap.parse_args()
    unity = find_unity(a.unity)
    if not unity:
        print("Unity not found: pass --unity or set TREEGEN_UNITY", file=sys.stderr)
        return 2
    proj = os.path.join(ROOT, ".cache", "unity-askr-check")
    if a.fresh:
        shutil.rmtree(proj, ignore_errors=True)
    os.makedirs(os.path.join(proj, "Assets", "Editor"), exist_ok=True)
    os.makedirs(os.path.join(proj, "Packages"), exist_ok=True)
    deps = dict(MANIFEST["dependencies"])
    deps["com.askrgarden.unity"] = "file:" + os.path.join(ROOT, "engine", "unity").replace("\\", "/")
    if a.method.startswith("AskrGraphGen."):
        deps["com.unity.render-pipelines.high-definition"] = deps["com.unity.render-pipelines.universal"]
    for p in a.package:
        name, _, version = p.partition("=")
        deps[name] = version
    with open(os.path.join(proj, "Packages", "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"dependencies": deps}, fh, indent=2)
    for f in os.listdir(os.path.join(ROOT, "scripts", "unity")):
        if f.startswith("Askr") and f.endswith(".cs"):
            shutil.copy(os.path.join(ROOT, "scripts", "unity", f), os.path.join(proj, "Assets", "Editor"))
    # The Shader Graph generator reaches Unity internals and needs HDRP: it is only in the project while it runs.
    graphgen = os.path.join(proj, "Assets", "AskrGraphGen")
    shutil.rmtree(graphgen, ignore_errors=True)
    if os.path.isfile(graphgen + ".meta"):
        os.remove(graphgen + ".meta")
    if a.method.startswith("AskrGraphGen."):
        shutil.copytree(os.path.join(ROOT, "scripts", "unity", "graphgen"), graphgen)
    if a.tree:
        tree = os.path.join(proj, "Assets", "Tree")
        shutil.rmtree(tree, ignore_errors=True)
        shutil.copytree(a.tree, tree)
    report = os.path.join(proj, "askr_check.txt")
    if os.path.isfile(report):
        os.remove(report)
    log = os.path.join(proj, "unity.log")
    cmd = [unity, "-batchmode", "-projectPath", proj, "-executeMethod", a.method, "-logFile", log]
    if a.nographics:
        cmd.insert(2, "-nographics")
    proc = subprocess.run(cmd, timeout=3600)
    if os.path.isfile(report):
        print(open(report, encoding="utf-8").read())
    else:
        print(f"no report (exit {proc.returncode}); log: {log}", file=sys.stderr)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
