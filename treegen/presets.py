"""Sample projects (``askrgarden-cli new --preset``). Our own parameter sets; no other tool's presets were copied."""

from __future__ import annotations

from .nodes.base import REGISTRY
from .project import new_document
from .seasons import temperate


def _node(nid: str, ntype: str, **params) -> dict:
    full = REGISTRY[ntype].full_params(params)
    return {"id": nid, "type": ntype, "params": full}


def _edges(*pairs: tuple[str, str]) -> list[dict]:
    return [{"from": a, "to": b} for a, b in pairs]


def _layout(skeleton: list[str], meshing: list[str]) -> dict:
    """Two rows that fit the editor's graph pane: the skeleton chain on top, materials, meshers and output below."""
    pos = {nid: [x * 190, 0] for x, nid in enumerate(skeleton)}
    pos.update({nid: [x * 190, 190] for x, nid in enumerate(meshing)})
    return {"positions": pos, "viewport": {"x": 40, "y": 60, "zoom": 0.85}}


def _meshing_edges(last: str, leaves: str) -> list[tuple[str, str]]:
    """The usual tail: the last skeleton node feeds leaves and bark; materials feed meshers; meshers feed the output."""
    return [(f"{last}.skeleton", f"{leaves}.skeleton"), (f"{last}.skeleton", "bark.skeleton"),
            ("bark_mat.material", "bark.material"), (f"{leaves}.foliage", "foliage.foliage"),
            ("leaf_mat.material", "foliage.material"), ("bark.mesh", "out.meshes"), ("foliage.mesh", "out.meshes")]


MESHING_ROW = ["bark_mat", "bark", "leaf_mat", "foliage", "out"]


def broadleaf(name: str = "Broadleaf") -> dict:
    nodes = [
        _node("trunk", "trunk", length={"value": 7.5, "variance": 0.6}, base_radius=0.28, wobble=0.06),
        _node("boughs", "branches", count={"value": 12, "variance": 2}, range_start=0.32, range_end=0.93,
              angle={"curve": [[0, 70], [1, 35]], "domain": "along_parent"},
              length_of_parent={"curve": [[0, 0.58], [0.5, 0.52], [1, 0.24]], "domain": "along_parent"},
              radius_ratio=0.6, up_bend=25, gravity=8, segments=10),
        _node("twigs", "branches", count={"value": 8, "variance": 2}, range_start=0.2, range_end=0.98,
              angle=45, length_of_parent={"curve": [[0, 0.45], [1, 0.2]], "domain": "along_parent"},
              radius_ratio=0.5, up_bend=10, gravity=15, segments=5, placement="alternate"),
        _node("radius", "radius_rule", exponent=2.3, min_tip_radius=0.006, flare=0.5),
        _node("leaves", "leaves", count={"value": 12, "variance": 3}, range_start=0.25,
              size={"value": 0.34, "variance": 0.07}, tip_cluster=2),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.36, 0.27, 0.2, 1.0],
              roughness_factor=0.92, tile_size_m=0.9),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.25, 0.45, 0.14, 1.0],
              roughness_factor=0.6, alpha_mode="mask", double_sided=True, seasons=temperate(),
              translucency_factor=0.4),
        _node("bark", "bark_mesher"),
        _node("foliage", "leaf_mesher"),
        _node("out", "tree_output", name=name.lower().replace(" ", "_")),
    ]
    edges = _edges(("trunk.skeleton", "boughs.parent"), ("boughs.skeleton", "twigs.parent"),
                   ("twigs.skeleton", "radius.skeleton"), *_meshing_edges("radius", "leaves"))
    editor = _layout(["trunk", "boughs", "twigs", "radius", "leaves"], MESHING_ROW)
    return new_document(name, 1234, nodes, edges, editor, layout="preset:broadleaf")


