"""Binary FBX 7.4 writer and 7.x reader (stdlib + numpy).

The binary layout (node records with typed properties, zlib-compressed arrays, the fixed footer) follows the public
description in the Blender developer notes "FBX binary file format specification" (2013) and the object model of the
Autodesk FBX SDK documentation (Objects + Connections, ``Properties70``, layer elements). Written from those
descriptions; no code was copied from any exporter.

Scene: a ``Null`` model ``<name>`` with one mesh model per LOD (``<name>_LOD<n>``, the suffix Unity uses to build an
LOD Group); a baked impostor adds its card as one more model ``<name>_LOD<N>`` (N = number of mesh LODs, so it is the
last level), with UV set 1 card-local. Each LOD geometry holds all its materials (``LayerElementMaterial`` by polygon). Layers: normals,
UV set 0 (``UVMap``), vertex colours (wind data), UV sets 1–2 (pivot, level). Y up, right-handed, 1 unit = 1 m
(``UnitScaleFactor`` 100 cm). Output is deterministic: fixed creation time and file id, sorted ids.
"""

from __future__ import annotations

import os
import struct
import zlib
from pathlib import Path

import numpy as np

from ..bones import euler_xyz
from ..mesh import Mesh, merge_by_material

VERSION = 7400
_HEAD = b"Kaydara FBX Binary  \x00\x1a\x00"
_SENTINEL = b"\x00" * 13
_FILE_ID = b"\x28\xb3\x2a\xeb\xb6\x24\xcc\xc2\xbf\xc8\xb0\x2a\xa9\x2b\xfc\xf1"
_FOOT_ID = b"\xfa\xbc\xab\x09\xd0\xc8\xd4\x66\xb1\x76\xfb\x83\x1c\xf7\x26\x7e"
_FOOT_END = b"\xf8\x5a\x8c\x6a\xde\xf5\xd9\x7e\xec\xe9\x0c\xe3\x75\x8f\x29\x0b"
_TIME = "1970-01-01 10:00:00:000"


# ---- record model ------------------------------------------------------------------------------------------------

class I32(int):
    pass


class I64(int):
    pass


class F64(float):
    pass


class Raw(bytes):
    pass


class Node:
    __slots__ = ("name", "props", "children")

    def __init__(self, name: str, *props, children: list | None = None):
        self.name = name
        self.props = list(props)
        self.children = children or []

    def add(self, name: str, *props) -> "Node":
        n = Node(name, *props)
        self.children.append(n)
        return n


def _prop(v) -> bytes:
    if isinstance(v, bool):
        return b"C" + (b"\x01" if v else b"\x00")
    if isinstance(v, I64):
        return b"L" + struct.pack("<q", v)
    if isinstance(v, (I32, int)):
        return b"I" + struct.pack("<i", v)
    if isinstance(v, (F64, float)):
        return b"D" + struct.pack("<d", v)
    if isinstance(v, Raw):
        return b"R" + struct.pack("<I", len(v)) + bytes(v)
    if isinstance(v, str):
        s = v.encode("utf-8")
        return b"S" + struct.pack("<I", len(s)) + s
    if isinstance(v, np.ndarray):
        code, dt = {"f": (b"d", "<f8"), "i": (b"i", "<i4"), "u": (b"i", "<i4"), "b": (b"b", "u1")}[v.dtype.kind]
        if v.dtype == np.int64:
            code, dt = b"l", "<i8"
        data = np.ascontiguousarray(v.ravel(), dtype=dt).tobytes()
        enc = 0
        if len(data) > 128:
            data, enc = zlib.compress(data, 6), 1
        return code + struct.pack("<III", v.size, enc, len(data)) + data
    raise TypeError(f"FBX property of unsupported type {type(v).__name__}")


