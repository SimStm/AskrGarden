"""SpeedTree Modeler project importer: read ``.spm`` / ``.stt`` files and convert them to native documents.

File layout: gzip-compressed UTF-8 XML (plain XML is
accepted as a fallback) with a ``<SpeedTree>`` root. ``<Generators>`` holds the generator hierarchy (``<Generator
Type="Branch|Tree|Frond|Leaf Mesh|Cap|...">`` with properties), ``<Links>`` the explicit generator-to-generator
parent links (present in many project files), ``<Nodes>`` the cached generated instances (a node's ``ParentGUID``
points to its parent node, whose ``GeneratorGUID`` identifies the parent generator), ``<Statistics>`` /
``<TreeInfo>`` metadata and ``<Assets>`` materials (``Material_v8`` with ``Map`` texture slots and groups with
``Members``) and meshes (``Mesh`` with external ``Filename`` or an ``EmbeddedData_v7`` block).

The importer is read-only towards the SpeedTree file and approximate: it runs no other program. Generators are mapped
faithfully where the graph has an equivalent node: Branch -> ``trunk`` / ``branches``, leaf-like generators ->
``leaves`` / ``fronds``, Cap -> ``cap``, Knot -> ``knots``, Fin -> ``fins`` + ``leaf_mesher``, Decal -> ``decals`` +
``leaf_mesher``, MeshDetail -> ``leaves`` custom cards, and one ``pbr_material`` per SpeedTree material actually used.
Material maps (Color, Opacity, Normal, Gloss, Specular/Metallic, AO, Height, Subsurface) become PBR texture slots and
factors. When an ``out_dir`` is given, referenced textures that exist on disk are copied under
``<out_dir>/<name>_textures/<material>/`` and embedded meshes are decoded and written as OBJ under
``<out_dir>/<name>_meshes/``; document paths are relative to ``out_dir``. Without ``out_dir`` everything is still
parsed and reported, but texture and mesh params stay empty so the document builds without missing-file warnings.

Embedded mesh format: base64 fields ``Vertices`` (``NumVertices`` * 148 bytes = 37
little-endian float32 per vertex: position = 0:3, normal = 3:6, tangent = 6:9, bitangent = 9:12, uv = 12:14, then
extra shading data) and ``Indices`` (uint32 little-endian, 3 per triangle). Some files lack the last
base64 character of the vertex buffer; the decoder pads to the expected size. The embedded card vertices use x
across, y up from the base, z normal with height about 1, matching ``leaf_mesher`` custom cards; positions are
normalized to height 1 when written to OBJ.

The files are Z-up, with lengths in feet; the default ``scale`` of 0.3048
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

import numpy as np

from . import imageio
from . import spm_draw, spm_fit
from .spine import Bends, Force, cornered, facing, grown, heading, shaken

DEFAULT_SCALE = 0.3048  # feet -> meters
GRAVITY_DEGREES = 1400.0  # bend of a whole stem per unit of gravity; approximate
MAX_BRANCH_STEMS = 4000  # keeps converted graphs interactive to build
SAVED_KNOT_GAP = 0.1  # children closer than this fraction of a stem's reach make one point of its curve
SEASON_TIMES = {"spring": 0.0, "summer": 0.333, "autumn": 0.666, "winter": 1.0}  # the labels of the season slider
SEASON_MAPS = (("base_color", ("Color",), "srgb", "rgba"), ("opacity", ("Opacity",), "linear", "r"),
               ("normal", ("Normal",), "linear", "rgb"), ("translucency", ("SubsurfaceColor",), "srgb", "rgb"))
LEAF_CUT = 0.15  # how full the crowns of imported files look
LEAF_DRAWS = {  # param of the leaves node: the property it comes from, and the sign of the factor between them
    "size": ("Leaves:Size", 1), "angle": ("Local Orientation:Align", -1),
    "to_sky": ("Local Orientation:Sky influence", 1), "sky_fold": ("Local Orientation:Fold", 1),
    "face": ("Local Orientation:Face", 1), "pitch": ("Final Adjustments:Up", 1), "yaw": ("Final Adjustments:Out", 1),
    "spin": ("Final Adjustments:Right", 1), "fold": ("Deformation:Fold", 1), "curl": ("Deformation:Curl", 1),
    "twist": ("Deformation:Twist", 1), "card_width": ("Deformation:Scale:X", 1), "card_length": ("Deformation:Scale:Y", 1),
}
FROND_DRAWS = {"fold": ("Shape:Fold", 1), "roll": ("Shape:Roll", 1), "width": ("Shape:Scale:Width", 1),
               "curl": ("Shape:Curl", 1), "hang": ("Shape:Gravity", 1)}
SAVED_KNOT_ERROR = 0.004  # a stem's saved points stay this close to its curve, as a fraction of its length
PARENT_RADIUS = 0.85  # how much of its parent's radius there a stem of 100 % gets
FORCE_KINDS = {0: "direction", 1: "magnet", 2: "gnarl", 4: "curl", 5: "planar"}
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
_NUM = r"\s*([-+]?[\d.]+(?:[eE][-+]?\d+)?)"
_POSITION_RE = re.compile(rf"\(X:{_NUM},\s*Y:{_NUM},\s*Z:{_NUM}\s*\)")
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
    more_cutouts: list = field(default_factory=list)  # ids of the other shapes cut out of the same picture
    back_material_id: str = "-1"
    atlas: str = "0"
    atlas_name: str = ""
    variations: dict = field(default_factory=dict)
    variation_amount: float = 0.0
    unwrap_scale: float = 1.0
    season_curve: list = field(default_factory=list)  # weight over the year (0-1)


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
    ranges: list = field(default_factory=list)  # part of the parent it fills, the same of its parent, ... (first, last)


@dataclass
class SpmNode:
    guid: str
    generator_guid: str
    parent_guid: str | None
    type: str
    name: str
    hidden: bool
    position: tuple | None = None  # attachment point in SpeedTree units (Z up), parsed from the cached name
    skinned: bool = True  # the instance carries geometry (m_bHasSkin)
    alive: bool = True  # placed and not deleted, culled or pruned
    anchor: int = -1  # which anchor of the parent's mesh it sits on
    turned: float = 0.0  # turned by hand about its parent, turns
    edits: dict = field(default_factory=dict)  # property -> what was added by hand to this instance only

    @property
    def visible(self) -> bool:
        """The instance is drawn: placed, not hidden and with geometry."""
        return self.alive and self.skinned and not self.hidden


@dataclass
class SpmCamera:
    """The perspective view saved with the project, in SpeedTree units (Z up)."""
    eye: tuple
    pivot: tuple


@dataclass
class SpmForce:
    """A thing in the scene that bends the stems whose generator turns it on. SpeedTree units, Z up."""
    name: str
    kind: int  # 0 direction, 1 magnet, 2 gnarl, 3 twist, 4 curl, 5 planar, 6 mesh
    strength: float
    position: tuple
    axis: tuple  # where its own Z points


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
    camera: SpmCamera | None = None  # the saved perspective view
    thumbnail: bytes | None = None  # the JPEG picture SpeedTree embeds when it saves
    season: float | None = None  # the saved season slider, 0 (spring) to 1 (winter)
    forces: list = field(default_factory=list)  # SpmForce, those switched on
    light: dict | None = None  # the sun and sky of the saved scene
    wind: dict = field(default_factory=dict)  # properties of the first fan
    capsules: list = field(default_factory=list)  # collision capsules: (end, other end, radius) in SpeedTree units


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


def _curve_points(points: list) -> list:
    """The curve through control points ``(x, y, tangent x, tangent y, length)`` as ``[x, y]`` points with straight
    lines between them: each span is a cubic Bezier whose handles are tangent times length."""
    if not points:
        return []
    size = max(max(abs(p[1]) for p in points), 1e-9)
    out = [[points[0][0], points[0][1]]]
    for a, b in zip(points, points[1:]):
        c1 = (a[0] + a[2] * a[4], a[1] + a[3] * a[4])
        c2 = (b[0] - b[2] * b[4], b[1] - b[3] * b[4])
        if a[4] or b[4]:
            line = []
            for i in range(1, 16):
                t = i / 16
                k = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3)
                line.append([sum(q * v for q, v in zip(k, (a[j], c1[j], c2[j], b[j]))) for j in (0, 1)])
            out += _simplified([out[-1]] + line + [[b[0], b[1]]], 0.004 * size)[1:]
        else:
            out.append([b[0], b[1]])
    for i in range(1, len(out)):  # handles may overshoot: x never goes back
        out[i][0] = max(out[i][0], out[i - 1][0])
    return out


def _simplified(line: list, gap: float) -> list:
    """The fewest points of a line that keep it within ``gap`` in y (Douglas-Peucker on y)."""
    if len(line) < 3:
        return line
    (x0, y0), (x1, y1) = line[0], line[-1]
    off = [abs(y - (y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y0)) for x, y in line[1:-1]]
    far = max(range(len(off)), key=off.__getitem__)
    if off[far] <= gap:
        return [line[0], line[-1]]
    return _simplified(line[:far + 2], gap)[:-1] + _simplified(line[far + 1:], gap)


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
        handle = [_parse_float_text(cp.findtext(k), 0.0) for k in ("TangentX", "TangentY", "Length")]
        if math.isfinite(x) and math.isfinite(y):
            pts.append([x, y] + [h if math.isfinite(h) else 0.0 for h in handle])
    return _curve_points(pts)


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
    variance = swing = 0.0
    if var_text not in (None, ""):
        try:
            v = float(var_text)
            if math.isfinite(v):
                variance, swing = abs(v), v  # even on both sides: the sign only turns the drawn numbers around
        except ValueError:
            pass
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
    return {"value": value, "variance": variance, "swing": swing, "profile": _parse_points(profile_elem), "compound": compound,
            "text": text, "enabled": _parse_bool(pr.findtext("Enabled") or "true"),
            "bell": _parse_int_text(pr.findtext("Distribution"), 0) == 1,
            "outliers": _clamp(_parse_float_text(pr.findtext("Outliers"), 0.0), 0.0, 1.0),
            "relative": _parse_bool(pr.findtext("Relative") or "true")}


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


def _spread(gen, name: str) -> float:
    """Variance of a property with its sign: below 0 a low number drawn gives the high value."""
    p = prop(gen, name)
    v = p.get("swing", p.get("variance", 0.0)) if isinstance(p, dict) else 0.0
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else 0.0


def _variance(gen, name: str) -> float:
    return abs(_spread(gen, name))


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
            more_cutouts=[m.attrib["ID"].strip() for m in item.iterfind("SupplementalCutoutMeshIDs/CutoutMesh") if m.get("ID")],
            back_material_id=_child_text(item, "BackMaterialID") or "-1",
            atlas=_child_text(item, "Atlas") or "0",
            atlas_name=_child_text(item, "AtlasName") or "",
            variations=variations,
            variation_amount=_elem_float(item, "VariationAmount", 0.0),
            unwrap_scale=_elem_float(item, "UnwrapScale", 1.0),
            season_curve=_parse_points(item.find("SeasonCurve")),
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


def _facing(props: dict) -> np.ndarray:
    """Where the Z axis of an object of the scene points, from its saved rotation."""
    def number(name, default=0.0):
        v = scalar(props, name, default)
        return default if v is None else v

    a = np.array([number(f"Transform:Rotation:Axis {k}", float(k == "Z")) for k in "XYZ"])
    size, turn = float(np.linalg.norm(a)), math.radians(number("Transform:Rotation:Angle"))
    a, z = (a / size if size > 0 else np.array([0.0, 0.0, 1.0])), np.array([0.0, 0.0, 1.0])
    return z * math.cos(turn) + np.cross(a, z) * math.sin(turn) + a * (a @ z) * (1 - math.cos(turn))


def _parse_light(root: ET.Element) -> dict | None:
    """The sun and sky the tree was saved with: angles as in our preview (0 = +Z, 90 = +X), sRGB colours 0-1."""
    elem = root.find(".//Light")
    props = _parse_properties(elem.find("Properties")) if elem is not None else {}
    if int(scalar(props, "Light:Type", 0) or 0) != 1:  # 1: a sun; lamps have a place, not a direction
        return None

    # as written: a colour such as 1e203040 would read as a number
    written = {_child_text(p, "Name"): (p.findtext("Value") or "").strip() for p in elem.find("Properties")}

    def colour(name: str) -> list | None:
        text = written.get(name, "")
        if not re.fullmatch(r"[0-9a-fA-F]{8}", text):
            return None
        return [round(int(text[i:i + 2], 16) / 255.0, 4) for i in (6, 4, 2)]  # alpha, blue, green, red

    x, y, z = (float(v) for v in _facing(props))
    out = {"azimuth": round(math.degrees(math.atan2(x, -y)) % 360.0, 2),
           "elevation": round(math.degrees(math.asin(max(-1.0, min(1.0, z)))), 2),
           "color": colour("Environment:Directional:Color"),
           "intensity": float(scalar(props, "Environment:Directional:Intensity", 2.0) or 0.0),
           "sky": colour("Environment:Ambient:Sky"), "horizon": colour("Environment:Ambient:Horizon"),
           "ground": colour("Environment:Ambient:Ground"),
           "ambient": float(scalar(props, "Environment:Ambient:Intensity", 0.75) or 0.0)}
    return None if None in out.values() else out


def _parse_forces(root: ET.Element) -> list:
    out = []
    for elem in root.iterfind("Forces/Force"):
        props = _parse_properties(elem.find("Properties"))
        if props.get("Force:Enabled") is False:
            continue

        def number(name, default=0.0):
            v = scalar(props, name, default)
            return default if v is None else v

        out.append(SpmForce(_child_text(elem, "Name"), int(number("Force:Type")), number("Force:Strength", 0.5),
                            tuple(number(f"Transform:Translation:{k}") for k in "XYZ"), tuple(float(v) for v in _facing(props))))
    return out


def _parse_capsules(root: ET.Element) -> list:
    out = []
    for elem in root.iterfind("CoreCollisionObjects/Capsule"):
        ends = [elem.find("Position"), elem.find("Position2")]
        radius = _parse_float_text(_child_text(elem, "Radius"), 0.0)
        if None not in ends and radius > 0:
            out.append((*(tuple(_parse_float_text(e.get(k), 0.0) for k in "XYZ") for e in ends), radius))
    return out


def _parse_position(name: str) -> tuple | None:
    """The attachment point SpeedTree writes in a cached node's name: ``<name>_node_(X:1., Y:2., Z:3.)``."""
    m = _POSITION_RE.search(name)
    if m is None:
        return None
    try:
        p = tuple(float(v) for v in m.groups())
    except ValueError:
        return None
    return p if all(math.isfinite(v) for v in p) else None


