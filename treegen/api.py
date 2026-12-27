"""The headless API: every front end (CLI, server, future MCP and desktop shells) calls these functions.

JSON-friendly inputs and outputs; geometry stays in numpy inside ``TreeResult``.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from . import __version__, graph, nodes, project
from .mesh import WIND_LAYOUT, Mesh, bounds, finite_check, merge_by_material
from .nodes.output import IMPOSTOR_DEFAULT, IMPOSTOR_QUALITY, wind_profile
from .skeleton import Skeleton

_CACHE = graph.Cache(limit=512)

EXPORT_FORMATS = ("glb", "gltf", "fbx", "obj", "usda")


@dataclass
class Lod:
    index: int
    detail: float
    meshes: list  # list[Mesh]
    screen_size: float
    shadow: list = field(default_factory=list)

    @property
    def triangles(self) -> int:
        return sum(m.triangle_count for m in self.meshes)

    @property
    def vertices(self) -> int:
        return sum(m.vertex_count for m in self.meshes)


@dataclass
class TreeResult:
    name: str
    lods: list
    materials: dict  # name -> Material
    settings: dict
    skeleton: Skeleton
    warnings: list
    stats: dict
    metadata: dict
    impostor: Any = None
    bones: Any = None  # treegen.bones.Bones when the tree output asks for them


# ---- catalog, documents, validation ------------------------------------------------------------------------------


def describe_nodes() -> dict:
    return nodes.catalog()


def presets() -> list[str]:
    from .presets import PRESETS

    return sorted(PRESETS)


def preset_categories() -> dict:
    """Preset name -> category, when ``treegen.presets`` defines ``PRESET_CATEGORIES`` (else empty)."""
    from . import presets as _presets

    return dict(getattr(_presets, "PRESET_CATEGORIES", {}) or {})


def new_project(preset: str = "broadleaf", name: str | None = None) -> dict:
    from .presets import PRESETS

    if preset not in PRESETS:
        raise ValueError(f"unknown preset {preset!r}; choose one of {sorted(PRESETS)}")
    return PRESETS[preset](name) if name else PRESETS[preset]()


def _impostor_issues(doc: dict) -> list[dict]:
    issues = []
    for i, n in enumerate(doc.get("graph", {}).get("nodes", [])):
        if n.get("type") != "tree_output":
            continue
        p = (n.get("params") or {})
        imp = p.get("impostor")
        if imp is not None:
            path = f"graph.nodes[{i}].params.impostor"
            unknown = set(imp) - set(IMPOSTOR_DEFAULT)
            if unknown:
                issues.append({"node": n["id"], "path": path, "message": f"unknown keys {sorted(unknown)}"})
            if imp.get("grid", 8) not in (6, 8, 12, 16):
                issues.append({"node": n["id"], "path": path + ".grid", "message": "grid must be 6, 8, 12 or 16"})
            if imp.get("layout", "hemi") not in ("hemi", "full"):
                issues.append({"node": n["id"], "path": path + ".layout", "message": "layout must be hemi or full"})
            fp = imp.get("frame_px", 256)
            if not isinstance(fp, int) or fp < 32 or fp > 1024 or fp % 8:
                issues.append({"node": n["id"], "path": path + ".frame_px", "message": "frame_px: 32-1024, multiple of 8"})
            if imp.get("strips", 8) not in (1, 2, 4, 8):
                issues.append({"node": n["id"], "path": path + ".strips", "message": "strips must be 1, 2, 4 or 8"})
            if imp.get("normal_scale", 0.5) not in (0.25, 0.5, 1, 1.0):
                issues.append({"node": n["id"], "path": path + ".normal_scale", "message": "normal_scale: 0.25, 0.5 or 1"})
        lods = p.get("lods")
        if lods is not None:
            if not lods or not all(isinstance(x, (int, float)) and 0 < x <= 1 for x in lods):
                issues.append({"node": n["id"], "path": f"graph.nodes[{i}].params.lods",
                               "message": "lods must be a non-empty list of fractions in (0, 1]"})
            elif any(b > a for a, b in zip(lods, lods[1:])):
                issues.append({"node": n["id"], "path": f"graph.nodes[{i}].params.lods",
                               "message": "lods must go from more to less detail"})
    return issues


def validate(doc: Any) -> dict:
    """``{"ok", "errors", "warnings"}``. Issues of nodes that do not feed the output are warnings."""
    errors = project.validate_shell(doc)
    warnings: list[dict] = []
    if not errors:
        try:
            doc = project.migrate(doc)
        except project.ProjectError as e:
            errors.append({"node": None, "path": "schema_version", "message": str(e)})
    if not errors:
        errors, warnings = graph.split_issues(doc, graph.check(doc))
        errors += _impostor_issues(doc)
        if not any(n.get("type") == "tree_output" for n in doc["graph"]["nodes"]):
            errors.append({"node": None, "path": "graph.nodes", "message": "the graph needs a tree_output node"})
        for p in project.absolute_paths(doc):
            errors.append({"node": None, "path": p, "message": "absolute path: use a path relative to the project"})
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def _output_node(doc: dict) -> dict:
    return next(n for n in doc["graph"]["nodes"] if n["type"] == "tree_output")


def _output_params(doc: dict) -> dict:
    return nodes.REGISTRY["tree_output"].full_params(_output_node(doc).get("params"))


def _find_skeleton(doc: dict, results: dict) -> Skeleton:
    edges, _ = graph.parse_edges(doc)
    by_id = {n["id"]: n for n in doc["graph"]["nodes"]}
    for e in edges:
        if by_id.get(e.dst, {}).get("type") == "bark_mesher" and e.dst_port == "skeleton" and e.src in results:
            return results[e.src][e.src_port]
    best = Skeleton()
    for out in results.values():
        for v in out.values():
            if isinstance(v, Skeleton) and len(v.stems) > len(best.stems):
                best = v
    return best


def tree_stems(doc: dict, base_dir: str = ".", cache: graph.Cache | None = _CACHE, cancel=None) -> dict:
    """Every stem of the full-detail tree, for the hand editing of the 3D view: its path (``stem_edits.paths``), the
    node that grew it, parent, level, place on the parent, points and radii. Hidden stems are listed too."""
    from .stem_edits import paths

    doc = project.migrate(doc)
    params = _output_params(doc)
    results, _ = graph.evaluate(doc, base_dir=base_dir, cache=cache, cancel=cancel,
                                options={"detail": min(1.0, max(0.02, float((params["lods"] or [1.0])[0])))})
    skel = _find_skeleton(doc, results)
    gone = skel.gone
    return {"stems": [
        {"path": path, "node": s.node, "parent": s.parent, "level": s.level, "at": round(float(s.parent_t), 5),
         "points": np.round(s.points, 4).ravel().tolist(), "radii": np.round(s.radii, 5).tolist(),
         **({"hidden": True} if gone[i] else {}), **({"drawn": True} if s.drawn else {})}
        for i, (s, path) in enumerate(zip(skel.stems, paths(skel)))]}


def suggested_screen_sizes(n: int, impostor: bool) -> list[float]:
    """Screen height fraction where each LOD stops being used (Unity LOD Group style). The impostor takes over at 12%:
    about 130 pixels on a 1080p screen, half of what one of its default frames holds."""
    if impostor:
        ratio = max(0.45, 0.24 ** (1 / max(n - 1, 1)))  # long chains stay above the 12%
        return [round(0.5 * ratio ** k, 4) for k in range(n - 1)] + [0.12]
    sizes = [round(0.5 * (0.45 ** k), 4) for k in range(n)]
    sizes[-1] = 0.02
    if n > 1:
        sizes[-1] = min(sizes[-1], sizes[-2] * 0.6)
    return sizes


def switch_sizes(params: dict, impostor: bool | None = None) -> list[float]:
    """Switch size of every LOD of a tree_output node: its own list, or the suggested one. ``impostor``: whether the
    card follows the last mesh (None = as the node says)."""
    if impostor is None:
        impostor = bool({**IMPOSTOR_DEFAULT, **(params.get("impostor") or {})}["enabled"])
    return params["lod_screen_sizes"] or suggested_screen_sizes(len(params["lods"] or [1.0]), impostor)


def _crown_ao(meshes: list[Mesh], centre: np.ndarray, radii: np.ndarray) -> None:
    for m in meshes:
        if not m.vertex_count:
            continue
        q = (m.positions - centre) / radii
        rn = np.sqrt((q ** 2).sum(axis=1))
        ao = 0.35 + 0.65 * np.clip(rn, 0, 1) ** 0.8
        if m.kind == "bark":
            ao = np.maximum(ao, 0.55)
        m.color0 = m.color0.copy()
        m.color0[:, 3] = ao.astype(np.float32)


def _capsules(skel: Skeleton, saved=()) -> list[dict]:
    if not skel.stems:
        return []
    rows = [[float(v) for v in r] for r in saved or () if isinstance(r, (list, tuple)) and len(r) == 7]
    if rows:
        return [{"stem": 0, "a": [round(v, 4) for v in r[:3]], "b": [round(v, 4) for v in r[3:6]], "radius": round(r[6], 4)}
                for r in rows]
    trunk_r = max((float(s.radii[0]) for s in skel.stems if s.level == 0), default=0.1)
    out = []
    for i, s in enumerate(skel.stems):
        if s.level > 1 or s.radii[0] < 0.35 * trunk_r:
            continue
        n = len(s.points)
        pieces = 3 if s.level == 0 else 2
        cuts = np.linspace(0, n - 1, pieces + 1).astype(int)
        for a, b in zip(cuts[:-1], cuts[1:]):
            if b <= a:
                continue
            r = float(s.radii[a:b + 1].mean())
            if r < 0.25 * trunk_r:
                break
            out.append({"stem": i, "a": [round(float(x), 4) for x in s.points[a]],
                        "b": [round(float(x), 4) for x in s.points[b]], "radius": round(r, 4)})
    return out


def build(doc: dict, base_dir: str = ".", lods: list[int] | None = None, cache: graph.Cache | None = _CACHE,
          impostor: bool | str | None = None, detail_scale: float = 1.0, cancel=None) -> TreeResult:
    """Evaluate the graph once per LOD and return meshes, materials, metadata and stats.

    ``lods``: only these LOD indices (the editor previews one LOD); None = all. ``impostor``: bake the impostor
    (None = when enabled in tree_output and every LOD is built; a name of ``IMPOSTOR_QUALITY`` = bake it that sharp,
    whatever the node says). ``detail_scale``: preview draft quality
    multiplier on every LOD's detail fraction (1.0 = the document as is). ``cancel``: callable returning True to
    abandon the build (raises ``graph.BuildCancelled``).
    """
    t0 = time.perf_counter()
    doc = project.migrate(doc)
    out_node = _output_node(doc)
    params = _output_params(doc)
    imp_cfg = dict(IMPOSTOR_DEFAULT)
    imp_cfg.update(params.get("impostor") or {})
    if isinstance(impostor, str):
        if impostor not in IMPOSTOR_QUALITY:
            raise ValueError(f"unknown impostor quality {impostor!r}; choose from {list(IMPOSTOR_QUALITY)}")
        imp_cfg.update(IMPOSTOR_QUALITY[impostor])
    fractions = [float(x) for x in (params["lods"] or [1.0])]
    season = {} if params["season"] == "none" else {"season": params["season"]}
    want = list(range(len(fractions))) if lods is None else [i for i in lods if 0 <= i < len(fractions)]
    # A partial build (editor preview, per-LOD stats) never bakes; its sizes are those of the full export.
    screen = switch_sizes(params, impostor if lods is None else None)
    name = params["name"] or "tree"
    warnings: list[dict] = []
    built: list[Lod] = []
    skeleton = Skeleton()
    materials: dict = {}
    crown = None
    for i in want:
        detail = min(1.0, max(0.02, fractions[i] * float(detail_scale)))
        if cancel is not None and cancel():
            raise graph.BuildCancelled()
        results, warns = graph.evaluate(doc, base_dir=base_dir, cache=cache, options={"detail": detail, **season},
                                        cancel=cancel)
        if i == want[0]:
            warnings += warns
        res = results[out_node["id"]]["result"]
        if not skeleton.stems:
            skeleton = _find_skeleton(doc, results).visible()
        meshes = [m for m in res["meshes"] if m.vertex_count]
        if params["merge_by_material"]:
            meshes = merge_by_material(meshes)
        named = []
        for m in meshes:
            mm = Mesh(**{**m.__dict__})
            mm.name = f"{name}_LOD{i}_{m.material.name}"
            named.append(mm)
            materials.setdefault(m.material.name, m.material)
        if crown is None:
            leaves = [m.positions for m in named if m.kind == "leaves" and m.vertex_count]
            pts = np.concatenate(leaves) if leaves else (np.concatenate([m.positions for m in named]) if named
                                                         else np.zeros((1, 3)))
            lo, hi = pts.min(0), pts.max(0)
            crown = ((lo + hi) / 2, np.maximum((hi - lo) / 2, 0.1))
        _crown_ao(named, *crown)
        for m in named:
            for problem in finite_check(m):
                warnings.append({"node": None, "message": problem})
            if m.vertex_count > 65535:
                warnings.append({"node": None, "message": f"{m.name}: {m.vertex_count} vertices (over 65,535: "
                                                          "some engines need 32-bit indices)"})
        lod = Lod(i, detail, named, float(screen[i]) if i < len(screen) else 0.01)
        if params["shadow_proxy"]:
            if cancel is not None and cancel():
                raise graph.BuildCancelled()
            sres, _ = graph.evaluate(doc, base_dir=base_dir, cache=cache,
                                     options={"detail": min(detail * 0.3, 0.12), **season}, cancel=cancel)
            sh = [m for m in sres[out_node["id"]]["result"]["meshes"] if m.vertex_count]
            sh = merge_by_material(sh)
            lod.shadow = []
            for m in sh:
                mm = Mesh(**{**m.__dict__})
                mm.name = f"{name}_LOD{i}_Shadow_{m.material.name}"
                lod.shadow.append(mm)
        if cancel is not None and cancel():
            raise graph.BuildCancelled()
        built.append(lod)

    all_meshes = [m for lod in built for m in lod.meshes]
    lo, hi = bounds(all_meshes) if all_meshes else (np.zeros(3), np.zeros(3))
    trunk = [s for s in skeleton.stems if s.level == 0]
    leaf_pts = [m.positions for lod in built[:1] for m in lod.meshes if m.kind == "leaves" and m.vertex_count]
    if leaf_pts:
        lp = np.concatenate(leaf_pts)
        crown_r = float(np.sqrt(lp[:, 0] ** 2 + lp[:, 2] ** 2).max())
    else:
        crown_r = float(max(abs(lo[0]), abs(lo[2]), abs(hi[0]), abs(hi[2])))
    metadata = {
        "name": name,
        "species": params["species"],
        **season,
        "units": "meters",
        "up_axis": "+Y",
        "height_m": round(float(hi[1] - min(lo[1], 0.0)), 4),
        "crown_radius_m": round(crown_r, 4),
        "trunk_base_radius_m": round(max((float(s.radii[0]) for s in trunk), default=0.0), 4),
        "bounds": {"min": [round(float(x), 4) for x in lo], "max": [round(float(x), 4) for x in hi]},
        "lods": [{"index": l.index, "detail": l.detail, "screen_size": l.screen_size, "triangles": l.triangles,
                  "vertices": l.vertices, "meshes": [m.name for m in l.meshes],
                  **({"shadow_meshes": [m.name for m in l.shadow]} if l.shadow else {})} for l in built],
        "wind": {**wind_meaning(), "profile": wind_profile(params)} if params["wind_data"] else None,
        "collision_capsules": _capsules(skeleton, params["collision_saved"]) if params["collision"] else [],
        "wind_fade_distance_hint": "fade wind amplitude to 0 before the last LOD switch",
    }
    rig = None
    if params["bones"] and skeleton.stems:
        from . import bones

        rig = bones.make(skeleton, params["bone_levels"], params["bones_per_stem"], params["bones_max"])
        metadata["bones"] = rig.metadata()
    result = TreeResult(name=name, lods=built, materials=materials, settings=params, skeleton=skeleton,
                        warnings=warnings, stats={}, metadata=metadata, bones=rig)
    bake = imp_cfg["enabled"] if impostor is None else impostor
    if bake and lods is None:
        from .impostor import bake_impostor

        result.impostor = bake_impostor(result, imp_cfg, base_dir)
        metadata["impostor"] = result.impostor.metadata()
    leaves_n = 0
    if built:
        leaves_n = sum(m.cards for m in built[0].meshes)
    result.stats = {
        "build_ms": round((time.perf_counter() - t0) * 1000, 1),
        "stems": len(skeleton.stems),
        "levels": skeleton.max_level + 1,
        "leaf_cards": leaves_n,
        "lods": [{"index": l.index, "triangles": l.triangles, "vertices": l.vertices} for l in built],
        "warnings": len(warnings),
    }
    return result


def wind_meaning() -> dict:
    return {
        "layout": WIND_LAYOUT,
        "COLOR_0.r": "detail flutter weight: at most 0.35 on wood, 0.5 where a leaf leaves its twig, 1 at its tip",
        "COLOR_0.g": "phase, random per stem (per leaf on cards), 0-1",
        "COLOR_0.b": "branch bend weight, 0 at the stem base, grows to the tip",
        "COLOR_0.a": "crown ambient occlusion, darker inside",
        "TEXCOORD_1.xy": "pivot of the stem this vertex bends around: x, y (object space, meters)",
        "TEXCOORD_2.x": "pivot z",
        "TEXCOORD_2.y": "hierarchy level, normalized: 0 trunk, 1 deepest",
    }


# ---- export ------------------------------------------------------------------------------------------------------


def export(doc: dict, fmt: str | list[str], out_dir: str, base_dir: str = ".", result: TreeResult | None = None,
           fbx_via: str = "native", textures: bool = True, atlas: bool = False, cards: dict | None = None,
           impostor: bool | str | None = None, variant: dict | None = None) -> dict:
    """Build (unless ``result`` is given) and write files. Returns ``{"files": [...], "warnings": [...]}``.

    ``impostor``: ``None`` follows ``tree_output.impostor.enabled``; ``True`` bakes and exports it even when the
    node has it off; ``False`` leaves it out; ``"light"``, ``"standard"``, ``"high"`` or ``"max"`` bakes it that sharp
    (``IMPOSTOR_QUALITY``). When it is left out only because the node has it off, the result
    carries a warning saying so.

    ``textures=False``: no texture files and no texture links in the materials (factors only); the impostor, whose
    atlases are textures, is left out too.

    ``atlas=True``: one material, one texture set, one mesh per LOD, UVs already remapped (layout in
    ``<name>_export.json`` under ``"atlas"``; see ``treegen.atlas``).

    ``cards={"planes": 1-4, "px": 128-2048 (default 512), "only": False}``: also write the plant as textured
    vegetation cards (``<name>_Card.<ext>``, ``<name>_Card_BaseColor.png``, ``<name>_Card_Normal.png``; manifest key
    ``"cards"``); ``only=True`` writes just those files and the manifest. See ``treegen.vegcards``.

    ``variant``: set by ``export_variants``, for the manifest and the names of the textures the variants share.
    """
    from . import export as ex

    fmts = [fmt] if isinstance(fmt, str) else list(fmt)
    for f in fmts:
        if f not in EXPORT_FORMATS:
            raise ValueError(f"unknown format {f!r}; choose from {list(EXPORT_FORMATS)}")
    if cards:
        from .vegcards import normalize_options

        cards = normalize_options(cards)  # fail before the (slow) build on bad options
    if result is None:
        only_cards = bool(cards and cards["only"])
        result = build(doc, base_dir=base_dir, impostor=False if (not textures or only_cards) else impostor,
                       lods=[0] if only_cards else None)
    else:
        only_cards = False
    info = ex.write_all(result, fmts, out_dir, fbx_via=fbx_via, textures=textures, atlas=atlas, cards=cards,
                        variant=variant)
    if impostor is None and textures and not only_cards and result.impostor is None:
        info.setdefault("warnings", []).append({
            "node": None,
            "message": "impostor not exported: 'Export the impostor' is off on the tree output node "
                       "(turn it on, or use 'Include impostor' in the export dialog / --impostor)"})
    return info


def export_variants(doc: dict, fmt: str | list[str], out_dir: str, variants, base_dir: str = ".", **options) -> dict:
    """Several trees of one project, in size classes, plus ``<name>_variants.json`` (``treegen.variants``).

    ``variants``: ``{"sapling": 1, "young": 2, "mature": 3, "dead": 1}``, ``"sapling:1,mature:3"`` or ``"4"``.
    ``options``: ``fbx_via``, ``textures``, ``atlas``, ``cards`` and ``impostor``, as in ``export``.
    """
    from . import variants as v

    return v.export(doc, [fmt] if isinstance(fmt, str) else list(fmt), out_dir, variants, base_dir, **options)


def build_preview_glb(doc: dict, base_dir: str = ".", lod: int = 0, cache: graph.Cache | None = _CACHE,
                      detail_scale: float = 1.0, cancel=None) -> tuple[bytes, dict]:
    """One LOD as GLB bytes for the editor viewport, plus stats and warnings.

    ``detail_scale`` < 1 renders a draft (preview quality multiplier); ``info["draft"]`` says so. ``cancel``:
    callable returning True to abandon the build (raises ``graph.BuildCancelled``).
    """
    from .io.gltf import glb_bytes
    from .textures import TextureExporter

    result = build(doc, base_dir=base_dir, lods=[lod], cache=cache, impostor=False, detail_scale=detail_scale,
                   cancel=cancel)
    if cancel is not None and cancel():
        raise graph.BuildCancelled()
    tex = TextureExporter(prefix=result.name, target="gltf", level=1, through_px=512)
    # the skeleton is drawn from the metadata: turning bones on sends the same mesh again
    plain = replace(result, bones=None, settings={**result.settings, "leaf_instances": False},
                    metadata={k: v for k, v in result.metadata.items() if k != "bones"})
    data = glb_bytes(plain, tex)
    # the pictures each material really uses, also those that come from a texture pack's manifest
    used = {m.name: {slot: r.abs_path.replace("\\", "/") for slot, r in m.textures.items() if r.data is None}
            for m in result.materials.values()}
    info = {"stats": result.stats, "materials": used, "warnings": result.warnings + tex.warnings, "metadata": result.metadata,
            "skeleton": skeleton_lines(result.skeleton), "draft": bool(detail_scale < 0.999)}
    return data, info


def build_impostor_preview(doc: dict, base_dir: str = ".", cache: graph.Cache | None = _CACHE) -> tuple[dict, dict]:
    """The impostor atlases (file name -> PNG bytes) and metadata for the editor preview, baked as on export."""
    result = build(doc, base_dir=base_dir, cache=cache, impostor=True)
    imp = result.impostor
    return dict(imp.files), {**imp.metadata(), "bake_ms": imp.bake_ms, "base_color": imp.base_color_file(),
                             "normal_depth": f"{result.name}_Impostor_NormalDepth.png"}


def skeleton_lines(skel: Skeleton, limit: int = 20000) -> list:
    """Stem polylines for the editor's 'show skeleton' overlay (display only, not geometry building)."""
    out, total = [], 0
    for s in skel.stems:
        pts = np.round(s.points, 4).tolist()
        total += len(pts)
        if total > limit:
            break
        out.append({"level": s.level, "points": pts})
    return out