def _encode(node: Node, offset: int) -> bytes:
    props = b"".join(_prop(p) for p in node.props)
    name = node.name.encode("ascii")
    head_len = 13 + len(name)
    body = bytearray()
    pos = offset + head_len + len(props)
    for c in node.children:
        enc = _encode(c, pos)
        body += enc
        pos += len(enc)
    if node.children or not node.props:
        body += _SENTINEL
    end = offset + head_len + len(props) + len(body)
    return struct.pack("<IIIB", end, len(node.props), len(props), len(name)) + name + props + bytes(body)


def encode(nodes: list[Node]) -> bytes:
    out = bytearray(_HEAD + struct.pack("<I", VERSION))
    for n in nodes:
        out += _encode(n, len(out))
    out += _SENTINEL
    out += _FOOT_ID + b"\x00" * 4
    pad = ((len(out) + 15) & ~15) - len(out)
    out += b"\x00" * (pad or 16)
    out += struct.pack("<I", VERSION) + b"\x00" * 120 + _FOOT_END
    return bytes(out)


# ---- scene building ----------------------------------------------------------------------------------------------

def _p70(parent: Node, rows: list[tuple]) -> Node:
    p = parent.add("Properties70")
    for r in rows:
        p.add("P", *r)
    return p


def _fbx_name(name: str, cls: str) -> str:
    return f"{name}\x00\x01{cls}"


class _Ids:
    def __init__(self):
        self.next = 1000000

    def __call__(self) -> I64:
        self.next += 1
        return I64(self.next)


def _header(creator: str) -> list[Node]:
    ext = Node("FBXHeaderExtension")
    ext.add("FBXHeaderVersion", I32(1003))
    ext.add("FBXVersion", I32(VERSION))
    ext.add("EncryptionType", I32(0))
    ts = ext.add("CreationTimeStamp")
    for k, v in (("Version", 1000), ("Year", 1970), ("Month", 1), ("Day", 1), ("Hour", 10), ("Minute", 0),
                 ("Second", 0), ("Millisecond", 0)):
        ts.add(k, I32(v))
    ext.add("Creator", creator)
    si = ext.add("SceneInfo", _fbx_name("GlobalInfo", "SceneInfo"), "UserData")
    si.add("Type", "UserData")
    si.add("Version", I32(100))
    md = si.add("MetaData")
    md.add("Version", I32(100))
    for k in ("Title", "Subject", "Author", "Keywords", "Revision", "Comment"):
        md.add(k, "")
    _p70(si, [("DocumentUrl", "KString", "Url", "", ""), ("SrcDocumentUrl", "KString", "Url", "", ""),
              ("Original", "Compound", "", ""), ("Original|ApplicationName", "KString", "", "", "treegen"),
              ("LastSaved", "Compound", "", ""), ("LastSaved|ApplicationName", "KString", "", "", "treegen")])
    gs = Node("GlobalSettings")
    gs.add("Version", I32(1000))
    _p70(gs, [
        ("UpAxis", "int", "Integer", "", I32(1)), ("UpAxisSign", "int", "Integer", "", I32(1)),
        ("FrontAxis", "int", "Integer", "", I32(2)), ("FrontAxisSign", "int", "Integer", "", I32(1)),
        ("CoordAxis", "int", "Integer", "", I32(0)), ("CoordAxisSign", "int", "Integer", "", I32(1)),
        ("OriginalUpAxis", "int", "Integer", "", I32(1)), ("OriginalUpAxisSign", "int", "Integer", "", I32(1)),
        ("UnitScaleFactor", "double", "Number", "", F64(100.0)),
        ("OriginalUnitScaleFactor", "double", "Number", "", F64(100.0)),
        ("AmbientColor", "ColorRGB", "Color", "", F64(0), F64(0), F64(0)),
        ("DefaultCamera", "KString", "", "", "Producer Perspective"),
        ("TimeMode", "enum", "", "", I32(11)),
        ("TimeSpanStart", "KTime", "Time", "", I64(0)), ("TimeSpanStop", "KTime", "Time", "", I64(46186158000)),
        ("CustomFrameRate", "double", "Number", "", F64(24.0)),
    ])
    return [ext, Node("FileId", Raw(_FILE_ID)), Node("CreationTime", _TIME), Node("Creator", creator), gs]