def conifer(name: str = "Conifer") -> dict:
    nodes = [
        _node("trunk", "trunk", length={"value": 12, "variance": 1}, base_radius=0.3, tip_radius_ratio=0.03,
              wobble=0.02, segments=24),
        _node("whorls", "branches", placement="whorled", per_whorl=5, density=0, count=50, range_start=0.12,
              range_end=0.98, angle={"curve": [[0, 95], [1, 60]], "domain": "along_parent"},
              length={"curve": [[0, 3.6], [1, 0.4]], "domain": "along_parent"}, length_of_parent=0,
              limit_to_parent_rest=False, radius_ratio=0.35, up_bend=0, gravity=25, segments=6),
        _node("sprigs", "branches", placement="opposite", count=6, range_start=0.15, range_end=1.0, angle=60,
              length_of_parent={"curve": [[0, 0.4], [1, 0.15]], "domain": "along_parent"}, radius_ratio=0.45,
              gravity=10, up_bend=0, segments=2, min_radius=0.004),
        _node("radius", "radius_rule", exponent=2.1, min_tip_radius=0.004, flare=0.4),
        _node("needles", "leaves", count=5, range_start=0.0, size={"value": 0.5, "variance": 0.06},
              orientation="face_up", angle=40, tip_cluster=1),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.3, 0.2, 0.14, 1.0],
              roughness_factor=0.95, tile_size_m=1.2),
        _node("leaf_mat", "pbr_material", name="needles", base_color_factor=[0.12, 0.3, 0.14, 1.0],
              roughness_factor=0.7, alpha_mode="mask", double_sided=True, translucency_factor=0.2),
        _node("bark", "bark_mesher", radial_segments_min=3, radial_segments_max=10),
        _node("foliage", "leaf_mesher", card="cross"),
        _node("out", "tree_output", name=name.lower().replace(" ", "_"), species="conifer"),
    ]
    edges = _edges(("trunk.skeleton", "whorls.parent"), ("whorls.skeleton", "sprigs.parent"),
                   ("sprigs.skeleton", "radius.skeleton"), *_meshing_edges("radius", "needles"))
    editor = _layout(["trunk", "whorls", "sprigs", "radius", "needles"], MESHING_ROW)
    return new_document(name, 77, nodes, edges, editor, layout="preset:conifer")


def colonized(name: str = "Colonized") -> dict:
    nodes = [
        _node("trunk", "trunk", length=4.0, base_radius=0.22, segments=8, wobble=0.05),
        _node("crown", "volume_shape", shape="ellipsoid", size=[3.6, 2.8, 3.6], center=[0, 6.2, 0]),
        _node("grow", "space_colonization", attractors=900, step=0.3, influence_radius=7, kill_radius=1.6,
              start_at=0.7, bias_strength=0.15),
        _node("radius", "radius_rule", exponent=2.4, min_tip_radius=0.008, flare=0.5),
        _node("leaves", "leaves", select="not_trunk", count=3, range_start=0.5, size={"value": 0.3, "variance": 0.06},
              tip_cluster=1),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.4, 0.33, 0.25, 1.0],
              roughness_factor=0.9),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.3, 0.5, 0.15, 1.0],
              roughness_factor=0.6, alpha_mode="mask", double_sided=True, seasons=temperate(),
              translucency_factor=0.4),
        _node("bark", "bark_mesher", radial_segments_min=3, radial_segments_max=10),
        _node("foliage", "leaf_mesher"),
        _node("out", "tree_output", name=name.lower().replace(" ", "_")),
    ]
    edges = _edges(("trunk.skeleton", "grow.skeleton"), ("crown.volume", "grow.volume"),
                   ("grow.skeleton", "radius.skeleton"), *_meshing_edges("radius", "leaves"))
    editor = _layout(["trunk", "grow", "radius", "leaves"], MESHING_ROW)
    editor["positions"]["crown"] = [0, -200]
    return new_document(name, 4321, nodes, edges, editor, layout="preset:colonized")


def birch(name: str = "Birch") -> dict:
    """Slender, light tree: a thin leaning trunk, short upright boughs and long hanging twigs."""
    nodes = [
        _node("trunk", "trunk", length={"value": 10, "variance": 0.8}, base_radius=0.16, tip_radius_ratio=0.08,
              wobble=0.05, lean_angle=4, flare=0.3),
        _node("boughs", "branches", count={"value": 14, "variance": 3}, range_start=0.38, range_end=0.97,
              angle={"curve": [[0, 55], [1, 30]], "domain": "along_parent"},
              length_of_parent={"curve": [[0, 0.38], [0.6, 0.3], [1, 0.12]], "domain": "along_parent"},
              radius_ratio=0.45, up_bend=30, gravity=5, segments=8),
        _node("twigs", "branches", count={"value": 8, "variance": 2}, range_start=0.3, range_end=1.0, angle=35,
              length_of_parent={"curve": [[0, 0.7], [1, 0.4]], "domain": "along_parent"},
              radius_ratio=0.45, up_bend=0, gravity=55, segments=6, limit_to_parent_rest=False),
        _node("radius", "radius_rule", exponent=2.5, min_tip_radius=0.004, flare=0.3),
        _node("leaves", "leaves", count={"value": 10, "variance": 3}, range_start=0.35,
              size={"value": 0.2, "variance": 0.05}, tip_cluster=1, orientation="face_out", tilt=35),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.78, 0.76, 0.72, 1.0],
              roughness_factor=0.8, tile_size_m=0.7),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.36, 0.52, 0.16, 1.0],
              roughness_factor=0.55, alpha_mode="mask", double_sided=True, seasons=temperate([0.6, 0.36, 0.02]),
              translucency_factor=0.5),
        _node("bark", "bark_mesher", radial_segments_max=10),
        _node("foliage", "leaf_mesher"),
        _node("out", "tree_output", name=name.lower().replace(" ", "_"), species="birch"),
    ]
    edges = _edges(("trunk.skeleton", "boughs.parent"), ("boughs.skeleton", "twigs.parent"),
                   ("twigs.skeleton", "radius.skeleton"), *_meshing_edges("radius", "leaves"))
    editor = _layout(["trunk", "boughs", "twigs", "radius", "leaves"], MESHING_ROW)
    return new_document(name, 2024, nodes, edges, editor, layout="preset:birch")