def _parse_camera(root: ET.Element) -> SpmCamera | None:
    """The saved perspective camera (the window's ``Camera`` block: a pivot and the offset from it to the eye)."""
    window = root.find("Window")
    cam = None if window is None else window.find(".//Camera")
    if cam is None:
        return None
    vals = [_child_text(cam, f"{k}_{i}") for k in ("m_vecPivot", "m_vecCameraToPivot") for i in range(3)]
    try:
        v = [float(x) for x in vals]
    except ValueError:
        return None
    if not all(math.isfinite(x) for x in v) or not any(v[3:]):
        return None
    return SpmCamera(eye=tuple(v[i] + v[i + 3] for i in range(3)), pivot=tuple(v[:3]))


def _parse_thumbnail(root: ET.Element) -> bytes | None:
    text = "".join((root.findtext("Thumbnail") or "").split())
    if not text:
        return None
    try:
        data = _decode_b64(text)
    except (ValueError, binascii.Error):
        return None
    return data if data[:2] == b"\xff\xd8" else None


def _parse_season(root: ET.Element) -> float | None:
    elem = root.find(".//m_sTimelineData.m_fSeason")
    value = _parse_float_text(elem.text, -1.0) if elem is not None else -1.0
    return value if 0.0 <= value <= 1.0 else None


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
        name = _child_text(nelem, "Name")
        extra = nelem.find("Extra")

        def flag(tag: str, default: bool) -> bool:
            text = "" if extra is None else _child_text(extra, tag)
            return _parse_bool(text) if text else default

        turned, edits = _hand_edits(extra)
        alive = flag("m_bValidPosition", True) and not flag("m_bDeleted", False) and not flag("m_bCulled", False)
        nodes.append(SpmNode(guid=guid, generator_guid=gguid.strip(), parent_guid=pguid.strip() or None,
                             type=ntype, name=name, hidden=hidden, position=_parse_position(name),
                             skinned=flag("m_bHasSkin", True), alive=alive,
                             anchor=_parse_int_text("" if extra is None else _child_text(extra, "m_nAnchorIndex"), -1),
                             turned=turned, edits=edits))
    return nodes


def _hand_edits(extra: ET.Element | None) -> tuple[float, dict]:
    """What was changed by hand on one instance: ``(turns about its parent, {property: offset})``. ``<Edits>`` lists the
    offsets, each written as the whole number with the bits of a 32-bit float; ``<Indices>`` says what each one is for."""
    edits = None if extra is None else extra.find("Edits")
    indices = None if edits is None else extra.find("Indices")
    if indices is None:
        return 0.0, {}
    offsets = []
    for e in edits:
        try:
            v = struct.unpack("<f", struct.pack("<i", int(e.attrib.get("offset", "0"))))[0]
        except (ValueError, struct.error):
            v = 0.0
        offsets.append(v if math.isfinite(v) and abs(v) < 1e6 else 0.0)
    turned, out = 0.0, {}
    for item in indices:
        at = _parse_int_text(item.attrib.get("index", ""), -1)
        if 0 <= at < len(offsets):
            if item.tag == "rotation":
                turned = offsets[at]
            elif item.attrib.get("which_name"):
                out[item.attrib["which_name"]] = offsets[at]
    return turned, out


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
        meshes=_parse_meshes(root), camera=_parse_camera(root), thumbnail=_parse_thumbnail(root),
        season=_parse_season(root), forces=_parse_forces(root),
        light=_parse_light(root), wind=_parse_properties(root.find("Fan/Properties")), capsules=_parse_capsules(root),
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


ANCHOR_BYTES = 40
SPIRAL_DEGREES = 36.0  # turn from one node to the next per unit of Spiral


def mesh_anchors(mesh: SpmMesh) -> list:
    """``(kind, row)`` per anchor of an embedded mesh. The row has three corners of the triangle it sits on, then the
    anchor's place and its tip as parts of the first two corners, and the half of the card it belongs to, 1 or -1 (see
    the ``anchors`` param of leaves)."""
    ed = mesh.embedded_data or {}
    n = int(ed.get("num_anchors") or 0)
    geom = decode_mesh_geometry(mesh) if n > 0 else None
    raw = _decode_b64(ed.get("anchors") or "") if geom is not None else b""
    if geom is None or len(raw) < n * ANCHOR_BYTES - 4:
        return []
    raw = raw.ljust(n * ANCHOR_BYTES, b"\0")
    corners = [i for t in geom["triangles"] for i in t]
    out = []
    for k in range(n):
        first, _, a, b, _, c, d, _, kind, half = struct.unpack_from("<i7f2i", raw, k * ANCHOR_BYTES)
        if 0 <= first <= len(corners) - 3 and all(math.isfinite(v) for v in (a, b, c, d)):
            tri = [v for i in corners[first:first + 3] for v in geom["positions"][i]]
            out.append((kind, tri + [a, b, c, d, 1 if half == 1 else -1]))
    return out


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