def _geometry(gid: I64, name: str, parts: list[Mesh], wind: bool, card: bool = False) -> Node:
    offs = np.cumsum([0] + [m.vertex_count for m in parts[:-1]])
    pos = np.concatenate([m.positions for m in parts]).astype(np.float64)
    tri = np.concatenate([m.indices.astype(np.int64) + o for m, o in zip(parts, offs)])
    mat = np.concatenate([np.full(m.triangle_count, k, np.int32) for k, m in enumerate(parts)])
    pvi = tri.astype(np.int32).copy()
    pvi[:, 2] = -pvi[:, 2] - 1
    flat = tri.ravel()

    g = Node("Geometry", gid, _fbx_name(name, "Geometry"), "Mesh")
    g.add("Properties70")
    g.add("GeometryVersion", I32(124))
    g.add("Vertices", pos.ravel())
    g.add("PolygonVertexIndex", pvi.ravel())

    nrm = np.concatenate([m.normals for m in parts]).astype(np.float64)
    le = g.add("LayerElementNormal", I32(0))
    le.add("Version", I32(102))
    le.add("Name", "")
    le.add("MappingInformationType", "ByPolygonVertex")
    le.add("ReferenceInformationType", "Direct")
    le.add("Normals", nrm[flat].ravel())

    def uv_layer(i: int, label: str, uv: np.ndarray) -> None:
        e = g.add("LayerElementUV", I32(i))
        e.add("Version", I32(101))
        e.add("Name", label)
        e.add("MappingInformationType", "ByPolygonVertex")
        e.add("ReferenceInformationType", "IndexToDirect")
        e.add("UV", uv.astype(np.float64).ravel())
        e.add("UVIndex", flat.astype(np.int32))

    uv0 = np.concatenate([m.uv0 for m in parts]).astype(np.float64)
    uv_layer(0, "UVMap", np.c_[uv0[:, 0], 1.0 - uv0[:, 1]])
    if wind:
        col = np.clip(np.concatenate([m.color0 for m in parts]), 0, 1).astype(np.float64)
        e = g.add("LayerElementColor", I32(0))
        e.add("Version", I32(101))
        e.add("Name", "treegen_wind")
        e.add("MappingInformationType", "ByPolygonVertex")
        e.add("ReferenceInformationType", "IndexToDirect")
        e.add("Colors", col.ravel())
        e.add("ColorIndex", flat.astype(np.int32))
        uv_layer(1, "treegen_pivot_xy", np.concatenate([m.uv1 for m in parts]))
        uv_layer(2, "treegen_pivot_z_level", np.concatenate([m.uv2 for m in parts]))
    elif card:  # impostor card: UV set 1 is card-local, no wind data
        uv_layer(1, "treegen_card_uv", np.concatenate([m.uv1 for m in parts]))

    e = g.add("LayerElementMaterial", I32(0))
    e.add("Version", I32(101))
    e.add("Name", "")
    if len(parts) == 1:
        e.add("MappingInformationType", "AllSame")
        e.add("ReferenceInformationType", "IndexToDirect")
        e.add("Materials", np.zeros(1, np.int32))
    else:
        e.add("MappingInformationType", "ByPolygon")
        e.add("ReferenceInformationType", "IndexToDirect")
        e.add("Materials", mat)

    def layer(i: int, elems: list[tuple[str, int]]) -> None:
        lay = g.add("Layer", I32(i))
        lay.add("Version", I32(100))
        for typ, idx in elems:
            le = lay.add("LayerElement")
            le.add("Type", typ)
            le.add("TypedIndex", I32(idx))

    base = [("LayerElementNormal", 0), ("LayerElementMaterial", 0), ("LayerElementUV", 0)]
    if wind:
        base.append(("LayerElementColor", 0))
    layer(0, base)
    if wind:
        layer(1, [("LayerElementUV", 1)])
        layer(2, [("LayerElementUV", 2)])
    elif card:
        layer(1, [("LayerElementUV", 1)])
    return g