def bush(name: str = "Bush") -> dict:
    """Several stems from the ground, spreading out, dense small leaves; about 2 m tall."""
    nodes = [
        _node("stems", "trunk", count=6, length={"value": 1.7, "variance": 0.3}, base_radius=0.035,
              tip_radius_ratio=0.2, spread=0.15, spread_angle=28, wobble=0.12, flare=0.0, segments=8),
        _node("shoots", "branches", count={"value": 8, "variance": 2}, range_start=0.2, range_end=0.95, angle=45,
              length_of_parent={"curve": [[0, 0.55], [1, 0.25]], "domain": "along_parent"},
              radius_ratio=0.6, up_bend=20, gravity=8, segments=5),
        _node("radius", "radius_rule", exponent=2.2, min_tip_radius=0.003, flare=0.0),
        _node("leaves", "leaves", count={"value": 14, "variance": 3}, range_start=0.15,
              size={"value": 0.16, "variance": 0.04}, tip_cluster=2),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.32, 0.25, 0.2, 1.0],
              roughness_factor=0.9, tile_size_m=0.4),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.2, 0.38, 0.12, 1.0],
              roughness_factor=0.6, alpha_mode="mask", double_sided=True, seasons=temperate(),
              translucency_factor=0.35),
        _node("bark", "bark_mesher", radial_segments_min=3, radial_segments_max=6),
        _node("foliage", "leaf_mesher", crown_amount=0.8),
        _node("out", "tree_output", name=name.lower().replace(" ", "_"), species="bush"),
    ]
    edges = _edges(("stems.skeleton", "shoots.parent"), ("shoots.skeleton", "radius.skeleton"),
                   *_meshing_edges("radius", "leaves"))
    editor = _layout(["stems", "shoots", "radius", "leaves"], MESHING_ROW)
    return new_document(name, 99, nodes, edges, editor, layout="preset:bush")


def fern(name: str = "Fern") -> dict:
    """A low fern: an L-system of arching rachises carrying paired leaflet cards (fronds) along every stem."""
    nodes = [
        _node("lsys", "lsystem", grammar="fern", iterations=4, angle=25, length=0.03, length_decay=0.92,
              base_radius=0.012, radius_scale=0.7, up_bend=10),
        _node("radius", "radius_rule", exponent=2.0, min_tip_radius=0.001, flare=0.0),
        _node("fronds", "fronds", select="all", pairs=2, range_start=0.3, range_end=1.0,
              size={"value": 0.05, "variance": 0.012}, angle=58, angle_jitter=8, droop=0.22, tip_leaf=True),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.17, 0.11, 0.07, 1.0],
              roughness_factor=0.9, tile_size_m=0.2),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.16, 0.42, 0.1, 1.0],
              roughness_factor=0.6, alpha_mode="mask", double_sided=True, translucency_factor=0.45),
        _node("bark", "bark_mesher", radial_segments_min=3, radial_segments_max=6),
        _node("foliage", "leaf_mesher", crown_amount=0.7),
        _node("out", "tree_output", name=name.lower().replace(" ", "_"), species="fern"),
    ]
    edges = _edges(("lsys.skeleton", "radius.skeleton"), *_meshing_edges("radius", "fronds"))
    editor = _layout(["lsys", "radius", "fronds"], MESHING_ROW)
    return new_document(name, 31, nodes, edges, editor, layout="preset:fern")


