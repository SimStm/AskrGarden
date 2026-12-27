"""glTF 2.0 / GLB writer and reader (stdlib + numpy).

Spec: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html. One node per LOD (``<name>_LOD<n>``) under a
root node, one primitive per material. Engine vertex data goes in COLOR_0, TEXCOORD_1, TEXCOORD_2; tree data the
format has no place for goes in ``extras.treegen`` (knowledge/product/export-and-import.md).
"""

from __future__ import annotations

import base64
import json
import os
import re
import struct
from pathlib import Path

import numpy as np

from ..material import DEFAULT_LEAF, Material
from ..mesh import Mesh
from ..mesh.parts import split

FLOAT, USHORT, UINT, UBYTE = 5126, 5123, 5125, 5121
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963
REPEAT, CLAMP = 10497, 33071
INSTANCING = "EXT_mesh_gpu_instancing"


class _Builder:
    def __init__(self, embed_images: bool):
        self.bin = bytearray()
        self.views: list[dict] = []
        self.accessors: list[dict] = []
        self.images: list[dict] = []
        self.textures: list[dict] = []
        self.samplers = [
            {"magFilter": 9729, "minFilter": 9987, "wrapS": REPEAT, "wrapT": REPEAT},
            {"magFilter": 9729, "minFilter": 9987, "wrapS": CLAMP, "wrapT": CLAMP},
        ]
        self.embed = embed_images
        self._image_index: dict[str, int] = {}
        self._tex_index: dict[tuple, int] = {}

    def view(self, data: bytes, target: int | None = None) -> int:
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.bin += data
        self.views.append(v)
        return len(self.views) - 1

    def accessor(self, arr: np.ndarray, kind: str, target: int | None, minmax: bool = False) -> int:
        if kind == "SCALAR_INDEX":
            arr = np.asarray(arr).ravel()
            ctype = USHORT if arr.size == 0 or arr.max() < 65535 else UINT
            data = arr.astype(np.uint16 if ctype == USHORT else np.uint32)
            acc = {"bufferView": self.view(data.tobytes(), target), "componentType": ctype, "count": int(arr.size),
                   "type": "SCALAR"}
        else:
            a = np.ascontiguousarray(arr, dtype=np.float32)
            acc = {"bufferView": self.view(a.tobytes(), target), "componentType": FLOAT, "count": int(len(a)),
                   "type": kind}
            if minmax and len(a):
                acc["min"] = [float(x) for x in a.min(axis=0)]
                acc["max"] = [float(x) for x in a.max(axis=0)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def shorts(self, arr: np.ndarray) -> int:
        """Four bone numbers per vertex."""
        self.accessors.append({"bufferView": self.view(np.ascontiguousarray(arr, np.uint16).tobytes(), ARRAY_BUFFER),
                               "componentType": USHORT, "count": int(len(arr)), "type": "VEC4"})
        return len(self.accessors) - 1

    def matrices(self, arr: np.ndarray) -> int:
        data = np.ascontiguousarray(np.swapaxes(arr, 1, 2), np.float32)  # glTF matrices go column by column
        self.accessors.append({"bufferView": self.view(data.tobytes()), "componentType": FLOAT, "count": int(len(arr)),
                               "type": "MAT4"})
        return len(self.accessors) - 1

    def texture(self, name: str, data: bytes, sampler: int, mime: str) -> int:
        if name not in self._image_index:
            if self.embed:
                img = {"name": os.path.splitext(name)[0], "bufferView": self.view(data), "mimeType": mime}
            else:
                img = {"name": os.path.splitext(name)[0], "uri": name}
            self.images.append(img)
            self._image_index[name] = len(self.images) - 1
        key = (self._image_index[name], sampler)
        if key not in self._tex_index:
            self.textures.append({"source": key[0], "sampler": sampler})
            self._tex_index[key] = len(self.textures) - 1
        return self._tex_index[key]


def _material(b: _Builder, mat: Material, tex, leafy: bool) -> dict:
    leafy = (mat.wrap == "clamp") if mat.wrap else leafy
    sampler = 1 if leafy else 0
    pbr = {"baseColorFactor": [round(float(x), 6) for x in mat.base_color_factor],
           "metallicFactor": round(float(mat.metallic_factor), 6),
           "roughnessFactor": round(float(mat.roughness_factor), 6)}
    out: dict = {"name": mat.name, "pbrMetallicRoughness": pbr}

    def tx(fname):
        return b.texture(fname, tex.files[fname], sampler, tex.mime(fname))

    if tex is not None:
        f = tex.base_color(mat)
        if f:
            pbr["baseColorTexture"] = {"index": tx(f)}
        f = tex.metallic_roughness(mat)
        if f:
            pbr["metallicRoughnessTexture"] = {"index": tx(f)}
        f = tex.normal(mat, "opengl")
        if f:
            out["normalTexture"] = {"index": tx(f), "scale": round(float(mat.normal_scale), 6)}
        f = tex.occlusion_r(mat)
        if f:
            out["occlusionTexture"] = {"index": tx(f), "strength": round(float(mat.occlusion_strength), 6)}
        f = tex.extra(mat, "emissive")
        if f:
            out["emissiveTexture"] = {"index": tx(f)}
            out["emissiveFactor"] = [1.0, 1.0, 1.0]
    if mat.alpha_mode == "mask":
        out["alphaMode"] = "MASK"
        out["alphaCutoff"] = round(float(mat.alpha_cutoff), 6)
    if mat.double_sided:
        out["doubleSided"] = True
    extras = {"translucency_factor": mat.translucency_factor, "tile_size_m": mat.tile_size_m}
    if tex is not None:
        files = {}
        for slot in ("height", "translucency", "tint_mask"):
            f = tex.extra(mat, slot)
            if f:
                files[slot] = f
        if files:
            extras["textures"] = files
        f = tex.through_small(mat)
        if f:
            extras["through_texture"] = tx(f)
    out["extras"] = {"treegen": extras}
    return out


def _primitive(b: _Builder, m: Mesh, mat_index: int, wind: bool, bones=None) -> dict:
    attrs = {
        "POSITION": b.accessor(m.positions, "VEC3", ARRAY_BUFFER, minmax=True),
        "NORMAL": b.accessor(m.normals, "VEC3", ARRAY_BUFFER),
        "TANGENT": b.accessor(m.tangents, "VEC4", ARRAY_BUFFER),
        "TEXCOORD_0": b.accessor(m.uv0, "VEC2", ARRAY_BUFFER),
    }
    if wind:
        attrs["TEXCOORD_1"] = b.accessor(m.uv1, "VEC2", ARRAY_BUFFER)
        attrs["TEXCOORD_2"] = b.accessor(m.uv2, "VEC2", ARRAY_BUFFER)
        attrs["COLOR_0"] = b.accessor(np.clip(m.color0, 0, 1), "VEC4", ARRAY_BUFFER)
    if bones is not None:
        joints, weights = bones.weights(m)
        attrs["JOINTS_0"] = b.shorts(joints)
        attrs["WEIGHTS_0"] = b.accessor(weights, "VEC4", ARRAY_BUFFER)
    return {"attributes": attrs, "indices": b.accessor(m.indices, "SCALAR_INDEX", ELEMENT_ARRAY_BUFFER),
            "material": mat_index, "mode": 4}


def build_document(result, tex, embed_images: bool, lods: list[int] | None = None) -> tuple[dict, bytes]:
    b = _Builder(embed_images)
    wind = bool(result.settings.get("wind_data", True))
    materials: list[dict] = []
    mat_index: dict[str, int] = {}
    meshes: list[dict] = []
    nodes: list[dict] = [{"name": result.name, "children": []}]
    bones = result.bones if lods is None else None
    skins: list[dict] = []
    if bones is not None:
        from ..bones import quaternion

        first = len(nodes)
        for name, m in zip(bones.names, bones.local()):
            nodes.append({"name": name, "translation": [round(float(v), 6) for v in m[:3, 3]],
                          "rotation": quaternion(m[:3, :3])})
        for i, p in enumerate(bones.parent):
            nodes[0 if p < 0 else first + int(p)].setdefault("children", []).append(first + i)
        skins.append({"name": result.name, "skeleton": first, "joints": list(range(first, first + len(bones))),
                      "inverseBindMatrices": b.matrices(np.linalg.inv(bones.world()))})

    def mat_of(m: Mesh) -> int:
        key = m.material.name
        if key not in mat_index:
            materials.append(_material(b, m.material, tex, m.kind != "bark" or m.material.alpha_mode == "mask"))
            mat_index[key] = len(materials) - 1
        return mat_index[key]

    def add_mesh_node(name: str, parts: list[Mesh], use_wind: bool, extras: dict | None = None, rig=None,
                      repeated: list | None = None) -> None:
        prims = [_primitive(b, m, mat_of(m), use_wind, rig) for m in parts if m.vertex_count]
        if not prims and not repeated:
            return
        node: dict = {"name": name}
        if prims:
            meshes.append({"name": name, "primitives": prims})
            node["mesh"] = len(meshes) - 1
        if rig is not None:
            node["skin"] = 0
        if extras:
            node["extras"] = {"treegen": extras}
        nodes.append(node)
        nodes[0]["children"].append(len(nodes) - 1)
        for part in repeated or ():
            meshes.append({"name": part.shape.name, "primitives": [_primitive(b, part.shape, mat_of(part.shape), use_wind)]})
            attrs = {"TRANSLATION": b.accessor(part.at, "VEC3", None), "ROTATION": b.accessor(part.turn, "VEC4", None),
                     "SCALE": b.accessor(np.repeat(part.size[:, None], 3, 1), "VEC3", None)}
            if use_wind:
                attrs |= {"_TREEGEN_WIND": b.accessor(part.wind, "VEC4", None),
                          "_TREEGEN_PIVOT": b.accessor(part.pivot, "VEC3", None)}
            nodes.append({"name": part.shape.name, "mesh": len(meshes) - 1, "extensions": {INSTANCING: {"attributes": attrs}}})
            node.setdefault("children", []).append(len(nodes) - 1)

    for lod in result.lods:
        if lods is not None and lod.index not in lods:
            continue
        kept, repeated = lod.meshes, []
        if bones is None and result.settings.get("leaf_instances"):
            done = [split(m) for m in lod.meshes]
            kept, repeated = [m for m, _ in done if m is not None], [p for _, ps in done for p in ps]
        add_mesh_node(f"{result.name}_LOD{lod.index}", kept, wind,
                      {"lod": lod.index, "detail": lod.detail, "screen_size": lod.screen_size}, bones, repeated)
        if lod.shadow:
            add_mesh_node(f"{result.name}_LOD{lod.index}_Shadow", lod.shadow, False,
                          {"lod": lod.index, "shadow_proxy": True}, bones)
    imp = getattr(result, "impostor", None)
    if imp is not None and lods is None:
        imesh = imp.card_mesh()
        add_mesh_node(imesh.name, [imesh], False, imp.metadata())
    doc = {
        "asset": {"version": "2.0", "generator": "treegen " + _version()},
        "scene": 0,
        "scenes": [{"name": result.name, "nodes": [0],
                    "extras": {"treegen": _json_safe(result.metadata)}}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "accessors": b.accessors,
        "bufferViews": b.views,
        "buffers": [{"byteLength": len(b.bin)}],
    }
    if any("extensions" in n for n in nodes):
        doc["extensionsUsed"] = doc["extensionsRequired"] = [INSTANCING]  # a reader without it would show one leaf
    if skins:
        doc["skins"] = skins
    if b.images:
        doc["images"] = b.images
        doc["textures"] = b.textures
        doc["samplers"] = b.samplers
    while len(b.bin) % 4:
        b.bin.append(0)
    doc["buffers"][0]["byteLength"] = len(b.bin)
    return doc, bytes(b.bin)


def _version() -> str:
    from .. import __version__

    return __version__


def _json_safe(x):
    if isinstance(x, dict):
        return {k: _json_safe(v) for k, v in x.items() if v is not None}
    if isinstance(x, (list, tuple)):
        return [_json_safe(v) for v in x]
    if isinstance(x, (np.floating,)):
        return float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


def glb_bytes(result, tex, lods: list[int] | None = None) -> bytes:
    doc, binary = build_document(result, tex, embed_images=True, lods=lods)
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    out = struct.pack("<4sII", b"glTF", 2, total)
    out += struct.pack("<I4s", len(js), b"JSON") + js
    out += struct.pack("<I4s", len(binary), b"BIN\x00") + binary
    return out


def write_glb(result, path: str, tex) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(glb_bytes(result, tex))
    return path


def write_gltf(result, path: str, tex) -> list[str]:
    doc, binary = build_document(result, tex, embed_images=False)
    bin_name = os.path.splitext(os.path.basename(path))[0] + ".bin"
    doc["buffers"][0]["uri"] = bin_name
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8", newline="\n")
    Path(os.path.join(os.path.dirname(path), bin_name)).write_bytes(binary)
    return [path, os.path.join(os.path.dirname(path), bin_name)]


# ---- reader ------------------------------------------------------------------------------------------------------

_NP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_N = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path: str) -> tuple[dict, list[bytes]]:
    data = Path(path).read_bytes()
    if data[:4] == b"glTF":
        _, _, _ = struct.unpack("<4sII", data[:12])
        pos = 12
        doc, chunks = None, []
        while pos < len(data):
            length, kind = struct.unpack("<I4s", data[pos:pos + 8])
            body = data[pos + 8:pos + 8 + length]
            pos += 8 + length
            if kind == b"JSON":
                doc = json.loads(body.decode("utf-8"))
            elif kind == b"BIN\x00":
                chunks.append(body)
        buffers = []
        for i, buf in enumerate(doc.get("buffers", [])):
            if "uri" in buf:
                buffers.append(_uri(buf["uri"], path))
            else:
                buffers.append(chunks[0] if chunks else b"")
        return doc, buffers
    doc = json.loads(data.decode("utf-8"))
    return doc, [_uri(b["uri"], path) for b in doc.get("buffers", [])]


def _uri(uri: str, path: str) -> bytes:
    if uri.startswith("data:"):
        return base64.b64decode(uri.split(",", 1)[1])
    return Path(os.path.join(os.path.dirname(path), uri)).read_bytes()


def read_accessor(doc: dict, buffers: list[bytes], index: int) -> np.ndarray:
    acc = doc["accessors"][index]
    n = _N[acc["type"]]
    dt = np.dtype(_NP[acc["componentType"]]).newbyteorder("<")
    count = acc["count"]
    if "bufferView" not in acc:
        return np.zeros((count, n) if n > 1 else count, np.float32)
    view = doc["bufferViews"][acc["bufferView"]]
    buf = buffers[view.get("buffer", 0)]
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = view.get("byteStride", 0)
    item = dt.itemsize * n
    if stride and stride != item:
        raw = np.frombuffer(buf, np.uint8, count=stride * (count - 1) + item, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, (count, item), (stride, 1))
        arr = np.frombuffer(rows.copy().tobytes(), dt).reshape(count, n)
    else:
        arr = np.frombuffer(buf, dt, count=count * n, offset=start).reshape(count, n)
    if acc.get("normalized"):
        arr = arr.astype(np.float32) / float(np.iinfo(dt).max)
    return arr if n > 1 else arr.ravel()


def _node_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    t = np.array(node.get("translation", [0, 0, 0]), float)
    q = np.array(node.get("rotation", [0, 0, 0, 1]), float)
    s = np.array(node.get("scale", [1, 1, 1]), float)
    x, y, z, w = q
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * s
    m[:3, 3] = t
    return m


def _copies(doc: dict, buffers: list[bytes], node: dict, m: np.ndarray) -> list[np.ndarray]:
    """Where the mesh of a node is drawn: once, or at every place ``EXT_mesh_gpu_instancing`` lists."""
    given = node.get("extensions", {}).get(INSTANCING, {}).get("attributes")
    if not given:
        return [m]
    rows = {key: read_accessor(doc, buffers, given[name]).astype(float) for key, name in
            (("translation", "TRANSLATION"), ("rotation", "ROTATION"), ("scale", "SCALE")) if name in given}
    if not rows:
        return [m]
    return [m @ _node_matrix({k: v[i] for k, v in rows.items()}) for i in range(len(next(iter(rows.values()))))]


def read(path: str, only_lod0: bool = True) -> Mesh:
    """All triangle primitives of the default scene joined into one mesh (node transforms applied).

    With ``only_lod0`` a file written by treegen gives only its LOD0 node.
    """
    doc, buffers = load(path)
    P, N, UV, I = [], [], [], []
    base = 0
    scene = doc.get("scenes", [{}])[doc.get("scene", 0)] if doc.get("scenes") else {"nodes": list(range(len(doc.get("nodes", []))))}

    def visit(ni: int, parent: np.ndarray):
        nonlocal base
        node = doc["nodes"][ni]
        m = parent @ _node_matrix(node)
        name = node.get("name", "")
        skip = only_lod0 and re.search(r"_LOD0*[1-9]", name) is not None  # a group named "_LODGroup" is no level
        if "mesh" in node and not skip:
            for prim, m in ((p, k) for k in _copies(doc, buffers, node, m) for p in doc["meshes"][node["mesh"]]["primitives"]):
                if prim.get("mode", 4) != 4:
                    continue
                pos = read_accessor(doc, buffers, prim["attributes"]["POSITION"]).astype(float)
                p = (np.c_[pos, np.ones(len(pos))] @ m.T)[:, :3]
                if "NORMAL" in prim["attributes"]:
                    nrm = read_accessor(doc, buffers, prim["attributes"]["NORMAL"]).astype(float) @ np.linalg.inv(m[:3, :3])
                else:
                    nrm = np.zeros_like(p)
                uv = read_accessor(doc, buffers, prim["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in prim["attributes"] \
                    else np.zeros((len(p), 2))
                idx = read_accessor(doc, buffers, prim["indices"]).astype(np.int64) if "indices" in prim \
                    else np.arange(len(p))
                P.append(p)
                N.append(nrm)
                UV.append(uv)
                I.append(idx.reshape(-1, 3) + base)
                base += len(p)
        for c in () if skip else node.get("children", []):
            visit(c, parent @ _node_matrix(node))

    for ni in scene.get("nodes", []):
        visit(ni, np.eye(4))
    if not P:
        raise ValueError(f"{path}: no triangle meshes found")
    return finish_mesh(np.concatenate(P), np.concatenate(N), np.concatenate(UV), np.concatenate(I),
                       os.path.splitext(os.path.basename(path))[0])


def finish_mesh(pos, nrm, uv, idx, name: str) -> Mesh:
    """Normalize attributes of an imported mesh; compute missing normals, simple tangents and empty engine data."""
    pos = pos.astype(np.float32)
    idx = idx.astype(np.uint32)
    if not np.any(nrm):
        nrm = np.zeros_like(pos)
        tri = pos[idx]
        fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        for k in range(3):
            np.add.at(nrm, idx[:, k], fn)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    ref = np.where(np.abs(nrm[:, :1]) < 0.9, [[1.0, 0, 0]], [[0, 0, 1.0]])
    tan = np.cross(ref, nrm)
    tan = np.cross(nrm, tan)
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    n = len(pos)
    return Mesh(name, DEFAULT_LEAF, pos, nrm.astype(np.float32),
                np.c_[tan, np.ones(n)].astype(np.float32), np.asarray(uv, np.float32),
                np.c_[np.zeros((n, 3)), np.ones(n)].astype(np.float32), np.zeros((n, 2), np.float32),
                np.zeros((n, 2), np.float32), idx, "custom")