def _model(mid: I64, name: str, kind: str, local: np.ndarray | None = None) -> Node:
    m = Node("Model", mid, _fbx_name(name, "Model"), kind)
    m.add("Version", I32(232))
    rows = [("DefaultAttributeIndex", "int", "Integer", "", I32(0)), ("InheritType", "enum", "", "", I32(1))]
    if local is not None:
        rows += [("Lcl Translation", "Lcl Translation", "", "A", *(F64(v) for v in local[:3, 3])),
                 ("Lcl Rotation", "Lcl Rotation", "", "A", *(F64(v) for v in euler_xyz(local[:3, :3])))]
    _p70(m, rows)
    m.add("MultiLayer", I32(0))
    m.add("MultiTake", I32(0))
    m.add("Shading", True)
    m.add("Culling", "CullingOff")
    return m


def _matrix(m: np.ndarray) -> np.ndarray:
    return np.asarray(m, np.float64).T.ravel()


class _Rig:
    """The bones as ``LimbNode`` models, and one skin per geometry that follows them."""

    def __init__(self, bones, ids: _Ids, objects: Node, link, counts: dict, root: I64):
        self.bones, self.ids, self.objects, self.link, self.counts = bones, ids, objects, link, counts
        self.world = bones.world()
        self.models: list[I64] = []
        self.posed: list[tuple[I64, np.ndarray]] = [(root, np.eye(4))]
        for i, (name, local) in enumerate(zip(bones.names, bones.local())):
            mid, aid = ids(), ids()
            attr = Node("NodeAttribute", aid, _fbx_name(name, "NodeAttribute"), "LimbNode")
            _p70(attr, [("Size", "double", "Number", "", F64(max(float(bones.radius[i]), 1e-3)))])
            attr.add("TypeFlags", "Skeleton")
            objects.children += [attr, _model(mid, name, "LimbNode", local)]
            p = int(bones.parent[i])
            link("OO", mid, root if p < 0 else self.models[p])
            link("OO", aid, mid)
            self.models.append(mid)
            self.posed.append((mid, self.world[i]))
        counts["Model"] += len(bones)
        counts["NodeAttribute"] += len(bones)

    def skin(self, gid: I64, mid: I64, parts: list[Mesh]) -> None:
        both = [self.bones.weights(m) for m in parts]
        joints, weights = (np.concatenate([b[k] for b in both]) for k in (0, 1))
        sid = self.ids()
        skin = Node("Deformer", sid, _fbx_name("", "Deformer"), "Skin")
        skin.add("Version", I32(101))
        skin.add("Link_DeformAcuracy", F64(50.0))
        self.objects.children.append(skin)
        self.link("OO", sid, gid)
        self.counts["Deformer"] += 1
        for i, model in enumerate(self.models):
            who, slot = np.nonzero((joints == i) & (weights > 0))
            cid = self.ids()
            c = Node("Deformer", cid, _fbx_name("", "SubDeformer"), "Cluster")
            c.add("Version", I32(100))
            c.add("UserData", "", "")
            if len(who):
                c.add("Indexes", who.astype(np.int32))
                c.add("Weights", weights[who, slot].astype(np.float64))
            c.add("Transform", _matrix(np.linalg.inv(self.world[i])))
            c.add("TransformLink", _matrix(self.world[i]))
            self.objects.children.append(c)
            self.link("OO", cid, sid)
            self.link("OO", model, cid)
            self.counts["Deformer"] += 1
        self.posed.append((mid, np.eye(4)))

    def pose(self) -> None:
        pose = Node("Pose", self.ids(), _fbx_name("BindPose", "Pose"), "BindPose")
        pose.add("Type", "BindPose")
        pose.add("Version", I32(100))
        pose.add("NbPoseNodes", I32(len(self.posed)))
        for who, m in self.posed:
            row = pose.add("PoseNode")
            row.add("Node", who)
            row.add("Matrix", _matrix(m))
        self.objects.children.append(pose)
        self.counts["Pose"] += 1