THUMBNAIL_VIEW = (0.62, 0.38, 0.69)  # tree -> camera: three-quarter view, slightly from above


def render_thumbnail(doc: dict, base_dir: str = ".", size: int = 256) -> bytes:
    """A ``size`` x ``size`` RGBA PNG of the tree (transparent background) for galleries.

    Builds the lowest-detail LOD that still has leaves (the document's last LOD first) and renders one shaded frame
    with the impostor rasteriser (textures and alpha masks respected). Raises ``ValueError`` on a document with
    blocking errors. Deterministic: same document and textures, same bytes.
    """
    from .impostor import render_view
    from .nodes.base import REGISTRY

    size = int(size)
    if not 16 <= size <= 2048:
        raise ValueError("thumbnail size must be 16-2048 px")
    check = validate(doc)
    if not check["ok"]:
        e = check["errors"][0]
        raise ValueError(f"{e.get('path') or ''}: {e['message']}".lstrip(": "))
    doc = project.migrate(doc)
    params = REGISTRY["tree_output"].full_params(_output_node(doc).get("params"))
    n = len(params["lods"] or [1.0])
    cache = graph.Cache(limit=256)  # private: a gallery of thumbnails never churns the editor's cache
    meshes: list = []
    for i in range(n - 1, -1, -1):
        result = build(doc, base_dir=base_dir, lods=[i], cache=cache, impostor=False)
        got = [m for m in (result.lods[0].meshes if result.lods else []) if m.vertex_count]
        if got and (not meshes or any(m.kind == "leaves" for m in got)):
            meshes = got
        if any(m.kind == "leaves" for m in meshes):
            break
    return render_view(meshes, THUMBNAIL_VIEW, size)


