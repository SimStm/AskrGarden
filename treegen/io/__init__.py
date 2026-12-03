"""Writers and readers of exchange formats."""

from __future__ import annotations

import os


def read_mesh(path: str):
    """Read a mesh file (GLB, glTF, OBJ, FBX) into one ``Mesh``."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        from .gltf import read

        return read(path)
    if ext == ".obj":
        from .obj import read

        return read(path)
    if ext == ".fbx":
        from .fbx import read

        return read(path)
    raise ValueError(f"cannot import {ext or path!r}: use GLB, glTF, OBJ or FBX")