def _material(mid: I64, mat) -> Node:
    r, g, b, a = (float(x) for x in mat.base_color_factor)
    n = Node("Material", mid, _fbx_name(mat.name, "Material"), "")
    n.add("Version", I32(102))
    n.add("ShadingModel", "Phong")
    n.add("MultiLayer", I32(0))
    shin = max(2.0, (1.0 - float(mat.roughness_factor)) ** 2 * 100.0)
    _p70(n, [
        ("DiffuseColor", "Color", "", "A", F64(r), F64(g), F64(b)),
        ("DiffuseFactor", "Number", "", "A", F64(1.0)),
        ("SpecularColor", "Color", "", "A", F64(0.04), F64(0.04), F64(0.04)),
        ("SpecularFactor", "Number", "", "A", F64(1.0)),
        ("ShininessExponent", "Number", "", "A", F64(shin)),
        ("ReflectionFactor", "Number", "", "A", F64(float(mat.metallic_factor))),
        ("TransparencyFactor", "Number", "", "A", F64(1.0 - a)),
        ("Opacity", "double", "Number", "", F64(a)),
        ("Diffuse", "Vector3D", "Vector", "", F64(r), F64(g), F64(b)),
        ("Shininess", "double", "Number", "", F64(shin)),
    ])
    return n


def _texture(tid: I64, vid: I64, label: str, file: str) -> tuple[Node, Node]:
    t = Node("Texture", tid, _fbx_name(label, "Texture"), "")
    t.add("Type", "TextureVideoClip")
    t.add("Version", I32(202))
    t.add("TextureName", _fbx_name(label, "Texture"))
    _p70(t, [("UseMaterial", "bool", "", "", I32(1)), ("UseMipMap", "bool", "", "", I32(0))])
    t.add("Media", _fbx_name(label, "Video"))
    t.add("FileName", file)
    t.add("RelativeFilename", file)
    t.add("ModelUVTranslation", F64(0), F64(0))
    t.add("ModelUVScaling", F64(1), F64(1))
    t.add("Texture_Alpha_Source", "None")
    t.add("Cropping", I32(0), I32(0), I32(0), I32(0))
    v = Node("Video", vid, _fbx_name(label, "Video"), "Clip")
    v.add("Type", "Clip")
    _p70(v, [("Path", "KString", "XRefUrl", "", file), ("RelPath", "KString", "XRefUrl", "", file)])
    v.add("UseMipMap", I32(0))
    v.add("Filename", file)
    v.add("RelativeFilename", file)
    return t, v


