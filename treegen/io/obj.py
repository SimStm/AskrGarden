"""Wavefront OBJ + MTL writer and reader (text).

OBJ spec: Wavefront "Object Files (.obj)" appendix B1; MTL PBR extension (``Pr``, ``Pm``, ``map_Pr``, ``map_Pm``,
``norm``) as read by Blender and three.js. One ``.obj`` per LOD sharing one ``.mtl``: LOD0 is ``<name>.obj``, the
others ``<name>_LOD<n>.obj``; the impostor card is ``<name>_LOD<n>_Impostor.obj``. OBJ has no place for engine vertex data; UV v is flipped (OBJ v grows upwards).
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from ..mesh import Mesh, merge_by_material


def _f(x: float) -> str:
    s = f"{float(x):.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _rows(prefix: str, arr: np.ndarray) -> list[str]:
    return [prefix + " " + " ".join(_f(v) for v in row) for row in np.asarray(arr, float)]


def _mtl(materials: dict, tex) -> str:
    lines = ["# treegen material library", ""]
    for name, mat in materials.items():
        r, g, b, a = mat.base_color_factor
        lines += [f"newmtl {name}", f"Kd {_f(r)} {_f(g)} {_f(b)}", "Ka 0 0 0", "Ks 0.04 0.04 0.04",
                  f"Ns {_f(max(1.0, (1.0 - mat.roughness_factor) * 250))}",
                  f"Pr {_f(mat.roughness_factor)}", f"Pm {_f(mat.metallic_factor)}", f"d {_f(a)}", "illum 2"]
        if tex is not None:
            f = tex.base_color(mat)
            if f:
                lines.append(f"map_Kd {f}")
            op = mat.textures.get("opacity")
            if op is not None and mat.alpha_mode == "mask":
                f = tex.gray(mat, op)
                if f:
                    lines.append(f"map_d {f}")
            f = tex.normal(mat, "opengl")
            if f:
                lines += [f"norm {f}", f"map_Bump -bm {_f(mat.normal_scale)} {f}"]
            for slot, key in (("roughness", "map_Pr"), ("metallic", "map_Pm"), ("height", "disp")):
                ref = mat.textures.get(slot)
                if ref is not None:
                    f = tex.gray(mat, ref)
                    if f:
                        lines.append(f"{key} {f}")
            f = tex.occlusion_r(mat)
            if f:
                lines.append(f"map_Ka {f}")
        lines.append("")
    return "\n".join(lines)


def obj_text(meshes: list[Mesh], mtl_name: str, title: str) -> str:
    lines = [f"# {title} (treegen)", f"mtllib {mtl_name}", ""]
    base = 1
    for m in meshes:
        if not m.vertex_count:
            continue
        uv = np.c_[m.uv0[:, 0], 1.0 - m.uv0[:, 1]]
        lines += [f"o {m.name}"] + _rows("v", m.positions) + _rows("vt", uv) + _rows("vn", m.normals)
        lines += [f"usemtl {m.material.name}", "s 1"]
        idx = m.indices.astype(np.int64) + base
        lines += [f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}" for a, b, c in idx]
        base += m.vertex_count
        lines.append("")
    return "\n".join(lines)


def write_obj(result, base: str, tex) -> list[str]:
    """Write ``<base>.obj`` (LOD0), ``<base>_LOD<n>.obj``, the impostor card ``<base>_LOD<n>_Impostor.obj`` (when
    baked) and ``<base>.mtl``; returns the paths."""
    Path(base).parent.mkdir(parents=True, exist_ok=True)
    stem = os.path.basename(base)
    mtl_name = stem + ".mtl"
    files = []
    materials: dict = {}
    for lod in result.lods:
        meshes = merge_by_material(lod.meshes)
        for m in meshes:
            materials.setdefault(m.material.name, m.material)
        path = base + (".obj" if lod.index == 0 else f"_LOD{lod.index}.obj")
        Path(path).write_text(obj_text(meshes, mtl_name, f"{stem} LOD{lod.index}"), encoding="utf-8", newline="\n")
        files.append(path)
    imp = getattr(result, "impostor", None)
    if imp is not None:  # the octahedral card: one more object file, same .mtl (material + BaseColor atlas)
        card = imp.card_mesh()
        materials.setdefault(card.material.name, card.material)
        path = base + f"_LOD{imp.lod_index}_Impostor.obj"
        Path(path).write_text(obj_text([card], mtl_name, f"{stem} LOD{imp.lod_index} Impostor"), encoding="utf-8",
                              newline="\n")
        files.append(path)
    mtl_path = os.path.join(os.path.dirname(base), mtl_name)
    Path(mtl_path).write_text(_mtl(materials, tex), encoding="utf-8", newline="\n")
    files.append(mtl_path)
    return files


def read(path: str) -> Mesh:
    """All faces of an OBJ joined into one mesh (polygons fan-triangulated, negative indices allowed)."""
    from .gltf import finish_mesh

    V, T, N = [], [], []
    corners: dict[tuple, int] = {}
    pos, uv, nrm, tris = [], [], [], []

    def corner(tok: str) -> int:
        parts = tok.split("/")
        vi = int(parts[0])
        ti = int(parts[1]) if len(parts) > 1 and parts[1] else 0
        ni = int(parts[2]) if len(parts) > 2 and parts[2] else 0
        vi = vi - 1 if vi > 0 else len(V) + vi
        ti = (ti - 1 if ti > 0 else len(T) + ti) if ti else -1
        ni = (ni - 1 if ni > 0 else len(N) + ni) if ni else -1
        key = (vi, ti, ni)
        if key not in corners:
            corners[key] = len(pos)
            pos.append(V[vi])
            uv.append(T[ti] if ti >= 0 else (0.0, 0.0))
            nrm.append(N[ni] if ni >= 0 else (0.0, 0.0, 0.0))
        return corners[key]

    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            p = line.split()
            if not p:
                continue
            if p[0] == "v":
                V.append(tuple(float(x) for x in p[1:4]))
            elif p[0] == "vt":
                T.append((float(p[1]), 1.0 - float(p[2]) if len(p) > 2 else 1.0))
            elif p[0] == "vn":
                N.append(tuple(float(x) for x in p[1:4]))
            elif p[0] == "f":
                ids = [corner(t) for t in p[1:]]
                tris += [(ids[0], ids[k], ids[k + 1]) for k in range(1, len(ids) - 1)]
    if not tris:
        raise ValueError(f"{path}: no faces found")
    return finish_mesh(np.array(pos, float), np.array(nrm, float), np.array(uv, float), np.array(tris, np.int64),
                       os.path.splitext(os.path.basename(path))[0])
