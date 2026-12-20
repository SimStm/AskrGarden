"""SpeedTree Modeler project importer: read ``.spm`` / ``.stt`` files and convert them to native documents.

Observed file layout (SpeedTree Modeler v10.2.1 templates and samples): gzip-compressed UTF-8 XML (plain XML is
accepted as a fallback) with a ``<SpeedTree>`` root. ``<Generators>`` holds the generator hierarchy (``<Generator
Type="Branch|Tree|Frond|Leaf Mesh|Cap|...">`` with properties), ``<Links>`` the explicit generator-to-generator
parent links (present in many project files), ``<Nodes>`` the cached generated instances (a node's ``ParentGUID``
points to its parent node, whose ``GeneratorGUID`` identifies the parent generator), ``<Statistics>`` /
``<TreeInfo>`` metadata and ``<Assets>`` materials (``Material_v8`` with ``Map`` texture slots and groups with
``Members``) and meshes (``Mesh`` with external ``Filename`` or an ``EmbeddedData_v7`` block).

The importer is read-only towards the SpeedTree file and approximate: it never runs SpeedTree. Generators are mapped
faithfully where the graph has an equivalent node: Branch -> ``trunk`` / ``branches``, leaf-like generators ->
``leaves`` / ``fronds``, Cap -> ``cap``, Knot -> ``knots``, Fin -> ``fins`` + ``leaf_mesher``, Decal -> ``decals`` +
``leaf_mesher``, MeshDetail -> ``leaves`` custom cards, and one ``pbr_material`` per SpeedTree material actually used.
Material maps (Color, Opacity, Normal, Gloss, Specular/Metallic, AO, Height, Subsurface) become PBR texture slots and
factors. When an ``out_dir`` is given, referenced textures that exist on disk are copied under
``<out_dir>/<name>_textures/<material>/`` and embedded meshes are decoded and written as OBJ under
``<out_dir>/<name>_meshes/``; document paths are relative to ``out_dir``. Without ``out_dir`` everything is still
parsed and reported, but texture and mesh params stay empty so the document builds without missing-file warnings.

Embedded mesh format observed in the samples: base64 fields ``Vertices`` (``NumVertices`` * 148 bytes = 37
little-endian float32 per vertex: position = 0:3, normal = 3:6, tangent = 6:9, bitangent = 9:12, uv = 12:14, then
extra shading data) and ``Indices`` (uint32 little-endian, 3 per triangle). SpeedTree sometimes drops the last
base64 character of the vertex buffer; the decoder pads to the expected size. The embedded card vertices use x
across, y up from the base, z normal with height about 1, matching ``leaf_mesher`` custom cards; positions are
normalized to height 1 when written to OBJ.

SpeedTree files are Z-up and the installed templates express lengths in feet; the default ``scale`` of 0.3048
converts feet to meters (overridable through ``scale``). Everything that cannot be mapped is listed in the
conversion report (``generators``, ``skipped``, ``warnings``, ``approximations``, plus asset summaries
``materials``, ``textures``, ``meshes`` and ``settings``). The document's ``source`` block records the origin and a
compact ``spm`` section for a future write-back pass.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import math
import os
import re
import shutil
import struct
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass, field

DEFAULT_SCALE = 0.3048  # SpeedTree feet -> AskrGarden meters (inferred from template bounds and trunk lengths)
MAX_BRANCH_STEMS = 4000  # keeps converted graphs interactive to build
LEAF_TYPES = {"leaf mesh", "batchedleaf", "batched leaf", "frond", "leaf", "card"}
HELPER_REASONS = {
    "zone": "zone region (placement helper)",
    "base": "workflow helper (placement base)",
    "baseref": "workflow helper (placement base reference)",
    "stitch": "workflow helper (stitch)",
    "target": "workflow helper (growth target)",
    "branchmesh": "workflow helper (mesh-based trunk; external mesh not converted)",
    "conversiontools": "workflow helper (conversion tool)",
    "spine": "workflow helper (spine reference)",
}
VERTEX_FLOAT_COUNT = 37
VERTEX_STRIDE = VERTEX_FLOAT_COUNT * 4  # 148 bytes per embedded vertex
VERTEX_FORMAT = struct.Struct("<37f")

_INT_RE = re.compile(r"^[+-]?\d+$")
_FLOAT_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")
_B64_INVALID_RE = re.compile(r"[^A-Za-z0-9+/]")

_RESERVED_IDS = ("trunk", "radius", "leaves", "bark_mat", "leaf_mat", "bark", "foliage", "out")


class SpmError(ValueError):
    """Raised when a file is not a readable SpeedTree project/template."""


@dataclass
class SpmMap:
    name: str
    filename: str = ""
    enabled: bool = True
    brightness: float = 0.0
    contrast: float = 0.0
    saturation: float = 0.0
    tint: tuple = (0.0, 0.0, 0.0)
    color: tuple = (1.0, 1.0, 1.0)
    invert: bool = False
    invert_rgb: tuple = (False, False, False)
    tex_min: float = 0.0
    tex_max: float = 1.0
    to_linear: bool = False
    tex_size: tuple = (0, 0)


@dataclass
class SpmMaterial:
    id: str
    name: str
    maps: dict = field(default_factory=dict)  # map name -> SpmMap
    two_sided: bool = False
    group: bool = False
    members: list = field(default_factory=list)
    cutout_mesh_id: str = "-1"
    back_material_id: str = "-1"
    atlas: str = "0"
    atlas_name: str = ""
    variations: dict = field(default_factory=dict)
    variation_amount: float = 0.0
    unwrap_scale: float = 1.0


@dataclass
class SpmMesh:
    id: str
    name: str
    filename: str = ""
    embedded: bool = False
    embedded_data: dict | None = None
    cutout_material_id: str | None = None
    scale: float = 1.0
    fix_winding: bool = False
    flip_normals: bool = False


@dataclass
class SpmGenerator:
    guid: str
    type: str
    name: str
    level: int
    hidden: bool
    properties: dict = field(default_factory=dict)
    order: int = 0


@dataclass
class SpmNode:
    guid: str
    generator_guid: str
    parent_guid: str | None
    type: str
    name: str
    hidden: bool


@dataclass
class SpmModel:
    version: str
    version_string: str
    title: str
    source_path: str
    root_name: str
    generators: dict  # ordered guid -> SpmGenerator
    nodes: list  # SpmNode
    tree_info: dict  # str -> str
    bounds: dict | None  # {"min": [x, y, z], "max": [x, y, z]} in SpeedTree units (Z up), or None
    material_names: list
    parent_of: dict = field(default_factory=dict)  # generator guid -> parent generator guid or None
    instances: dict = field(default_factory=dict)  # generator guid -> visible instance count
    instances_by_parent: dict = field(default_factory=dict)  # parent guid -> {child guid: visible count}
    triangles: int | None = None
    materials: dict = field(default_factory=dict)  # ordered asset id -> SpmMaterial
    meshes: dict = field(default_factory=dict)  # ordered asset id -> SpmMesh


# ---- loading ---------------------------------------------------------------------------------------------------


def _norm_type(value: str) -> str:
    return re.sub(r"[\s_-]+", " ", (value or "").strip().lower()).strip()


def _norm_tag(value: str) -> str:
    return re.sub(r"[\s_-]+", "", (value or "").strip().lower())


def _child_text(elem: ET.Element, tag: str) -> str:
    child = elem.find(tag)
    if child is not None and child.text is not None:
        return child.text.strip()
    return ""


def _parse_bool(text: str) -> bool:
    return (text or "").strip().lower() in ("true", "1", "yes")


def _parse_float_text(text: str | None, default: float = 0.0) -> float:
    if text is None:
        return default
    s = text.strip()
    if s == "":
        return default
    try:
        v = float(s)
    except ValueError:
        return default
    return v if math.isfinite(v) else default


def _parse_int_text(text: str | None, default: int = 0) -> int:
    if text is None:
        return default
    try:
        return int(float(text.strip()))
    except ValueError:
        return default


def _elem_float(elem: ET.Element, tag: str, default: float = 0.0) -> float:
    return _parse_float_text(elem.findtext(tag), default)


def _elem_bool(elem: ET.Element, tag: str, default: bool = False) -> bool:
    child = elem.find(tag)
    if child is None:
        return default
    txt = (child.text or "").strip()
    if txt == "":
        return default
    return _parse_bool(txt)


def _parse_plain(text: str | None):
    """Parse a plain property value conservatively: bool, int, finite float, else the stripped string."""
    s = (text or "").strip()
    if s == "":
        return ""
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT_RE.match(s):
        try:
            return int(s)
        except ValueError:
            pass
    if _FLOAT_RE.match(s):
        try:
            v = float(s)
        except ValueError:
            v = None
        if v is not None and math.isfinite(v):
            return v
    return s


def _prop_id(value) -> str:
    """Property value as a compact string id ("8", "-10", ...)."""
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isfinite(value) and value == int(value):
            return str(int(value))
        return ""
    s = str(value).strip()
    return s


def _prop_was(gen, name: str | None):
    """Original SpeedTree value of a generator property (scalar for spline properties, plain value otherwise)."""
    if not name:
        return None
    p = prop(gen, name)
    if p is None:
        return None
    if isinstance(p, dict):
        return p.get("value")
    return p


def _inv(op: str, factor: float) -> dict:
    return {"op": op, "factor": _r(float(factor), 10)}


def _inv_if_identity(raw, emitted) -> dict | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        if abs(float(emitted) - float(raw)) <= 1e-6:
            return _inv("mul", 1.0)
    except (TypeError, ValueError):
        pass
    return None


def _parse_points(spline: ET.Element | None) -> list:
    if spline is None:
        return []
    pts: list = []
    for cp in spline.findall("ControlPoint"):
        try:
            x = float(cp.findtext("X"))
            y = float(cp.findtext("Y"))
        except (TypeError, ValueError):
            continue
        if math.isfinite(x) and math.isfinite(y):
            pts.append([x, y])
    return pts


def _parse_spline_property(pr: ET.Element) -> dict:
    raw = pr.findtext("Value")
    text = raw.strip() if raw is not None and raw.strip() != "" else None
    value = None
    if text is not None:
        parsed = _parse_plain(text)
        if isinstance(parsed, (int, float)) and not isinstance(parsed, bool):
            value = float(parsed)
            if not math.isfinite(value):
                value = None
    var_text = pr.findtext("Variance")
    variance = 0.0
    if var_text not in (None, ""):
        try:
            v = float(var_text)
            if math.isfinite(v):
                variance = max(0.0, v)
        except ValueError:
            variance = 0.0
    profile_elem = pr.find("ProfileSpline")
    if profile_elem is None:
        profile_elem = pr.find(".//ProfileSpline")
    compound_elem = pr.find("CompoundParentSpline")
    if compound_elem is None:
        compound_elem = pr.find(".//CompoundParentSpline")
    compound = []
    if compound_elem is not None:
        for spline in compound_elem.findall("Spline"):
            pts = _parse_points(spline)
            if pts:
                compound.append(pts)
    return {"value": value, "variance": variance, "profile": _parse_points(profile_elem), "compound": compound,
            "text": text}


def _parse_properties(props: ET.Element | None) -> dict:
    out: dict = {}
    if props is None:
        return out
    for pr in props:
        tag = pr.tag
        name = _child_text(pr, "Name")
        if not name:
            continue
        if tag == "Property":
            out[name] = _parse_plain(pr.findtext("Value"))
        elif tag == "SplineProperty":
            out[name] = _parse_spline_property(pr)
        elif tag.endswith("Property"):
            # other property layouts (for example UvPatchProperty) are kept as spline-like data when numeric
            parsed = _parse_spline_property(pr)
            if parsed["text"] is not None or parsed["profile"] or parsed["compound"]:
                out[name] = parsed
    return out


def prop(gen, name: str, default=None):
    """Parsed property ``name`` of a generator (or property dict), or ``default``."""
    props = gen.properties if isinstance(gen, SpmGenerator) else gen
    if not isinstance(props, dict):
        return default
    return props.get(name, default)


def scalar(gen, name: str, default=None):
    """Numeric scalar of a property (plain number or SplineProperty ``value``); ``default`` when missing/unusable."""
    p = prop(gen, name)
    if p is None:
        return default
    if isinstance(p, bool):
        return float(p)
    if isinstance(p, (int, float)):
        v = float(p)
    elif isinstance(p, dict):
        raw = p.get("value")
        if raw is None:
            return default
        try:
            v = float(raw)
        except (TypeError, ValueError):
            return default
    else:
        return default
    return v if math.isfinite(v) else default


def _variance(gen, name: str) -> float:
    p = prop(gen, name)
    if isinstance(p, dict):
        v = p.get("variance", 0.0)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0:
            return float(v)
    return 0.0


def _parse_bounds(stats: ET.Element | None) -> dict | None:
    if stats is None:
        return None
    b = stats.find("Bounds")
    if b is None:
        return None
    try:
        vals = [float(b.attrib[k]) for k in ("MinX", "MinY", "MinZ", "MaxX", "MaxY", "MaxZ")]
    except (KeyError, TypeError, ValueError):
        return None
    if not all(math.isfinite(v) and abs(v) < 1e30 for v in vals):
        return None
    lo, hi = vals[:3], vals[3:]
    if any(lo[i] > hi[i] for i in range(3)):
        return None
    return {"min": lo, "max": hi}


def _parse_triangles(stats: ET.Element | None) -> int | None:
    if stats is None:
        return None
    text = stats.findtext("TotalTriangles")
    if text is None or text.strip() == "":
        return None
    try:
        v = int(float(text.strip()))
    except ValueError:
        return None
    return v if v >= 0 else None


def _parse_tree_info(root: ET.Element) -> dict:
    info: dict = {}
    ti = root.find("TreeInfo")
    if ti is None:
        return info
    for item in ti:
        key = item.attrib.get("Key") or item.findtext("Key")
        if key is None:
            continue
        value = item.attrib.get("Value")
        if value is None:
            value = item.findtext("Value")
        info[str(key)] = "" if value is None else str(value)
    return info


def _parse_map(me: ET.Element) -> SpmMap | None:
    name = (me.attrib.get("Name") or _child_text(me, "Name") or "").strip()
    if not name:
        return None
    filename = (_child_text(me, "TexFilename") or "").replace("\\", "/").strip()
    tint = (_elem_float(me, "TexRed", 0.0), _elem_float(me, "TexGreen", 0.0), _elem_float(me, "TexBlue", 0.0))
    color = (_elem_float(me, "ColorX", 1.0), _elem_float(me, "ColorY", 1.0), _elem_float(me, "ColorZ", 1.0))
    return SpmMap(
        name=name,
        filename=filename,
        enabled=_elem_bool(me, "TexEnabled", True),
        brightness=_elem_float(me, "TexBrightness", 0.0),
        contrast=_elem_float(me, "TexContrast", 0.0),
        saturation=_elem_float(me, "TexSaturation", 0.0),
        tint=tint,
        color=color,
        invert=_elem_bool(me, "TexInvert", False),
        invert_rgb=(_elem_bool(me, "TexInvertRed", False), _elem_bool(me, "TexInvertGreen", False),
                    _elem_bool(me, "TexInvertBlue", False)),
        tex_min=_elem_float(me, "TexMin", 0.0),
        tex_max=_elem_float(me, "TexMax", 1.0),
        to_linear=_elem_bool(me, "TexToLinear", False),
        tex_size=(_parse_int_text(me.findtext("TexSizeX"), 0), _parse_int_text(me.findtext("TexSizeY"), 0)),
    )


def _parse_variations(mat: ET.Element) -> dict:
    var_elem = mat.find("Variations")
    if var_elem is None:
        return {}
    out: dict = {}
    for key in sorted(var_elem.attrib):
        parsed = _parse_plain(var_elem.attrib[key])
        out[key] = parsed
    return out


def _parse_materials(root: ET.Element) -> tuple[dict, list]:
    """Parse ``<Assets>`` material assets into ordered ``id -> SpmMaterial`` and legacy name list."""
    mats: dict = {}
    names: list = []
    assets = root.find("Assets")
    if assets is None:
        return mats, names
    for item in assets:
        tag = str(item.tag).lower()
        if not tag.startswith("material"):
            continue
        mid = (item.attrib.get("ID") or _child_text(item, "ID") or f"__mat_{len(mats) + 1}").strip()
        if mid in mats:
            k = 2
            while f"{mid}_{k}" in mats:
                k += 1
            mid = f"{mid}_{k}"
        name = (item.attrib.get("Name") or _child_text(item, "Name") or f"Material {mid}").strip()
        maps: dict = {}
        for me in item.findall("Map"):
            mp = _parse_map(me)
            if mp is not None:
                maps[mp.name] = mp
        members: list = []
        members_elem = item.find("Members")
        if members_elem is not None:
            for mem in members_elem:
                if str(mem.tag).lower() != "member":
                    continue
                mem_id = (_child_text(mem, "ID") or mem.attrib.get("ID") or "").strip()
                if mem_id:
                    members.append(mem_id)
        variations = _parse_variations(item)
        mats[mid] = SpmMaterial(
            id=mid,
            name=name,
            maps=maps,
            two_sided=_elem_bool(item, "TwoSided", False),
            group=_elem_bool(item, "IsGroup", False),
            members=members,
            cutout_mesh_id=_child_text(item, "CutoutMeshID") or "-1",
            back_material_id=_child_text(item, "BackMaterialID") or "-1",
            atlas=_child_text(item, "Atlas") or "0",
            atlas_name=_child_text(item, "AtlasName") or "",
            variations=variations,
            variation_amount=_elem_float(item, "VariationAmount", 0.0),
            unwrap_scale=_elem_float(item, "UnwrapScale", 1.0),
        )
        if name and name not in names:
            names.append(name)
    return mats, names


def _parse_embedded_data(elem: ET.Element) -> dict | None:
    ed_elem = None
    for child in elem:
        if str(child.tag).lower().startswith("embeddeddata"):
            ed_elem = child
            break
    if ed_elem is None:
        return None
    data = {
        "tag": ed_elem.tag,
        "num_vertices": _parse_int_text(ed_elem.attrib.get("NumVertices"), 0),
        "num_indices": _parse_int_text(ed_elem.attrib.get("NumIndices"), 0),
        "num_quad_indices": _parse_int_text(ed_elem.attrib.get("NumQuadIndices"), 0),
        "num_anchors": _parse_int_text(ed_elem.attrib.get("NumAnchors"), 0),
        "num_layers": _parse_int_text(ed_elem.attrib.get("NumLayers"), 0),
        "vertices": ed_elem.findtext("Vertices") or "",
        "indices": ed_elem.findtext("Indices") or "",
        "quad_indices": ed_elem.findtext("QuadIndices") or "",
        "extents": ed_elem.findtext("Extents") or "",
        "orig_extents": ed_elem.findtext("OrigExtents") or "",
        "orig_scale": ed_elem.findtext("OrigScale") or "",
        "anchors": ed_elem.findtext("Anchors") or "",
    }
    return data


def _parse_meshes(root: ET.Element) -> dict:
    meshes: dict = {}
    assets = root.find("Assets")
    if assets is None:
        return meshes
    for item in assets:
        tag = str(item.tag).lower()
        if not tag.startswith("mesh"):
            continue
        mid = (item.attrib.get("ID") or _child_text(item, "ID") or f"__mesh_{len(meshes) + 1}").strip()
        if mid in meshes:
            k = 2
            while f"{mid}_{k}" in meshes:
                k += 1
            mid = f"{mid}_{k}"
        name = (item.attrib.get("Name") or _child_text(item, "Name") or f"Mesh {mid}").strip()
        filename = (_child_text(item, "Filename") or "").replace("\\", "/").strip()
        ed = _parse_embedded_data(item)
        embedded = bool(ed is not None and (
            int(ed.get("num_vertices") or 0) > 0 or int(ed.get("num_indices") or 0) > 0))
        cutout_elem = item.find("Cutout")
        cutout = None
        if cutout_elem is not None:
            cutout = cutout_elem.attrib.get("MaterialID")
            if cutout is not None:
                cutout = str(cutout).strip()
        meshes[mid] = SpmMesh(
            id=mid,
            name=name,
            filename=filename,
            embedded=embedded,
            embedded_data=ed,
            cutout_material_id=cutout,
            scale=_elem_float(item, "Scale", 1.0),
            fix_winding=_elem_bool(item, "FixWinding", False),
            flip_normals=_elem_bool(item, "FlipNormals", False),
        )
    return meshes


def _parse_materials_legacy(root: ET.Element) -> list:
    names: list = []
    seen: set = set()
    assets = root.find("Assets")
    if assets is None:
        return names
    for item in assets:
        if not str(item.tag).lower().startswith("material"):
            continue
        name = item.attrib.get("Name")
        if name is None:
            name = item.findtext("Name")
        name = (name or "").strip()
        if name and name not in seen:
            seen.add(name)
            names.append(name)
    return names


def _parse_generators(root: ET.Element) -> dict:
    gens: dict = {}
    ge = root.find("Generators")
    if ge is None:
        return gens
    order = 0
    for gelem in ge:
        if str(gelem.tag).lower() != "generator":
            continue
        gtype = (gelem.attrib.get("Type") or _child_text(gelem, "Type") or "").strip()
        name = _child_text(gelem, "Name") or f"Generator {order + 1}"
        guid = _child_text(gelem, "GUID")
        if not guid or guid in gens:
            guid = f"__gen_{order + 1}"
            while guid in gens:
                guid += "_"
        lvl_text = _child_text(gelem, "Level")
        try:
            level = int(lvl_text) if lvl_text != "" else 0
        except ValueError:
            level = 0
        hidden = _parse_bool(_child_text(gelem, "Hidden") or gelem.attrib.get("Hidden", ""))
        props = _parse_properties(gelem.find("Properties"))
        gens[guid] = SpmGenerator(guid=guid, type=gtype, name=name, level=level, hidden=hidden, properties=props,
                                  order=order)
        order += 1
    return gens


def _parse_nodes(root: ET.Element) -> list:
    nodes: list = []
    ne = root.find("Nodes")
    if ne is None:
        return nodes
    for nelem in ne:
        if str(nelem.tag).lower() != "node":
            continue
        gguid = _child_text(nelem, "GeneratorGUID") or nelem.attrib.get("GeneratorGUID", "")
        pguid = _child_text(nelem, "ParentGUID") or nelem.attrib.get("ParentGUID", "")
        guid = _child_text(nelem, "GUID") or nelem.attrib.get("GUID", "")
        if not guid:
            guid = f"__node_{len(nodes) + 1}"
        hidden = _parse_bool(_child_text(nelem, "Hidden") or nelem.attrib.get("Hidden", ""))
        ntype = (nelem.attrib.get("Type") or _child_text(nelem, "Type") or "").strip()
        nodes.append(SpmNode(guid=guid, generator_guid=gguid.strip(), parent_guid=pguid.strip() or None,
                             type=ntype, name=_child_text(nelem, "Name"), hidden=hidden))
    return nodes


def _parse_links(root: ET.Element, gens: dict) -> dict:
    """Generator guid -> parent generator guid from the explicit ``<Links>`` section."""
    out: dict = {}
    links = root.find("Links")
    if links is None:
        return out
    for link in links:
        if str(link.tag).lower() != "link":
            continue
        src = _child_text(link, "SourceGUID")
        tgt = _child_text(link, "TargetGUID")
        if src in gens and tgt in gens and src != tgt and tgt not in out:
            out[tgt] = src
    return out


def _derive_hierarchy(model: SpmModel, link_parent: dict) -> None:
    gens = model.generators
    node_by_guid = {n.guid: n for n in model.nodes}
    visible = {guid: 0 for guid in gens}
    parent_votes: dict = {guid: {} for guid in gens}
    by_parent_counts: dict = {guid: {} for guid in gens}

    for node in model.nodes:
        if node.generator_guid not in gens:
            continue
        pnode = node_by_guid.get(node.parent_guid) if node.parent_guid else None
        pgen = pnode.generator_guid if pnode is not None and pnode.generator_guid in gens else None
        if node.hidden:
            continue
        visible[node.generator_guid] += 1
        if pgen and pgen != node.generator_guid:
            votes = parent_votes[node.generator_guid]
            votes[pgen] = votes.get(pgen, 0) + 1
            child_map = by_parent_counts[pgen]
            child_map[node.generator_guid] = child_map.get(node.generator_guid, 0) + 1

    def is_type(gen: SpmGenerator, norm: str) -> bool:
        return _norm_type(gen.type) == norm

    tree = next((g for g in gens.values() if is_type(g, "tree")), None)
    parent_of: dict = {}
    for gen in gens.values():
        if is_type(gen, "tree"):
            parent_of[gen.guid] = None
            continue
        parent = link_parent.get(gen.guid)
        if parent is None or parent not in gens or parent == gen.guid:
            votes = parent_votes.get(gen.guid) or {}
            if votes:
                parent = max(votes.items(), key=lambda kv: (kv[1], -gens[kv[0]].order))[0]
        if parent in gens and parent != gen.guid:
            parent_of[gen.guid] = parent
        else:
            parent_of[gen.guid] = None

    # .stt templates may have generators but no Nodes and no Links: chain Branch generators by level and order.
    branch_gens = [g for g in gens.values() if is_type(g, "branch")]
    if not model.nodes and not link_parent and branch_gens:
        ordered = sorted(branch_gens, key=lambda g: (g.level, g.order))
        prev = tree.guid if tree is not None else None
        for gen in ordered:
            parent_of[gen.guid] = prev
            prev = gen.guid

    # last resort for unparented generators: attach to the Tree at level 1 or to the closest lower-level generator
    for gen in gens.values():
        if is_type(gen, "tree") or parent_of.get(gen.guid) is not None:
            continue
        if tree is not None and gen.level <= 1:
            parent_of[gen.guid] = tree.guid
            continue
        candidates = [o for o in gens.values() if o is not gen and o is not tree and o.level < gen.level]
        if candidates:
            parent_of[gen.guid] = max(candidates, key=lambda o: (o.level, o.order)).guid

    model.parent_of = parent_of
    model.instances = visible
    model.instances_by_parent = {
        p: {c: by_parent_counts[p][c] for c in gens if c in by_parent_counts[p]}
        for p in gens if by_parent_counts[p]
    }


def _load_root(root: ET.Element, path: str) -> SpmModel:
    if root.tag != "SpeedTree":
        raise SpmError(f"not a SpeedTree file: root element is <{root.tag}>, expected <SpeedTree>")
    if root.find("Generators") is None:
        raise SpmError("not a SpeedTree project: missing <Generators>")
    gens = _parse_generators(root)
    nodes = _parse_nodes(root)
    stats = root.find("Statistics")
    link_parent = _parse_links(root, gens)
    tree = next((g for g in gens.values() if _norm_type(g.type) == "tree"), None)
    first = next(iter(gens.values()), None)
    root_name = tree.name if tree is not None else (first.name if first is not None else
                                                    os.path.splitext(os.path.basename(path))[0])
    version = (root.attrib.get("Version") or "").strip()
    version_string = (root.attrib.get("VersionString") or "").strip()
    title = (root.attrib.get("Title") or "").strip()
    materials, material_names = _parse_materials(root)
    if not material_names:
        material_names = _parse_materials_legacy(root)
    model = SpmModel(
        version=version, version_string=version_string, title=title, source_path=path, root_name=root_name,
        generators=gens, nodes=nodes, tree_info=_parse_tree_info(root), bounds=_parse_bounds(stats),
        material_names=material_names, triangles=_parse_triangles(stats), materials=materials,
        meshes=_parse_meshes(root),
    )
    _derive_hierarchy(model, link_parent)
    return model


def load(path) -> SpmModel:
    """Read a ``.spm`` project or ``.stt`` template (gzipped XML, or plain XML). Raises ``SpmError``."""
    path_str = os.fspath(path) if not isinstance(path, str) else path
    try:
        with open(path_str, "rb") as fh:
            raw = fh.read()
    except OSError:
        raise
    if not raw:
        raise SpmError(f"{path_str}: empty file")
    data = raw
    gz_attempted = False
    if raw[:2] == b"\x1f\x8b":
        gz_attempted = True
        try:
            data = gzip.decompress(raw)
        except (OSError, EOFError, zlib.error) as e:
            raise SpmError(f"{path_str}: bad gzip data: {e}") from e
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        if gz_attempted:
            raise SpmError(f"{path_str}: gzip data is not UTF-8 XML: {e}") from e
        try:
            data = gzip.decompress(raw)
        except (OSError, EOFError, zlib.error):
            raise SpmError(f"{path_str}: not a SpeedTree file (not gzip-compressed XML)") from e
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as e2:
            raise SpmError(f"{path_str}: not UTF-8 XML: {e2}") from e2
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise SpmError(f"{path_str}: not valid XML: {e}") from e
    return _load_root(root, path_str)


# ---- embedded mesh decoding / OBJ writing -----------------------------------------------------------------------


def _decode_b64(text: str) -> bytes:
    """Tolerant base64 decode for SpeedTree fields (whitespace, missing padding, one dropped trailing char)."""
    if not text:
        return b""
    s = _B64_INVALID_RE.sub("", "".join(str(text).split()))
    if not s:
        return b""
    # SpeedTree sometimes writes one character less than the encoded buffer needs; drop the orphan char.
    while len(s) % 4 == 1:
        s = s[:-1]
    rem = len(s) % 4
    if rem:
        s += "=" * (4 - rem)
    try:
        return base64.b64decode(s)
    except (binascii.Error, ValueError):
        core = s[:len(s) // 4 * 4]
        try:
            return base64.b64decode(core)
        except (binascii.Error, ValueError):
            return b""


def decode_mesh_geometry(mesh: SpmMesh) -> dict | None:
    """Decode an embedded SpeedTree mesh into positions/normals/uvs/triangles (lists, UTF-8 friendly)."""
    ed = mesh.embedded_data
    if not ed:
        return None
    nv = int(ed.get("num_vertices") or 0)
    ni = int(ed.get("num_indices") or 0)
    if nv <= 0 or ni < 3:
        return None
    vb = _decode_b64(ed.get("vertices") or "")
    ib = _decode_b64(ed.get("indices") or "")
    need_v = nv * VERTEX_STRIDE
    need_i = ni * 4
    if len(vb) < need_v - 16 or len(ib) < need_i - 16:
        return None
    if len(vb) < need_v:
        vb += b"\0" * (need_v - len(vb))
    else:
        vb = vb[:need_v]
    if len(ib) < need_i:
        ib += b"\0" * (need_i - len(ib))
    else:
        ib = ib[:need_i]
    positions: list = []
    normals: list = []
    uvs: list = []
    for i in range(nv):
        fl = VERTEX_FORMAT.unpack_from(vb, i * VERTEX_STRIDE)
        positions.append((float(fl[0]), float(fl[1]), float(fl[2])))
        normals.append((float(fl[3]), float(fl[4]), float(fl[5])))
        uvs.append((float(fl[12]), float(fl[13])))
    raw_idx = struct.unpack_from(f"<{ni}I", ib, 0)
    triangles: list = []
    for k in range(0, ni - 2, 3):
        a, b, c = raw_idx[k], raw_idx[k + 1], raw_idx[k + 2]
        if a < nv and b < nv and c < nv:
            triangles.append((int(a), int(b), int(c)))
    if not triangles:
        return None
    return {"positions": positions, "normals": normals, "uvs": uvs, "triangles": triangles,
            "num_vertices": nv, "num_indices": ni}


def _obj_num(v: float) -> str:
    text = f"{float(v):.6f}".rstrip("0").rstrip(".")
    if text in ("", "-0"):
        return "0"
    return text


def write_mesh_obj(path: str, geom: dict, name: str = "mesh") -> None:
    """Write decoded mesh geometry as OBJ (normalized height 1, x across, y up from base, z normal)."""
    pos = geom["positions"]
    uv = geom["uvs"]
    nrm = geom["normals"]
    tris = geom["triangles"]
    ys = [p[1] for p in pos]
    y_min = min(ys)
    span = max(ys) - y_min
    if not math.isfinite(span) or span < 1e-9:
        span = 1.0
    lines = ["# AskrGarden: SpeedTree embedded mesh", f"o {name}"]
    for x, y, z in pos:
        lines.append(f"v {_obj_num(x / span)} {_obj_num((y - y_min) / span)} {_obj_num(z / span)}")
    for u, v in uv:
        lines.append(f"vt {_obj_num(u)} {_obj_num(v)}")
    for nx, ny, nz in nrm:
        if abs(nx) + abs(ny) + abs(nz) < 1e-9:
            nx, ny, nz = 0.0, 0.0, 1.0
        lines.append(f"vn {_obj_num(nx)} {_obj_num(ny)} {_obj_num(nz)}")
    for a, b, c in tris:
        lines.append(f"f {a + 1}/{a + 1}/{a + 1} {b + 1}/{b + 1}/{b + 1} {c + 1}/{c + 1}/{c + 1}")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


# ---- description -----------------------------------------------------------------------------------------------


def describe(path) -> dict:
    """Summary dictionary of a SpeedTree file without converting it."""
    model = path if isinstance(path, SpmModel) else load(path)
    gens = list(model.generators.values())
    children_count = {g.guid: 0 for g in gens}
    for gen in gens:
        parent = model.parent_of.get(gen.guid)
        if parent in children_count:
            children_count[parent] += 1
    entries = []
    for gen in gens:
        parent_guid = model.parent_of.get(gen.guid)
        parent = model.generators.get(parent_guid) if parent_guid else None
        entries.append({
            "guid": gen.guid,
            "type": gen.type,
            "name": gen.name,
            "parent": parent.name if parent is not None else None,
            "parent_type": parent.type if parent is not None else None,
            "instances": int(model.instances.get(gen.guid, 0)),
            "children": int(children_count.get(gen.guid, 0)),
        })
    return {
        "format": "speedtree",
        "file": os.path.basename(model.source_path),
        "version": model.version,
        "version_string": model.version_string,
        "title": model.title,
        "generators": entries,
        "nodes": len(model.nodes),
        "triangles": model.triangles,
        "bounds": model.bounds,
        "tree_info": dict(model.tree_info),
        "materials": list(model.material_names),
        "material_assets": [{"id": m.id, "name": m.name, "group": m.group, "maps": list(m.maps)} for m in
                            model.materials.values()],
        "meshes": [{"id": m.id, "name": m.name, "embedded": m.embedded, "filename": m.filename,
                    "cutout_material_id": m.cutout_material_id} for m in model.meshes.values()],
    }


# ---- conversion ------------------------------------------------------------------------------------------------


def _clamp(value: float, lo: float, hi: float) -> float:
    return lo if value < lo else hi if value > hi else value


def _r(value: float, digits: int = 4) -> float:
    v = round(float(value), digits)
    return 0.0 if v == 0 else v


def _slug(text: str, fallback: str = "node") -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (text or "").strip().lower()).strip("_")
    if not s:
        s = fallback
    if not s[0].isalpha():
        s = "n_" + s
    return s


def _unique_id(base: str, used: set) -> str:
    nid = base
    k = 2
    while nid in used:
        nid = f"{base}_{k}"
        k += 1
    used.add(nid)
    return nid


def _safe_folder_name(text: str) -> str:
    s = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", str(text or "")).strip()
    return s or "tree"


def _make_node(node_id: str, ntype: str, **params) -> dict:
    from .nodes.base import REGISTRY

    spec = REGISTRY.get(ntype)
    if spec is None:
        out = dict(params)
        out.setdefault("seed_offset", 0)
        return {"id": node_id, "type": ntype, "params": out}
    return {"id": node_id, "type": ntype, "params": spec.full_params(params)}


def _varying(value: float, variance: float, lo: float, hi: float, digits: int = 4):
    v = _r(_clamp(value, lo, hi), digits)
    if variance and variance > 0 and math.isfinite(variance):
        return {"value": v, "variance": _r(variance, digits)}
    return v


def _nonflat_profile(profile) -> list | None:
    if not isinstance(profile, list) or len(profile) < 2:
        return None
    if len(profile) >= 3 or any(abs(y - 1.0) > 0.05 for _, y in profile):
        return profile
    return None


def _subsample(points: list, limit: int = 8) -> list:
    pts = sorted(points, key=lambda p: p[0])
    if len(pts) <= limit:
        return pts
    n = len(pts)
    idx = sorted({int(round(i * (n - 1) / (limit - 1))) for i in range(limit)})
    return [pts[i] for i in idx]


def _curve_param(profile: list, factor: float, hi: float, variance: float = 0.0) -> dict | None:
    """Map a SpeedTree profile spline (x 0..1, y multiplier) to an AskrGarden along_parent curve."""
    if not math.isfinite(factor) or factor <= 0:
        return None
    pts = []
    for x, y in _subsample(profile, 8):
        v = factor * y
        if not math.isfinite(v) or v <= 0:
            return None
        pts.append([_r(_clamp(x, 0.0, 1.0), 4), _r(_clamp(v, 0.0001, hi), 5)])
    if not pts or any(p[1] <= 0 for p in pts):
        return None
    out = {"curve": pts, "domain": "along_parent"}
    if variance and variance > 0 and math.isfinite(variance):
        out["variance"] = _r(variance, 5)
    return out


def _depth_map(model: SpmModel) -> dict:
    depths: dict = {}

    def walk(guid: str, stack: set) -> int:
        if guid in depths:
            return depths[guid]
        parent = model.parent_of.get(guid)
        if parent is None or parent in stack or parent not in model.generators:
            d = 0
        else:
            d = 1 + walk(parent, stack | {guid})
        depths[guid] = d
        return d

    for guid in model.generators:
        walk(guid, set())
    return depths


def _nearest_mapped_branch(model: SpmModel, guid: str, mapped_branch: dict, tree_guid: str | None,
                           trunk_guid: str | None) -> str | None:
    seen: set = set()
    parent = model.parent_of.get(guid)
    while parent is not None and parent not in seen:
        if parent in mapped_branch:
            return parent
        if tree_guid is not None and parent == tree_guid:
            return trunk_guid if trunk_guid in mapped_branch else None
        seen.add(parent)
        parent = model.parent_of.get(parent)
    return None


def _length_params(gen: SpmGenerator, scale: float, warnings: list):
    name = gen.name
    abs_prop = prop(gen, "Spine:Length:Absolute")
    rel_prop = prop(gen, "Spine:Length:+ % of parent")
    abs_raw = scalar(gen, "Spine:Length:Absolute", None)
    abs_var_raw = _variance(gen, "Spine:Length:Absolute")
    abs_m = abs_raw * scale if abs_raw is not None else 0.0
    if not math.isfinite(abs_m) or abs_m < 0:
        abs_m = 0.0
    abs_var = abs_var_raw * scale if abs_var_raw > 0 else 0.0

    length_val = 0
    if abs_m > 0:
        profile = _nonflat_profile(abs_prop.get("profile") if isinstance(abs_prop, dict) else None)
        if profile:
            curve = _curve_param(profile, abs_m, 60.0, abs_var)
            if curve is not None:
                length_val = curve
                warnings.append(f"{name}: profile curve on Spine:Length:Absolute approximated as an along_parent curve")
            else:
                length_val = _varying(abs_m, abs_var, 0.0, 60.0)
        else:
            length_val = _varying(abs_m, abs_var, 0.0, 60.0)

    rel_raw = scalar(gen, "Spine:Length:+ % of parent", None)
    rel_var_raw = _variance(gen, "Spine:Length:+ % of parent")
    has_rel = rel_raw is not None
    if has_rel:
        rel_base = _clamp(rel_raw, 0.0, 2.5)
    else:
        rel_base = 0.35
    if abs_m <= 0 and rel_base <= 0:
        rel_base = 0.35

    length_of_parent = None
    if has_rel and rel_raw > 0 and isinstance(rel_prop, dict):
        rprofile = _nonflat_profile(rel_prop.get("profile"))
        if rprofile:
            curve = _curve_param(rprofile, rel_raw, 3.0, rel_var_raw)
            if curve is not None:
                length_of_parent = curve
                warnings.append(f"{name}: profile curve on Spine:Length:+ % of parent approximated as an "
                                "along_parent curve")
    if length_of_parent is None:
        length_of_parent = _varying(rel_base, rel_var_raw, 0.0, 2.5)
    return length_val, length_of_parent


def _leaf_size(gen: SpmGenerator, prop_name: str = "Leaves:Size", scale: float = DEFAULT_SCALE):
    """Approximate leaf card size in meters and variance. Returns (size, variance, source_note).

    SpeedTree ``Leaves:Size`` and ``Fins:Size`` are in project units (feet) and are converted to meters with
    ``scale`` (clamped to 0.02-3.0 m). The ``Shape:Scale:Width/Height`` fallback is a plain unit multiplier.
    """
    raw = scalar(gen, prop_name, None)
    var = _variance(gen, prop_name)
    source = prop_name
    factor = scale
    if raw is None or raw <= 0:
        width = scalar(gen, "Shape:Scale:Width", None)
        height = scalar(gen, "Shape:Scale:Height", None)
        vals = [v for v in (width, height) if v is not None and math.isfinite(v) and v > 0]
        raw = max(vals) if vals else None
        var = max(_variance(gen, "Shape:Scale:Width"), _variance(gen, "Shape:Scale:Height"))
        source = "Shape:Scale:Width/Height"
        factor = 1.0
    if raw is None or raw <= 0 or not math.isfinite(raw):
        return 0.35, 0.0, "default"
    size = _clamp(raw * factor, 0.02, 3.0)
    variance = var * factor if var > 0 else 0.0
    if size >= 3.0 and raw * factor > 3.0:
        variance = min(variance, 0.5)
    return _r(size, 4), _r(variance, 4), source


def _material_map(maps: dict, *names: str) -> SpmMap | None:
    for nm in names:
        if nm in maps:
            return maps[nm]
    lowered = {k.lower(): v for k, v in maps.items()}
    for nm in names:
        if nm.lower() in lowered:
            return lowered[nm.lower()]
    return None


def _has_texture(mp: SpmMap | None) -> bool:
    return bool(mp is not None and mp.enabled and mp.filename)


class _Conversion:
    """One deterministic conversion pass from an ``SpmModel`` to an AskrGarden document and report."""

    def __init__(self, model: SpmModel, name: str | None, scale: float, seed: int, out_dir: str | None):
        if not isinstance(scale, (int, float)) or isinstance(scale, bool) or not math.isfinite(scale) or scale <= 0:
            raise ValueError("scale must be a positive finite number")
        self.model = model
        self.scale = float(scale)
        self.seed = int(seed)
        self.name = name if name is not None else (
            os.path.splitext(os.path.basename(model.source_path))[0] or "tree")
        self.out_dir = os.fspath(out_dir) if out_dir is not None else None
        self.spm_dir = os.path.dirname(os.path.abspath(model.source_path)) or "."
        self.basename = os.path.basename(model.source_path)
        self.slug_name = _slug(str(self.name), "tree")
        self.safe_name = _safe_folder_name(self.name)
        self.gens = list(model.generators.values())
        self.has_nodes = len(model.nodes) > 0
        self.nodes: list = []
        self.used_ids: set = set()
        self.warnings: list = []
        self.approximations: list = []
        self._approx_seen: set = set()
        self.report_notes: dict = {}
        self.skipped_reasons: dict = {}
        self.mapped_to: dict = {}
        self.mapped_props: dict = {}
        self.bindings: dict = {}  # generator guid -> ask param -> {prop, inv, was}
        self.material_records: list = []
        self.material_key_to_record: dict = {}
        self.material_id_to_node: dict = {}
        self.texture_records: list = []
        self.texture_dest: dict = {}
        self.mesh_geometry_cache: dict = {}
        self.mesh_records: dict = {}
        self.mesh_input_nodes: dict = {}  # mesh asset id -> node id
        self.mesh_slugs: set = set()
        self.mapped_branch: dict = {}
        self.mapped_branch_order: list = []
        self.expected_by_level: dict = {}
        self.bark_groups: dict = {}
        self.wire_records: list = []  # edge wiring records for meshers / foliage layers
        self.leaf_mesher_count = 0
        self.bark_mesher_count = 0
        self.expected_leaves = 0
        self.tree_gen: SpmGenerator | None = None
        self.tree_guid: str | None = None
        self.trunk_gen: SpmGenerator | None = None
        self.branch_ids: list = []
        self.foliage_placement_ids: list = []
        self.mesh_input_ids: list = []
        self.bark_mesh_ids: list = []

    # ---- small helpers ---------------------------------------------------------------------------------------

    def _approx(self, text: str) -> None:
        if text not in self._approx_seen:
            self._approx_seen.add(text)
            self.approximations.append(text)

    def _claim_id(self, preferred: str, fallback_base: str) -> str:
        if preferred not in self.used_ids:
            self.used_ids.add(preferred)
            return preferred
        return _unique_id(fallback_base, self.used_ids)

    def _add_node(self, node: dict) -> dict:
        self.nodes.append(node)
        return node

    def _bind(self, gen: SpmGenerator, param: str, prop_name: str | None, inv: dict | None = None,
              was=None) -> None:
        self.bindings.setdefault(gen.guid, {})[param] = {"prop": prop_name, "inv": inv, "was": was}

    def _select(self, gen: SpmGenerator, level: int) -> str:
        if level > 4:
            self._approx(f"{gen.name}: selection level {level} clamped to level_4 (the node selector stops at 4)")
            return "level_4"
        return f"level_{level}"

    def _bind_material_and_mesh(self, gen: SpmGenerator, mat_key: str | None, mat_ref: str | None,
                                mesh_key: str | None, mesh_val=None, material_param: str = "material",
                                mesh_param: str = "mesh") -> None:
        if mat_key or mat_ref:
            self._bind(gen, material_param, mat_key, None, _prop_was(gen, mat_key) if mat_key else mat_ref)
        if mesh_key:
            self._bind(gen, mesh_param, mesh_key, None,
                       mesh_val if mesh_val is not None else _prop_was(gen, mesh_key))

    def _material_ref(self, gen: SpmGenerator) -> tuple:
        """First property ``*:Material`` whose value matches a parsed material asset id."""
        mats = self.model.materials
        for name, value in gen.properties.items():
            if not name.endswith(":Material"):
                continue
            s = _prop_id(value)
            if not s or s in ("0", "-1"):
                continue
            if s in mats:
                return name, s
        return None, None

    def _resolve_material_leaves(self, mid: str, seen: set | None = None) -> list:
        mats = self.model.materials
        seen = seen or set()
        if mid in seen or mid not in mats:
            return []
        seen.add(mid)
        mat = mats[mid]
        if not mat.group:
            return [mid]
        out: list = []
        for mem in mat.members:
            for leaf in self._resolve_material_leaves(mem, seen):
                if leaf not in out:
                    out.append(leaf)
        return out

    def _material_view(self, ref_id: str) -> dict | None:
        mats = self.model.materials
        if not ref_id or ref_id not in mats:
            return None
        ref = mats[ref_id]
        leaves = self._resolve_material_leaves(ref_id)
        base = None
        for lid in leaves:
            m = mats.get(lid)
            if m is not None and any(_has_texture(mp) for mp in m.maps.values()):
                base = m
                break
        if base is None and leaves:
            base = mats.get(leaves[0])
        if base is None:
            base = ref
        maps: dict = {}
        for m in [base] + [mats[lid] for lid in leaves if lid in mats]:
            for map_name, mp in m.maps.items():
                maps.setdefault(map_name, mp)
        cutout = base.cutout_mesh_id
        if not self._valid_cutout(cutout) and ref is not base:
            cutout = ref.cutout_mesh_id
        variations = base.variations or ref.variations
        return {
            "ref_id": ref_id,
            "base_id": base.id,
            "name": ref.name or base.name,
            "maps": maps,
            "two_sided": bool(base.two_sided or ref.two_sided),
            "group": ref.group,
            "members": leaves,
            "cutout_mesh_id": cutout,
            "back_material_id": base.back_material_id or ref.back_material_id,
            "atlas": base.atlas or ref.atlas,
            "atlas_name": base.atlas_name or ref.atlas_name,
            "variations": variations,
            "variation_amount": base.variation_amount or ref.variation_amount,
        }

    def _valid_cutout(self, mesh_id: str | None) -> bool:
        return bool(mesh_id and str(mesh_id).strip() not in ("", "-1") and str(mesh_id).strip() in self.model.meshes)

    # ---- mesh assets -----------------------------------------------------------------------------------------

    def _mesh_geometry(self, mesh: SpmMesh) -> dict | None:
        if mesh.id in self.mesh_geometry_cache:
            return self.mesh_geometry_cache[mesh.id]
        geom = decode_mesh_geometry(mesh) if mesh.embedded_data else None
        self.mesh_geometry_cache[mesh.id] = geom
        return geom

    def _prepare_mesh_assets(self) -> None:
        """Decode and (when out_dir is given) write every embedded mesh; fill report mesh summaries."""
        for mesh in self.model.meshes.values():
            geom = self._mesh_geometry(mesh)
            entry = {
                "id": mesh.id,
                "name": mesh.name,
                "embedded": mesh.embedded,
                "external": mesh.filename or None,
                "cutout_material_id": mesh.cutout_material_id,
                "scale": _r(mesh.scale, 4),
                "vertices": geom["num_vertices"] if geom else 0,
                "indices": len(geom["triangles"]) * 3 if geom else 0,
                "obj": None,
                "note": "",
            }
            if mesh.embedded_data is not None and geom is not None:
                if self.out_dir is not None:
                    slug = _unique_id(_slug(mesh.name or f"mesh_{mesh.id}", "mesh"), self.mesh_slugs)
                    rel = f"{self.safe_name}_meshes/{slug}.obj"
                    dest = os.path.join(self.out_dir, rel.replace("/", os.sep))
                    try:
                        write_mesh_obj(dest, geom, slug)
                        entry["obj"] = rel
                    except OSError as e:
                        self.warnings.append(f"mesh {mesh.name}: could not write {rel}: {e}")
                else:
                    entry["note"] = "not written (no out_dir)"
            elif mesh.embedded_data is not None:
                entry["note"] = "embedded data could not be decoded"
            elif mesh.filename:
                entry["note"] = "external mesh file"
            else:
                entry["note"] = "no embedded data or file"
            self.mesh_records[mesh.id] = entry

    def _resolve_cutout_mesh_id(self, material_id: str | None) -> str | None:
        if not material_id:
            return None
        mats = self.model.materials
        if material_id not in mats:
            return None
        for leaf_id in self._resolve_material_leaves(material_id):
            cut = mats[leaf_id].cutout_mesh_id
            if self._valid_cutout(cut):
                return str(cut).strip()
        # a leaf material itself
        cut = mats[material_id].cutout_mesh_id
        if self._valid_cutout(cut):
            return str(cut).strip()
        return None

    def _channel_mesh_value(self, gen: SpmGenerator, mat_key: str | None) -> tuple:
        """Return (property_name, raw_value) of the mesh channel paired with a material channel."""
        mesh_key = (mat_key[:-len("Material")] + "Mesh") if mat_key and mat_key.endswith("Material") else None
        if mesh_key and mesh_key in gen.properties:
            return mesh_key, gen.properties[mesh_key]
        for name, value in gen.properties.items():
            if not name.endswith(":Mesh") or name == "Generation:Collections:Mesh":
                continue
            s = _prop_id(value)
            if s and _INT_RE.match(s):
                return name, value
        return mesh_key, None

    def _resolve_mesh_asset(self, gen: SpmGenerator, mat_key: str | None, mat_ref: str | None) -> tuple:
        """Return (SpmMesh | None, mesh property name | None, note)."""
        mesh_key, raw = self._channel_mesh_value(gen, mat_key)
        s = _prop_id(raw)
        if not s or not _INT_RE.match(s):
            return None, mesh_key, ""
        iv = int(s)
        mats = self.model.materials
        if iv < 0:
            # -9 / -10: use the cutout mesh of the material referenced in the same channel
            channel_mat = None
            if mesh_key and mesh_key.endswith(":Mesh") and mesh_key[:-len("Mesh")] + "Material" in gen.properties:
                channel_mat = _prop_id(gen.properties[mesh_key[:-len("Mesh")] + "Material"])
            mid = channel_mat if channel_mat and channel_mat in mats else mat_ref
            cut = self._resolve_cutout_mesh_id(mid)
            if cut and cut in self.model.meshes:
                return self.model.meshes[cut], mesh_key, ""
            return None, mesh_key, "material has no cutout mesh"
        # positive: first as a material id whose cutout mesh is used, otherwise as a mesh id directly
        cut = self._resolve_cutout_mesh_id(str(iv))
        if cut and cut in self.model.meshes:
            return self.model.meshes[cut], mesh_key, ""
        if str(iv) in self.model.meshes:
            return self.model.meshes[str(iv)], mesh_key, ""
        return None, mesh_key, "mesh asset not found"

    def _mesh_input_for(self, mesh: SpmMesh) -> str | None:
        """Node id of a ``mesh_input`` reading the written OBJ for ``mesh``, or None when unavailable."""
        rel = self.mesh_records.get(mesh.id, {}).get("obj")
        if not rel:
            return None
        if mesh.id in self.mesh_input_nodes:
            return self.mesh_input_nodes[mesh.id]
        node_id = _unique_id("mesh_" + _slug(mesh.name or f"card_{mesh.id}", "card"), self.used_ids)
        node = _make_node(node_id, "mesh_input", path=rel, scale=1.0, mesh_name=mesh.name)
        self._add_node(node)
        self.mesh_input_nodes[mesh.id] = node_id
        self.mesh_input_ids.append(node_id)
        return node_id

    # ---- materials -------------------------------------------------------------------------------------------

    def _copy_texture(self, material_node_id: str, src_abs: str, source_rel: str, slot: str) -> str | None:
        base = os.path.basename(source_rel.replace("\\", "/")) or f"{slot}.png"
        folder = f"{self.safe_name}_textures/{material_node_id}"
        dest_rel = f"{folder}/{base}"
        k = 1
        while dest_rel in self.texture_dest and self.texture_dest[dest_rel] != os.path.abspath(src_abs):
            k += 1
            stem, ext = os.path.splitext(base)
            suffix = f"_{slot}" if k == 2 else f"_{slot}_{k}"
            dest_rel = f"{folder}/{stem}{suffix}{ext}"
        self.texture_dest[dest_rel] = os.path.abspath(src_abs)
        dest_abs = os.path.join(self.out_dir, dest_rel.replace("/", os.sep))
        try:
            os.makedirs(os.path.dirname(dest_abs), exist_ok=True)
            shutil.copyfile(src_abs, dest_abs)
        except OSError as e:
            self.warnings.append(f"texture {source_rel}: copy failed: {e}")
            return None
        return dest_rel

    def _prepared_map(self, record: dict, slot: str, mp: SpmMap | None, color_space: str, channel: str,
                      invert: bool = False, normal_convention: str | None = None) -> dict | None:
        if not _has_texture(mp):
            return None
        src = os.path.normpath(os.path.join(self.spm_dir, mp.filename.replace("/", os.sep)))
        exists = os.path.isfile(src)
        rel = None
        copied = False
        missing = False
        if self.out_dir is not None:
            if exists:
                rel = self._copy_texture(record["node_id"], src, mp.filename, slot)
                copied = rel is not None
            else:
                missing = True
                self.warnings.append(f"{record['name']}: texture for {slot} not found: {mp.filename}")
        self.texture_records.append({
            "material": record["name"],
            "node": record["node_id"],
            "slot": slot,
            "source": mp.filename,
            "exists": exists,
            "copied": copied,
            "path": rel,
            "missing": missing,
        })
        if rel is None:
            return None
        param = {"path": rel, "color_space": color_space, "channel": channel}
        if normal_convention is not None:
            param["normal_convention"] = normal_convention
        if invert:
            param["invert"] = True
        return param

    def _build_material_params(self, record: dict, view: dict | None, kind: str) -> dict:
        maps = view["maps"] if view is not None else {}
        op_map = _material_map(maps, "Opacity")
        color_map = _material_map(maps, "Color")
        normal_map = _material_map(maps, "Normal")
        gloss_map = _material_map(maps, "Gloss", "Roughness")
        metallic_map = _material_map(maps, "Metallic")
        specular_map = _material_map(maps, "Specular")
        ao_map = _material_map(maps, "AO")
        height_map = _material_map(maps, "Height")
        subs_color_map = _material_map(maps, "SubsurfaceColor")
        subs_amount_map = _material_map(maps, "SubsurfaceAmount")
        has_opacity = _has_texture(op_map)
        leaf_like = kind == "leaf"
        alpha_mode = "mask" if (has_opacity or leaf_like) else "opaque"

        if view is None or not maps:
            if kind == "leaf":
                base_color_factor = [0.25, 0.45, 0.14, 1.0]
                roughness_factor = 0.6
                translucency_factor = 0.4
            else:
                base_color_factor = [0.36, 0.27, 0.2, 1.0]
                roughness_factor = 0.92
                translucency_factor = 0.0
            base_color = None
        else:
            if color_map is not None:
                rgb = [_clamp(color_map.color[i] * (1.0 + color_map.tint[i]), 0.0, 4.0) for i in range(3)]
            else:
                rgb = [1.0, 1.0, 1.0]
            base_color_factor = [_r(rgb[0], 4), _r(rgb[1], 4), _r(rgb[2], 4), 1.0]
            channel = "rgba" if (leaf_like or has_opacity) else "rgb"
            base_color = self._prepared_map(record, "base_color", color_map, "srgb", channel) if color_map else None
            roughness_factor = 1.0
            subs_has = (_has_texture(subs_color_map) or _has_texture(subs_amount_map)
                        or (subs_amount_map is not None and any(abs(c) > 1e-6 for c in subs_amount_map.color)))
            translucency_factor = 0.5 if subs_has else 0.0

        opacity = self._prepared_map(record, "opacity", op_map, "linear", "r",
                                     invert=bool(op_map.invert) if op_map else False) if has_opacity else None
        normal = (self._prepared_map(record, "normal", normal_map, "linear", "rgb", normal_convention="opengl")
                  if _has_texture(normal_map) else None)
        # Gloss is smoothness; our roughness is 1 - gloss unless SpeedTree already inverted the map
        roughness = (self._prepared_map(record, "roughness", gloss_map, "linear", "r",
                                        invert=not bool(gloss_map.invert)) if _has_texture(gloss_map) else None)
        metal_src = metallic_map if _has_texture(metallic_map) else (
            specular_map if _has_texture(specular_map) else None)
        metallic = (self._prepared_map(record, "metallic", metal_src, "linear", "r",
                                       invert=bool(metal_src.invert)) if metal_src else None)
        if metallic is not None:
            metallic_factor = 1.0
        elif metallic_map is not None:
            metallic_factor = _r(_clamp(float(metallic_map.color[0]), 0.0, 1.0), 4)
        else:
            metallic_factor = 0.0
        occlusion = (self._prepared_map(record, "occlusion", ao_map, "linear", "r",
                                        invert=bool(ao_map.invert)) if _has_texture(ao_map) else None)
        height = (self._prepared_map(record, "height", height_map, "linear", "r",
                                     invert=bool(height_map.invert)) if _has_texture(height_map) else None)
        translucency = (self._prepared_map(record, "translucency", subs_color_map, "srgb", "rgb")
                        if _has_texture(subs_color_map) else None)
        texture_slots = {}
        for slot, entry in (("base_color", base_color), ("opacity", opacity), ("normal", normal),
                            ("roughness", roughness), ("metallic", metallic), ("occlusion", occlusion),
                            ("height", height), ("translucency", translucency)):
            if entry is not None:
                texture_slots[slot] = entry["path"]
        record["textures"] = texture_slots
        two_sided = bool(view["two_sided"]) if view is not None else kind == "leaf"
        double_sided = bool(two_sided or leaf_like)
        params = dict(
            name=record["name"],
            base_color=base_color,
            opacity=opacity,
            normal=normal,
            roughness=roughness,
            metallic=metallic,
            occlusion=occlusion,
            height=height,
            translucency=translucency,
            base_color_factor=base_color_factor,
            roughness_factor=_r(roughness_factor, 4),
            metallic_factor=metallic_factor,
            normal_scale=1.0,
            occlusion_strength=1.0,
            alpha_mode=alpha_mode,
            alpha_cutoff=0.5,
            double_sided=double_sided,
            tile_size_m=0.9 if (view is None and kind == "bark") else 1.0,
            tile_size_from_manifest=False,
            atlas=[[0.0, 0.0, 1.0, 1.0]],
            translucency_factor=_r(translucency_factor, 4),
        )
        return params

    def _ensure_material(self, ref_id: str | None, kind: str, gen: SpmGenerator | None = None) -> dict:
        view_probe = self._material_view(ref_id) if ref_id and ref_id in self.model.materials else None
        key = ("ref", view_probe["base_id"]) if view_probe is not None else ("neutral", kind)
        existing = self.material_key_to_record.get(key)
        if existing is not None:
            if kind == "leaf" and "leaf" not in existing["kinds"]:
                existing["kinds"].add("leaf")
                params = existing["node"]["params"]
                params["alpha_mode"] = "mask"
                params["double_sided"] = True
                if existing.get("textures") and "base_color" in existing["textures"]:
                    base = params.get("base_color")
                    if isinstance(base, dict) and base.get("channel") == "rgb":
                        base["channel"] = "rgba"
            if ref_id:
                self.material_id_to_node.setdefault(ref_id, existing["node_id"])
                if view_probe is not None:
                    for leaf_id in view_probe["members"]:
                        self.material_id_to_node.setdefault(leaf_id, existing["node_id"])
            return existing
        view = view_probe
        if view is None:
            key_name = "leaves" if kind == "leaf" else "bark"
            fallback_base = "leaf_mat" if kind == "leaf" else "bark_mat"
        else:
            key_name = view["name"]
            fallback_base = f"{_slug(key_name, 'material')}_mat"
        node_id = _unique_id(fallback_base, self.used_ids)
        record = {"key": key, "ref_id": ref_id if view is not None else None, "name": key_name,
                  "node_id": node_id, "node": None, "kinds": {kind}, "view": view, "textures": {},
                  "member_ids": view["members"] if view is not None else []}
        params = self._build_material_params(record, view, kind)
        node = _make_node(node_id, "pbr_material", **params)
        record["node"] = node
        self._add_node(node)
        self.material_records.append(record)
        self.material_key_to_record[key] = record
        if record["ref_id"]:
            self.material_id_to_node.setdefault(record["ref_id"], node_id)
            for leaf_id in record["member_ids"]:
                self.material_id_to_node.setdefault(leaf_id, node_id)
        return record

    # ---- skeleton (trunk + branches) -------------------------------------------------------------------------

    def _build_skeleton(self) -> None:
        model = self.model
        gens = self.gens
        self.tree_gen = next((g for g in gens if _norm_type(g.type) == "tree"), None)
        self.tree_guid = self.tree_gen.guid if self.tree_gen is not None else None
        branch_gens = [g for g in gens if _norm_type(g.type) == "branch"]

        trunk_gen: SpmGenerator | None = None
        if branch_gens:
            if self.tree_guid is not None:
                root_candidates = [g for g in branch_gens
                                   if model.parent_of.get(g.guid) in (self.tree_guid, None)]
            else:
                root_candidates = [g for g in branch_gens if model.parent_of.get(g.guid) is None]
            if not root_candidates:
                min_level = min(g.level for g in branch_gens)
                root_candidates = [g for g in branch_gens if g.level == min_level]
            named = [g for g in root_candidates if "trunk" in g.name.lower()]
            trunk_gen = named[0] if named else root_candidates[0]
        else:
            self.warnings.append("no branch generators in file")
        self.trunk_gen = trunk_gen

        bounds_height_m = 0.0
        if model.bounds:
            try:
                dz = float(model.bounds["max"][2]) - float(model.bounds["min"][2])
                if math.isfinite(dz) and dz > 0:
                    bounds_height_m = dz * self.scale
            except (KeyError, IndexError, TypeError, ValueError):
                bounds_height_m = 0.0

        trunk_id = self._claim_id("trunk", "trunk")
        if trunk_gen is not None:
            if self.has_nodes:
                raw_count = int(model.instances.get(trunk_gen.guid, 0))
                if raw_count <= 0:
                    self.warnings.append(f"{trunk_gen.name}: no visible trunk instances in file; using 1 stem")
                    raw_count = 1
            else:
                raw_count = 1
            trunk_count = int(_clamp(raw_count, 1, 12))
            if raw_count > 12:
                self.warnings.append(f"trunk stem count clamped from {raw_count} to 12")
            length_raw = scalar(trunk_gen, "Spine:Length:Absolute", None)
            length_var_raw = _variance(trunk_gen, "Spine:Length:Absolute")
            length_from_prop = bool(length_raw is not None and length_raw > 0 and math.isfinite(length_raw))
            if length_from_prop:
                length = length_raw * self.scale
                length_var = length_var_raw * self.scale if length_var_raw > 0 else 0.0
            else:
                fallback = bounds_height_m * 0.75 if bounds_height_m > 0 else 8.0
                length = fallback
                length_var = 0.0
                self.warnings.append(f"{trunk_gen.name}: trunk length missing or zero; using {_r(fallback, 3)} m")
            length_clamped = length > 80.0 or length < 0.1
            if length_clamped:
                self.warnings.append(f"trunk length clamped from {_r(length, 3)} to the 0.1-80 m range")
            length = _clamp(length, 0.1, 80.0)
            length_var = max(0.0, length_var)
            trunk_length_param = _varying(length, length_var, 0.1, 80.0, 4)

            radius_prop = prop(trunk_gen, "Skin:Radius:Absolute")
            radius_raw = scalar(trunk_gen, "Skin:Radius:Absolute", None)
            radius_from_prop = bool(radius_raw is not None and radius_raw > 0 and math.isfinite(radius_raw))
            if radius_from_prop:
                base_radius = radius_raw * self.scale
            else:
                base_radius = max(0.02, 0.025 * length)
                self.approximations.append(f"{trunk_gen.name}: base radius derived from trunk height "
                                           "(SpeedTree value missing)")
            radius_clamped = base_radius < 0.005 or base_radius > 4.0
            base_radius = _clamp(base_radius, 0.005, 4.0)
            tip_ratio = 0.2
            tip_from_profile = False
            if isinstance(radius_prop, dict):
                profile = radius_prop.get("profile") or []
                if isinstance(profile, list) and len(profile) >= 2:
                    first_y = float(profile[0][1])
                    last_y = float(profile[-1][1])
                    if abs(first_y) > 1e-6:
                        tip_ratio = last_y / first_y
                    tip_from_profile = True
                    tip_ratio = _clamp(tip_ratio, 0.02, 0.9)
            trunk_params = dict(
                count=trunk_count, length=trunk_length_param, base_radius=_r(base_radius, 4),
                tip_radius_ratio=_r(tip_ratio, 4),
                wobble=0.06, wobble_frequency=0.25, segments=10, flare=0.3, flare_height=0.5,
            )
            if trunk_count > 1:
                trunk_params["spread"] = 0.15
                trunk_params["spread_angle"] = 15.0
            trunk_note = (f"trunk ({trunk_count} stem{'s' if trunk_count != 1 else ''}, "
                          f"length {_r(length, 3)} m, base radius {_r(base_radius, 3)} m)")
            trunk_expected = trunk_count
        else:
            trunk_count = 1
            trunk_params = dict(count=1, length=8.0, base_radius=0.25, tip_radius_ratio=0.2, wobble=0.06,
                                wobble_frequency=0.25, segments=10, flare=0.3, flare_height=0.5)
            trunk_note = "default trunk (no branch generators in file)"
            trunk_expected = 1

        self._add_node(_make_node(trunk_id, "trunk", **trunk_params))
        self.expected_by_level = {0: trunk_expected}
        total_expected = trunk_expected

        branch_scale_factor = 1.0
        if self.has_nodes and branch_gens:
            total_branch_instances = sum(int(model.instances.get(g.guid, 0)) for g in branch_gens
                                         if g is not trunk_gen)
            if total_branch_instances > MAX_BRANCH_STEMS:
                branch_scale_factor = MAX_BRANCH_STEMS / float(total_branch_instances)
                self.warnings.append(f"file has {total_branch_instances} branch instances; branch counts scaled by "
                                     f"{_r(branch_scale_factor, 3)} to keep the build interactive")

        if trunk_gen is not None:
            self.mapped_branch[trunk_gen.guid] = {
                "node_id": trunk_id, "skel_level": 0, "count": trunk_count, "ancestor": None,
                "expected_stems": trunk_expected, "gen": trunk_gen,
                "skinned": scalar(trunk_gen, "Skin:Type", 0) != 3,
            }
            self.mapped_branch_order.append(trunk_gen.guid)
            self.report_notes[trunk_gen.guid] = trunk_note
            self.mapped_to[trunk_gen.guid] = trunk_id
            self.mapped_props[trunk_gen.guid] = {
                "count": "cached Nodes", "length": "Spine:Length:Absolute",
                "base_radius": "Skin:Radius:Absolute", "tip_radius_ratio": "Skin:Radius:Absolute profile",
            }
            self.mapped_props[trunk_gen.guid] = {k: v for k, v in self.mapped_props[trunk_gen.guid].items()
                                                 if v is not None}
            self._bind(trunk_gen, "count", None, None, raw_count if self.has_nodes else None)
            if length_from_prop:
                self._bind(trunk_gen, "length", "Spine:Length:Absolute",
                           None if length_clamped else _inv("div", self.scale),
                           _prop_was(trunk_gen, "Spine:Length:Absolute"))
            else:
                self._bind(trunk_gen, "length", None, None, None)
            if radius_from_prop:
                self._bind(trunk_gen, "base_radius", "Skin:Radius:Absolute",
                           None if radius_clamped else _inv("div", self.scale),
                           _prop_was(trunk_gen, "Skin:Radius:Absolute"))
            else:
                self._bind(trunk_gen, "base_radius", None, None, None)
            self._bind(trunk_gen, "tip_radius_ratio",
                       "Skin:Radius:Absolute profile" if tip_from_profile else None, None,
                       _r(tip_ratio, 4) if tip_from_profile else None)

        depth = _depth_map(model)
        branch_order = sorted((g for g in branch_gens if g is not trunk_gen),
                              key=lambda g: (depth.get(g.guid, 0), g.order))
        for gen in branch_order:
            parent_guid = model.parent_of.get(gen.guid)
            anc_guid = _nearest_mapped_branch(model, gen.guid, self.mapped_branch, self.tree_guid,
                                              trunk_gen.guid if trunk_gen is not None else None)
            if anc_guid is None:
                reason = "no mapped parent branch"
                self.skipped_reasons[gen.guid] = reason
                self.report_notes[gen.guid] = f"skipped: {reason}"
                continue
            anc_info = self.mapped_branch[anc_guid]
            parent_skel_level = int(anc_info["skel_level"])
            select = self._select(gen, parent_skel_level)
            new_level = parent_skel_level + 1
            child_inst = int(model.instances.get(gen.guid, 0)) if self.has_nodes else None
            node_count_raw = None

            parent_stems = int(self.expected_by_level.get(parent_skel_level, 1) or 1)
            if self.has_nodes:
                child_inst = int(model.instances.get(gen.guid, 0))
                if child_inst <= 0:
                    reason = "no visible instances in file"
                    self.skipped_reasons[gen.guid] = reason
                    self.report_notes[gen.guid] = f"skipped: {reason}"
                    continue
                parent_inst = int(model.instances.get(parent_guid, 0)) if parent_guid else 0
                if parent_inst <= 0:
                    parent_inst = 1
                ratio = child_inst / float(parent_inst)
                count_src = "cached Nodes"
                if ratio >= 1.0:
                    count = int(round(ratio))
                    note = f"{count} per parent ({child_inst} instances / {parent_inst} parents)"
                else:
                    count = 1
                    note = f"1 per parent ({child_inst} instances / {parent_inst} parents; ratio < 1 approximated)"
                    self.approximations.append(f"{gen.name}: {child_inst} instances over {parent_inst} parents "
                                               f"({ratio:.2f} per parent) approximated as 1 per parent")
                if count > 500:
                    self.warnings.append(f"{gen.name}: branch count clamped from {count} to 500 per parent")
                    count = 500
                if branch_scale_factor < 1.0:
                    count = max(1, int(round(count * branch_scale_factor)))
                    note += f"; scaled by {_r(branch_scale_factor, 3)}"
                    self.approximations.append(f"{gen.name}: branch count scaled by {_r(branch_scale_factor, 3)} "
                                               "to cap total stems")
            else:
                abs_num = scalar(gen, "Generation:Absolute:Number", 0.0)
                if abs_num is not None and abs_num > 0:
                    raw_count = abs_num
                    src = "Generation:Absolute:Number"
                else:
                    prop_num = scalar(gen, "Generation:Proportional:Number", 0.0)
                    if prop_num is not None and prop_num > 0:
                        raw_count = prop_num
                        src = "Generation:Proportional:Number"
                    else:
                        raw_count = 8.0
                        src = "default"
                node_count_raw = raw_count if src != "default" else None
                count = int(_clamp(int(round(raw_count)), 1, 500))
                count_src = src
                note = f"{count} per parent (no cached Nodes; {src})"

            remaining = MAX_BRANCH_STEMS - sum(self.expected_by_level.values())
            if remaining <= 0:
                reason = "branch stem budget reached"
                self.skipped_reasons[gen.guid] = reason
                self.report_notes[gen.guid] = f"skipped: {reason}"
                self.warnings.append(f"{gen.name}: skipped because the {MAX_BRANCH_STEMS}-stem budget was reached")
                continue
            created = parent_stems * count
            if created > remaining:
                allowed = max(1, remaining // max(parent_stems, 1))
                if allowed < count:
                    self.warnings.append(f"{gen.name}: branch count clamped from {count} to {allowed} to keep the "
                                         "build interactive")
                    count = allowed
                    created = parent_stems * count
                    note += f"; clamped to {count} by stem budget"
            self.expected_by_level[new_level] = int(self.expected_by_level.get(new_level, 0)) + created
            total_expected += created

            first = scalar(gen, "Generation:First", 0.25)
            last = scalar(gen, "Generation:Last", 0.95)
            start = _clamp(first if first is not None else 0.25, 0.0, 0.99)
            end = _clamp(last if last is not None else 0.95, 0.01, 1.0)
            if end <= start:
                end = min(1.0, start + 0.4)
            start, end = _r(start, 4), _r(end, 4)

            # SpeedTree's Start angle is measured from the horizontal (the parent's perpendicular); AskrGarden's
            # branch angle is measured from the parent tangent, so the two are complementary.
            start_angle = scalar(gen, "Spine:Orientation:Start angle", None)
            angle_present = start_angle is not None and math.isfinite(start_angle)
            angle_invertible = False
            if angle_present:
                raw_angle = 90.0 - math.degrees(abs(start_angle))
                angle = _clamp(raw_angle, 5.0, 120.0)
                angle_invertible = 5.0 <= raw_angle <= 120.0
            else:
                angle = 45.0
            angle = _r(angle, 4)

            length_val, length_of_parent = _length_params(gen, self.scale, self.warnings)
            abs_raw = scalar(gen, "Spine:Length:Absolute", None)
            rel_raw = scalar(gen, "Spine:Length:+ % of parent", None)

            rr_raw = scalar(gen, "Skin:Radius:+ % of parent", None)
            radius_ratio_invertible = bool(rr_raw is not None and 0.05 <= rr_raw <= 0.95)
            radius_ratio = 0.55 if rr_raw is None else _clamp(rr_raw, 0.05, 0.95)
            radius_ratio = _r(radius_ratio, 4)

            g_raw = scalar(gen, "Spine:Shape:Gravity", 0.0)
            gravity_invertible = False
            if g_raw is not None and abs(g_raw) > 0.005:
                gravity = _clamp(abs(g_raw) * 180.0 / math.pi, 0.0, 70.0)
            else:
                gravity = 10.0
            if "root" in gen.name.lower() or (g_raw is not None and g_raw > 0.15):
                gravity = min(60.0, 20.0 + gravity)
            else:
                if (g_raw is not None and g_raw > 0.005 and abs(g_raw) * 180.0 / math.pi <= 70.0
                        and "root" not in gen.name.lower()):
                    gravity_invertible = True
            gravity = _r(gravity, 4)

            node_id = _unique_id(_slug(gen.name, "branch"), self.used_ids)
            params = dict(
                select=select, count=int(count), range_start=start, range_end=end, angle=angle,
                length=length_val, length_of_parent=length_of_parent, radius_ratio=radius_ratio,
                tip_radius_ratio=0.15, up_bend=12.0, gravity=gravity, wobble=0.1, wobble_frequency=0.8, segments=4,
                min_radius=0.0, limit_to_parent_rest=False, placement="spiral",
            )
            self._add_node(_make_node(node_id, "branches", **params))
            self.branch_ids.append(node_id)
            self.mapped_branch[gen.guid] = {
                "node_id": node_id, "skel_level": new_level, "count": int(count), "ancestor": anc_guid,
                "expected_stems": created, "gen": gen,
                "skinned": scalar(gen, "Skin:Type", 0) != 3,
            }
            self.mapped_branch_order.append(gen.guid)
            self.report_notes[gen.guid] = f"{select}, {note}"
            self.mapped_to[gen.guid] = node_id
            self.mapped_props[gen.guid] = {
                "select": "parent generator", "count": count_src, "range_start": "Generation:First",
                "range_end": "Generation:Last", "angle": "Spine:Orientation:Start angle",
                "length": "Spine:Length:Absolute", "length_of_parent": "Spine:Length:+ % of parent",
                "radius_ratio": "Skin:Radius:+ % of parent", "gravity": "Spine:Shape:Gravity",
            }
            self._bind(gen, "select", None, None, None)
            self._bind(gen, "count", None if self.has_nodes else (count_src if count_src != "default" else None),
                       None, child_inst if self.has_nodes else node_count_raw)
            first_prop = prop(gen, "Generation:First")
            last_prop = prop(gen, "Generation:Last")
            self._bind(gen, "range_start", "Generation:First" if first_prop is not None else None,
                       _inv_if_identity(first, start), _prop_was(gen, "Generation:First"))
            self._bind(gen, "range_end", "Generation:Last" if last_prop is not None else None,
                       _inv_if_identity(last, end), _prop_was(gen, "Generation:Last"))
            self._bind(gen, "angle", "Spine:Orientation:Start angle" if start_angle is not None else None,
                       _inv("ang90", 1.0) if angle_invertible else None,
                       _prop_was(gen, "Spine:Orientation:Start angle"))
            if abs_raw is not None and abs_raw > 0:
                no_curve = isinstance(length_val, (int, float)) and not isinstance(length_val, bool)
                unclamped = 0.1 <= abs_raw * self.scale <= 80.0
                self._bind(gen, "length", "Spine:Length:Absolute",
                           _inv("div", self.scale) if (no_curve and unclamped) else None,
                           _prop_was(gen, "Spine:Length:Absolute"))
            else:
                self._bind(gen, "length", None, None, None)
            if rel_raw is not None:
                no_curve = isinstance(length_of_parent, (int, float)) and not isinstance(length_of_parent, bool)
                inv_rel = _inv_if_identity(rel_raw, length_of_parent) if no_curve else None
                self._bind(gen, "length_of_parent", "Spine:Length:+ % of parent", inv_rel,
                           _prop_was(gen, "Spine:Length:+ % of parent"))
            else:
                self._bind(gen, "length_of_parent", None, None, None)
            self._bind(gen, "radius_ratio", "Skin:Radius:+ % of parent" if rr_raw is not None else None,
                       _inv("mul", 1.0) if radius_ratio_invertible else None,
                       _prop_was(gen, "Skin:Radius:+ % of parent"))
            g_prop = prop(gen, "Spine:Shape:Gravity")
            self._bind(gen, "gravity", "Spine:Shape:Gravity" if g_prop is not None else None,
                       _inv("mul", math.pi / 180.0) if gravity_invertible else None,
                       _prop_was(gen, "Spine:Shape:Gravity"))
        self.total_expected_stems = total_expected

        radius_id = self._claim_id("radius", "radius")
        self._add_node(_make_node(radius_id, "radius_rule", exponent=2.3, min_tip_radius=0.005, flare=0.4))

    def _resolve_bark_refs(self) -> None:
        """Assign every mapped branch/trunk its bark material reference (inheriting along the branch chain)."""
        model = self.model
        for guid in self.mapped_branch_order:
            info = self.mapped_branch[guid]
            gen = info["gen"]
            key, ref = self._material_ref(gen)
            if ref is None:
                parent = model.parent_of.get(guid)
                seen: set = set()
                while parent is not None and parent not in seen:
                    pinfo = self.mapped_branch.get(parent)
                    if pinfo is not None:
                        ref = pinfo.get("bark_ref")
                        break
                    seen.add(parent)
                    parent = model.parent_of.get(parent)
                key = None
            info["bark_ref"] = ref
            info["bark_prop"] = key
            self.mapped_props.setdefault(guid, {})["material"] = key
        # One material per skeleton level: conflicting siblings use the first referenced material deterministically.
        levels: dict = {}
        for guid in self.mapped_branch_order:
            lvl = int(self.mapped_branch[guid]["skel_level"])
            levels.setdefault(lvl, []).append(guid)
        for lvl in sorted(levels):
            guids = levels[lvl]
            owner_ref = next((self.mapped_branch[g].get("bark_ref") for g in guids
                              if self.mapped_branch[g].get("bark_ref")), None)
            owner = next((g for g in guids if self.mapped_branch[g].get("bark_ref") == owner_ref), guids[0])
            for g in guids:
                if self.mapped_branch[g].get("bark_ref") != owner_ref:
                    self._approx(f"{self.mapped_branch[g]['gen'].name}: shares skeleton level {lvl} with "
                                 f"{self.mapped_branch[owner]['gen'].name}; using its bark material")
                    self.mapped_branch[g]["bark_ref"] = owner_ref
        for guid in self.mapped_branch_order:
            info = self.mapped_branch[guid]
            rec = self._ensure_material(info.get("bark_ref"), "bark", info["gen"])
            info["bark_record"] = rec
            group = self.bark_groups.setdefault(rec["node_id"], {"record": rec, "levels": [], "mapped": []})
            lvl = int(info["skel_level"])
            if lvl not in group["levels"]:
                group["levels"].append(lvl)
            group["mapped"].append(guid)
            gen = info["gen"]
            mat_prop = info.get("bark_prop")
            if mat_prop:
                was = _prop_was(gen, mat_prop)
            elif info.get("bark_ref"):
                ref = str(info.get("bark_ref"))
                was = int(ref) if ref.lstrip("-").isdigit() else ref
            else:
                was = None
            self._bind(gen, "material", mat_prop, None, was)
        if not self.bark_groups:
            rec = self._ensure_material(None, "bark", None)
            self.bark_groups[rec["node_id"]] = {"record": rec, "levels": [0], "mapped": []}

    def _build_bark_meshers(self) -> None:
        radius_id = "radius"
        for rec_node_id, group in self.bark_groups.items():
            rec = group["record"]
            levels = sorted(set(group["levels"]))
            level_guids: dict = {}
            for guid in group["mapped"]:
                level_guids.setdefault(int(self.mapped_branch[guid]["skel_level"]), []).append(guid)
            mesh_levels: list[int] = []
            for lvl in levels:
                guids = level_guids.get(lvl, [])
                skinned = [bool(self.mapped_branch[g].get("skinned", True)) for g in guids]
                if guids and not any(skinned):
                    self._approx(f"spine-only branches (Skin:Type 3) at level {lvl} have no bark tube")
                    for g in guids:
                        note = self.report_notes.get(g)
                        if note is not None:
                            self.report_notes[g] = note + "; spine-only (no bark tube)"
                    continue
                if guids and any(skinned) and not all(skinned):
                    self._approx(f"level {lvl} mixes spine-only and skinned branches; bark tube drawn for all "
                                 "of them")
                mesh_levels.append(lvl)
            if not mesh_levels:
                group["mesher_id"] = None
                continue
            if self.bark_mesher_count == 0:
                mesher_id = self._claim_id("bark", "bark")
            else:
                mesher_id = _unique_id(f"bark_{_slug(rec['name'], 'bark')}", self.used_ids)
            self.bark_mesher_count += 1
            mesh_name = "bark" if self.bark_mesher_count == 1 else _slug(rec["name"], "bark")
            params = dict(levels=",".join(str(l) for l in mesh_levels), mesh_name=mesh_name,
                          radial_segments_min=3, radial_segments_max=6, length_resolution=0.5, caps=False)
            self._add_node(_make_node(mesher_id, "bark_mesher", **params))
            self.bark_mesh_ids.append(mesher_id)
            self.wire_records.append({
                "kind": "bark", "skeleton_from": radius_id, "node_id": mesher_id,
                "material_id": rec["node_id"], "out_mesh": mesher_id,
            })
            group["mesher_id"] = mesher_id

    # ---- counts / ranges -------------------------------------------------------------------------------------

    def _count_from_nodes(self, gen: SpmGenerator, anc_level: int, default: int, maximum: int, label: str,
                          zero_is_skip: bool) -> tuple:
        """Return (count | None, note, skip_reason | None)."""
        if not self.has_nodes:
            return default, f"no cached Nodes; default {label} {default}", None
        visible = int(self.model.instances.get(gen.guid, 0))
        if visible <= 0:
            if zero_is_skip:
                return None, "", "no visible instances in file"
            self.warnings.append(f"{gen.name}: no cached {label} instances in file; using default {label} {default}")
            return default, f"no cached {label} instances; default {label} {default}", None
        parent_guid = self.model.parent_of.get(gen.guid)
        parent = self.model.generators.get(parent_guid) if parent_guid else None
        ptype = _norm_type(parent.type) if parent is not None else ""
        if parent is not None and ptype in ("branch", "tree"):
            denom = int(self.model.instances.get(parent_guid, 0))
        else:
            denom = int(self.expected_by_level.get(anc_level, 0))
        if denom <= 0:
            denom = 1
        ratio = visible / float(denom)
        if ratio >= 1.0:
            count = int(round(ratio))
            note = f"{count} per parent ({visible} instances / {denom} parents)"
        else:
            count = 1
            self._approx(f"{gen.name}: {visible} instances over {denom} parents ({ratio:.2f} per parent) "
                         "approximated as 1 per parent")
            note = f"1 per parent ({visible} instances / {denom} parents; ratio < 1 approximated)"
        if count < 1:
            count = 1
        if count > maximum:
            self.warnings.append(f"{gen.name}: {label} count clamped from {count} to {maximum} per parent")
            count = maximum
            note += f"; clamped to {maximum}"
        return int(count), note, None

    @staticmethod
    def _range_params(gen: SpmGenerator, first_default: float, last_default: float) -> tuple:
        first = scalar(gen, "Generation:First", first_default)
        last = scalar(gen, "Generation:Last", last_default)
        start = _clamp(first if first is not None else first_default, 0.0, 0.99)
        end = _clamp(last if last is not None else last_default, 0.01, 1.0)
        if end <= start:
            end = min(1.0, start + 0.4)
        return _r(start, 4), _r(end, 4)

    def _bind_ranges(self, gen: SpmGenerator, start: float, end: float) -> None:
        first_prop = prop(gen, "Generation:First")
        last_prop = prop(gen, "Generation:Last")
        raw_first = scalar(gen, "Generation:First", None) if first_prop is not None else None
        raw_last = scalar(gen, "Generation:Last", None) if last_prop is not None else None
        self._bind(gen, "range_start", "Generation:First" if first_prop is not None else None,
                   _inv_if_identity(raw_first, start) if first_prop is not None else None,
                   _prop_was(gen, "Generation:First"))
        self._bind(gen, "range_end", "Generation:Last" if last_prop is not None else None,
                   _inv_if_identity(raw_last, end) if last_prop is not None else None,
                   _prop_was(gen, "Generation:Last"))

    def _bind_size(self, gen: SpmGenerator, size_source: str, emitted_size: float) -> None:
        if size_source == "Mesh:Scale:Absolute":
            raw = scalar(gen, "Mesh:Scale:Absolute", None)
            unclamped = raw is not None and 0.01 <= raw * self.scale <= 5.0
            self._bind(gen, "size", "Mesh:Scale:Absolute",
                       _inv("div", self.scale) if unclamped else None, _prop_was(gen, "Mesh:Scale:Absolute"))
            return
        if size_source in ("Leaves:Size", "Fins:Size") or size_source == "Shape:Scale:Width/Height":
            raw = scalar(gen, size_source, None) if size_source != "Shape:Scale:Width/Height" else None
            if size_source == "Shape:Scale:Width/Height":
                vals = [scalar(gen, "Shape:Scale:Width", None), scalar(gen, "Shape:Scale:Height", None)]
                vals = [v for v in vals if v is not None and math.isfinite(v) and v > 0]
                raw = max(vals) if vals else None
            has_prop = (prop(gen, size_source) is not None if size_source != "Shape:Scale:Width/Height"
                        else (prop(gen, "Shape:Scale:Width") is not None or prop(gen, "Shape:Scale:Height") is not None))
            if raw is None or raw <= 0 or not has_prop:
                self._bind(gen, "size", None, None, None)
                return
            # Leaves:Size/Fins:Size are feet (converted with the project scale); Shape:Scale is a plain multiplier.
            factor = self.scale if size_source != "Shape:Scale:Width/Height" else 1.0
            unclamped = (0.02 <= raw * factor <= 3.0 and size_source != "Shape:Scale:Width/Height")
            inv = (_inv("div", factor) if factor != 1.0 else _inv("mul", 1.0)) if unclamped else None
            was = _prop_was(gen, size_source) if size_source != "Shape:Scale:Width/Height" else raw
            self._bind(gen, "size", size_source, inv, was)
            return
        self._bind(gen, "size", None, None, None)

    # ---- leaf layers -----------------------------------------------------------------------------------------

    def _map_leaf_generator(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            reason = "no mapped skeleton ancestor"
            self.skipped_reasons[gen.guid] = reason
            self.report_notes[gen.guid] = f"skipped: {reason}"
            return
        anc_info = self.mapped_branch[anc_guid]
        anc_level = int(anc_info["skel_level"])
        anc_node_id = str(anc_info["node_id"])
        select = self._select(gen, anc_level)
        is_frond = _norm_type(gen.type) == "frond"
        count, count_note, skip = self._count_from_nodes(gen, anc_level, 10, 500, "leaf" if not is_frond else "frond",
                                                         zero_is_skip=False)
        if skip is not None:
            self.skipped_reasons[gen.guid] = skip
            self.report_notes[gen.guid] = f"skipped: {skip}"
            return
        if is_frond:
            start, end = 0.0, 1.0
        else:
            start, end = self._range_params(gen, 0.1, 1.0)
        size, size_var, size_source = _leaf_size(gen, "Leaves:Size", self.scale)
        mat_key, mat_ref = self._material_ref(gen)
        material = self._ensure_material(mat_ref, "leaf", gen)

        mesh_asset, mesh_key, mesh_note = self._resolve_mesh_asset(gen, mat_key, mat_ref)
        geom = self._mesh_geometry(mesh_asset) if mesh_asset is not None and mesh_asset.embedded else None
        custom = False
        mesh_obj_rel = None
        if mesh_asset is not None and mesh_asset.embedded and geom is not None:
            if self.out_dir is not None and self.mesh_records.get(mesh_asset.id, {}).get("obj"):
                custom = True
                mesh_obj_rel = self.mesh_records[mesh_asset.id]["obj"]
            elif self.out_dir is None:
                self._approx("embedded card meshes are not written without out_dir; card layers use quads")
            else:
                self._approx(f"{gen.name}: embedded mesh {mesh_asset.name} could not be written; using quads")
        elif mesh_asset is not None and mesh_asset.filename:
            self._approx(f"{gen.name}: mesh asset {mesh_asset.name} is an external file "
                         f"({mesh_asset.filename}); using quad cards")
        elif mesh_asset is None and mesh_note not in ("", "material has no cutout mesh"):
            self._approx(f"{gen.name}: {mesh_note}; using quad cards")

        cross_prop = prop(gen, "Leaves:Cross") if not is_frond else None
        cross = cross_prop is True or (isinstance(cross_prop, str) and cross_prop.strip().lower() == "true")
        if is_frond:
            node_id = _unique_id(_slug(gen.name, "fronds"), self.used_ids)
            params = dict(select=select, style="spine", source_node=anc_node_id, range_start=start, range_end=end,
                          size={"value": 1.0, "variance": 0.0}, atlas_variants=[1.0])
            self._add_node(_make_node(node_id, "fronds", **params))
            fog_node_type = "fronds"
            self.foliage_placement_ids.append(node_id)
            self.mapped_props[gen.guid] = {
                "select": "parent generator", "style": "spine (one whole card per parent stem)",
                "source_node": "parent generator", "range_start": "Generation:First", "range_end": "Generation:Last",
                "size": size_source, "material": mat_key, "mesh": mesh_key,
            }
            anc_expected = anc_info.get("expected_stems")
            if not isinstance(anc_expected, (int, float)) or isinstance(anc_expected, bool) or anc_expected <= 0:
                anc_expected = int(count) * int(self.expected_by_level.get(anc_level, 0))
            expected_cards = int(anc_expected)
        else:
            node_id = _unique_id(_slug(gen.name, "leaves"), self.used_ids)
            params = dict(select=select, source_node=anc_node_id, placement="random", count=int(count),
                          range_start=start, range_end=end, size=_varying(size, size_var, 0.005, 10.0, 4),
                          angle=55.0, orientation="face_up", tilt=25.0, tip_cluster=0, atlas_variants=[1.0])
            self._add_node(_make_node(node_id, "leaves", **params))
            fog_node_type = "leaves"
            self.foliage_placement_ids.append(node_id)
            self.mapped_props[gen.guid] = {
                "select": "parent generator", "source_node": "parent generator",
                "count": "cached Nodes" if self.has_nodes else "default",
                "range_start": "Generation:First", "range_end": "Generation:Last", "size": size_source,
                "material": mat_key, "mesh": mesh_key,
            }
            expected_cards = int(count) * int(self.expected_by_level.get(anc_level, 0))
        self.mapped_props[gen.guid] = {k: v for k, v in self.mapped_props[gen.guid].items() if v is not None}
        visible_count = int(self.model.instances.get(gen.guid, 0)) if self.has_nodes else None
        self._bind(gen, "select", None, None, None)
        if not is_frond:
            self._bind(gen, "count", None, None, visible_count)
        self._bind_ranges(gen, start, end)
        if not is_frond:
            self._bind_size(gen, size_source, size)
        self._bind_material_and_mesh(gen, mat_key, mat_ref, mesh_key)
        self.mapped_to[gen.guid] = node_id
        self.expected_leaves += expected_cards
        card_note = ", custom card" if custom else ""
        self.report_notes[gen.guid] = (
            f"frond card along each parent stem ({select}, {count_note}, size 1.0 = full stem length{card_note}, "
            f"material {material['name']})"
            if is_frond else
            f"{fog_node_type} layer ({params['select']}, {count_note}, size from {size_source}{card_note}, "
            f"material {material['name']})"
        )
        mesher_id, mesh_input_id = self._add_leaf_mesher(gen, node_id, fog_node_type, material, mesh_asset if custom
                                                         else None, cross, size_source,
                                                         bend_along_stem=is_frond)
        self.wire_records.append({
            "kind": "foliage", "skeleton_from": "radius", "placement_id": node_id, "placement_type": fog_node_type,
            "mesher_id": mesher_id, "material_id": material["node_id"], "mesh_input_id": mesh_input_id,
            "out_mesh": mesher_id,
        })

    def _add_leaf_mesher(self, gen: SpmGenerator, placement_id: str, placement_type: str, material: dict,
                         mesh_asset: SpmMesh | None, cross: bool, size_source: str,
                         bend_along_stem: bool = False) -> tuple:
        self.leaf_mesher_count += 1
        if self.leaf_mesher_count == 1:
            mesher_id = self._claim_id("foliage", "foliage")
        else:
            mesher_id = _unique_id(f"foliage_{_slug(placement_id, 'layer')}", self.used_ids)
        custom = mesh_asset is not None and self.mesh_records.get(mesh_asset.id, {}).get("obj") is not None
        card = "custom" if custom else ("cross" if cross else "quad")
        params = dict(mesh_name=_slug(gen.name, "leaves" if placement_type == "leaves" else "fronds"), card=card,
                      pivot="base", normals="flat" if custom else "crown")
        if bend_along_stem:
            params["bend_along_stem"] = True
        self._add_node(_make_node(mesher_id, "leaf_mesher", **params))
        mesh_input_id = self._mesh_input_for(mesh_asset) if custom else None
        return mesher_id, mesh_input_id

    # ---- fins / decals / mesh detail / cap / knots -----------------------------------------------------------

    def _map_fin(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            self.skipped_reasons[gen.guid] = "no mapped skeleton ancestor"
            self.report_notes[gen.guid] = "skipped: no mapped skeleton ancestor"
            return
        anc_level = int(self.mapped_branch[anc_guid]["skel_level"])
        count, count_note, skip = self._count_from_nodes(gen, anc_level, 12, 500, "fin", zero_is_skip=True)
        if skip is not None:
            self.skipped_reasons[gen.guid] = skip
            self.report_notes[gen.guid] = f"skipped: {skip}"
            return
        start, end = self._range_params(gen, 0.05, 0.95)
        size, size_var, size_source = _leaf_size(gen, "Fins:Size", self.scale)
        mat_key, mat_ref = self._material_ref(gen)
        material = self._ensure_material(mat_ref, "leaf", gen)
        mesh_asset, mesh_key, mesh_note = self._resolve_mesh_asset(gen, mat_key, mat_ref)
        geom = self._mesh_geometry(mesh_asset) if mesh_asset is not None and mesh_asset.embedded else None
        custom = bool(self.out_dir is not None and mesh_asset is not None and mesh_asset.embedded and geom is not None
                      and self.mesh_records.get(mesh_asset.id, {}).get("obj"))
        if mesh_asset is not None and mesh_asset.embedded and not custom:
            if self.out_dir is None:
                self._approx("embedded card meshes are not written without out_dir; card layers use quads")
            else:
                self._approx(f"{gen.name}: embedded mesh {mesh_asset.name} could not be written; using quads")
        select = self._select(gen, anc_level)
        node_id = _unique_id(_slug(gen.name, "fins"), self.used_ids)
        params = dict(select=select, count=int(count), range_start=start, range_end=end,
                      size=_varying(size, size_var, 0.005, 10.0, 4), angle=45.0, atlas_variants=[1.0])
        self._add_node(_make_node(node_id, "fins", **params))
        self.foliage_placement_ids.append(node_id)
        self.mapped_to[gen.guid] = node_id
        self.expected_leaves += int(count) * int(self.expected_by_level.get(anc_level, 0))
        self.report_notes[gen.guid] = (f"fins layer ({select}, {count_note}, size from {size_source}, "
                                       f"material {material['name']})")
        self.mapped_props[gen.guid] = {k: v for k, v in {
            "select": "parent generator", "count": "cached Nodes" if self.has_nodes else "default",
            "range_start": "Generation:First", "range_end": "Generation:Last", "size": size_source,
            "material": mat_key, "mesh": mesh_key,
        }.items() if v is not None}
        self._bind(gen, "select", None, None, None)
        self._bind(gen, "count", None, None, int(self.model.instances.get(gen.guid, 0)) if self.has_nodes else None)
        self._bind_ranges(gen, start, end)
        self._bind_size(gen, size_source, size)
        self._bind_material_and_mesh(gen, mat_key, mat_ref, mesh_key)
        mesher_id, mesh_input_id = self._add_leaf_mesher(gen, node_id, "fins", material,
                                                         mesh_asset if custom else None, False, size_source)
        self.wire_records.append({
            "kind": "foliage", "skeleton_from": "radius", "placement_id": node_id, "placement_type": "fins",
            "mesher_id": mesher_id, "material_id": material["node_id"], "mesh_input_id": mesh_input_id,
            "out_mesh": mesher_id,
        })

    def _map_decal(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            self.skipped_reasons[gen.guid] = "no mapped skeleton ancestor"
            self.report_notes[gen.guid] = "skipped: no mapped skeleton ancestor"
            return
        anc_level = int(self.mapped_branch[anc_guid]["skel_level"])
        count, count_note, skip = self._count_from_nodes(gen, anc_level, 6, 500, "decal", zero_is_skip=True)
        if skip is not None:
            self.skipped_reasons[gen.guid] = skip
            self.report_notes[gen.guid] = f"skipped: {skip}"
            return
        start, end = self._range_params(gen, 0.05, 0.95)
        size, size_var, size_source = self._mesh_size(gen, 0.3)
        mat_key, mat_ref = self._material_ref(gen)
        material = self._ensure_material(mat_ref, "leaf", gen)
        mesh_asset, mesh_key, mesh_note = self._resolve_mesh_asset(gen, mat_key, mat_ref)
        geom = self._mesh_geometry(mesh_asset) if mesh_asset is not None and mesh_asset.embedded else None
        custom = bool(self.out_dir is not None and mesh_asset is not None and mesh_asset.embedded and geom is not None
                      and self.mesh_records.get(mesh_asset.id, {}).get("obj"))
        if mesh_asset is not None and mesh_asset.embedded and not custom:
            if self.out_dir is None:
                self._approx("embedded card meshes are not written without out_dir; card layers use quads")
            else:
                self._approx(f"{gen.name}: embedded mesh {mesh_asset.name} could not be written; using quads")
        elif mesh_asset is not None and mesh_asset.filename and not mesh_asset.embedded:
            self._approx(f"{gen.name}: mesh asset {mesh_asset.name} is an external file "
                         f"({mesh_asset.filename}); using quad cards")
        select = self._select(gen, anc_level)
        node_id = _unique_id(_slug(gen.name, "decals"), self.used_ids)
        params = dict(select=select, count=int(count), range_start=start, range_end=end,
                      size=_varying(size, size_var, 0.005, 10.0, 4), tilt=0.0, atlas_variants=[1.0])
        self._add_node(_make_node(node_id, "decals", **params))
        self.foliage_placement_ids.append(node_id)
        self.mapped_to[gen.guid] = node_id
        self.expected_leaves += int(count) * int(self.expected_by_level.get(anc_level, 0))
        self.report_notes[gen.guid] = (f"decals layer ({select}, {count_note}, size from {size_source}, "
                                       f"material {material['name']})")
        self.mapped_props[gen.guid] = {k: v for k, v in {
            "select": "parent generator", "count": "cached Nodes" if self.has_nodes else "default",
            "range_start": "Generation:First", "range_end": "Generation:Last", "size": size_source,
            "material": mat_key, "mesh": mesh_key,
        }.items() if v is not None}
        self._bind(gen, "select", None, None, None)
        self._bind(gen, "count", None, None, int(self.model.instances.get(gen.guid, 0)) if self.has_nodes else None)
        self._bind_ranges(gen, start, end)
        self._bind_size(gen, size_source, size)
        self._bind_material_and_mesh(gen, mat_key, mat_ref, mesh_key)
        mesher_id, mesh_input_id = self._add_leaf_mesher(gen, node_id, "decals", material,
                                                         mesh_asset if custom else None, False, size_source)
        self.wire_records.append({
            "kind": "foliage", "skeleton_from": "radius", "placement_id": node_id, "placement_type": "decals",
            "mesher_id": mesher_id, "material_id": material["node_id"], "mesh_input_id": mesh_input_id,
            "out_mesh": mesher_id,
        })

    def _map_mesh_detail(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            self.skipped_reasons[gen.guid] = "no mapped skeleton ancestor"
            self.report_notes[gen.guid] = "skipped: no mapped skeleton ancestor"
            return
        anc_level = int(self.mapped_branch[anc_guid]["skel_level"])
        count, count_note, skip = self._count_from_nodes(gen, anc_level, 8, 500, "detail", zero_is_skip=True)
        if skip is not None:
            self.skipped_reasons[gen.guid] = skip
            self.report_notes[gen.guid] = f"skipped: {skip}"
            return
        mat_key, mat_ref = self._material_ref(gen)
        mesh_asset, mesh_key, mesh_note = self._resolve_mesh_asset(gen, mat_key, mat_ref)
        if mesh_asset is None:
            reason = mesh_note or "no mesh asset"
            self.skipped_reasons[gen.guid] = reason
            self.report_notes[gen.guid] = f"skipped: {reason}"
            return
        if not mesh_asset.embedded:
            reason = "external mesh file"
            self.skipped_reasons[gen.guid] = reason
            self.report_notes[gen.guid] = f"skipped: {reason}"
            return
        geom = self._mesh_geometry(mesh_asset)
        if geom is None:
            reason = "embedded mesh could not be decoded"
            self.skipped_reasons[gen.guid] = reason
            self.report_notes[gen.guid] = f"skipped: {reason}"
            return
        start, end = self._range_params(gen, 0.05, 0.95)
        size, size_var, size_source = self._mesh_size(gen, None)
        if size_source == "default":
            size, size_var, size_source = _leaf_size(gen, "Leaves:Size", self.scale)
        material = self._ensure_material(mat_ref, "leaf", gen)
        custom = bool(self.out_dir is not None and self.mesh_records.get(mesh_asset.id, {}).get("obj"))
        if self.out_dir is None:
            self._approx("embedded card meshes are not written without out_dir; card layers use quads")
        select = self._select(gen, anc_level)
        node_id = _unique_id(_slug(gen.name, "leaves"), self.used_ids)
        params = dict(select=select, source_node=str(self.mapped_branch[anc_guid]["node_id"]), placement="random",
                      count=int(count), range_start=start, range_end=end,
                      size=_varying(size, size_var, 0.005, 10.0, 4),
                      angle=90.0, orientation="face_out", tilt=0.0, tip_cluster=0, atlas_variants=[1.0])
        self._add_node(_make_node(node_id, "leaves", **params))
        self.foliage_placement_ids.append(node_id)
        self.mapped_to[gen.guid] = node_id
        self.expected_leaves += int(count) * int(self.expected_by_level.get(anc_level, 0))
        self._approx(f"{gen.name}: MeshDetail approximated as leaf cards using mesh {mesh_asset.name}")
        self.report_notes[gen.guid] = (f"mesh detail approximated as leaf cards ({select}, {count_note}, "
                                       f"size from {size_source}, material {material['name']})")
        self.mapped_props[gen.guid] = {k: v for k, v in {
            "select": "parent generator", "count": "cached Nodes" if self.has_nodes else "default",
            "range_start": "Generation:First", "range_end": "Generation:Last", "size": size_source,
            "material": mat_key, "mesh": mesh_key,
        }.items() if v is not None}
        self._bind(gen, "select", None, None, None)
        self._bind(gen, "count", None, None, int(self.model.instances.get(gen.guid, 0)) if self.has_nodes else None)
        self._bind_ranges(gen, start, end)
        self._bind_size(gen, size_source, size)
        self._bind_material_and_mesh(gen, mat_key, mat_ref, mesh_key)
        mesher_id, mesh_input_id = self._add_leaf_mesher(gen, node_id, "leaves", material,
                                                         mesh_asset if custom else None, False, size_source)
        self.wire_records.append({
            "kind": "foliage", "skeleton_from": "radius", "placement_id": node_id, "placement_type": "leaves",
            "mesher_id": mesher_id, "material_id": material["node_id"], "mesh_input_id": mesh_input_id,
            "out_mesh": mesher_id,
        })

    def _mesh_size(self, gen: SpmGenerator, default: float | None):
        """Card size from Mesh:Scale:Absolute (feet -> meters) or a heuristic fallback."""
        raw = scalar(gen, "Mesh:Scale:Absolute", None)
        var = _variance(gen, "Mesh:Scale:Absolute")
        if raw is not None and raw > 0 and math.isfinite(raw):
            size = _clamp(raw * self.scale, 0.01, 5.0)
            variance = _clamp(var * self.scale, 0.0, 2.5) if var > 0 else 0.0
            return _r(size, 4), _r(variance, 4), "Mesh:Scale:Absolute"
        if default is not None:
            return default, 0.0, "default"
        return 0.35, 0.0, "default"

    def _map_cap(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            self.skipped_reasons[gen.guid] = "no mapped skeleton ancestor"
            self.report_notes[gen.guid] = "skipped: no mapped skeleton ancestor"
            return
        if self.has_nodes and int(self.model.instances.get(gen.guid, 0)) <= 0:
            self.skipped_reasons[gen.guid] = "no visible instances in file"
            self.report_notes[gen.guid] = "skipped: no visible instances in file"
            return
        anc_level = int(self.mapped_branch[anc_guid]["skel_level"])
        select = self._select(gen, anc_level)
        size_prop = None
        raw_size = scalar(gen, "Cap:Size", None)
        if raw_size is not None and raw_size > 0:
            size_prop = "Cap:Size"
        elif prop(gen, "Cap:Scale") is not None:
            raw_size = scalar(gen, "Cap:Scale", 1.0)
            size_prop = "Cap:Scale"
        else:
            raw_size = 1.0
        size_unclamped = bool(size_prop and raw_size is not None and 0.05 <= raw_size <= 5.0)
        size = _clamp(raw_size if raw_size is not None else 1.0, 0.05, 5.0)
        height_prop = None
        raw_h = scalar(gen, "Cap:Height", None)
        if raw_h is not None and raw_h >= 0 and prop(gen, "Cap:Height") is not None:
            height = _clamp(raw_h, 0.0, 4.0)
            height_prop = "Cap:Height"
        else:
            height = 0.8
        raw_slope = scalar(gen, "Cap:Slope", None)
        raw_angle = scalar(gen, "Cap:Angle", None)
        slope_prop = None
        slope_raw = None
        if raw_slope is not None and 0.0 <= raw_slope <= 1.0:
            slope = raw_slope
            slope_prop = "Cap:Slope"
            slope_raw = raw_slope
        elif raw_angle is not None:
            slope = _clamp(raw_angle, 0.0, 1.0)
            slope_prop = "Cap:Angle"
            slope_raw = raw_angle
        elif raw_slope is not None:
            slope = _clamp(raw_slope, 0.0, 1.0)
            slope_prop = "Cap:Slope"
            slope_raw = raw_slope
            self._approx(f"{gen.name}: Cap:Slope clamped to 0..1")
        else:
            slope = 0.0
        lip_h_prop = prop(gen, "Cap:Lip:Height")
        lip_t_prop = prop(gen, "Cap:Lip:Thickness")
        lip_h_raw = scalar(gen, "Cap:Lip:Height", 0.0)
        lip_t_raw = scalar(gen, "Cap:Lip:Thickness", 0.0)
        lip_height = _clamp(lip_h_raw or 0.0, 0.0, 2.0)
        lip_thickness = _clamp(lip_t_raw or 0.0, 0.0, 2.0)
        segments_raw = scalar(gen, "Segments:Rings", None)
        segments = int(_clamp(int(round(segments_raw)) if segments_raw is not None else 8, 3, 24))
        # material: own reference, else the parent branch's bark material
        mat_key, mat_ref = self._material_ref(gen)
        if mat_ref is None:
            mat_ref = self.mapped_branch[anc_guid].get("bark_ref")
            mat_key = None
        material = self._ensure_material(mat_ref, "bark", gen)
        node_id = _unique_id(_slug(gen.name, "cap"), self.used_ids)
        params = dict(select=select, size=_r(size, 4), height=_r(height, 4),
                      lip_height=_r(lip_height, 4), lip_thickness=_r(lip_thickness, 4), slope=_r(slope, 4),
                      segments=segments)
        self._add_node(_make_node(node_id, "cap", **params))
        self.mapped_to[gen.guid] = node_id
        self.report_notes[gen.guid] = (f"cap on {select} (size {_r(size, 3)}, slope {_r(slope, 3)}, "
                                       f"material {material['name']})")
        self.mapped_props[gen.guid] = {k: v for k, v in {
            "select": "parent generator", "size": size_prop, "height": height_prop, "slope": slope_prop,
            "lip_height": "Cap:Lip:Height" if lip_h_prop is not None else None,
            "lip_thickness": "Cap:Lip:Thickness" if lip_t_prop is not None else None,
            "segments": "Segments:Rings" if segments_raw is not None else None, "material": mat_key,
        }.items() if v is not None}
        self._bind(gen, "select", None, None, None)
        self._bind(gen, "size", size_prop,
                   _inv("mul", 1.0) if size_unclamped else None,
                   _prop_was(gen, size_prop) if size_prop else None)
        self._bind(gen, "height", height_prop,
                   _inv("mul", 1.0) if (height_prop and 0.0 <= raw_h <= 4.0) else None,
                   _prop_was(gen, "Cap:Height"))
        self._bind(gen, "slope", slope_prop,
                   _inv("mul", 1.0) if (slope_prop and slope_raw is not None and 0.0 <= slope_raw <= 1.0
                                        and abs(slope - slope_raw) < 1e-6) else None,
                   _prop_was(gen, slope_prop) if slope_prop else None)
        self._bind(gen, "lip_height", "Cap:Lip:Height" if lip_h_prop is not None else None,
                   _inv("mul", 1.0) if (lip_h_prop is not None and 0.0 <= (lip_h_raw or 0.0) <= 2.0) else None,
                   _prop_was(gen, "Cap:Lip:Height"))
        self._bind(gen, "lip_thickness", "Cap:Lip:Thickness" if lip_t_prop is not None else None,
                   _inv("mul", 1.0) if (lip_t_prop is not None and 0.0 <= (lip_t_raw or 0.0) <= 2.0) else None,
                   _prop_was(gen, "Cap:Lip:Thickness"))
        self._bind(gen, "segments", "Segments:Rings" if segments_raw is not None else None,
                   _inv("mul", 1.0) if (segments_raw is not None and 3.0 <= segments_raw <= 24.0) else None,
                   _prop_was(gen, "Segments:Rings"))
        self._bind(gen, "material", mat_key, None, _prop_was(gen, mat_key) if mat_key else None)
        self.wire_records.append({
            "kind": "mesh", "skeleton_from": "radius", "node_id": node_id, "material_id": material["node_id"],
            "out_mesh": node_id,
        })

    def _map_knot(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            self.skipped_reasons[gen.guid] = "no mapped skeleton ancestor"
            self.report_notes[gen.guid] = "skipped: no mapped skeleton ancestor"
            return
        anc_level = int(self.mapped_branch[anc_guid]["skel_level"])
        select = self._select(gen, anc_level)
        count, count_note, skip = self._count_from_nodes(gen, anc_level, 4, 64, "knot", zero_is_skip=True)
        if skip is not None:
            self.skipped_reasons[gen.guid] = skip
            self.report_notes[gen.guid] = f"skipped: {skip}"
            return
        start, end = self._range_params(gen, 0.15, 0.85)
        size_raw = scalar(gen, "Core:Size %", None)
        core_prop = prop(gen, "Core:Size %")
        if size_raw is None or size_raw <= 0:
            size_raw = 1.0
        size_inv = _inv("mul", 1.0) if (core_prop is not None and 0.1 <= size_raw <= 3.0) else None
        size = _clamp(size_raw, 0.1, 3.0)
        outer = scalar(gen, "Outer:Size", None)
        if outer is not None and outer > 0 and prop(gen, "Outer:Size") is not None:
            height = _clamp(outer, 0.1, 3.0)
            height_prop = "Outer:Size"
        else:
            height = 0.7
            height_prop = None
        mat_key, mat_ref = self._material_ref(gen)
        if mat_ref is None:
            mat_ref = self.mapped_branch[anc_guid].get("bark_ref")
            mat_key = None
        material = self._ensure_material(mat_ref, "bark", gen)
        node_id = _unique_id(_slug(gen.name, "knots"), self.used_ids)
        params = dict(select=select, count=int(count), range_start=start, range_end=end,
                      size=_r(size, 4), height=_r(height, 4), segments=8)
        self._add_node(_make_node(node_id, "knots", **params))
        self.mapped_to[gen.guid] = node_id
        self.report_notes[gen.guid] = (f"knots on {select} ({count_note}, size {_r(size, 3)}, "
                                       f"material {material['name']})")
        self.mapped_props[gen.guid] = {k: v for k, v in {
            "select": "parent generator", "count": "cached Nodes" if self.has_nodes else "default",
            "range_start": "Generation:First", "range_end": "Generation:Last",
            "size": "Core:Size %" if core_prop is not None else None,
            "height": height_prop, "material": mat_key,
        }.items() if v is not None}
        self._bind(gen, "select", None, None, None)
        self._bind(gen, "count", None, None, int(self.model.instances.get(gen.guid, 0)) if self.has_nodes else None)
        self._bind_ranges(gen, start, end)
        self._bind(gen, "size", "Core:Size %" if core_prop is not None else None, size_inv,
                   _prop_was(gen, "Core:Size %"))
        self._bind(gen, "height", height_prop,
                   _inv("mul", 1.0) if (height_prop and 0.1 <= outer <= 3.0) else None,
                   _prop_was(gen, "Outer:Size"))
        self._bind(gen, "material", mat_key, None, _prop_was(gen, mat_key) if mat_key else None)
        self.wire_records.append({
            "kind": "mesh", "skeleton_from": "radius", "node_id": node_id, "material_id": material["node_id"],
            "out_mesh": node_id,
        })

    # ---- report / document -----------------------------------------------------------------------------------

    def _map_remaining(self) -> None:
        for gen in self.gens:
            if gen.guid == (self.tree_guid or ""):
                continue
            if gen.guid == (self.trunk_gen.guid if self.trunk_gen is not None else ""):
                continue
            if gen.guid in self.mapped_branch or gen.guid in self.mapped_to or gen.guid in self.skipped_reasons:
                continue
            nt = _norm_type(gen.type)
            if nt in LEAF_TYPES:
                self._map_leaf_generator(gen)
                continue
            if nt == "cap":
                self._map_cap(gen)
                continue
            if nt == "knot":
                self._map_knot(gen)
                continue
            if nt == "fin":
                self._map_fin(gen)
                continue
            if nt == "decal":
                self._map_decal(gen)
                continue
            if nt in ("meshdetail", "mesh detail"):
                self._map_mesh_detail(gen)
                continue
            helper = _norm_tag(gen.type).replace("-", "")
            if helper in HELPER_REASONS:
                reason = HELPER_REASONS[helper]
                self.skipped_reasons[gen.guid] = reason
                self.report_notes[gen.guid] = f"skipped: {reason}"
                continue
            reason = "generator type not supported yet"
            self.skipped_reasons[gen.guid] = reason
            self.report_notes[gen.guid] = f"skipped: {reason}"

    def _wire_edges(self) -> None:
        edges: list = []
        prev = "trunk"
        for bid in self.branch_ids:
            edges.append({"from": f"{prev}.skeleton", "to": f"{bid}.parent"})
            prev = bid
        edges.append({"from": f"{prev}.skeleton", "to": "radius.skeleton"})
        for rec in self.wire_records:
            kind = rec["kind"]
            if kind == "bark":
                edges.append({"from": f"{rec['skeleton_from']}.skeleton", "to": f"{rec['node_id']}.skeleton"})
                edges.append({"from": f"{rec['material_id']}.material", "to": f"{rec['node_id']}.material"})
            elif kind == "mesh":
                edges.append({"from": f"{rec['skeleton_from']}.skeleton", "to": f"{rec['node_id']}.skeleton"})
                edges.append({"from": f"{rec['material_id']}.material", "to": f"{rec['node_id']}.material"})
            else:
                edges.append({"from": f"{rec['skeleton_from']}.skeleton",
                              "to": f"{rec['placement_id']}.skeleton"})
                edges.append({"from": f"{rec['placement_id']}.foliage", "to": f"{rec['mesher_id']}.foliage"})
                edges.append({"from": f"{rec['material_id']}.material", "to": f"{rec['mesher_id']}.material"})
                if rec.get("mesh_input_id"):
                    edges.append({"from": f"{rec['mesh_input_id']}.mesh",
                                  "to": f"{rec['mesher_id']}.custom_card"})
            edges.append({"from": f"{rec['out_mesh']}.mesh", "to": "out.meshes"})
        self.edges = edges

    def _species(self) -> str:
        info = self.model.tree_info
        lowered = {str(k).lower(): str(v).strip() for k, v in info.items()}
        for key in ("species", "scientificnames", "scientificname", "names", "name"):
            val = lowered.get(key)
            if val:
                return val
        return "tree"

    def _build_report(self) -> dict:
        gens = self.gens
        skipped_report = [{"name": g.name, "type": g.type, "reason": self.skipped_reasons[g.guid]}
                          for g in gens if g.guid in self.skipped_reasons]
        report_generators = []
        unsupported = []
        for gen in gens:
            mapped = self.mapped_to.get(gen.guid)
            if gen is self.tree_gen:
                note = "root generator (global settings; not a stem)"
                mapped = None
            elif gen.guid in self.skipped_reasons:
                note = self.report_notes.get(gen.guid, f"skipped: {self.skipped_reasons[gen.guid]}")
            elif mapped is not None:
                note = self.report_notes.get(gen.guid, gen.type)
            else:
                reason = self.skipped_reasons.get(gen.guid, "unmapped")
                self.skipped_reasons[gen.guid] = reason
                mapped = None
                note = f"skipped: {reason}"
                skipped_report.append({"name": gen.name, "type": gen.type, "reason": reason})
                unsupported.append(f"{gen.name} ({gen.type})")
            report_generators.append({
                "name": gen.name,
                "type": gen.type,
                "instances": int(self.model.instances.get(gen.guid, 0)),
                "mapped_to": mapped,
                "note": note,
            })
        if unsupported:
            self._approx("unsupported generators skipped: " + ", ".join(dict.fromkeys(unsupported)))
        helper_names = [f"{g.name} ({g.type})" for g in gens
                        if self.skipped_reasons.get(g.guid) in
                        (list(HELPER_REASONS.values()) + ["zone region (placement helper)"])]
        if helper_names:
            self._approx("SpeedTree workflow helpers (not geometry) skipped: " + ", ".join(dict.fromkeys(helper_names)))
        tex_copied = sum(1 for t in self.texture_records if t["copied"])
        meshes_written = sum(1 for m in self.mesh_records.values() if m["obj"])
        report = {
            "format": "speedtree",
            "file": self.basename,
            "version": self.model.version_string or self.model.version,
            "generators": report_generators,
            "skipped": skipped_report,
            "warnings": self.warnings,
            "approximations": self.approximations,
            "materials": [{
                "id": rec["ref_id"],
                "name": rec["name"],
                "node": rec["node_id"],
                "group": bool(rec["view"]["group"]) if rec["view"] else False,
                "source_ids": list(rec["member_ids"]),
                "double_sided": bool(rec["node"]["params"].get("double_sided")),
                "alpha_mode": rec["node"]["params"].get("alpha_mode"),
                "textures": dict(rec["textures"]),
            } for rec in self.material_records],
            "textures": list(self.texture_records),
            "meshes": [dict(entry) for entry in self.mesh_records.values()],
            "settings": {
                "title": self.model.title,
                "tree_info": dict(self.model.tree_info),
                "bounds": self.model.bounds,
                "triangles": self.model.triangles,
            },
            "stats": {
                "stems": int(self.total_expected_stems),
                "leaves": int(self.expected_leaves),
                "nodes_created": len(self.nodes),
                "materials": len(self.material_records),
                "textures": len(self.texture_records),
                "textures_copied": tex_copied,
                "meshes": len(self.mesh_records),
                "meshes_written": meshes_written,
            },
        }
        return report

    def run(self) -> tuple[dict, dict]:
        from .project import new_document

        self._build_skeleton()
        self._resolve_bark_refs()
        self._build_bark_meshers()
        self._prepare_mesh_assets()
        self._map_remaining()

        out_id = self._claim_id("out", "out")
        out_params = dict(name=self.slug_name, species=self._species(), wind_data=True, collision=True)
        self._add_node(_make_node(out_id, "tree_output", **out_params))
        self._wire_edges()

        # deterministic layout: placement/skeleton row 0, materials/meshers/output row 1
        placement_ids = [n["id"] for n in self.nodes
                         if n["type"] in ("trunk", "branches", "radius_rule", "leaves", "fronds", "fins",
                                          "decals")]
        other_ids = [n["id"] for n in self.nodes if n["id"] not in placement_ids]
        positions: dict = {}
        for i, nid in enumerate(placement_ids):
            positions[nid] = [i * 205, 0]
        for i, nid in enumerate(other_ids):
            positions[nid] = [i * 205, 190]
        editor = {"positions": positions, "viewport": {"x": 40, "y": 60, "zoom": 0.75}}
        doc = new_document(str(self.name), int(self.seed), self.nodes, self.edges, editor)

        spm_generators = {}
        for gen in self.gens:
            node_id = self.mapped_to.get(gen.guid)
            spm_generators[gen.guid] = {
                "type": gen.type,
                "name": gen.name,
                "node": node_id if gen is not self.tree_gen else None,
                "props": {k: v for k, v in self.mapped_props.get(gen.guid, {}).items() if v is not None},
                "bindings": dict(self.bindings.get(gen.guid, {})),
            }
        spm_materials = {mid: self.material_id_to_node[mid] for mid in self.model.materials
                         if mid in self.material_id_to_node}
        tex_copied = sum(1 for t in self.texture_records if t["copied"])
        meshes_written = sum(1 for m in self.mesh_records.values() if m["obj"])
        doc["source"] = {
            "tool": "SpeedTree Modeler",
            "version": self.model.version_string or self.model.version,
            "file": self.basename,
            "generators": len(self.gens),
            "materials": {
                "count": len(self.material_records),
                "names": [rec["name"] for rec in self.material_records],
                "textures": {"referenced": len(self.texture_records), "copied": tex_copied},
                "meshes": {"referenced": len(self.mesh_records), "written": meshes_written},
            },
            "spm": {
                "original": os.path.abspath(self.model.source_path),
                "version": self.model.version_string or self.model.version,
                "scale": self.scale,
                "generators": spm_generators,
                "materials": spm_materials,
            },
        }
        report = self._build_report()
        return doc, report


def _base_approximations() -> list:
    return [
        f"units converted from feet to meters (x{DEFAULT_SCALE:g} by default); the tree is regenerated in "
        "+Y-up space",
        "generation modes, curves and placement are approximated as counts, ranges and simple curves",
        "leaf and fin sizes are converted from feet to meters (clamped to 0.02-3.0 m)",
        "texture brightness/contrast/saturation adjustments are not applied; RGB tints are folded into "
        "base_color_factor; normal maps are assumed OpenGL (+Y up)",
    ]


def _convert_model(model: SpmModel, name: str | None, scale: float, seed: int,
                   out_dir: str | None = None) -> tuple[dict, dict]:
    conv = _Conversion(model, name=name, scale=scale, seed=seed, out_dir=out_dir)
    conv.approximations.extend(_base_approximations())
    if out_dir is None:
        conv.approximations.append(
            "textures and embedded card meshes are not written without out_dir; materials keep factors/settings "
            "and texture paths stay empty")
    else:
        conv.approximations.append(
            f"textures and embedded meshes are copied under {conv.safe_name}_textures/ and {conv.safe_name}_meshes/ "
            "(paths in the document are relative to out_dir)")
    return conv.run()


def convert(path, name: str | None = None, scale: float = DEFAULT_SCALE, seed: int = 1234,
            out_dir: str | None = None) -> tuple[dict, dict]:
    """Convert a SpeedTree ``.spm`` / ``.stt`` file into ``(treegen_document, report)``.

    ``name`` defaults to the file stem. ``scale`` converts SpeedTree units into meters (default 0.3048, feet to
    meters). ``out_dir`` (optional) is the folder the converted project will live in: referenced textures that
    exist on disk are copied under ``<out_dir>/<name>_textures/`` and embedded meshes are written as OBJ under
    ``<out_dir>/<name>_meshes/``, with document params storing paths relative to ``out_dir``. Without ``out_dir``
    the document keeps material factors/settings but no texture or mesh file params. Conversion is deterministic:
    the same file, name, scale, seed and out_dir always give the same document.
    """
    model = path if isinstance(path, SpmModel) else load(path)
    return _convert_model(model, name=name, scale=scale, seed=seed, out_dir=out_dir)