def fbx_bytes(result, tex) -> bytes:
    from .. import __version__

    creator = f"treegen {__version__}"
    ids = _Ids()
    wind = bool(result.settings.get("wind_data", True))
    objects = Node("Objects")
    links: list[Node] = []

    def link(kind: str, child: I64, parent: I64, prop: str | None = None) -> None:
        links.append(Node("C", kind, child, parent, *([prop] if prop else [])))

    root_id, attr_id = ids(), ids()
    attr = Node("NodeAttribute", attr_id, _fbx_name(result.name, "NodeAttribute"), "Null")
    attr.add("TypeFlags", "Null")
    objects.children += [attr, _model(root_id, result.name, "Null")]
    link("OO", root_id, I64(0))
    link("OO", attr_id, root_id)

    mat_ids: dict[str, I64] = {}
    imp = getattr(result, "impostor", None)
    card_materials = {imp.material().name} if imp is not None else set()
    counts = {"Model": 1, "NodeAttribute": 1, "Geometry": 0, "Material": 0, "Texture": 0, "Video": 0, "Deformer": 0, "Pose": 0}
    rig = _Rig(result.bones, ids, objects, link, counts, root_id) if result.bones is not None else None

    def material_id(mat) -> I64:
        if mat.name in mat_ids:
            return mat_ids[mat.name]
        mid = ids()
        mat_ids[mat.name] = mid
        objects.children.append(_material(mid, mat))
        counts["Material"] += 1
        if tex is not None:
            slots = [("DiffuseColor", tex.base_color(mat)), ("NormalMap", tex.normal(mat, "opengl"))]
            for slot, ref_slot in (("SpecularFactor", "roughness"), ("ReflectionFactor", "metallic")):
                ref = mat.textures.get(ref_slot)
                slots.append((slot, tex.gray(mat, ref) if ref else None))
            if mat.alpha_mode == "mask" and (mat.textures.get("opacity") is not None or mat.name in card_materials):
                slots.append(("TransparentColor", tex.base_color(mat)))
            for slot, f in slots:
                if not f:
                    continue
                tid, vid = ids(), ids()
                t, v = _texture(tid, vid, os.path.splitext(f)[0], f)
                objects.children += [t, v]
                counts["Texture"] += 1
                counts["Video"] += 1
                link("OP", tid, mid, slot)
                link("OO", vid, tid)
        return mid

    for lod in result.lods:
        parts = [m for m in merge_by_material(lod.meshes) if m.vertex_count]
        if not parts:
            continue
        name = f"{result.name}_LOD{lod.index}"
        mid, gid = ids(), ids()
        objects.children.append(_geometry(gid, name, parts, wind))
        objects.children.append(_model(mid, name, "Mesh"))
        counts["Model"] += 1
        counts["Geometry"] += 1
        link("OO", mid, root_id)
        link("OO", gid, mid)
        for m in parts:
            link("OO", material_id(m.material), mid)
        if rig is not None:
            rig.skin(gid, mid, parts)
        shadow = [m for m in merge_by_material(lod.shadow) if m.vertex_count] if lod.shadow else []
        if shadow:  # optional cheaper shadow caster, as in glTF: no wind data, not an LOD level
            sname = f"{result.name}_LOD{lod.index}_Shadow"
            smid, sgid = ids(), ids()
            objects.children += [_geometry(sgid, sname, shadow, False), _model(smid, sname, "Mesh")]
            counts["Model"] += 1
            counts["Geometry"] += 1
            link("OO", smid, root_id)
            link("OO", sgid, smid)
            for m in shadow:
                link("OO", material_id(m.material), smid)
            if rig is not None:
                rig.skin(sgid, smid, shadow)

    if imp is not None:
        # the octahedral card is the last LOD level: named <name>_LOD<n> (n = mesh LOD count) so Unity's importer
        # adds it to the LOD Group (a "_Impostor" suffix would break the grouping)
        card = imp.card_mesh(imp.fbx_mesh_name)
        mid, gid = ids(), ids()
        objects.children.append(_geometry(gid, card.name, [card], False, card=True))
        objects.children.append(_model(mid, card.name, "Mesh"))
        counts["Model"] += 1
        counts["Geometry"] += 1
        link("OO", mid, root_id)
        link("OO", gid, mid)
        link("OO", material_id(card.material), mid)

    if rig is not None:
        rig.pose()

    docs = Node("Documents")
    docs.add("Count", I32(1))
    doc = docs.add("Document", ids(), "", "Scene")
    _p70(doc, [("SourceObject", "object", "", ""), ("ActiveAnimStackName", "KString", "", "", "")])
    doc.add("RootNode", I64(0))

    defs = Node("Definitions")
    defs.add("Version", I32(100))
    defs.add("Count", I32(1 + sum(counts.values())))
    defs.add("ObjectType", "GlobalSettings").add("Count", I32(1))
    for k in ("Model", "NodeAttribute", "Geometry", "Material", "Texture", "Video", "Deformer", "Pose"):
        if counts[k]:
            defs.add("ObjectType", k).add("Count", I32(counts[k]))

    takes = Node("Takes")
    takes.add("Current", "")
    nodes = _header(creator) + [docs, Node("References"), defs, objects, Node("Connections", children=links), takes]
    return encode(nodes)


