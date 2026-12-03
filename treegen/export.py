"""Write a built tree to files: one call per format plus ``<name>_export.json``."""

from __future__ import annotations

import dataclasses
import json
import os
from pathlib import Path

from . import __version__
from .textures import TextureExporter


def _target(fmt: str) -> str:
    return "gltf" if fmt in ("glb", "gltf") else fmt


def write_all(result, fmts: list[str], out_dir: str, fbx_via: str = "native", textures: bool = True) -> dict:
    """``textures=False``: no texture file is written and materials carry factors only (writers get no
    ``TextureExporter``); an impostor is left out, since its atlases are textures."""
    os.makedirs(out_dir, exist_ok=True)
    files: list[str] = []
    listing: list[dict] = []
    warnings = list(result.warnings)
    if not textures and getattr(result, "impostor", None) is not None:
        meta = {k: v for k, v in result.metadata.items() if k != "impostor"}
        result = dataclasses.replace(result, impostor=None, metadata=meta)
        warnings.append({"node": None, "message": "impostor left out: its atlases are textures and textures are off"})
    for fmt in fmts:
        tex = TextureExporter(prefix=result.name, target=_target(fmt)) if textures else None
        base = os.path.join(out_dir, result.name)
        if fmt == "glb":
            from .io.gltf import write_glb

            files.append(write_glb(result, base + ".glb", tex))
            # loose copies of maps glTF has no slot for (height, translucency, tint mask) for engine scripts
            extra = {k: v for k, v in (tex.files.items() if tex else ()) if any(
                e["file"] == k and e["slot"] in ("height", "translucency", "tint_mask") for e in tex.listing)}
            for k, v in sorted(extra.items()):
                Path(out_dir, k).write_bytes(v)
                files.append(os.path.join(out_dir, k))
        elif fmt == "gltf":
            from .io.gltf import write_gltf

            files += write_gltf(result, base + ".gltf", tex)
        elif fmt == "obj":
            from .io.obj import write_obj

            files += write_obj(result, base, tex)
        elif fmt == "usda":
            from .io.usda import write_usda

            files += write_usda(result, base, tex)
        elif fmt == "fbx":
            if fbx_via == "blender":
                from .io.blender import fbx_via_blender

                files += fbx_via_blender(result, base, out_dir, textures=textures)
            else:
                from .io.fbx import write_fbx

                files.append(write_fbx(result, base + ".fbx", tex))
        if tex is not None:
            if fmt != "glb" and not (fmt == "fbx" and fbx_via == "blender"):
                files += tex.write(out_dir)
            for row in tex.listing:
                listing.append({**row, "format": fmt})
            warnings += tex.warnings
    imp = getattr(result, "impostor", None)
    if imp is not None:
        files += imp.write(out_dir)
    manifest = {
        "format": "treegen-export",
        "generator": f"treegen {__version__}",
        **result.metadata,
        "files": sorted({os.path.basename(f) for f in files}),
        "materials": {k: _material_json(v, textures) for k, v in sorted(result.materials.items())},
        "textures": listing,
        "formats": fmts,
        **({} if textures else {"textures_included": False}),
    }
    mpath = os.path.join(out_dir, f"{result.name}_export.json")
    with open(mpath, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(_clean(manifest), fh, indent=2)
        fh.write("\n")
    files.append(mpath)
    seen, uniq = set(), []
    for f in files:
        if f not in seen:
            seen.add(f)
            uniq.append(f)
    return {"files": uniq, "warnings": warnings, "stats": result.stats}


def _material_json(mat, textures: bool) -> dict:
    d = mat.to_json()
    if not textures:
        d["textures"] = {}
        d.pop("pbrgen_manifest", None)
    return d


def _clean(x):
    import numpy as np

    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    return x