def rebase_paths(doc: dict, old_dir: str, new_dir: str) -> tuple[dict, int]:
    """A copy of ``doc`` whose relative file references (texture params, ``path`` params such as
    ``pbrgen_manifest`` and the mesh input file) still point to the same files when the project file moves from
    ``old_dir`` to ``new_dir``. Returns ``(doc, number of rewritten paths)``.
    """
    import copy

    from .bundle import _refs

    doc = copy.deepcopy(doc)
    changed = 0
    for params, key, kind in _refs(doc):
        rel = params[key] if kind == "path" else params[key]["path"]
        if os.path.isabs(rel) or rel.startswith("/") or (len(rel) > 1 and rel[1] == ":"):
            continue
        target = os.path.normpath(os.path.join(old_dir, rel))
        try:
            new = os.path.relpath(target, new_dir).replace("\\", "/")
        except ValueError:  # another drive (Windows): leave it
            continue
        if new == rel:
            continue
        changed += 1
        if kind == "path":
            params[key] = new
        else:
            params[key] = {**params[key], "path": new}
    return doc, changed


def import_mesh_info(path: str) -> dict:
    from .io import read_mesh

    m = read_mesh(path)
    lo, hi = m.positions.min(0), m.positions.max(0)
    return {"path": path, "vertices": m.vertex_count, "triangles": m.triangle_count,
            "bounds": {"min": lo.round(4).tolist(), "max": hi.round(4).tolist()}}