def write_fbx(result, path: str, tex) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(fbx_bytes(result, tex))
    return path


# ---- reader ------------------------------------------------------------------------------------------------------

_ARR = {b"f": "<f4", b"d": "<f8", b"l": "<i8", b"i": "<i4", b"b": "u1"}


def parse(data: bytes) -> list[Node]:
    """Parse a binary FBX (7.x, 32- or 64-bit records) into ``Node`` trees."""
    if not data.startswith(_HEAD[:20]):
        if data[:200].lstrip().startswith((b";", b"FBXHeaderExtension")):
            raise ValueError("ASCII FBX is not supported: re-save it as binary FBX")
        raise ValueError("not an FBX file")
    version = struct.unpack("<I", data[23:27])[0]
    wide = version >= 7500
    head = struct.Struct("<QQQB" if wide else "<IIIB")

    def read_props(pos: int, count: int) -> tuple[list, int]:
        props = []
        for _ in range(count):
            t = data[pos:pos + 1]
            pos += 1
            if t == b"Y":
                props.append(struct.unpack_from("<h", data, pos)[0]); pos += 2
            elif t == b"C":
                props.append(bool(data[pos])); pos += 1
            elif t == b"I":
                props.append(struct.unpack_from("<i", data, pos)[0]); pos += 4
            elif t == b"F":
                props.append(struct.unpack_from("<f", data, pos)[0]); pos += 4
            elif t == b"D":
                props.append(struct.unpack_from("<d", data, pos)[0]); pos += 8
            elif t == b"L":
                props.append(struct.unpack_from("<q", data, pos)[0]); pos += 8
            elif t in (b"S", b"R"):
                n = struct.unpack_from("<I", data, pos)[0]
                raw = data[pos + 4:pos + 4 + n]
                props.append(raw.decode("utf-8", "replace") if t == b"S" else raw)
                pos += 4 + n
            elif t in _ARR:
                n, enc, clen = struct.unpack_from("<III", data, pos)
                raw = data[pos + 12:pos + 12 + clen]
                if enc == 1:
                    raw = zlib.decompress(raw)
                props.append(np.frombuffer(raw, _ARR[t], count=n).copy())
                pos += 12 + clen
            else:
                raise ValueError(f"unknown FBX property type {t!r} at {pos - 1}")
        return props, pos

    def read_node(pos: int) -> tuple[Node | None, int]:
        end, nprops, _plen, nlen = head.unpack_from(data, pos)
        if end == 0:
            return None, pos + head.size
        pos += head.size
        name = data[pos:pos + nlen].decode("ascii", "replace")
        pos += nlen
        props, pos = read_props(pos, nprops)
        node = Node(name, *props)
        while pos < end:
            child, pos = read_node(pos)
            if child is None:
                break
            node.children.append(child)
        return node, end

    nodes, pos = [], 27
    while pos < len(data) - head.size:
        n, pos = read_node(pos)
        if n is None:
            break
        nodes.append(n)
    return nodes


def _child(node: Node, name: str) -> Node | None:
    return next((c for c in node.children if c.name == name), None)


def _layer_values(geo: Node, elem: str, data_name: str, index_name: str, width: int, pvi_flat: np.ndarray,
                  npoly_corners: np.ndarray) -> np.ndarray | None:
    le = next((c for c in geo.children if c.name == elem and c.props and c.props[0] == 0), None)
    if le is None:
        return None
    arr = _child(le, data_name)
    if arr is None:
        return None
    vals = np.asarray(arr.props[0], float).reshape(-1, width)
    mapping = _child(le, "MappingInformationType").props[0]
    ref = _child(le, "ReferenceInformationType").props[0]
    idx_node = _child(le, index_name)
    if ref in ("IndexToDirect", "Index") and idx_node is not None:
        idx = np.asarray(idx_node.props[0], np.int64)
    else:
        idx = None
    if mapping == "ByPolygonVertex":
        sel = idx if idx is not None else np.arange(len(pvi_flat))
    elif mapping in ("ByVertice", "ByVertex", "ByControlPoint"):
        sel = idx[pvi_flat] if idx is not None else pvi_flat
    elif mapping == "ByPolygon":
        poly = np.repeat(np.arange(len(npoly_corners)), npoly_corners)
        sel = idx[poly] if idx is not None else poly
    elif mapping == "AllSame":
        sel = np.zeros(len(pvi_flat), np.int64)
    else:
        return None
    return vals[sel]