def _on_line(path: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Points of a line at fractional point numbers ``at``."""
    k = np.arange(len(path))
    return np.stack([np.interp(at, k, path[:, i]) for i in range(3)], 1)


def _at_part(path: list, part: float) -> np.ndarray:
    """The place at ``part`` (0-1) of the length of a line of points."""
    pts = np.array(path, float)
    gone = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    return np.array([np.interp(part * gone[-1], gone, pts[:, i]) for i in range(3)])


def _at_length(path: np.ndarray, size: float) -> np.ndarray:
    """The place ``size`` along a line of points."""
    gone = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    return np.array([np.interp(size, gone, path[:, i]) for i in range(3)])


def _least_turn(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Matrix of the smallest turn that takes direction ``a`` to ``b``."""
    a, b = a / max(np.linalg.norm(a), 1e-12), b / max(np.linalg.norm(b), 1e-12)
    hinge, c = np.cross(a, b), float(a @ b)
    if c < -0.999999:
        side = np.cross(a, [1.0, 0.0, 0.0] if abs(a[0]) < 0.9 else [0.0, 1.0, 0.0])
        side /= np.linalg.norm(side)
        return 2.0 * np.outer(side, side) - np.eye(3)
    k = np.array([[0.0, -hinge[2], hinge[1]], [hinge[2], 0.0, -hinge[0]], [-hinge[1], hinge[0], 0.0]])
    return np.eye(3) + k + k @ k / (1.0 + c)


def _facing_up(tangent: np.ndarray) -> np.ndarray:
    """The direction square to ``tangent`` that points up; +X on a vertical one."""
    up = np.array([0.0, 1.0, 0.0]) - tangent * tangent[1]
    size = np.linalg.norm(up)
    return up / size if size > 1e-4 else np.array([1.0, 0.0, 0.0])


def _turned(v: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """``v`` carried from tangent ``a`` to tangent ``b``."""
    return _least_turn(a, b) @ v


def _fewer_points(path: np.ndarray, error: float) -> np.ndarray:
    """The line without the points it can lose while staying within ``error``."""
    keep = np.zeros(len(path), bool)
    keep[[0, -1]] = True
    parts = [(0, len(path) - 1)]
    while parts:
        a, b = parts.pop()
        if b - a < 2:
            continue
        leg = path[b] - path[a]
        rel = path[a + 1:b] - path[a]
        f = np.clip(rel @ leg / max(float(leg @ leg), 1e-18), 0.0, 1.0)
        gap = np.linalg.norm(rel - f[:, None] * leg, axis=1)
        k = int(gap.argmax())
        if gap[k] > error:
            keep[a + 1 + k] = True
            parts += [(a, a + 1 + k), (a + 1 + k, b)]
    return path[keep]


def _along_profile(gen: SpmGenerator, name: str, x: np.ndarray) -> np.ndarray:
    """A property's curve along the stem itself at ``x``, 1 without one."""
    p = prop(gen, name)
    pts = sorted((float(a), float(b)) for a, b in (p.get("profile") if isinstance(p, dict) else None) or [])
    return np.interp(x, [a for a, _ in pts], [b for _, b in pts]) if len(pts) > 1 else np.ones_like(x)


def _part_of(path: list, length: float, at) -> float:
    """How far along a line of points ``at`` stands, 0-1 of ``length``."""
    best, gone, out = math.inf, 0.0, 0.0
    for a, b in zip(path, path[1:]):
        d = [q - p for p, q in zip(a, b)]
        size = math.hypot(*d)
        if size < 1e-12:
            continue
        f = _clamp(sum((x - p) * k for x, p, k in zip(at, a, d)) / size ** 2, 0.0, 1.0)
        gap = math.dist(at, [p + k * f for p, k in zip(a, d)])
        if gap < best:
            best, out = gap, gone + size * f
        gone += size
    return _clamp(out / length, 0.0, 1.0) if length > 0 else 0.0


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


def _subsample(points: list, limit: int = 16) -> list:
    pts = [list(p) for p in sorted(points, key=lambda p: p[0])]
    size = max((abs(p[1]) for p in pts), default=0.0)
    gap = 0.002 * size
    out = pts
    while len(out) > limit:
        out, gap = _simplified(pts, gap), gap * 1.5 + 1e-9
    return [tuple(p) for p in out]


def _curves(gen: SpmGenerator, name: str) -> list:
    """The curves that multiply a property by where its node stands: on its parent, then on its grandparent, ..."""
    p = prop(gen, name)
    out = []
    for c in (p.get("compound") if isinstance(p, dict) else None) or []:
        pts = sorted((float(x), float(y)) for x, y in c)
        out.append(pts if len(pts) > 1 else [(0.0, 1.0), (1.0, 1.0)])
    return out


def _picked(shares: list, at: float) -> int:
    """Which of ``shares`` the number ``at`` in 0-1 falls in."""
    at, some = at * sum(shares), [i for i, s in enumerate(shares) if s > 0] or [0]
    for i in some[:-1]:
        if at < shares[i]:
            return i
        at -= shares[i]
    return some[-1]


def _in_range(gen: SpmGenerator, name: str) -> bool:
    """Whether the curves of a property count the place from the first to the last one a generator uses, or else along the
    whole parent."""
    p = prop(gen, name)
    return not isinstance(p, dict) or p.get("relative", True)


def _moved(gen: SpmGenerator) -> float:
    """How much farther along its parent everything stands than its part of the range says."""
    return scalar(gen, "Generation:Shared:Position", 0.0) or 0.0


def _placed_curve(gen: SpmGenerator, step: int, pts: list, height: float = 1.0, inside: bool = True) -> list:
    """Curve number ``step`` of ``_curves`` with its places moved from a part of the range to a part of the stem, when
    they are ``inside`` the range."""
    first, last = gen.ranges[step] if inside and step < len(gen.ranges) else (0.0, 1.0)
    out = [[_r(_clamp(first + (last - first) * x, 0.0, 1.0)), _r(y * height)] for x, y in _subsample(pts)]
    return sorted(out, key=lambda p: p[0])


def _above(gen: SpmGenerator, name: str, skip: int) -> list:
    """The curves of ``_curves`` from ``skip`` on, as ``above``; those that change nothing at the end are left out."""
    up = _curves(gen, name)[skip:]
    while up and all(abs(y - 1.0) < 1e-6 for _, y in up[-1]):
        up.pop()
    return [_placed_curve(gen, skip + i, c, inside=_in_range(gen, name)) for i, c in enumerate(up)]


def _lerp(pts: list, x: float) -> float:
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y1 if x1 <= x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def _profile_mean(gen: SpmGenerator, name: str) -> float:
    """Mean of a property's curve along the stem itself (1 without one)."""
    p = prop(gen, name)
    pts = sorted((float(x), float(y)) for x, y in (p.get("profile") if isinstance(p, dict) else None) or [])
    if len(pts) < 2:
        return 1.0
    return sum(_lerp(pts, i / 32) for i in range(33)) / 33


def _by_position(gen: SpmGenerator, name: str, factor: float, lo: float, hi: float, plus: float = 0.0):
    """``property * factor + plus`` as an AskrGarden value, with its curves by where the part stands on its parent and
    by where that one stands on its own. With ``plus`` only the first curve is kept, the others are averaged. None when
    the file does not have it."""
    raw = scalar(gen, name, None)
    if raw is None:
        return None
    curves, var = _curves(gen, name), _variance(gen, name) * abs(factor)
    flat = not curves or all(abs(y - 1.0) < 1e-3 for _, y in curves[0])
    if plus != 0.0:
        for c in curves[1:]:
            raw *= sum(_lerp(c, i / 32) for i in range(33)) / 33
        if flat:
            return _varying(raw * factor + plus, var, lo, hi)
        curve = _placed_curve(gen, 0, curves[0], raw * factor, _in_range(gen, name))
        return {"curve": [[x, _r(_clamp(y + plus, lo, hi))] for x, y in curve], "domain": "along_parent",
                **({"variance": _r(var)} if var > 0 else {})}
    return _shaped(_varying(raw * factor, var, lo, hi), None if flat else _placed_curve(gen, 0, curves[0], inside=_in_range(gen, name)),
                   "along_parent", _above(gen, name, 1))


def _along_itself(gen: SpmGenerator, name: str, factor: float, lo: float, hi: float):
    """``property * factor`` with the curve along the part itself, and the curves of where it stands under ``above``."""
    raw = scalar(gen, name, None)
    if raw is None:
        return None
    p = prop(gen, name)
    own = sorted((float(x), float(y)) for x, y in (p.get("profile") if isinstance(p, dict) else None) or [])
    flat = len(own) < 2 or all(abs(y - 1.0) < 1e-3 for _, y in own)
    return _shaped(_varying(raw * factor, _variance(gen, name) * abs(factor), lo, hi),
                   None if flat else [[_r(_clamp(x, 0.0, 1.0)), _r(y)] for x, y in _subsample(own)], "along_stem",
                   _above(gen, name, 0))


def _shaped(out, curve: list | None, domain: str, above: list):
    """A constant or value with variance, multiplied by its curves."""
    if curve is None and not above:
        return out
    out = dict(out) if isinstance(out, dict) else {"value": out}
    if curve is not None:
        out.update(curve=curve, domain=domain)
    if above:
        out["above"] = above
    if out.get("variance") and (above or domain == "along_parent"):
        out["even"] = True
    return out


def _scaled(value, factor: float):
    """An AskrGarden value times ``factor``."""
    if abs(factor - 1.0) < 1e-9:
        return value
    if not isinstance(value, dict):
        return _r(value * factor)
    out = dict(value)
    for k in ("value", "variance"):
        if k in out:
            out[k] = _r(out[k] * factor)
    if "curve" in out and "value" not in out:
        out["curve"] = [[x, _r(y * factor)] for x, y in out["curve"]]
    return out


def _plain(gen: SpmGenerator, name: str, value) -> bool:
    """Whether ``value`` from ``_by_position`` is the file's number times a factor, so an edit can be written back."""
    return value is not None and not (isinstance(value, dict) and "curve" in value) and all(
        abs(y - 1.0) < 1e-6 for c in _curves(gen, name) for _, y in c)


def _radius_profile(gen: SpmGenerator) -> list:
    """The curve of a stem's radius along it."""
    p = prop(gen, "Skin:Radius:Absolute")
    pts = _nonflat_profile(p.get("profile") if isinstance(p, dict) else None)
    return [[_r(_clamp(x, 0.0, 1.0)), _r(_clamp(y, 0.0, 10.0))] for x, y in _subsample(pts or [], 20)]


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


def _length_params(gen: SpmGenerator, scale: float) -> tuple:
    """``(length, length_of_parent)`` of a branch generator; both add up."""
    fixed = scalar(gen, "Spine:Length:Absolute", 0.0) or 0.0
    part = scalar(gen, "Spine:Length:+ % of parent", None)
    length = _by_position(gen, "Spine:Length:Absolute", scale, 0.0, 60.0) if fixed > 0 else 0
    if part is not None and part > 0:
        return length, _by_position(gen, "Spine:Length:+ % of parent", 1.0, 0.0, 3.0)
    return length, 0.0 if part is not None and fixed > 0 else 0.35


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


_LUMA = np.array([0.299, 0.587, 0.114], np.float32)


def _is_adjusted(mp: SpmMap) -> bool:
    return bool(any(abs(v) > 1e-3 for v in (mp.brightness, mp.contrast, mp.saturation, mp.tex_min, mp.tex_max - 1.0,
                                            *mp.tint)) or any(mp.invert_rgb))


def adjust_map(img: np.ndarray, mp: SpmMap) -> np.ndarray:
    """Pixels of a texture (0-1, h x w x channels) after the sliders of its map; alpha is kept.

    On the stored values (no linear conversion): invert, brightness (added),
    contrast (around 0.5: four times stronger above zero than below), saturation, a tint that keeps the average, then
    the output range. The result is cut only at the end; the range also cuts what is below its minimum.
    """
    grey = img.shape[2] < 3
    x = (np.repeat(img[..., :1], 3, axis=2) if grey else img[..., :3]).astype(np.float32)
    for c in range(3):
        if mp.invert != mp.invert_rgb[c]:
            x[..., c] = 1.0 - x[..., c]
    slope = 1.0 + (4.0 if mp.contrast > 0 else 1.0) * mp.contrast
    x = (x + mp.brightness - 0.5) * slope + 0.5
    if mp.saturation:
        x = (x @ _LUMA)[..., None] * -mp.saturation + x * (1.0 + mp.saturation)
    tint = np.array(mp.tint, np.float32)
    x += 1.5 * tint - 0.5 * tint.sum()
    x = np.clip(mp.tex_min + (mp.tex_max - mp.tex_min) * np.maximum(x, 0.0), 0.0, 1.0)
    if grey and np.ptp(x, axis=2).max(initial=0.0) < 1e-4:
        x = x[..., :1]
    return np.concatenate([x, img[..., -1:]], axis=2) if img.shape[2] in (2, 4) else x


class _Place(list):
    """Where an instance stands, see ``_Conversion._where``. ``whole``: the same as parts of the whole parents."""

    def __init__(self, inside: list, whole: list):
        super().__init__(inside)
        self.whole = whole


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
        self.leaf_rows: dict = {}  # leaf generator guid -> its nodes: id, instance guid -> row, anchors by kind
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

    def _bindings_of(self, guid: str, params: dict) -> dict:
        """Bindings of a generator. A value with a curve keeps the amount it came with, to write an edit back."""
        out = {}
        for name, b in self.bindings.get(guid, {}).items():
            value = params.get(name)
            if (isinstance(value, dict) and value.get("curve") and value.get("value") and b["prop"] and b["was"]
                    and isinstance(b["was"], (int, float)) and name in ("length", "length_of_parent", "radius_ratio", "size")):
                b = {**b, "inv": {"op": "mul", "factor": b["was"] / value["value"]}, "ask": value["value"]}
            out[name] = b
        return out

    def _select(self, gen: SpmGenerator, level: int) -> str:
        if level > 4:  # the selector stops at 4; source_node already picks the right stems
            return "all"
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

    def _in_season(self, mid: str) -> float:
        """How much of a material is seen at the saved time of the year, 0-1."""
        mat = self.model.materials.get(mid)
        if mat is None or self.model.season is None or not mat.season_curve:
            return 1.0
        return max(0.0, _lerp(mat.season_curve, self.model.season))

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
        members = list(mat.members)
        if self.model.season is not None and len(members) > 1:  # members follow the year: the saved season first
            now = max(range(len(members)), key=lambda i: self._in_season(members[i]))
            members.insert(0, members.pop(now))
        for mem in members:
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

    def _cutouts(self, gen: SpmGenerator, mat_key: str, mat_ref: str) -> list:
        """The shapes a leaf channel picks from by chance: all the cutouts of its material when it does not name one."""
        raw = _prop_id(self._channel_mesh_value(gen, mat_key)[1])
        if not raw or not _INT_RE.match(raw) or int(raw) >= 0:
            return [None]
        first = self._resolve_cutout_mesh_id(mat_ref)
        owner = next((m for m in self._resolve_material_leaves(mat_ref)
                      if str(self.model.materials[m].cutout_mesh_id).strip() == first), None)
        more = [m for m in self.model.materials[owner].more_cutouts if m in self.model.meshes] if owner is not None else []
        return [first, *more] if more else [None]

    def _resolve_mesh_asset(self, gen: SpmGenerator, mat_key: str | None, mat_ref: str | None, cut: str | None = None
                            ) -> tuple:
        """Return (SpmMesh | None, mesh property name | None, note). ``cut``: the one of ``_cutouts`` to use."""
        mesh_key, raw = self._channel_mesh_value(gen, mat_key)
        if cut in self.model.meshes:
            return self.model.meshes[cut], mesh_key, ""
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
        # positive: a mesh id; some files name the material whose cutout is used instead
        if str(iv) in self.model.meshes:
            return self.model.meshes[str(iv)], mesh_key, ""
        cut = self._resolve_cutout_mesh_id(str(iv))
        if cut and cut in self.model.meshes:
            return self.model.meshes[cut], mesh_key, ""
        return None, mesh_key, "mesh asset not found"

    def _mesh_input_for(self, mesh: SpmMesh) -> str | None:
        """Node id of a ``mesh_input`` reading the written OBJ for ``mesh``, or None when unavailable."""
        rel = self.mesh_records.get(mesh.id, {}).get("obj")
        if not rel:
            return None
        if mesh.id in self.mesh_input_nodes:
            return self.mesh_input_nodes[mesh.id]
        node_id = _unique_id("mesh_" + _slug(mesh.name or f"card_{mesh.id}", "card"), self.used_ids)
        node = _make_node(node_id, "mesh_input", path=rel, scale=mesh.scale if mesh.scale > 0 else 1.0,
                          mesh_name=mesh.name)
        self._add_node(node)
        self.mesh_input_nodes[mesh.id] = node_id
        self.mesh_input_ids.append(node_id)
        return node_id

    # ---- materials -------------------------------------------------------------------------------------------

    def _adjusted_png(self, record: dict, src_abs: str, mp: SpmMap) -> bytes | None:
        """The texture with the sliders of its map applied, or None when it cannot be read."""
        try:
            with open(src_abs, "rb") as f:
                data = f.read()
            bits = 16 if len(data) > 24 and data[24] == 16 else 8
            return imageio.encode_png(adjust_map(imageio.decode_png(data, src_abs), mp), bits, 4)
        except (OSError, imageio.ImageError) as e:
            self.warnings.append(f"{record['name']}: brightness, contrast and tint of {mp.filename} not applied: {e}")
            return None

    def _copy_texture(self, material_node_id: str, src_abs: str, source_rel: str, slot: str,
                      data: bytes | None = None) -> str | None:
        """Copy a texture next to the project, or write ``data`` (its adjusted pixels) in its place."""
        base = os.path.basename(source_rel.replace("\\", "/")) or f"{slot}.png"
        if data is not None:
            base = f"{os.path.splitext(base)[0]}_{slot}_adjusted.png"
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
            if data is None:
                shutil.copyfile(src_abs, dest_abs)
            else:
                with open(dest_abs, "wb") as f:
                    f.write(data)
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
        data = None
        if self.out_dir is not None:
            if exists:
                # colour and normal maps have no inversion of their own in AskrGarden: it goes into the pixels too
                if _is_adjusted(mp) or (mp.invert and channel != "r"):
                    data = self._adjusted_png(record, src, mp)
                rel = self._copy_texture(record["node_id"], src, mp.filename, slot, data)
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
            "adjusted": data is not None,
            "path": rel,
            "missing": missing,
        })
        if rel is None:
            return None
        param = {"path": rel, "color_space": color_space, "channel": channel}
        if normal_convention is not None:
            param["normal_convention"] = normal_convention
        if invert != (data is not None and mp.invert and channel == "r"):
            param["invert"] = True
        return param

    def _pixels(self, mp: SpmMap | None) -> np.ndarray | None:
        """First channel of a map's texture with its sliders applied, or None when there is nothing to read."""
        if self.out_dir is None or not _has_texture(mp):
            return None
        try:
            img = imageio.read_png(os.path.join(self.spm_dir, mp.filename.replace("/", os.sep)))
        except (OSError, imageio.ImageError):
            return None
        return adjust_map(img, mp)[..., 0]

    def _subsurface_amount(self, color: SpmMap | None, amount: SpmMap | None, opacity: SpmMap | None) -> float:
        """How much light the material lets through (0-1): the mean of the amount map where the leaf is solid."""
        if not _has_texture(amount):
            return _clamp(float(amount.color[0]), 0.0, 1.0) if amount is not None else float(_has_texture(color))
        img = self._pixels(amount)
        if img is None:
            return 1.0
        solid = self._pixels(opacity)
        solid = solid > LEAF_CUT if solid is not None and solid.shape == img.shape else np.ones(img.shape, bool)
        return float(img[solid].mean()) if solid.any() else 0.0

    def _add_seasons(self) -> None:
        """How the leaves look in the seasons that are not the saved one: the material that shows most at that time, and
        the part of the leaves that has not dropped."""
        mats = self.model.materials

        def turns(mid):  # a material seen all year has no other one in its place
            ys = [y for _, y in mats[mid].season_curve or [(0.0, 1.0)]]
            return max(ys) - min(ys) > 0.05

        for record in self.material_records:
            if "leaf" not in record["kinds"] or record["view"] is None:
                continue
            gens, near = list(record["gens"].values()), []
            for mid in [record["ref_id"], *(k for g in gens for k in self._leaf_materials(g))]:
                near += [m for m in self._resolve_material_leaves(mid) if m not in near and turns(m)]
            near = near if turns(record["view"]["base_id"]) else []
            looks = {}
            for season, at in SEASON_TIMES.items():
                row = {}
                shown = {m: _lerp(mats[m].season_curve, at) for m in near}
                best = max(near, key=shown.get) if near else None
                if best is not None and shown[best] > max(shown.get(record["view"]["base_id"], 0.0), 0.0) + 0.05:
                    for slot, names, space, channel in SEASON_MAPS:
                        ref = self._prepared_map(record, f"{slot}_{season}", _material_map(mats[best].maps, *names), space,
                                                 channel, **({"normal_convention": "opengl"} if slot == "normal" else {}))
                        if ref is not None:
                            row[slot] = ref
                counts = [max(self.model.instances.get(g.guid, 0), 1) for g in gens]
                left = sum(n * self._left_at(g, at) for g, n in zip(gens, counts)) / max(sum(counts), 1)
                if gens and left < 0.995:
                    row["keep"] = _r(left, 3)
                if row:
                    looks[season] = row
            if looks:
                record["node"]["params"]["seasons"] = looks

    @staticmethod
    def _leaf_materials(gen: SpmGenerator) -> list:
        return [_prop_id(v) for k, v in gen.properties.items()
                if k.startswith(("Leaves:Type:", "Material:Frond:")) and k.endswith(":Material")]

    @staticmethod
    def _left_at(gen: SpmGenerator, at: float) -> float:
        """Part of the leaves still on the tree at a time of the year (0 spring to 1 winter)."""
        when = scalar(gen, "Season:Drop time", None)
        if when is None:
            return 1.0
        spread = max(_variance(gen, "Season:Drop time"), 1e-3)
        return _clamp((when + spread - at) / (2.0 * spread), 0.0, 1.0)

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
            if color_map is not None:  # SpeedTree's colour is an sRGB one, multiplied in linear light
                rgb = [float(v) for v in imageio.srgb_to_linear(np.clip(np.array(color_map.color[:3]), 0.0, 1.0))]
            else:
                rgb = [1.0, 1.0, 1.0]
            base_color_factor = [_r(rgb[0], 4), _r(rgb[1], 4), _r(rgb[2], 4), 1.0]
            channel = "rgba" if (leaf_like or has_opacity) else "rgb"
            base_color = self._prepared_map(record, "base_color", color_map, "srgb", channel) if color_map else None
            roughness_factor = 1.0
            translucency_factor = 0.5 * self._subsurface_amount(subs_color_map, subs_amount_map, op_map)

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
            alpha_cutoff=LEAF_CUT if alpha_mode == "mask" else 0.5,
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
            if gen is not None:
                existing["gens"][gen.guid] = gen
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
                  "gens": {} if gen is None else {gen.guid: gen},
                  "member_ids": view["members"] if view is not None else []}
        params = self._build_material_params(record, view, kind)
        node = _make_node(node_id, "pbr_material", **params)
        record["node"] = node
        self._add_node(node)
        if view is not None and view["variation_amount"]:
            self.warnings.append(f"{key_name}: its colour variation ({view['variation_amount']:g}) is not imported; the engine "
                                 "materials of AskrGarden vary the colour of each tree")
        self.material_records.append(record)
        self.material_key_to_record[key] = record
        if record["ref_id"]:
            self.material_id_to_node.setdefault(record["ref_id"], node_id)
            for leaf_id in record["member_ids"]:
                self.material_id_to_node.setdefault(leaf_id, node_id)
        return record

    # ---- saved placements ------------------------------------------------------------------------------------

    def _index_instances(self) -> None:
        """Group the cached instances that were really placed, by generator and by parent."""
        self.node_by_guid = {n.guid: n for n in self.model.nodes}
        self.nth: dict = {}  # which child of its generator each instance is, among those with the same parent
        count: dict = {}
        for n in self.model.nodes:
            key = (n.parent_guid, n.generator_guid)
            self.nth[n.guid] = count.get(key, 0)
            count[key] = self.nth[n.guid] + 1
        self.tips: dict = {}
        self.count, self.part_seeds = count, {}  # how many of them there are; the seed each one gives to its children
        self.grew: dict = {}  # instance guid -> its whole path, the same before the late noise, the frame of each step
        self.exact: dict = {}  # instance guid -> whether its curve is the very one of the file
        self.keys: dict = {}  # instance guid -> its family key
        self.placed: dict = {}
        self.children: dict = {}
        for n in self.model.nodes:
            if not n.alive or n.hidden or n.position is None:
                continue
            up = self.node_by_guid.get(n.parent_guid)
            if up is not None and _norm_type(up.type) != "tree" and not any(n.position):
                continue  # still at the origin although it belongs to a stem: it was never placed
            self.placed.setdefault(n.generator_guid, []).append(n)
            if n.parent_guid:
                self.children.setdefault(n.parent_guid, []).append(n)
        self.stem_row: dict = {}  # instance guid -> (generator guid, row in that generator's saved list)
        self.to_fit: set = set()  # stems whose way is read from the leaves on their fronds, at the end
        self.stem_path: dict = {}  # instance guid -> its points, meters
        self.stem_length: dict = {}
        self.stem_radius: dict = {}  # at the base, meters
        self.stem_whole: dict = {}  # the same before it broke
        self.where: dict = {}
        self.rise: dict = {}  # how much farther along its parent a welded stem starts than the place it has there, meters
        self.sides: dict = {}  # generator guid -> the side of the parent each instance leaves from
        for gen in self.gens:
            gen.ranges = []

    def _to_meters(self, p) -> tuple:
        """SpeedTree units, Z up -> meters, Y up."""
        return p[0] * self.scale, p[2] * self.scale, -p[1] * self.scale

    def _parent_row(self, node: SpmNode, anc_guid: str) -> int | None:
        """Row of the stem of ``anc_guid`` that carries ``node``, looking through unmapped parents."""
        seen: set = set()
        cur = self.node_by_guid.get(node.parent_guid) if node.parent_guid else None
        while cur is not None and cur.guid not in seen:
            seen.add(cur.guid)
            hit = self.stem_row.get(cur.guid)
            if hit is not None and hit[0] == anc_guid:
                return hit[1]
            cur = self.node_by_guid.get(cur.parent_guid) if cur.parent_guid else None
        at_root = self.trunk_gen is not None and anc_guid == self.trunk_gen.guid
        return 0 if at_root else None  # a generator placed on the Tree itself stands on the first trunk

    def _parent_stem(self, node: SpmNode) -> SpmNode | None:
        cur = self.node_by_guid.get(node.parent_guid) if node.parent_guid else None
        for _ in range(16):
            if cur is None or cur.guid in self.stem_path:
                return cur
            cur = self.node_by_guid.get(cur.parent_guid) if cur.parent_guid else None
        return None

    def _where(self, node: SpmNode) -> list:
        """Where an instance stands on its parent, 0-1 from the first to the last place its generator uses, then where
        that parent stands on its own, and so on."""
        known = self.where.get(node.guid)
        if known is not None:
            return known
        up = self.node_by_guid.get(node.parent_guid) if node.parent_guid else None
        gen = self.model.generators.get(node.generator_guid)
        ground = up is None or _norm_type(up.type) == "tree" or up.position is None
        above, stem, t = [] if ground else self._where(up), None if ground else self._parent_stem(node), 0.0
        if ground:  # on the ground the place is the distance from the middle, up to the tree's own radius
            size = scalar(self.tree_gen, "Shape:Radius", 10.0) if self.tree_gen is not None else 10.0
            t = math.hypot(node.position[0], node.position[1]) / size if size else 0.0
        elif stem is not None and _norm_type(node.type) != "frond":
            t = _part_of(self.stem_path[stem.guid], self.stem_length[stem.guid], self._to_meters(node.position))
        first, last = self._range(gen, above) if gen is not None else (0.0, 1.0)

        moved = _moved(gen) if gen is not None else 0.0

        def inside(t):
            t = _clamp(t, 0.0, 1.0)
            return _Place([_clamp((t - moved - first) / (last - first), 0.0, 1.0) if last - first > 1e-6 else 0.0] + above,
                          [t] + getattr(above, "whole", []))

        self.where[node.guid] = inside(t)
        size = self.stem_length[stem.guid] if stem is not None else 0.0
        if (size > 0.0 and _norm_type(node.type) == "branch" and prop(gen, "Skin:Welding:Enabled") is True
                and prop(gen, "Spine:Orientation:Weld start") is not True and not self._is_tip(node, gen)):
            together = scalar(gen, "Generation:Mode", 3) == 6 and not scalar(gen, "Generation:Interval:Spread", 0.0)
            step = self._interval_step(node, gen) if together else [node]
            places = [_part_of(self.stem_path[stem.guid], size, self._to_meters(n.position)) for n in step]
            for _ in range(3):  # the angle and the radius depend on the place in turn
                for n in step:
                    self.where[n.guid] = self.where[node.guid]
                for n in step:
                    angle = self._amount(gen, "Spine:Orientation:Start angle", self.where[node.guid], 0.25, n)
                    self.rise[n.guid] = (self._amount(gen, "Skin:Welding:Offset", self.where[node.guid], node=n)
                                         * self._base_radius(n, gen) * (2.0 - 4.0 * angle))
                self.where[node.guid] = inside(sum(p - self.rise[n.guid] / size for n, p in zip(step, places)) / len(step))
            for n in step:
                self.where[n.guid] = self.where[node.guid]
        return self.where[node.guid]

    def _interval_step(self, node: SpmNode, gen: SpmGenerator) -> list:
        """The stems of the Interval step that ``node`` belongs to. A step stands at one spot of the parent
        and reads the curves there; what differs between the stems is only where each one meets the bark. With Spread on
        they do stand at places of their own, and this does not apply."""
        group = [n for n in self.model.nodes if n.generator_guid == gen.guid and n.parent_guid == node.parent_guid]
        draws = self._draws(group[0], gen, len(group))
        placed = group[:-1] if self._is_tip(group[-1], gen) else group
        for first, each in self._steps(gen, "Interval:Count", None, len(placed), draws):
            # A stem SpeedTree could not place is saved at the origin.
            step = [n for n in placed[first:first + each] if n.alive and n.position is not None and any(n.position)]
            if node in step:
                return step
        return [node]

    @staticmethod
    def _range(gen: SpmGenerator, above: list) -> tuple[float, float]:
        """The part of a parent that a generator fills. ``above``: where that parent stands."""
        ends = []
        for name, default in (("Generation:First", 0.0), ("Generation:Last", 1.0)):
            v = scalar(gen, name, default)
            v = default if v is None else v
            for c, t in zip(_curves(gen, name)[1:], above):
                v *= _lerp(c, t)
            ends.append(_clamp(v, 0.0, 1.0))
        return ends[0], max(ends)

    def _set_ranges(self, gen: SpmGenerator) -> None:
        """Fill ``gen.ranges``: its own part of its parent, averaged over its instances, then those of its ancestors."""
        up = self.model.generators.get(self.model.parent_of.get(gen.guid))
        if up is not None and not up.ranges:
            self._set_ranges(up)
        each = [self._range(gen, self._where(n)[1:]) for n in self.placed.get(gen.guid, [])[:200]] or [self._range(gen, [])]
        own = (0.0, 1.0) if up is None or _norm_type(up.type) == "tree" else tuple(
            sum(e[k] for e in each) / len(each) for k in (0, 1))
        gen.ranges = [(own[0] + _moved(gen), own[1] + _moved(gen))] + (up.ranges if up is not None else [])

    def _drawn(self, node: SpmNode, gen: SpmGenerator, name: str) -> float | None:
        """The number that the file draws for a property of one instance, 0-1 but for the rare tail of a bell; None
        where it is not known."""
        p = prop(gen, name)
        p = p if isinstance(p, dict) else {}
        group, step = spm_draw.PLACES.get(name, (None, 0))
        if name.startswith("Forces:"):
            group, step = "Forces", next((i for i, f in enumerate(self.model.forces) if f.name == name[7:]), None)
        seed = scalar(gen, f"Random Seeds:{group}", None) if group and step is not None else None
        if seed is None:
            return None
        key = self.keys.get(node.guid)
        if key is None:
            family, cur = [], node
            while cur is not None and len(family) < 24:
                family.append(self.nth[cur.guid])
                cur = self.node_by_guid.get(cur.parent_guid) if cur.parent_guid else None
            key = self.keys[node.guid] = spm_draw.family_key(family)
        return spm_draw.drawn(int(seed), key, step, p.get("bell", False), p.get("outliers", 0.0))

    def _amount(self, gen: SpmGenerator, name: str, where: list, default: float = 0.0, node: SpmNode | None = None
                ) -> float:
        """A property for one instance, with the random part of ``node``. ``where``: as ``_where`` gives it."""
        v = scalar(gen, name, default)
        v = default if v is None else v
        for c, t in zip(_curves(gen, name), where if _in_range(gen, name) else getattr(where, "whole", where)):
            v *= _lerp(c, t)
        spread = _spread(gen, name) if node is not None else 0.0
        if spread:  # the curves do not change it
            u = self._drawn(node, gen, name)
            v += spread * (2.0 * u - 1.0) if u is not None else 0.0
        return v + node.edits.get(name, 0.0) if node is not None else v

    def _length_by_rule(self, node: SpmNode, gen: SpmGenerator) -> float:
        """Length the generator's own properties ask for, meters."""
        where, up = self._where(node), self._parent_stem(node)
        return max(0.0, self._amount(gen, "Spine:Length:Absolute", where, node=node) * self.scale
                   + self._amount(gen, "Spine:Length:+ % of parent", where, node=node)
                   * (self.stem_whole[up.guid] if up is not None else 0.0))

    def _seed_of(self, node: SpmNode, gen: SpmGenerator, name: str) -> int:
        """A seed that is itself a property with a random part."""
        return int(math.floor(self._amount(gen, name, self._where(node), node=node) + 0.5))

    def _left(self, node: SpmNode, gen: SpmGenerator) -> float:
        """The part of a stem that is left when it is broken, 1 when it is whole."""
        where = self._where(node)
        chance = self._amount(gen, "Spine:Break:Chance", where, node=node)
        if chance < 0.999 and (chance <= 0.0 or scalar(gen, "Random Seeds:Spine", None) is None
                               or spm_draw.seeded(self._seed_of(node, gen, "Spine:Break:Seed")) >= chance):
            return 1.0
        return _clamp(self._amount(gen, "Spine:Break:Spot", where, 1.0, node), 0.01, 1.0)

    def _ball(self, node: SpmNode, gen: SpmGenerator) -> tuple | None:
        """``(centre, radius, part)`` of the ball that ends a stem, when a stem below it has Shape Control on: the
        stem fills ``part`` of the way to it. Meters."""
        def stops(g):
            return prop(g, "Spine:Length:Stop shape control") is True

        up = self._parent_stem(node)
        while up is not None and not stops(gen):
            low = self.model.generators[up.generator_guid]
            path = self.stem_path[up.guid]
            if prop(low, "Shape Control:Style") == 1 and len(path) > 1:
                where, whole = self._where(up), self.stem_whole[up.guid]
                more = any(_norm_type(g.type) == "branch" and not stops(g) for g in self.gens
                           if self.model.parent_of.get(g.guid) == gen.guid)
                radius = (self._amount(low, "Shape Control:Size:Absolute", where) * self.scale
                          + self._amount(low, "Shape Control:Size:+ % of size", where) * whole)
                part = self._amount(low, "Shape Control:Distribution", where, 1.0) if more else 1.0
                return _at_part(path, self._amount(low, "Shape Control:Position", where)), radius, part
            if stops(low):
                return None
            up = self._parent_stem(up)
        return None

    def _stand(self, up: SpmNode, at: np.ndarray, rise: float = 0.0) -> tuple:
        """Where something stands on the stem ``up``: the direction of the stem there, the side that counts as 0 and the
        way from the middle of the stem to ``at``. ``rise``: how much farther than its place it starts."""
        path = np.array(self.stem_path[up.guid])
        if self.exact.get(up.guid):
            path, grew, frames = self.grew[up.guid]
        leg = np.diff(path, axis=0)
        size = np.maximum((leg * leg).sum(1), 1e-18)
        part = np.clip(((at - path[:-1]) * leg).sum(1) / size, 0.0, 1.0)
        gap = at - path[:-1] - leg * part[:, None]
        k = int((gap * gap).sum(1).argmin())
        off, spot = gap[k], k + float(part[k])
        if rise:
            gone = np.r_[0.0, np.cumsum(np.sqrt(size))]
            spot = float(np.interp(np.interp(spot, np.arange(len(gone)), gone) - rise, gone, np.arange(len(gone))))
            k = min(int(spot), len(leg) - 1)
        along = heading(path, spot)
        if self.exact.get(up.guid):
            zero = facing(path, grew, frames, spot)
        else:
            tangent = leg / np.sqrt(size)[:, None]
            zero = _facing_up(tangent[0])
            for a, b in zip(tangent[:k], tangent[1:k + 1]):
                zero = _turned(zero, a, b)
            zero = _turned(zero, tangent[k], along)
        return along, zero, off - along * (off @ along)

    def _path_by_rule(self, node: SpmNode, gen: SpmGenerator, length: float | None = None) -> np.ndarray:
        """Points of a stem as its generator's properties make it grow, meters, before it breaks."""
        where, up = self._where(node), self._parent_stem(node)
        base = np.array(self._to_meters(node.position))
        steps = max(1, round(scalar(gen, "Segments:Accuracy", 20.0) or 20.0) - 1)
        x = np.arange(steps) / steps
        angle = math.pi * self._amount(gen, "Spine:Orientation:Start angle", where, 0.25, node)
        path = np.array(self.stem_path[up.guid]) if up is not None else np.zeros((0, 3))
        if len(path) < 2:  # from the ground the angle counts from the ground, away from the middle
            along, out = np.array([0.0, 1.0, 0.0]), base * [1.0, 0.0, 1.0]
            size = np.linalg.norm(out)
            side = math.radians(self._side_of(node, gen))
            turned = 2.0 * math.pi * (scalar(gen, "Generation:Shared:Rotation", 0.0) or 0.0)
            out = out / size if size > 1e-6 else np.array([math.cos(side), 0.0, -math.sin(side)])
            first = math.cos(angle) * out + math.sin(angle) * along
        else:
            along, zero, off = self._stand(up, base, self.rise.get(node.guid, 0.0))
            side = math.radians(self._side_of(node, gen))
            out = zero * math.cos(side) + np.cross(along, zero) * math.sin(side)
            thick = np.linalg.norm(off)
            low = self.model.generators[up.generator_guid]
            girth = self.stem_radius.get(up.guid, 0.0) * self._taper_at(up, low, self._where(node)[0])
            if thick > max(1e-3, 0.5 * girth) and (self.exact.get(up.guid) or node.guid not in self.sides[gen.guid]
                                                   or out @ off < 0.9 * thick):
                out = off / thick  # off the axis: the file shows the side itself
            first = math.cos(angle) * along + math.sin(angle) * out
            if self._is_tip(node, gen):
                first = along
        if length is None:
            length, ball = self._length_by_rule(node, gen), self._ball(node, gen)
            if ball is not None:
                to = np.array(ball[0]) - base
                near = float(to @ first)
                rest = near * near - float(to @ to) + ball[1] ** 2
                if rest > 0 and near + math.sqrt(rest) > 0:
                    length = (near + math.sqrt(rest)) * ball[2] * self._amount(
                        gen, "Spine:Length:Shape scale", where, 1.0)

        def pull(name, unit=1.0):
            return (unit * self._amount(gen, name, where, node=node) * _along_profile(gen, name, x))[None]

        forces = []
        for f in self.model.forces:
            p = prop(gen, "Forces:" + f.name)
            if f.kind in FORCE_KINDS and isinstance(p, dict) and p.get("enabled"):
                axis = np.array([f.axis[0], f.axis[2], -f.axis[1]]) * (-1.0 if f.kind == 0 else 1.0)
                forces.append(Force(FORCE_KINDS[f.kind], pull("Forces:" + f.name, f.strength),
                                    np.array(self._to_meters(f.position)), axis))
        curl = [pull("Spine:Shape:Parent Curl:" + n, math.radians(u)) for n, u in (("Right", -10), ("Up", 10), ("Out", 10))]
        base = base - (along if len(path) < 2 else out) * self._amount(gen, "Generation:Sink", where) * self.scale
        length = max(length, 1e-4)
        bends = Bends(side=np.array([math.cos(turned), 0.0, -math.sin(turned)]) if len(path) < 2 else None)
        seed = self._seed_of(node, gen, "Spine:Noise:Seed")
        bends.roll = np.array([180.0 * self._amount(gen, "Spine:Orientation:Roll", where, node=node)])
        bends.twist = pull("Spine:Shape:Twist") * (x + 1.0 / steps) * length / self.scale / 10.0
        early = pull("Spine:Noise:Early:Amount", 10.0)[0]
        if early.any():
            at = x * self._amount(gen, "Spine:Noise:Early:Turbulence", where)
            bends.wander = np.stack([early * spm_draw.noise(at, seed + 75), early * spm_draw.noise(at, seed)], 1)[None]
            bends.hold = np.full((1, steps), 45.0 * self._amount(gen, "Spine:Noise:Early:Threshold", where))
        zigzag = pull("Spine:Shape:Zigzag:Intensity", 22.5)[0]
        if zigzag.any():
            leg = (self._amount(gen, "Spine:Shape:Zigzag:Segment length:Absolute", where) * self.scale
                   + self._amount(gen, "Spine:Shape:Zigzag:Segment length:+ Relative", where)
                   * 4.0 * self._base_radius(node, gen))
            each = max(1, math.ceil(leg * steps / length - 1e-6))
            bends.zigzag = np.zeros((1, steps))
            bends.zigzag[0, ::each] = zigzag[::each] * [1.0 if k == 0 else -2.0 if k % 2 else 2.0
                                                       for k in range(len(zigzag[::each]))]
        path, frames = grown(base[None], first[None], np.array([length]), along[None], out[None],
                             hang=pull("Spine:Shape:Gravity"), follow=pull("Spine:Shape:Ancestor"),
                             curl=np.stack(curl, -1), forces=forces, bends=bends)
        grew = path[0]
        x = np.arange(steps + 1) / steps
        late = pull("Spine:Noise:Late:Amount", 0.1 * length)[0]
        if late.any():
            at = x * self._amount(gen, "Spine:Noise:Late:Turbulence", where)
            late = late / (1.0 + np.exp(6.0 - 12.0 * x * length / max(3.0 * self._base_radius(node, gen), 1e-9)))
            shift = np.stack([-spm_draw.noise(at, seed + 1075) * late, spm_draw.noise(at, seed + 1000) * late], 1)
            path = shaken(path, frames, shift[None], np.array([self._amount(gen, "Spine:Noise:Late:Smooth", where)]))
        path = path[0]
        jink = pull("Spine:Jink:Amount")[0]
        pieces = math.floor(self._amount(gen, "Spine:Jink:Absolute", where) + 0.5
                            + self._amount(gen, "Spine:Jink:+ Relative", where) * length / self.scale / 2.0)
        if jink.any() and pieces > 1:
            even = self._amount(gen, "Spine:Jink:Uniformity", where)
            corners, first_seed = [0], self._seed_of(node, gen, "Spine:Jink:Seed")
            for k in range(steps + 1):
                u = 2.0 * spm_draw.seeded(first_seed + k)
                corners.append(corners[-1] + max(1, int((steps + 1) / pieces * (u * (1.0 - even) + even))))
                if corners[-1] >= steps:
                    break
            path = cornered(path, corners[:-1] + [steps], jink)
        self.grew[node.guid] = path, grew, frames[0]
        return path

    def _saved_girth(self, gen: SpmGenerator, names: dict) -> dict:
        """The params that give every saved stem of ``gen`` its own thickness."""
        nodes = sorted((n for n in self.placed.get(gen.guid, []) if self.stem_row.get(n.guid, ("",))[0] == gen.guid),
                       key=lambda n: self.stem_row[n.guid][1])
        rows = self._draw_rows(gen, nodes, names)
        left = [_r(self.stem_length[n.guid] / max(self.stem_whole[n.guid], 1e-9), 4) for n in nodes]
        if any(v < 1.0 for v in left):
            rows.append(["left"] + left)
        tips = [int(self._is_tip(n, gen)) for n in nodes]
        if any(tips):
            rows.append(["tip"] + tips)
        return {"stubby": _r(_clamp(scalar(gen, "Skin:Radius:Length compensation", 1.0) or 0.0, 0.0, 10.0)), "saved_draws": rows}

    def _base_radius(self, node: SpmNode, gen: SpmGenerator) -> float:
        """Radius of a stem at its base before its curve along the stem, meters."""
        where, up = self._where(node), self._parent_stem(node)
        if self._is_tip(node, gen):
            return self._tip_radius(up, self.model.generators[up.generator_guid])
        size = self._amount(gen, "Skin:Radius:Absolute", where, node=node) * self.scale
        if up is not None:
            low = self.model.generators[up.generator_guid]
            t = _part_of(self.stem_path[up.guid], self.stem_whole[up.guid], self._to_meters(node.position))
            t = _clamp(t - self.rise.get(node.guid, 0.0) / max(self.stem_whole[up.guid], 1e-9), 0.0, 1.0)
            at = self.stem_radius[up.guid] * self._taper_at(up, low, t)
            size += self._amount(gen, "Skin:Radius:+ % of parent", where, node=node) * PARENT_RADIUS * at
        return size

    def _flat(self, node: SpmNode, gen: SpmGenerator) -> float:
        """How much of the curve of its radius a stem loses for being short and thick, 0-1."""
        thick = self.stem_radius.get(node.guid, 0.0) * self._amount(gen, "Skin:Radius:Length compensation",
                                                                    self._where(node), 1.0, node)
        if thick <= 1e-9:
            return 0.0
        return _clamp(1.2 - 0.1 * self.stem_whole.get(node.guid, 0.0) / thick, 0.0, 1.0)

    def _taper_at(self, node: SpmNode, gen: SpmGenerator, t: float) -> float:
        """Radius of a stem at the part ``t`` of its whole length, over the one at its base."""
        flat = self._flat(node, gen)
        return flat + (1.0 - flat) * float(_along_profile(gen, "Skin:Radius:Absolute", np.array([t]))[0])

    def _tube(self, gen: SpmGenerator) -> tuple[int, float]:
        """``(rings, sides)`` SpeedTree gives a typical stem of a generator, from its Segments properties."""
        def number(name):
            return scalar(gen, "Segments:" + name, 0.0) or 0.0

        stems = [n.guid for n in self.placed.get(gen.guid, []) if n.guid in self.stem_whole]
        if not stems:
            return 5, 3.0
        long = float(np.median([self.stem_whole[k] for k in stems])) / self.scale
        thick = float(np.median([self.stem_radius[k] for k in stems])) / self.scale
        rings = number("Length:Absolute")
        if prop(gen, "Segments:Length:Relative basis") == 1:
            rings += number("Length: + Relative") * long / max(thick, 0.01)
        else:
            rings += number("Length: + Relative") * long
        rings *= 1.0 - 0.75 * _clamp(number("Length:Optimization"), 0.0, 1.0)
        sides = number("Radial:Absolute") + number("Radial: + Relative") * (3.0 + 2.3 * thick)
        return int(_clamp(round(rings), 3, 101)), max(3.0, sides)

    def _side_of(self, node: SpmNode, gen: SpmGenerator) -> float:
        if gen.guid not in self.sides:
            self.sides[gen.guid] = self._sides(gen)
        return self.sides[gen.guid].get(node.guid, 0.0)

    def _carried(self, node: SpmNode) -> tuple[list, bool]:
        """Points attached to a stem, also through what is not a stem (a leaf on a frond), and whether any of them
        is on the stem itself."""
        out: list = []
        direct = False
        queue = [(c, True) for c in self.children.get(node.guid, [])]
        while queue:
            c, first = queue.pop()
            out.append(self._to_meters(c.position))
            if _norm_type(c.type) == "frond":
                queue += [(k, False) for k in self.children.get(c.guid, [])]
            else:
                direct = direct or first
        return out, direct

    def _leaves_on_frond(self, node: SpmNode) -> bool:
        return any(sum(k.anchor >= 0 or self._anchor_kind(self.model.generators[k.generator_guid]) > 0
                       for k in self.children.get(c.guid, []) if k.generator_guid in self.model.generators) >= spm_fit.ENOUGH
                   for c in self.children.get(node.guid, []) if _norm_type(c.type) == "frond")

    def _carries(self, node: SpmNode, gen: SpmGenerator, path: np.ndarray, whole: float) -> bool:
        """Whether what is attached to a stem stands on its bark if it runs along ``path``. A weld or a relief can lift
        some of it."""
        thick, gaps = self._base_radius(node, gen), []
        for c in self.children.get(node.guid, []):
            if _norm_type(c.type) != "frond":
                at = np.array(self._to_meters(c.position))
                t = _part_of(path.tolist(), whole, at)
                off = float(np.linalg.norm(at - _at_length(path, t * whole)))
                bark = thick * self._taper_at(node, gen, t)
                gaps.append(off / (2.5 * bark + 0.01 * whole))
        return bool(gaps) and float(np.percentile(gaps, 75)) < 1.0

    def _stem_knots(self, node: SpmNode, gen: SpmGenerator, fit: bool = True) -> list:
        """The points a saved stem passes through: the curve its properties give it, turned and bent to meet what it
        carries (averaging a group cancels the offsets around the bark). ``fit``: a stem that only carries fronds with
        leaves on them is left as its properties make it, for ``spm_fit`` to turn."""
        base = self._to_meters(node.position)
        self.stem_length[node.guid], self.stem_path[node.guid] = 0.0, [base]
        pts, direct = self._carried(node)
        path, left = self._path_by_rule(node, gen), self._left(node, gen)
        if left < 1.0:
            path = _on_line(path, np.linspace(0.0, left * (len(path) - 1), len(path)))
        length = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        whole = self.stem_whole[node.guid] = length / left
        self.stem_radius[node.guid] = self._base_radius(node, gen)
        if fit and not direct and self.out_dir is not None and self._leaves_on_frond(node):
            self.to_fit.add(node.guid)
            pts = []
        if direct and self._carries(node, gen, path, whole):
            pts = []  # nothing to correct
        held = np.array(pts, float).reshape(-1, 3) - base
        reach = np.linalg.norm(held, axis=1)
        if len(held) and reach.max() > 1e-3:
            far, held = reach.max(), held[reach > 0.04 * reach.max()]
            reach = np.linalg.norm(held, axis=1)
            last, sure = 0.5, False
            if direct:
                carried = {c.generator_guid for c in self.children.get(node.guid, [])}
                carried = [self.model.generators[k] for k in carried if k in self.model.generators]
                last = _clamp(max((scalar(g, "Generation:Last", 1.0) or 0.0 for g in carried), default=1.0), 0.5, 1.0)
                sure = any(prop(g, "Generation:Shared:Extend parent") for g in carried)  # one of them is on the tip
            path = path - base
            for _ in range(3):
                chord = np.maximum.accumulate(np.linalg.norm(path, axis=1))
                longest = far if sure else _clamp(chord[-1], far * 1.02, far / last * 1.02)
                path *= longest / max(chord[-1], 1e-9)
                chord *= longest / max(chord[-1], 1e-9)
                on = _on_line(path, np.interp(reach, chord, np.arange(len(path))))
                path = path @ _least_turn(on.mean(0), held.mean(0)).T
            if direct or len(held) >= 6:
                place = np.interp(reach, chord, np.arange(len(path)))
                off = held - _on_line(path, place)
                gap = (SAVED_KNOT_GAP if direct else 0.3) * far
                at, shift, order = [0.0], [np.zeros(3)], np.argsort(reach, kind="stable")
                start = 0
                for k in range(1, len(order) + 1):
                    if k == len(order) or reach[order[k]] - reach[order[start]] >= gap:
                        group = order[start:k]
                        at.append(max(float(place[group].mean()), at[-1] + 1e-6))
                        shift.append(off[group].mean(0))
                        start = k
                step = np.arange(len(path))
                path = path + np.stack([np.interp(step, at, [v[i] for v in shift]) for i in range(3)], 1)
            path = path + base
            length = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum())
        knots = _fewer_points(path, SAVED_KNOT_ERROR * length)
        self.exact[node.guid] = direct and not pts
        self.stem_length[node.guid], self.stem_whole[node.guid] = length, max(length, whole if left < 1.0 else 0.0)
        self.stem_path[node.guid] = [tuple(float(v) for v in p) for p in knots]
        return self.stem_path[node.guid]

    def _saved_rows(self, gen: SpmGenerator, anc_guid: str | None, stems: bool) -> list:
        """The ``saved`` param of a generator's node; empty when the file has no usable instances."""
        rows: list = []
        lost = 0
        for n in self.placed.get(gen.guid, []):
            if not stems and not n.visible:
                continue
            parent = 0 if anc_guid is None else self._parent_row(n, anc_guid)
            if parent is None:
                lost += 1
                continue
            if stems:
                self.stem_row[n.guid] = (gen.guid, len(rows))
            knots = self._stem_knots(n, gen) if stems else [self._to_meters(n.position)]
            rows.append([parent] + [_r(c, 4) for p in knots for c in p])
        if lost:
            self.warnings.append(f"{gen.name}: {lost} instances have no parent stem and were left out")
        return rows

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

        self._index_instances()
        self.use_saved = sum(len(self.placed.get(g.guid, [])) for g in branch_gens) <= MAX_BRANCH_STEMS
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
            saved = self._saved_rows(trunk_gen, None, stems=True) if self.use_saved else []
            if saved:
                trunk_params.update(self._saved_girth(trunk_gen, {"base_radius": ("Skin:Radius:Absolute", 1)}))
                trunk_params.update(placement="saved", saved=saved, radius_profile=_radius_profile(trunk_gen), flare=0.0,
                                    segments=self._tube(trunk_gen)[0] - 1)
                trunk_count = len(saved)
            trunk_note = (f"trunk ({trunk_count} stem{'s' if trunk_count != 1 else ''}, "
                          f"length {_r(length, 3)} m, base radius {_r(base_radius, 3)} m)"
                          + (", as saved in the file" if saved else ""))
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
            self._set_ranges(gen)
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
            start = _clamp((first if first is not None else 0.25) + _moved(gen), 0.0, 0.99)
            end = _clamp((last if last is not None else 0.95) + _moved(gen), 0.01, 1.0)
            if end <= start:
                end = min(1.0, start + 0.4)
            start, end = _r(start, 4), _r(end, 4)

            # Start angle is a fraction of a half turn, measured from the parent's own direction.
            start_angle = scalar(gen, "Spine:Orientation:Start angle", None)
            angle = _by_position(gen, "Spine:Orientation:Start angle", 180.0, 0.0, 180.0)
            angle_invertible = _plain(gen, "Spine:Orientation:Start angle", angle) and 0.0 <= start_angle <= 1.0
            if angle is None:
                angle = 45.0

            length_val, length_of_parent = _length_params(gen, self.scale)
            abs_raw = scalar(gen, "Spine:Length:Absolute", None)
            rel_raw = scalar(gen, "Spine:Length:+ % of parent", None)

            rr_raw = scalar(gen, "Skin:Radius:+ % of parent", None)
            radius_ratio = _by_position(gen, "Skin:Radius:+ % of parent", PARENT_RADIUS, 0.0, 2.0)
            radius_abs = _by_position(gen, "Skin:Radius:Absolute", self.scale, 0.0, 4.0) or 0.0
            if radius_ratio is None:
                radius_ratio = 0.55 if not radius_abs else 0.0
            radius_ratio_invertible = (_plain(gen, "Skin:Radius:+ % of parent", radius_ratio)
                                       and rr_raw is not None and 0.0 <= rr_raw <= 2.0)

            # Gravity: positive bends to the ground, negative to the sky.
            g_raw = scalar(gen, "Spine:Shape:Gravity", 0.0) or 0.0
            bend = GRAVITY_DEGREES * _profile_mean(gen, "Spine:Shape:Gravity")
            gravity = _by_position(gen, "Spine:Shape:Gravity", bend, 0.0, 180.0) or 0.0
            up_bend = _by_position(gen, "Spine:Shape:Gravity", -bend, 0.0, 180.0) or 0.0
            gravity_invertible = (_plain(gen, "Spine:Shape:Gravity", gravity) and 0.0 < g_raw * bend <= 180.0)

            saved = self._saved_rows(gen, anc_guid, stems=True) if self.use_saved else []
            if saved:
                self.expected_by_level[new_level] += len(saved) - created
                total_expected += len(saved) - created
                created = len(saved)
                note = f"{len(saved)} stems as saved in the file"
            node_id = _unique_id(_slug(gen.name, "branch"), self.used_ids)
            params = dict(
                select=select, count=int(count), range_start=start, range_end=end, angle=angle,
                length=length_val, length_of_parent=length_of_parent, radius_ratio=radius_ratio,
                radius=radius_abs, radius_profile=_radius_profile(gen),
                tip_radius_ratio=0.15, up_bend=up_bend, gravity=gravity, wobble=0.1, wobble_frequency=0.8, segments=4,
                min_radius=0.0, limit_to_parent_rest=False, placement="spiral",
                source_node=str(anc_info["node_id"]),
            )
            if saved:
                skinned = scalar(gen, "Skin:Type", 0) != 3
                params.update(self._saved_girth(gen, {"radius": ("Skin:Radius:Absolute", 1),
                                                      "radius_ratio": ("Skin:Radius:+ % of parent", 1)}))
                params.update(placement="saved", saved=saved, radius_profile=_radius_profile(gen),
                              segments=self._tube(gen)[0] - 1 if skinned else 12)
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
                       _inv("div", 180.0) if angle_invertible else None,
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
                       _inv("div", PARENT_RADIUS) if radius_ratio_invertible else None,
                       _prop_was(gen, "Skin:Radius:+ % of parent"))
            g_prop = prop(gen, "Spine:Shape:Gravity")
            self._bind(gen, "gravity", "Spine:Shape:Gravity" if g_prop is not None else None,
                       _inv("div", bend) if gravity_invertible else None,
                       _prop_was(gen, "Spine:Shape:Gravity"))
        self.total_expected_stems = total_expected

        radius_id = self._claim_id("radius", "radius")
        if trunk_params.get("placement") == "saved":  # the file says how thick every stem is
            self._add_node(_make_node(radius_id, "radius_rule", method="keep"))
        else:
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

    @staticmethod
    def _trunk_relief(gen: SpmGenerator) -> dict:
        """The displacement of the trunk's skin that changes its outline."""
        def number(name, default=0.0):
            v = scalar(gen, "Displacement:" + name, default)
            return default if v is None else v

        out: dict = {}
        lumps, foot = number("Shape:Amount"), number("Flares:Radius")
        if lumps > 0:
            curve = _nonflat_profile((prop(gen, "Displacement:Shape:Amount") or {}).get("profile"))
            out["trunk_relief"] = _r(lumps, 4) if not curve else {
                "value": _r(lumps, 4), "curve": [[_r(x, 4), _r(y, 4)] for x, y in _subsample(curve, 10)],
                "domain": "along_stem"}
            out["trunk_relief_lumps"] = _r(_clamp(number("Shape:Scale", 3.0), 1.0, 16.0), 3)
        if foot > 0:
            out.update(root_flare=_r(_clamp(foot, 0.0, 12.0), 4),
                       root_flare_height=_r(_clamp(number("Flares:Height", 0.25), 0.0, 1.0), 4),
                       root_flare_pinch=_r(_clamp(number("Flares:Pinch", 0.5), 0.0, 1.0), 4),
                       root_flare_ridges=_r(_clamp(number("Flares:Noise scale", 1.0), 1.0, 16.0), 3))
        return out

    def _build_bark_meshers(self) -> None:
        radius_id = "radius"
        for rec_node_id, group in self.bark_groups.items():
            rec = group["record"]
            levels = sorted(set(group["levels"]))
            level_guids: dict = {}
            for guid in group["mapped"]:
                level_guids.setdefault(int(self.mapped_branch[guid]["skel_level"]), []).append(guid)
            mesh_levels: list[int] = []
            mixed = False  # a level with spine-only and skinned branches: pick the skinned generators by name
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
                if not all(skinned):
                    mixed = True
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
            if self.use_saved and self.stem_radius:
                thickest = max(group["mapped"], key=lambda g: max(
                    (self.stem_radius.get(n.guid, 0.0) for n in self.placed.get(g, [])), default=0.0))
                params.update(radial_segments_max=int(_clamp(self._tube(self.model.generators[thickest])[1], 3, 24)),
                              radial_falloff=1.0, length_resolution=0.2, **self._weld(group["mapped"]))
            if 0 in mesh_levels and self.trunk_gen is not None:
                params.update(self._trunk_relief(self.trunk_gen))
            if mixed:
                params["source_nodes"] = ",".join(str(self.mapped_branch[g]["node_id"]) for g in group["mapped"]
                                                  if self.mapped_branch[g].get("skinned", True))
            self._add_node(_make_node(mesher_id, "bark_mesher", **params))
            self.bark_mesh_ids.append(mesher_id)
            self.wire_records.append({
                "kind": "bark", "skeleton_from": radius_id, "node_id": mesher_id,
                "material_id": rec["node_id"], "out_mesh": mesher_id,
            })
            group["mesher_id"] = mesher_id

    def _weld(self, guids: list) -> dict:
        """The params that open the feet of these stems as the file welds them: one spread for all, by thickness."""
        trunk = max(self.stem_radius.values(), default=0.0)
        spread, plain = [], 0.0
        for g in guids:
            gen = self.model.generators[g]
            thick = [self.stem_radius.get(n.guid, 0.0) for n in self.placed.get(g, [])]
            if gen is self.trunk_gen or not thick:
                continue
            if prop(gen, "Skin:Welding:Enabled") is True:
                number = lambda name, default: scalar(gen, "Skin:Welding:Spread:" + name, default) or 0.0
                spread.append((sum(thick), number("Amount", 0.1) * (number("Upper scale", 0.25) + number("Lower scale", 0.25)) / 2))
            else:
                plain = max(plain, *thick)
        size = sum(w for w, _ in spread)
        if size <= 0.0 or trunk <= 0.0:
            return {}
        return {"weld": _r(_clamp(sum(w * s for w, s in spread) / size, 0.05, 1.5), 3),
                "weld_above": _r(_clamp(plain / trunk + 0.001, 0.0, 1.0), 3)}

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

    def _leaf_kinds(self, gen: SpmGenerator) -> list:
        """The leaves a generator mixes, as ``(material property, material id, share, cutout or None)`` with the season
        applied."""
        out = []
        for name, value in gen.properties.items():
            if not (name.startswith(("Leaves:Type:", "Material:Frond:")) and name.endswith(":Material")):
                continue
            mid = _prop_id(value)
            share = scalar(gen, name[: -len("Material")] + "Weight", 1.0) or 0.0
            if mid in self.model.materials:
                cuts = self._cutouts(gen, name, mid) if name.startswith("Leaves:") else [None]
                out += [(name, mid, share * self._in_season(mid) / len(cuts), cut) for cut in cuts]
        if any(k[2] > 0 for k in out):
            return [k for k in out if k[2] > 0]
        return out[:1] or [(*self._material_ref(gen), 1.0, None)]

    def _draws(self, node: SpmNode, gen: SpmGenerator, count: int) -> spm_draw.Draws | None:
        """What ``gen`` draws for the ``count`` parts it has on the parent of ``node``; None where a seed is missing."""
        seed = scalar(gen, "Random Seeds:Generation", None)
        up = self.node_by_guid.get(node.parent_guid) if node.parent_guid else None
        parent = spm_draw.OF_THE_TREE if up is None or _norm_type(up.type) == "tree" else self._part_seed(up)
        return None if seed is None or parent is None else spm_draw.Draws(int(seed), parent, count)

    def _part_seed(self, node: SpmNode) -> int | None:
        if node.guid not in self.part_seeds:
            gen = self.model.generators.get(node.generator_guid)
            draws = None if gen is None else self._draws(node, gen, self.count[node.parent_guid, node.generator_guid])
            self.part_seeds[node.guid] = None if draws is None else draws.part_seed(self.nth[node.guid])
        return self.part_seeds[node.guid]

    def _is_tip(self, node: SpmNode, gen: SpmGenerator) -> bool:
        """Whether a part goes on from the tip of its parent instead of leaving from its side: the last one of a
        generator with Extend parent on, when it stands there."""
        known = self.tips.get(node.guid)
        if known is None:
            known, up = False, self._parent_stem(node)
            if (prop(gen, "Generation:Shared:Extend parent") == 1 and node.alive and node.position is not None
                    and self.nth[node.guid] == self.count[node.parent_guid, node.generator_guid] - 1
                    and up is not None and up.guid in self.stem_radius):
                path, low = self.stem_path[up.guid], self.model.generators[up.generator_guid]
                far = math.dist(path[-1], self._to_meters(node.position))
                known = len(path) > 1 and far < max(0.02 * self.stem_length[up.guid], 1.5 * self._tip_radius(up, low))
            self.tips[node.guid] = known
        return known

    def _tip_radius(self, node: SpmNode, gen: SpmGenerator) -> float:
        t = self.stem_length[node.guid] / max(self.stem_whole[node.guid], 1e-9)
        return self.stem_radius[node.guid] * self._taper_at(node, gen, t)

    def _steps(self, gen: SpmGenerator, name: str, each: int | None, total: int, draws) -> list:
        """``(first part, parts)`` of every step of a generator that has ``total`` parts on a parent. ``name``: the
        property that says how many parts a step has; ``each``: that number where it is fixed."""
        v = scalar(gen, "Generation:" + name, 3.0)
        v, loose, out, first = 3.0 if v is None else v, _spread(gen, "Generation:" + name), [], 0
        while first < total:
            n = each
            if n is None:
                x = v + (loose * (2.0 * draws.step(len(out), first) - 1.0) if loose and draws is not None else 0.0)
                n = max(1, int(math.floor(x + 0.5)))
            n = min(n, total - first)
            out.append((first, n))
            first += n
        return out

    def _sides(self, gen: SpmGenerator) -> dict:
        """The side of its parent each instance leaves from, degrees from the side that faces up. SpeedTree spreads
        them in a fixed order, so this follows from the generator's mode and the instance's place in the file."""
        def number(name, default=0.0):
            v = scalar(gen, "Generation:" + name, default)
            return default if v is None else v

        rows: dict = {}
        for n in self.model.nodes:
            if n.generator_guid == gen.guid:
                rows.setdefault(n.parent_guid, []).append(n)
        mode = int(number("Mode", 3))
        turn, loose = 360.0 * number("Shared:Rotation"), 360.0 * _spread(gen, "Generation:Shared:Rotation")
        way = prop(gen, "Generation:Shared:Rotation")
        way = (way.get("bell", False), way.get("outliers", 0.0)) if isinstance(way, dict) else ()
        kind = {1: "Proportional", 2: "Steps", 3: "Absolute", 4: "Absolute Steps", 5: "Phyllotaxy:Arrangement",
                6: "Interval"}.get(mode)
        aligned = 90.0 if kind is None or prop(gen, f"Generation:{kind}:Align") is not False else 0.0
        out: dict = {}
        for group in rows.values():
            draws = self._draws(group[0], gen, len(group))
            placed = group[:-1] if self._is_tip(group[-1], gen) else group
            # Leaves, and nodes of stems without bark, start on either side of their parent, on the toss of a coin.
            tossed = (5, 6) if _norm_type(gen.type) in LEAF_TYPES else (5,) if scalar(gen, "Skin:Type", 0) == 3 else ()
            either = 180.0 if (mode in tossed and draws is not None
                               and draws.turned() and scalar(gen, f"Generation:{kind}:Align style", 0.0) == 1) else 0.0
            if mode in (1, 3) or (mode in (2, 4) and kind is not None):
                sweep, roll = 360.0 * number(kind + ":Sweep", 1.0), 360.0 * number(kind + ":Roll")
                each = len(placed) if mode in (1, 3) else max(1, round(number(kind + ":Per Step:Number", 1.0)))
                step = 360.0 * number(kind + ":Per Step:Roll") if mode in (2, 4) else 0.0
                for k, n in enumerate(placed):
                    out[n.guid] = 90.0 + ((k % each + 0.5) / each - 0.5) * sweep + roll + step * (k // each) + aligned
            elif mode == 5:
                style = int(number("Phyllotaxy:Arrangement:Style"))
                each = {0: 2, 1: 2, 2: 2, 3: 1, 4: 1}.get(style)
                step = {1: 90.0, 3: 180.0, 4: 180.0}.get(style, 0.0)
                step += SPIRAL_DEGREES * number("Phyllotaxy:Nodes:Spiral")
                aligned = 0.0 if style == 0 else aligned  # an opposite pair: one above, one below
                counts = self._steps(gen, "Phyllotaxy:Arrangement:Children per node", each, len(placed), draws)
                for i, (first, each) in enumerate(counts):
                    if style in (2, 4) and draws is None:
                        continue  # turned at random
                    chance = 180.0 + 360.0 * draws.step(i, first) if style in (2, 4) else 0.0
                    for k, n in enumerate(placed[first:first + each]):
                        out[n.guid] = aligned + 360.0 * k / each + step * i + chance
            elif mode == 6:
                sweep, step = number("Interval:Sweep", 1.0) ** 2, SPIRAL_DEGREES * number("Interval:Spiral")
                balance = prop(gen, "Generation:Interval:Balance") is True
                for i, (first, each) in enumerate(self._steps(gen, "Interval:Count", None, len(placed), draws)):
                    half = 180.0 / each if balance and i % 2 else 0.0
                    for k, n in enumerate(placed[first:first + each]):
                        out[n.guid] = aligned + 360.0 * (sweep * (1.25 + k / each) - 0.25) + step * i + half
            elif mode == 0:
                for n in placed:
                    out[n.guid] = 90.0
            for k, n in enumerate(placed):
                if n.guid in out:
                    out[n.guid] += turn + either + (
                        loose * (2.0 * draws.turn(k, *way) - 1.0) if draws is not None else 0.0) + 360.0 * n.turned
        return {g: _r(v % 360.0, 2) for g, v in out.items()}

    def _draw_rows(self, gen: SpmGenerator, nodes: list, names: dict) -> list:
        """The ``saved_draws`` of a node: what the file drew for each of ``nodes``. ``names``: ``{param: (property, factor
        from the property to the param)}``."""
        out = []
        for param, (name, factor) in names.items():
            spread = _spread(gen, name) * factor
            if not spread or not nodes:
                continue
            u = [self._drawn(n, gen, name) for n in nodes]
            if None not in u:
                out.append([param] + [_r(v if spread > 0 else 1.0 - v, 4) for v in u])
        return out

    def _leaf_pose(self, gen: SpmGenerator, span: float) -> dict:
        """Orientation and shape of the leaves. ``span``: height of the leaf mesh in its own units."""
        def value(name, factor, lo, hi):
            return _by_position(gen, name, factor, lo, hi)

        out = {
            "angle": _by_position(gen, "Local Orientation:Align", -90.0, 0.0, 180.0, 90.0),
            "sink": value("Generation:Sink", self.scale, -10.0, 10.0),
            "to_sky": value("Local Orientation:Sky influence", 1.0, -2.0, 2.0),
            "sky_fold": value("Local Orientation:Fold", 1.0, -2.0, 2.0),
            "face": value("Local Orientation:Face", 180.0, -720.0, 720.0),
            "to_stem": value("Sensitivity:Parent:Amount", 1.0, -2.0, 2.0),
            "level": value("Sensitivity:Sky", 1.0, -2.0, 2.0),
            "pitch": value("Final Adjustments:Up", 180.0, -720.0, 720.0),
            "yaw": value("Final Adjustments:Out", 180.0, -720.0, 720.0),
            "spin": value("Final Adjustments:Right", 180.0, -720.0, 720.0),
            "fold": value("Deformation:Fold", span, -3.0, 3.0),
            "curl": value("Deformation:Curl", span, -3.0, 3.0),
            "twist": value("Deformation:Twist", span, -8.0, 8.0),
            "card_width": value("Deformation:Scale:X", 1.0, 0.01, 10.0),
            "card_length": value("Deformation:Scale:Y", 1.0, 0.01, 10.0),
        }
        default = {"angle": 90.0, "card_width": 1.0, "card_length": 1.0}
        return {k: default.get(k, 0.0) if v is None else v for k, v in out.items()}

    def _map_leaf_generator(self, gen: SpmGenerator) -> None:
        if not self.use_saved or not self.placed.get(gen.guid):
            self._map_foliage_layer(gen)
            return
        if _norm_type(gen.type) == "frond":
            self._map_frond(gen)
            return
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        above = self.model.parent_of.get(gen.guid)
        carrier = self.model.generators.get(above) if above is not None else None
        on_leaf = carrier is not None and _norm_type(carrier.type) in LEAF_TYPES
        if on_leaf and carrier.guid not in self.mapped_to and carrier.guid not in self.skipped_reasons:
            self._map_leaf_generator(carrier)
        if anc_guid is None:
            self._map_foliage_layer(gen)
            return
        # children sit on the anchors of the card that carries them; the rest stand where the file has them, on the stem
        kind = self._anchor_kind(gen)
        sources = [s for s in self.leaf_rows.get(carrier.guid, []) if s["anchors"].get(kind) or not kind] if on_leaf else []
        info = self.mapped_branch[anc_guid]
        kinds = self._leaf_kinds(gen)
        group = self._leaf_groups(gen, kinds)
        size = _by_position(gen, "Leaves:Size", self.scale, 0.005, 10.0)
        size, size_source = (size, "Leaves:Size") if size is not None else (_leaf_size(gen, scale=self.scale)[0], "default")
        sides = self._sides(gen)
        cross = str(prop(gen, "Leaves:Cross")).strip().lower() == "true"
        self.leaf_rows[gen.guid] = []
        placed_total, names = 0, []
        for (mat_key, mat_ref, _, cut), members in zip(kinds, group):
            if not members:
                continue
            material = self._ensure_material(mat_ref, "leaf", gen)
            mesh, mesh_key, geom = self._leaf_mesh(gen, mat_key, mat_ref, cut)
            ys = [v[1] for v in geom["positions"]] if geom is not None else [0.0, 1.0]
            span = max(max(ys) - min(ys), 1e-6)
            for source in (*sources, None):
                rows, row_of = self._leaf_saved(gen, members, anc_guid, sides, source)
                if not rows:
                    continue
                members = [n for n in members if n.guid not in row_of]
                node_id = _unique_id(_slug(gen.name, "leaves"), self.used_ids)
                params = dict(select=self._select(gen, int(info["skel_level"])), source_node=str(info["node_id"]),
                              placement="saved" if source is None else "on_leaves", saved=rows, count=10, range_start=0.0,
                              range_end=1.0, size=_scaled(size, span), orientation="posed", tilt=0.0, tip_cluster=0,
                              atlas_variants=[1.0], **self._leaf_pose(gen, span))
                if source is not None:
                    params["anchors"] = source["anchors"][0] if kind else []
                order = sorted(row_of, key=row_of.get)
                params["saved_draws"] = self._draw_rows(gen, [self.node_by_guid[g] for g in order], LEAF_DRAWS)
                self._add_node(_make_node(node_id, "leaves", **params))
                self.foliage_placement_ids.append(node_id)
                self.leaf_rows[gen.guid].append({"node": node_id, "rows": row_of, "anchors": self._anchor_rows(mesh, span)})
                mesher_id, mesh_input_id = self._add_leaf_mesher(gen, node_id, "leaves", material, mesh, cross, size_source)
                self.wire_records.append({
                    "kind": "foliage", "skeleton_from": "radius", "placement_id": node_id, "placement_type": "leaves",
                    "parents_from": None if source is None else source["node"], "mesher_id": mesher_id,
                    "material_id": material["node_id"], "mesh_input_id": mesh_input_id, "out_mesh": mesher_id})
                if not names:
                    self.mapped_to[gen.guid] = node_id
                    self.mapped_props[gen.guid] = {k: v for k, v in {
                        "select": "parent generator", "source_node": "parent generator", "count": "cached Nodes",
                        "size": size_source, "material": mat_key, "mesh": mesh_key}.items() if v is not None}
                    self._bind(gen, "select", None, None, None)
                    self._bind(gen, "count", None, None, int(self.model.instances.get(gen.guid, 0)))
                    plain = span == 1.0 or abs(span - 1.0) < 1e-9
                    self._bind_size(gen, size_source, 0.0) if plain else self._bind(gen, "size", None, None, None)
                    self._bind_material_and_mesh(gen, mat_key, mat_ref, mesh_key)
                names.append(node_id)
                placed_total += len(rows)
        if not names:
            self.skipped_reasons[gen.guid] = "none of its leaves has a parent"
            self.report_notes[gen.guid] = "skipped: none of its leaves has a parent"
            return
        self.expected_leaves += placed_total
        self.report_notes[gen.guid] = (f"{placed_total} leaves as saved in the file, in {len(names)} "
                                       f"{'layer' if len(names) == 1 else 'layers'} ({', '.join(names)}), "
                                       f"size from {size_source}")

    def _frond_shape(self, gen: SpmGenerator) -> dict:
        """How the fronds bend. The file turns its steps by the piece, AskrGarden by the whole way to the edge."""
        steps = max(1, round(scalar(gen, "Segments:Accuracy", 20.0) or 20.0) - 1)

        def value(name, factor, lo, hi, default=0.0):
            v = _along_itself(gen, name, factor, lo, hi)
            return default if v is None else v

        stem = self.model.generators.get(self.model.parent_of.get(gen.guid))
        turn = _along_itself(stem, "Spine:Orientation:Roll", 180.0, -720.0, 720.0) if stem is not None else None
        if isinstance(turn, dict) and "above" in turn:  # the curves are those of the stem that carries the frond
            turn["above"].insert(0, [[0.0, 1.0], [1.0, 1.0]])
        flip = prop(gen, "Material:Flip")
        return {
            "turn": turn if turn is not None else 0.0, "fold": value("Shape:Fold", 1.0, -2.0, 2.0), "roll": value("Shape:Roll", 1.0, -8.0, 8.0),
            "width": value("Shape:Scale:Width", 1.0, 0.01, 10.0, 1.0),
            "curl": value("Shape:Curl", steps / 8.0, -8.0, 8.0),
            "hang": value("Shape:Gravity", float(steps), -40.0, 40.0),
            "cover_start": _r(_clamp(scalar(gen, "Shape:Boundary:Start", 0.0) or 0.0, 0.0, 1.0)),
            "cover_end": _r(_clamp(scalar(gen, "Shape:Boundary:End", 1.0), 0.0, 1.0)),
            "mirror": 0.5 if flip is True else 0.0, "steps": min(steps, 60),
        }

    def _frond_draws(self, gen: SpmGenerator, nodes: list) -> list:
        out = self._draw_rows(gen, nodes, FROND_DRAWS)
        stem = self.model.generators.get(self.model.parent_of.get(gen.guid))
        stems = [self.node_by_guid.get(n.parent_guid) for n in nodes]
        if stem is not None and None not in stems:
            out += self._draw_rows(stem, stems, {"turn": ("Spine:Orientation:Roll", 1)})
        return out

    def _map_frond(self, gen: SpmGenerator) -> None:
        anc_guid = _nearest_mapped_branch(self.model, gen.guid, self.mapped_branch, self.tree_guid,
                                          self.trunk_gen.guid if self.trunk_gen is not None else None)
        if anc_guid is None:
            self._map_foliage_layer(gen)
            return
        info = self.mapped_branch[anc_guid]
        kinds = self._leaf_kinds(gen)
        self.leaf_rows[gen.guid] = []
        total, names = 0, []
        for (mat_key, mat_ref, _, cut), members in zip(kinds, self._leaf_groups(gen, kinds)):
            carried: dict = {}
            for n in members:
                row = self._parent_row(n, anc_guid)
                if row is not None:
                    carried.setdefault(row, []).append(n.guid)
            if not carried:
                continue
            material = self._ensure_material(mat_ref, "leaf", gen)
            mesh, mesh_key, geom = self._leaf_mesh(gen, mat_key, mat_ref, cut)
            rows = sorted(carried)
            node_id = _unique_id(_slug(gen.name, "fronds"), self.used_ids)
            half = max((abs(v[0]) for v in geom["positions"]), default=0.0) if geom is not None else 0.0
            self._add_node(_make_node(node_id, "fronds", select=self._select(gen, int(info["skel_level"])), style="spine",
                                      source_node=str(info["node_id"]), size=1.0, atlas_variants=[1.0], saved=rows,
                                      reach=_r(half), **self._frond_shape(gen),
                                      saved_draws=self._frond_draws(gen, [self.node_by_guid[carried[r][0]] for r in rows])))
            self.foliage_placement_ids.append(node_id)
            self.leaf_rows[gen.guid].append({"node": node_id, "anchors": self._anchor_rows(mesh, 1.0),
                                             "rows": {g: i for i, r in enumerate(rows) for g in carried[r]}})
            mesher_id, mesh_input_id = self._add_leaf_mesher(gen, node_id, "fronds", material, mesh, False, "",
                                                             bend_along_stem=True)
            self.wire_records.append({
                "kind": "foliage", "skeleton_from": "radius", "placement_id": node_id, "placement_type": "fronds",
                "mesher_id": mesher_id, "material_id": material["node_id"], "mesh_input_id": mesh_input_id,
                "out_mesh": mesher_id})
            if not names:
                self.mapped_to[gen.guid] = node_id
                self.mapped_props[gen.guid] = {k: v for k, v in {
                    "select": "parent generator", "style": "spine (one whole card per parent stem)",
                    "source_node": "parent generator", "material": mat_key, "mesh": mesh_key}.items() if v is not None}
                self._bind(gen, "select", None, None, None)
                self._bind_material_and_mesh(gen, mat_key, mat_ref, mesh_key)
            names.append(node_id)
            total += len(rows)
        if not names:
            self.skipped_reasons[gen.guid] = "none of its fronds has a parent"
            self.report_notes[gen.guid] = "skipped: none of its fronds has a parent"
            return
        self.expected_leaves += total
        self.report_notes[gen.guid] = (f"{total} fronds along their stems, in {len(names)} "
                                       f"{'layer' if len(names) == 1 else 'layers'} ({', '.join(names)})")

    def _leaf_mesh(self, gen: SpmGenerator, mat_key: str | None, mat_ref: str | None, cut: str | None = None) -> tuple:
        """``(mesh to use or None, its property, geometry)`` of a leaf generator's card."""
        mesh, mesh_key, note = self._resolve_mesh_asset(gen, mat_key, mat_ref, cut)
        geom = self._mesh_geometry(mesh) if mesh is not None and mesh.embedded else None
        if geom is not None and self.out_dir is not None and self.mesh_records.get(mesh.id, {}).get("obj"):
            return mesh, mesh_key, geom
        if geom is not None and self.out_dir is None:
            self._approx("embedded card meshes are not written without out_dir; card layers use quads")
        elif geom is not None:
            self._approx(f"{gen.name}: embedded mesh {mesh.name} could not be written; using quads")
        elif mesh is not None and mesh.filename:
            self._approx(f"{gen.name}: mesh asset {mesh.name} is an external file ({mesh.filename}); using quad cards")
        elif mesh is None and note not in ("", "material has no cutout mesh"):
            self._approx(f"{gen.name}: {note}; using quad cards")
        return None, mesh_key, geom

    def _leaf_groups(self, gen: SpmGenerator, kinds: list) -> list:
        """Which instances wear which of ``kinds``. What an instance carries tells it: children on anchors need a card
        with those anchors. The type then follows from the number the file draws for the instance; the shape among the
        cutouts of one material does not (that draw is not known), so it is dealt evenly, always the same way."""
        visible = [n for n in self.placed.get(gen.guid, []) if n.visible]
        out: list = [[] for _ in kinds]
        if len(kinds) == 1:
            return [visible]
        carried = self._carried_on_anchors(gen)
        anchors = [self._anchor_counts(gen, key, ref, cut) for key, ref, _, cut in kinds]
        wanted = set().union(*carried.values()) if carried else set()
        for i, n in enumerate(visible):
            where = self._where(n)
            has = carried.get(n.guid, {})
            fits = [all(a.get(k, 0) >= c for k, c in has.items()) if has else not wanted & a.keys() for a in anchors]
            fits = fits if any(fits) else [True] * len(kinds)
            shares = []
            for key, _, share, _ in kinds:
                for c, t in zip(_curves(gen, key[: -len("Material")] + "Weight"), where):
                    share *= _lerp(c, t)
                shares.append(max(0.0, share))
            shares = [s if ok else 0.0 for s, ok in zip(shares, fits)]
            if not any(shares):
                shares = [float(ok) for ok in fits]
            dealt = (i * 0.6180339887498949) % 1.0
            drawn = self._drawn(n, gen, "Leaves:Type")
            types = list(dict.fromkeys(k[0] for k in kinds))
            of_type = [sum(s for s, k in zip(shares, kinds) if k[0] == t) for t in types]
            kind = types[_picked(of_type, dealt if drawn is None else drawn)]
            out[_picked([s if k[0] == kind else 0.0 for s, k in zip(shares, kinds)], dealt)].append(n)
        return out

    def _carried_on_anchors(self, gen: SpmGenerator) -> dict:
        """``{instance: {kind of anchor: how many leaves it carries on them}}``."""
        kinds = {g.guid: self._anchor_kind(g) for g in self.model.generators.values()
                 if self.model.parent_of.get(g.guid) == gen.guid and _norm_type(g.type) in LEAF_TYPES}
        count: dict = {}
        for n in self.model.nodes:
            if kinds.get(n.generator_guid):
                key = (n.parent_guid, n.generator_guid)
                count[key] = count.get(key, 0) + 1
        out: dict = {}
        for (parent, child), c in count.items():
            row = out.setdefault(parent, {})
            row[kinds[child]] = max(c, row.get(kinds[child], 0))
        return out

    def _anchor_counts(self, gen: SpmGenerator, mat_key: str | None, mat_ref: str | None, cut: str | None = None) -> dict:
        mesh = self._resolve_mesh_asset(gen, mat_key, mat_ref, cut)[0]
        out: dict = {}
        for kind, _ in mesh_anchors(mesh) if mesh is not None else []:
            out[kind] = out.get(kind, 0) + 1
        return out

    @staticmethod
    def _anchor_kind(gen: SpmGenerator) -> int:
        return int(scalar(gen, "Generation:Anchors", 0.0) or 0)

    @staticmethod
    def _anchor_rows(mesh: SpmMesh | None, span: float) -> dict:
        """The anchors of a leaf mesh by kind, in heights of the card. Kind 0 is every anchor, in the order of the mesh."""
        out: dict = {}
        for kind, row in mesh_anchors(mesh) if mesh is not None else []:
            row = [_r(v / span, 5) for v in row[:9]] + [_r(v, 5) for v in row[9:]]
            for k in {0, kind}:
                out.setdefault(k, []).append(row)
        return out

    def _leaf_saved(self, gen: SpmGenerator, members: list, anc_guid: str, sides: dict, source: dict | None) -> tuple:
        """``saved`` rows of the leaves in ``members`` and the row number of each. ``source``: the leaves they sit on."""
        rows: list = []
        row_of: dict = {}
        nth: dict = {}
        kind = self._anchor_kind(gen)
        if source is not None and kind:
            # the file tells the anchor; without that, the k-th child of a leaf sits on its k-th anchor of the kind
            count: dict = {}
            anchors = source["anchors"].get(0, [])
            own = {id(a) for a in source["anchors"].get(kind, [])}
            places = [i for i, a in enumerate(anchors) if id(a) in own]
            for n in self.model.nodes:
                if n.generator_guid == gen.guid:
                    k = count[n.parent_guid] = count.get(n.parent_guid, -1) + 1
                    nth[n.guid] = n.anchor if 0 <= n.anchor < len(anchors) else places[k] if k < len(places) else -1
        for n in members:
            if source is not None:
                parent = source["rows"].get(n.parent_guid)
                if parent is None or (kind and nth[n.guid] < 0):
                    row = None
                else:  # off the anchors, only the place is known
                    row = [parent, nth[n.guid]] if kind else [parent] + [_r(c, 4) for c in self._to_meters(n.position)]
            else:
                parent = self._parent_row(n, anc_guid)
                row = None if parent is None else [parent] + [_r(c, 4) for c in self._to_meters(n.position)]
                if row is not None and n.guid in sides:
                    row.append(sides[n.guid])
            if row is not None:
                row_of[n.guid] = len(rows)
                rows.append(row)
        if source is None:  # the node lists its leaves stem by stem
            order = sorted(range(len(rows)), key=lambda i: rows[i][0])
            back = {old: new for new, old in enumerate(order)}
            rows = [rows[i] for i in order]
            row_of = {g: back[i] for g, i in row_of.items()}
        return rows, row_of

    def _map_foliage_layer(self, gen: SpmGenerator) -> None:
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
                          angle=20.0, orientation="follow_stem", tilt=25.0, tip_cluster=0, atlas_variants=[1.0])
            saved = self._saved_rows(gen, anc_guid, stems=False) if self.use_saved else []
            if saved:
                params.update(placement="saved", saved=saved)
                count_note = f"{len(saved)} leaves as saved in the file"
            self._add_node(_make_node(node_id, "leaves", **params))
            fog_node_type = "leaves"
            self.foliage_placement_ids.append(node_id)
            self.mapped_props[gen.guid] = {
                "select": "parent generator", "source_node": "parent generator",
                "count": "cached Nodes" if self.has_nodes else "default",
                "range_start": "Generation:First", "range_end": "Generation:Last", "size": size_source,
                "material": mat_key, "mesh": mesh_key,
            }
            expected_cards = len(saved) or int(count) * int(self.expected_by_level.get(anc_level, 0))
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
        rings_raw = scalar(gen, "Segments:Rings", None)
        rings = int(_clamp(round(rings_raw), 1, 8)) if rings_raw is not None else 4
        # a cap closes the open end of its own stem, with as many sides
        segments, capped = 8, []
        if self.use_saved:
            capped = sorted({row for n in self.model.nodes if n.generator_guid == gen.guid and n.visible
                             and (row := self._parent_row(n, anc_guid)) is not None})
            if not capped:
                self.skipped_reasons[gen.guid] = "none of its caps has a parent"
                self.report_notes[gen.guid] = "skipped: none of its caps has a parent"
                return
            segments = int(_clamp(round(self._tube(self.model.generators[anc_guid])[1]), 3, 24))
        # material: own reference, else the parent branch's bark material
        mat_key, mat_ref = self._material_ref(gen)
        if mat_ref is None:
            mat_ref = self.mapped_branch[anc_guid].get("bark_ref")
            mat_key = None
        material = self._ensure_material(mat_ref, "bark", gen)
        node_id = _unique_id(_slug(gen.name, "cap"), self.used_ids)
        params = dict(select=select, size=_r(size, 4), height=_r(height, 4),
                      lip_height=_r(lip_height, 4), lip_thickness=_r(lip_thickness, 4), slope=_r(slope, 4),
                      segments=segments, rings=rings)
        if capped:
            params.update(source_node=str(self.mapped_branch[anc_guid]["node_id"]), saved=capped, bottom=False)
        self._add_node(_make_node(node_id, "cap", **params))
        self.mapped_to[gen.guid] = node_id
        self.report_notes[gen.guid] = (f"cap on {select} (size {_r(size, 3)}, slope {_r(slope, 3)}, "
                                       f"material {material['name']})")
        self.mapped_props[gen.guid] = {k: v for k, v in {
            "select": "parent generator", "size": size_prop, "height": height_prop, "slope": slope_prop,
            "lip_height": "Cap:Lip:Height" if lip_h_prop is not None else None,
            "lip_thickness": "Cap:Lip:Thickness" if lip_t_prop is not None else None,
            "rings": "Segments:Rings" if rings_raw is not None else None, "material": mat_key,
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
        self._bind(gen, "rings", "Segments:Rings" if rings_raw is not None else None,
                   _inv("mul", 1.0) if (rings_raw is not None and 1.0 <= rings_raw <= 8.0) else None,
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
        rows = []
        for n in self.placed.get(gen.guid, []) if self.use_saved else []:
            row = self._parent_row(n, anc_guid) if n.visible else None
            if row is not None:
                rows.append([row] + [_r(c, 4) for c in self._to_meters(n.position)])
        if rows:
            params.update(source_node=str(self.mapped_branch[anc_guid]["node_id"]), saved=sorted(rows))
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
            self._set_ranges(gen)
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
                if rec.get("parents_from"):
                    edges.append({"from": f"{rec['parents_from']}.foliage", "to": f"{rec['placement_id']}.parents"})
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

    def _height(self) -> float:
        box = self.model.bounds
        return max(float(box["max"][2]) - max(float(box["min"][2]), 0.0), 0.1) if box else 30.0

    def _lod_params(self) -> dict:
        """The LOD chain: how much of the tree the file keeps in each LOD, and where it changes when the file says."""
        tree = next((g for g in self.model.generators.values() if _norm_type(g.type) == "tree"), None)
        if tree is None or prop(tree, "Dynamic LOD:Enabled") is not True:
            return {}
        count = int(_clamp(scalar(tree, "Dynamic LOD:Number", 3) or 3, 1, 8))
        parts = {"Branches": 0, "Leaves": 0, "Fronds": 0}
        for g in self.model.generators.values():
            kind = _norm_type(g.type)
            name = "Branches" if kind == "branch" else "Fronds" if kind == "frond" else "Leaves" if kind in LEAF_TYPES else None
            if name:
                parts[name] += self.model.instances.get(g.guid, 0)
        curves = {k: (prop(tree, "Dynamic LOD:" + k) or {}).get("profile") for k in parts}
        weights = {k: n for k, n in parts.items() if n and curves[k]}
        if not weights or count < 2:
            return {"lods": [1.0]} if count < 2 else {}
        lods = [_r(_clamp(sum(n * _lerp(curves[k], i / (count - 1)) for k, n in weights.items()) / sum(weights.values()),
                          0.01, 1.0), 3) for i in range(count)]
        out = {"lods": [min(lods[: i + 1]) for i in range(count)]}
        near, far = (scalar(tree, "Level of Detail:" + k, 0.0) or 0.0 for k in ("Near", "Far"))
        card = scalar(tree, "Level of Detail:Billboard start", 0.0) or 0.0
        if prop(tree, "Level of Detail:Enabled") is True and 0 < near < far:  # distances, seen with a 60 degree camera
            ends = [near + (far - near) * i / max(count - 2, 1) for i in range(count - 1)] + [max(card, far * 1.01)]
            out["lod_screen_sizes"] = [_r(_clamp(self._height() / (1.1547 * d), 0.001, 1.0), 4) for d in ends]
        return out

    def _wind_params(self) -> dict:
        """The wind of the file in our terms. Its distances are lengths, ours are angles of the part that bends."""
        fan = self.model.wind
        if not fan:
            return {}

        def number(name):
            return float(scalar(fan, name, 0.0) or 0.0)

        def lean(name, length):
            on = prop(fan, name + ":Enabled") is not False
            return _r(math.degrees(math.atan2(max(number(name + ":Bend"), 0.0), max(length, 0.1))) if on else 0.0, 1)

        paths = [np.array(self.stem_path[n.guid]) for n in self.model.nodes  # branches of the trunk, above the roots
                 if self.stem_path.get(n.guid) is not None and (up := self._parent_stem(n)) is not None
                 and self._parent_stem(up) is None]
        lengths = [np.linalg.norm(np.diff(p, axis=0), axis=1).sum() for p in paths
                   if len(p) > 1 and p[0, 1] > 0.1 * self._height() * self.scale]
        reach = float(np.mean(lengths)) / self.scale if lengths else 0.3 * self._height()
        ripple = prop(fan, "SDK Ripple Motion:Enabled") is not False
        return {
            "wind_sway": _clamp(lean("SDK Shared Motion", self._height()), 0.0, 30.0),
            "wind_sway_speed": _r(_clamp(number("SDK Shared Motion:Speed"), 0.02, 3.0), 3),
            "wind_branch": _clamp(lean("SDK Branch Motion:Level 1", reach), 0.0, 60.0),
            "wind_branch_speed": _r(_clamp(number("SDK Branch Motion:Level 1:Speed"), 0.02, 5.0), 3),
            "wind_independence": _r(_clamp(number("SDK Branch Motion:Level 1:Independence") / 10.0, 0.0, 1.0), 3),
            "wind_flutter": _r(_clamp(number("SDK Ripple Motion:Directional") * self.scale, 0.0, 0.3) * ripple, 4),
            "wind_flutter_speed": _r(_clamp(number("SDK Ripple Motion:Speed"), 0.1, 12.0), 3),
            "wind_twist": _r(_clamp(number("SDK Ripple Motion:Planar") * self.scale, 0.0, 0.3) * ripple, 4),
        }

    def run(self) -> tuple[dict, dict]:
        from .project import new_document

        self._build_skeleton()
        self._resolve_bark_refs()
        self._build_bark_meshers()
        self._prepare_mesh_assets()
        self._map_remaining()

        self._add_seasons()
        out_id = self._claim_id("out", "out")
        out_params = dict(name=self.slug_name, species=self._species(), wind_data=True, collision=True,
                          **self._lod_params(), **self._wind_params())
        if self.model.capsules:
            out_params["collision_saved"] = [[_r(v, 4) for v in (*self._to_meters(a), *self._to_meters(b), r * self.scale)]
                                             for a, b, r in self.model.capsules]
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
        if self.out_dir is not None:
            spm_fit.fit(self, doc)

        made = {n["id"]: n.get("params", {}) for n in self.nodes}
        spm_generators = {}
        for gen in self.gens:
            node_id = self.mapped_to.get(gen.guid)
            spm_generators[gen.guid] = {
                "type": gen.type,
                "name": gen.name,
                "node": node_id if gen is not self.tree_gen else None,
                **({"nodes": [r["node"] for r in self.leaf_rows[gen.guid]]}
                   if len(self.leaf_rows.get(gen.guid, [])) > 1 else {}),
                "props": {k: v for k, v in self.mapped_props.get(gen.guid, {}).items() if v is not None},
                "bindings": self._bindings_of(gen.guid, made.get(node_id, {})),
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
        if self.model.light is not None:
            doc["source"]["spm"]["light"] = self.model.light
        report = self._build_report()
        return doc, report


def _base_approximations() -> list:
    return [
        f"units converted from feet to meters (x{DEFAULT_SCALE:g} by default); the tree is regenerated in "
        "+Y-up space",
        "generation modes, curves and placement are approximated as counts, ranges and simple curves",
        "leaf and fin sizes are converted from feet to meters (clamped to 0.02-3.0 m)",
        "brightness, contrast, saturation, tint and range set on a map are written into a copy of its texture; "
        "normal maps are assumed OpenGL (+Y up)",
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