def import_manifest_info(path: str, base_dir: str) -> dict:
    from .material import read_manifest

    slots, extras, notes = read_manifest(path, base_dir)
    return {"pbrgen_manifest": os.path.relpath(path, base_dir).replace("\\", "/"), "slots": slots, "extras": extras,
            "notes": notes}


def import_speedtree(path: str, name: str | None = None, scale: float | None = None,
                     out_dir: str | None = None) -> dict:
    """Read a SpeedTree .spm / .stt file and return {"doc": treegen document, "report": {...}}.

    When ``out_dir`` is given, referenced textures and embedded card meshes are written beside the project under
    ``<out_dir>/<name>_textures/`` and ``<out_dir>/<name>_meshes/`` and the document refers to them with relative
    paths. Without it, materials keep factors/settings but no texture file params.
    """
    from . import spm

    doc, report = spm.convert(path, name=name, scale=0.3048 if scale is None else float(scale), out_dir=out_dir)
    return {"doc": doc, "report": report}


def spm_original_path(doc: Any) -> str | None:
    """The original ``.spm`` / ``.stt`` path recorded when ``doc`` was imported, or None."""
    if not isinstance(doc, dict):
        return None
    source = doc.get("source")
    if not isinstance(source, dict):
        return None
    spm_meta = source.get("spm")
    if not isinstance(spm_meta, dict):
        return None
    original = spm_meta.get("original")
    if isinstance(original, str) and original.strip():
        return original
    return None


