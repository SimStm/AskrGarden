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


def write_all(result, fmts: list[str], out_dir: str, fbx_via: str = "native", textures: bool = True,
              atlas: bool = False, cards: dict | None = None, manifest: bool = True,
              variant: dict | None = None) -> dict:
    """``textures=False``: no texture file is written and materials carry factors only (writers get no
    ``TextureExporter``); an impostor is left out, since its atlases are textures.

    ``atlas=True``: merge all materials into one material with one texture set and the meshes of each LOD into one
    mesh (``treegen.atlas``); the layout goes to ``<name>_export.json`` under ``"atlas"``. ``cards``: vegetation
    cards ``{"planes": 1-4, "px": 128-2048, "only": bool}`` (``treegen.vegcards``): textured planes written as
    ``<name>_Card.<ext>`` plus ``<name>_Card_BaseColor.png`` / ``_Normal.png``; ``only`` leaves the tree files out.
    ``variant``: this tree's row of ``<name>_variants.json``; the trees of one project share their texture files.
    """
    os.makedirs(out_dir, exist_ok=True)
    files: list[str] = []
    listing: list[dict] = []
    warnings = list(result.warnings)
    card_cfg = None
    card_info = None
    card_files: list[str] = []
    if cards:
        from .vegcards import normalize_options

        card_cfg = normalize_options(cards)
        if not textures:
            warnings.append({"node": None, "message": "vegetation cards left out: they are textures and textures "
                                                      "are off"})
            card_cfg = None
        else:
            from .vegcards import write_cards

            card_info, card_files, card_warn = write_cards(result, card_cfg, fmts, out_dir, fbx_via)
            warnings += card_warn
    only_cards = bool(card_cfg and card_cfg["only"])
    atlas_info = None
    if atlas and not only_cards:
        if not textures:
            warnings.append({"node": None, "message": "atlas left out: it merges textures and textures are off"})
        else:
            from .atlas import build_atlas

            merged, atlas_info, awarn = build_atlas(result)
            warnings += awarn
            if atlas_info is not None:
                result = merged
    if only_cards:
        fmts_tree: list[str] = []
        result = dataclasses.replace(result, impostor=None,
                                     metadata={k: v for k, v in result.metadata.items() if k not in ("impostor", "lods")})
    else:
        fmts_tree = fmts
    if not textures and getattr(result, "impostor", None) is not None:
        meta = {k: v for k, v in result.metadata.items() if k != "impostor"}
        result = dataclasses.replace(result, impostor=None, metadata=meta)
        warnings.append({"node": None, "message": "impostor left out: its atlases are textures and textures are off"})
    unrigged = [f for f in fmts_tree if f in ("obj", "usda") or (f == "fbx" and fbx_via == "blender")]
    if result.bones is not None and unrigged:
        warnings.append({"node": None, "message": "bones are written to GLB, glTF and FBX only, not to "
                                                  + ", ".join(unrigged)})
    instances = []
    if result.settings.get("leaf_instances") and fmts_tree:
        from .mesh.parts import listing as parts_listing

        flat = [f for f in fmts_tree if f in ("obj", "fbx")]
        written = [f for f in fmts_tree if f == "usda" or (f in ("glb", "gltf") and result.bones is None)]  # bones need the whole mesh
        instances = parts_listing(result) if written else []
        leaves = any(m.kind == "leaves" for lod in result.lods for m in lod.meshes)
        say = None
        if flat:
            say = "leaves as instances are written to GLB, glTF and USD only; every leaf is in the mesh in " + ", ".join(flat)
        elif written and leaves and not instances:
            say = "leaves as instances: no two leaves have the same shape (leaves that bend or vary are all different)"
        elif result.bones is not None and any(f in ("glb", "gltf") for f in fmts_tree):
            say = "leaves as instances are left out of GLB and glTF: bones need every leaf in the mesh"
        if say:
            warnings.append({"node": None, "message": say})
    for fmt in fmts_tree:
        tex = TextureExporter(prefix=result.name if atlas_info or not variant else variant["of"], target=_target(fmt)) if textures else None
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
                # maps FBX has no slot for, written beside it for the engine packages, which read them from the sidecar
                for mat in result.materials.values() if tex else ():
                    if any(e["material"] == mat.name for e in tex.listing):
                        tex.occlusion_r(mat)
                        tex.extra(mat, "translucency")
        if tex is not None:
            if fmt != "glb" and not (fmt == "fbx" and fbx_via == "blender"):
                files += tex.write(out_dir)
            for row in tex.listing:
                listing.append({**row, "format": fmt})
            warnings += tex.warnings
    imp = getattr(result, "impostor", None)
    if imp is not None:
        files += imp.write(out_dir)
        if "fbx" in fmts_tree and fbx_via == "blender":
            warnings.append({"node": None, "message": "impostor: the FBX written through Blender has no card mesh "
                             "(use the built-in FBX writer for it); the atlases and the metadata are written"})
        names = imp.format_mesh_names()
        if "impostor" in result.metadata:
            result = dataclasses.replace(result, metadata={**result.metadata, "impostor": {
                **result.metadata["impostor"],
                "format_meshes": {f: names[_target(f) if f in ("glb", "gltf") else f] for f in sorted(fmts_tree)
                                  if f in names and not (f == "fbx" and fbx_via == "blender")}}})
    files += card_files
    write_manifest = manifest
    manifest = {
        "format": "treegen-export",
        "generator": f"treegen {__version__}",
        **result.metadata,
        **({"variant": {k: v for k, v in variant.items() if k != "name"}} if variant else {}),
        **({"leaf_instances": instances} if instances else {}),
        "files": sorted({os.path.basename(f) for f in files}),
        "materials": ({} if only_cards else {k: _material_json(v, textures) for k, v in
                                             sorted(result.materials.items())}),
        "textures": listing,
        "formats": fmts,
        **({} if textures else {"textures_included": False}),
        **({"cards": card_info} if card_info else {}),
    }
    if write_manifest:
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