def read(path: str, only_lod0: bool = True) -> Mesh:
    """All mesh geometries of a binary FBX joined into one mesh (only LOD0 of a treegen file)."""
    from .gltf import finish_mesh

    nodes = parse(Path(path).read_bytes())
    top = {n.name: n for n in nodes}
    scale = 1.0
    gs = top.get("GlobalSettings")
    if gs is not None:
        p70 = _child(gs, "Properties70")
        for p in (p70.children if p70 else []):
            if p.props and p.props[0] == "UnitScaleFactor":
                scale = float(p.props[4]) / 100.0
    objects = top.get("Objects", Node("Objects"))
    models = {c.props[0]: c.props[1].split("\x00")[0] for c in objects.children if c.name == "Model"}
    geo_model = {}
    for c in top.get("Connections", Node("Connections")).children:
        if c.props and c.props[0] == "OO" and c.props[2] in models:
            geo_model[c.props[1]] = models[c.props[2]]
    P, N, UV, I = [], [], [], []
    base = 0
    for geo in objects.children:
        if geo.name != "Geometry" or (len(geo.props) > 2 and geo.props[2] != "Mesh"):
            continue
        owner = geo_model.get(geo.props[0], "")
        if only_lod0 and "_LOD" in owner and "_LOD0" not in owner:
            continue
        verts = np.asarray(_child(geo, "Vertices").props[0], float).reshape(-1, 3) * scale
        raw = np.asarray(_child(geo, "PolygonVertexIndex").props[0], np.int64)
        ends = raw < 0
        flat = np.where(ends, -raw - 1, raw)
        stops = np.flatnonzero(ends)
        starts = np.r_[0, stops[:-1] + 1]
        counts = stops - starts + 1
        nrm = _layer_values(geo, "LayerElementNormal", "Normals", "NormalsIndex", 3, flat, counts)
        uv = _layer_values(geo, "LayerElementUV", "UV", "UVIndex", 2, flat, counts)
        p = verts[flat]
        nrm = nrm if nrm is not None else np.zeros_like(p)
        uv = np.c_[uv[:, 0], 1.0 - uv[:, 1]] if uv is not None else np.zeros((len(p), 2))
        tris = [np.c_[np.full(c - 2, s), s + np.arange(1, c - 1), s + np.arange(2, c)] for s, c in zip(starts, counts)
                if c >= 3]
        if not tris:
            continue
        P.append(p)
        N.append(nrm)
        UV.append(uv)
        I.append(np.concatenate(tris) + base)
        base += len(p)
    if not P:
        raise ValueError(f"{path}: no mesh geometry found")
    # FBX stores attributes per polygon corner: weld corners whose position, normal and UV are equal
    corners = np.c_[np.concatenate(P), np.concatenate(N), np.concatenate(UV)]
    uniq, first, inverse = np.unique(np.round(corners, 6), axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)  # keep first-seen order, so output does not depend on sort order of floats
    remap = np.empty(len(order), np.int64)
    remap[order] = np.arange(len(order))
    welded = corners[first[order]]
    tris = remap[inverse.ravel()][np.concatenate(I)]
    return finish_mesh(welded[:, :3], welded[:, 3:6], welded[:, 6:8], tris,
                       os.path.splitext(os.path.basename(path))[0])