def export_spm(doc: dict, out_path: str, base_dir: str = ".", write_back: bool = False,
                     original: str | None = None, allow_overwrite: bool | None = None) -> dict:
    """Write a ``.spm`` from ``doc`` and return the report of ``treegen.spm_write.write``.

    ``write_back=True`` (or an explicit ``original``) patches the original .spm file recorded on the document
    (``doc.source.spm.original``) keeping everything else as it was; otherwise a new project is synthesized.
    ``allow_overwrite``: True allows replacing the original file, False refuses it, None allows it only when
    ``write_back`` asked for the original as the output path.
    """
    from .spm_write import write

    return write(doc, out_path, base_dir=base_dir, write_back=write_back, original=original,
                 allow_overwrite=allow_overwrite)


def list_engines() -> list[dict]:
    """The engine support folders (unity, godot, unreal) and whether each is present in this build."""
    from . import engines

    return engines.list_engines()


def install_engine_package(engine: str, dest: str, as_zip: bool = False, overwrite: bool = True) -> dict:
    """Install the engine support package into a project or folder, or write it as a zip (``treegen.engines``).
    Raises ``treegen.engines.EngineError``."""
    from . import engines

    return engines.install_engine_package(engine, dest, as_zip=as_zip, overwrite=overwrite)


def version() -> str:
    return __version__
