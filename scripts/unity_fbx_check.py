"""Import an exported FBX into a throwaway Unity project (batch mode) and print what Unity made of it.

Usage: .venv/Scripts/python scripts/unity_fbx_check.py out/tree/tree.fbx [--unity PATH] [--keep]

Finds Unity through ``--unity``, ``TREEGEN_UNITY`` or the newest editor under the Unity Hub folder. The project lives
in ``.cache/unity-fbx-check`` (about 450 MB once Unity has filled it with its default packages) and is deleted
afterwards unless ``--keep``. The FBX and every texture beside it are copied into ``Assets/Tree``; the editor script
``scripts/unity/FbxCheck.cs`` reports scale, LOD Group, meshes, submeshes, UV sets, vertex colours and materials.
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB_GLOBS = ["C:/Program Files/Unity/Hub/Editor/*/Editor/Unity.exe",
             "/Applications/Unity/Hub/Editor/*/Unity.app/Contents/MacOS/Unity"]


def find_unity(explicit: str | None) -> str | None:
    for cand in (explicit, os.environ.get("TREEGEN_UNITY")):
        if cand and os.path.isfile(cand):
            return cand
    found = sorted(p for g in HUB_GLOBS for p in glob.glob(g))
    return found[-1] if found else None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("fbx")
    ap.add_argument("--unity")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    unity = find_unity(a.unity)
    if not unity:
        print("Unity not found: pass --unity or set TREEGEN_UNITY", file=sys.stderr)
        return 2
    proj = os.path.join(ROOT, ".cache", "unity-fbx-check")
    shutil.rmtree(proj, ignore_errors=True)
    tree = os.path.join(proj, "Assets", "Tree")
    os.makedirs(tree)
    os.makedirs(os.path.join(proj, "Assets", "Editor"))
    shutil.copy(os.path.join(ROOT, "scripts", "unity", "FbxCheck.cs"), os.path.join(proj, "Assets", "Editor"))
    src_dir = os.path.dirname(os.path.abspath(a.fbx))
    shutil.copy(a.fbx, tree)
    for f in os.listdir(src_dir):
        if f.lower().endswith((".png", ".jpg", ".jpeg", ".tga")):
            shutil.copy(os.path.join(src_dir, f), tree)
    log = os.path.join(proj, "unity.log")
    proc = subprocess.run([unity, "-batchmode", "-nographics", "-quit", "-projectPath", proj,
                           "-executeMethod", "FbxCheck.Run", "-logFile", log], timeout=1800)
    report = os.path.join(proj, "fbx_check.txt")
    ok = proc.returncode == 0 and os.path.isfile(report)
    if ok:
        print(open(report, encoding="utf-8").read())
    else:
        print(f"Unity failed (exit {proc.returncode}); log: {log}", file=sys.stderr)
    if not a.keep and ok:
        shutil.rmtree(proj, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