def grass_tuft(name: str = "Grass tuft") -> dict:
    """A clump of grass blades with paired leaflet cards (fronds) on each blade."""
    nodes = [
        _node("stems", "trunk", count=6, length={"value": 0.45, "variance": 0.22}, base_radius=0.006,
              tip_radius_ratio=0.4, flare=0.1, spread=0.08, spread_angle=12,
              lean_angle={"value": 8.0, "variance": 4.0}, lean_direction=0.0, wobble=0.12, wobble_frequency=1.2,
              segments=10),
        _node("radius", "radius_rule", min_tip_radius=0.002, flare=0.0),
        _node("fronds", "fronds", select="newest_level", pairs=7, range_start=0.1, range_end=1.0,
              size={"curve": [[0, 0.10], [0.55, 0.26], [1, 0.05]], "domain": "along_stem", "variance": 0.03},
              angle=62, angle_jitter=10, droop=0.35, tip_leaf=True, atlas_variants=[1.0]),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.22, 0.3, 0.1, 1.0],
              roughness_factor=0.85, tile_size_m=0.15),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.2, 0.45, 0.12, 1.0],
              roughness_factor=0.6, alpha_mode="mask", double_sided=True, translucency_factor=0.5),
        _node("bark", "bark_mesher", radial_segments_min=3, radial_segments_max=6),
        _node("foliage", "leaf_mesher", crown_amount=0.7),
        _node("out", "tree_output", name=name.lower().replace(" ", "_"), species="grass"),
    ]
    edges = _edges(("stems.skeleton", "radius.skeleton"), *_meshing_edges("radius", "fronds"))
    editor = _layout(["stems", "radius", "fronds"], MESHING_ROW)
    return new_document(name, 52, nodes, edges, editor, layout="preset:grass_tuft")


def forked_oak(name: str = "Forked oak") -> dict:
    """An oak-like broadleaf tree whose trunk splits into co-dominant limbs (stem_fork) before boughs and twigs."""
    nodes = [
        _node("trunk", "trunk", length={"value": 5.0, "variance": 0.4}, base_radius=0.3, wobble=0.05, segments=16,
              tip_radius_ratio=0.3, flare=0.5),
        _node("fork", "stem_fork", select="level_0", at=0.6, count=3, angle=30, length_ratio=0.95, repeat=1,
              decay=0.75, twist=40, segments=9, wobble=0.1),
        _node("boughs", "branches", select="newest_level", count={"value": 8, "variance": 2}, range_start=0.2,
              range_end=0.95, angle={"curve": [[0, 65], [1, 35]], "domain": "along_parent"},
              length_of_parent={"curve": [[0, 0.55], [0.5, 0.5], [1, 0.25]], "domain": "along_parent"},
              radius_ratio=0.5, up_bend=22, gravity=10, segments=8),
        _node("twigs", "branches", select="newest_level", count={"value": 7, "variance": 2}, range_start=0.25,
              range_end=0.98, angle=45, length_of_parent={"curve": [[0, 0.45], [1, 0.2]], "domain": "along_parent"},
              radius_ratio=0.5, up_bend=10, gravity=15, segments=5, placement="alternate"),
        _node("radius", "radius_rule", exponent=2.3, min_tip_radius=0.006, flare=0.3),
        _node("leaves", "leaves", select="newest_level", count={"value": 11, "variance": 3}, range_start=0.25,
              size={"value": 0.34, "variance": 0.07}, tip_cluster=2),
        _node("bark_mat", "pbr_material", name="bark", base_color_factor=[0.36, 0.27, 0.2, 1.0],
              roughness_factor=0.92, tile_size_m=0.9),
        _node("leaf_mat", "pbr_material", name="leaves", base_color_factor=[0.25, 0.45, 0.14, 1.0],
              roughness_factor=0.6, alpha_mode="mask", double_sided=True, seasons=temperate([0.42, 0.13, 0.02]),
              translucency_factor=0.4),
        _node("bark", "bark_mesher"),
        _node("foliage", "leaf_mesher"),
        _node("out", "tree_output", name=name.lower().replace(" ", "_"), species="broadleaf"),
    ]
    edges = _edges(("trunk.skeleton", "fork.skeleton"), ("fork.skeleton", "boughs.parent"),
                   ("boughs.skeleton", "twigs.parent"), ("twigs.skeleton", "radius.skeleton"),
                   *_meshing_edges("radius", "leaves"))
    editor = _layout(["trunk", "fork", "boughs", "twigs", "radius", "leaves"], MESHING_ROW)
    return new_document(name, 77, nodes, edges, editor, layout="preset:forked_oak")


BASE_PRESETS = {"broadleaf": broadleaf, "conifer": conifer, "colonized": colonized, "birch": birch, "bush": bush,
                "fern": fern, "grass_tuft": grass_tuft, "forked_oak": forked_oak}

# The species library (treegen/species.py) registers one preset per species, colours only. species.py imports the
# helpers above inside its functions, so importing either module first works.
from functools import partial  # noqa: E402

from .species import SPECIES, SPECIES_CATEGORIES  # noqa: E402
from .species import species_document as _species_document  # noqa: E402

PRESETS = {**BASE_PRESETS, **{sid: partial(_species_document, sid) for sid in SPECIES}}

PRESET_CATEGORIES: dict[str, str] = {"broadleaf": "broadleaf", "conifer": "conifer", "colonized": "broadleaf",
                                     "birch": "broadleaf", "bush": "shrub", "fern": "fern", "grass_tuft": "grass",
                                     "forked_oak": "broadleaf", **SPECIES_CATEGORIES}
