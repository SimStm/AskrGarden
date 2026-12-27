"""Comparison pictures for the documentation site, rendered on the CPU from sample projects.

    .venv/Scripts/python scripts/docs_renders.py            # every picture
    .venv/Scripts/python scripts/docs_renders.py lean lods  # only these

Each picture is a strip of renders of one project with one parameter changed (the change is listed in ``STRIPS``),
written to ``docs/site/public/images/renders/<name>.png``. The renderer is the impostor's software rasteriser
(``treegen.impostor``), the same one the editor's gallery thumbnails use, with one shared camera frame per strip so
sizes compare. The captions live in the Markdown pages, in both languages. Deterministic: same samples, same bytes.
"""

from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from treegen import api, imageio, impostor  # noqa: E402

OUT = ROOT / "docs/site/public/images/renders"
SAMPLES = ROOT / "samples"
VIEW = (0.62, 0.30, 0.73)  # tree -> camera, three-quarter view from slightly above
SIDE = (0.0, 0.08, 1.0)  # nearly level, for shapes
BACKGROUND = np.array([0.925, 0.935, 0.905], np.float32)
GAP = 6


def load(name: str) -> dict:
    return json.loads((SAMPLES / f"{name}.askrgarden").read_text(encoding="utf-8"))


def node(doc: dict, node_id: str) -> dict:
    return next(n for n in doc["graph"]["nodes"] if n["id"] == node_id)


def with_params(doc: dict, **changes) -> dict:
    """``with_params(doc, trunk={"lean_angle": 20})``: a copy with params of nodes replaced."""
    doc = copy.deepcopy(doc)
    for node_id, params in changes.items():
        node(doc, node_id).setdefault("params", {}).update(params)
    return doc


def leaf_demo(**mesher) -> dict:
    """A short stick carrying a few large leaves, to show the leaf mesher's shaping."""
    doc = load("broadleaf_textured")
    g = doc["graph"]
    g["nodes"] = [n for n in g["nodes"] if n["id"] not in ("boughs", "twigs")]
    g["edges"] = [e for e in g["edges"] if not e["from"].startswith(("boughs.", "twigs.")) and
                  not e["to"].startswith(("boughs.", "twigs."))]
    g["edges"].append({"from": "trunk.skeleton", "to": "radius.skeleton"})
    node(doc, "trunk")["params"].update({"length": 0.9, "base_radius": 0.012, "wobble": 0.0, "flare": 0.0,
                                         "count": 1, "lean_angle": 0.0})
    node(doc, "leaves")["params"].update({"count": 2, "range_start": 0.55, "range_end": 0.95, "size": 0.5,
                                          "orientation": "follow_stem", "placement": "opposite", "angle": 60.0,
                                          "tilt": 0.0, "tip_cluster": 0})
    node(doc, "foliage")["params"].update({"normals": "flat", **mesher})
    node(doc, "out")["params"]["lods"] = [1.0]
    return doc


def meshes_of(doc: dict, lod: int = 0) -> list:
    result = api.build(doc, base_dir=str(SAMPLES), lods=[lod], cache=None, impostor=False)
    return [m for m in result.lods[0].meshes if m.vertex_count and m.triangle_count and "Shadow" not in (m.name or "")]


def render(meshes: list, d: np.ndarray, centre: np.ndarray, half: float, depth_r: float, size: int) -> np.ndarray:
    """Like ``impostor.render_view`` but with a given frame; returns RGBA floats (sRGB, straight alpha)."""
    s = impostor.SUPERSAMPLE
    full = size * s
    right, _ = impostor.frame_axes(d)
    color, cover, normal, depth = impostor._render_frame([impostor._prepare(m) for m in meshes], d, centre, half,
                                                         full, depth_r)
    light = 0.55 * d + 0.75 * impostor.UP - 0.35 * right
    light /= np.linalg.norm(light)
    shade = 0.38 + 0.62 * np.clip(normal @ light.astype(np.float32), 0, 1)
    color = color * shade[:, None].astype(np.float32)
    col, alpha, _, _ = impostor._downsample(color.reshape(full, full, 3), cover.reshape(full, full),
                                            normal.reshape(full, full, 3), depth.reshape(full, full), full, s)
    rgb = np.where(alpha[..., None] > 0, imageio.linear_to_srgb(col), 0)
    return np.concatenate([rgb, alpha[..., None]], -1).astype(np.float32)


def strip(sets: list[list], view=VIEW, size: int = 360, own_frame: bool = False) -> np.ndarray:
    """Render several mesh sets side by side with one shared frame (or each on its own), on a light background."""
    if own_frame:
        tiles = [strip([ms], view, size) for ms in sets]
        gap = np.ones((tiles[0].shape[0], GAP, 3), np.float32)
        return np.concatenate([x for t in tiles for x in (t, gap)][:-1], 1)
    d = np.asarray(view, np.float64)
    d /= np.linalg.norm(d)
    right, up = impostor.frame_axes(d)
    allpts = np.concatenate([m.positions for ms in sets for m in ms]).astype(np.float64)
    c0 = (allpts.min(0) + allpts.max(0)) / 2
    half = 0.0
    for ms in sets:  # one half-size that fits every set, each set centred on its own outline
        pts = np.concatenate([m.positions for m in ms]).astype(np.float64)
        x, y = (pts - c0) @ right, (pts - c0) @ up
        half = max(half, float(x.max() - x.min()) / 2, float(y.max() - y.min()) / 2)
    half *= 1.06
    tiles = []
    for ms in sets:
        pts = np.concatenate([m.positions for m in ms]).astype(np.float64)
        x, y = (pts - c0) @ right, (pts - c0) @ up
        # same height for the ground line: centre vertically on the shared frame, horizontally on this set
        centre = c0 + right * (x.max() + x.min()) / 2 + up * (allpts @ up - c0 @ up).min() + up * half
        depth_r = float(np.sqrt(((allpts - centre) ** 2).sum(1)).max()) * 1.002 + 1e-6
        img = render(ms, d, centre, half, depth_r, size)
        a = img[..., 3:4]
        tiles.append(img[..., :3] * a + BACKGROUND * (1 - a))
    h = tiles[0].shape[0]
    gap = np.ones((h, GAP, 3), np.float32)
    row = [tiles[0]]
    for t in tiles[1:]:
        row += [gap, t]
    return np.concatenate(row, 1)


def lods_strip() -> np.ndarray:
    doc = load("broadleaf")
    n = len(node(doc, "out")["params"]["lods"])
    return strip([meshes_of(doc, i) for i in range(n)])


def ages_strip(name: str = "broadleaf", after: str = "radius") -> np.ndarray:
    """One tree at four ages, through an Age node put after ``after``."""
    sets = []
    for age in (0.2, 0.4, 0.7, 1.0):
        doc = load(name)
        g = doc["graph"]
        for e in g["edges"]:
            if e["from"] == f"{after}.skeleton":
                e["from"] = "age.skeleton"
        g["nodes"].append({"id": "age", "type": "age", "params": {"age": age}})
        g["edges"].append({"from": f"{after}.skeleton", "to": "age.skeleton"})
        sets.append(meshes_of(doc))
    return strip(sets, size=360)


def growth_classes() -> np.ndarray:
    """An oak and a birch as every class of ``treegen.variants``, each class in a frame of its own."""
    from treegen import variants as v

    rows = []
    for name in ("library/broadleaf/english_oak", "library/broadleaf/silver_birch"):
        doc, folder = load(name), SAMPLES / os.path.dirname(name)
        built = [api.build(v.document(doc, r)[0], base_dir=str(folder), lods=[0], cache=None, impostor=False)
                 for r in v.plan(doc, dict.fromkeys(v.CLASSES, 1))]
        rows.append(strip([[m for m in b.lods[0].meshes if m.vertex_count] for b in built], size=300, own_frame=True))
    return np.concatenate([rows[0], np.ones((GAP, rows[0].shape[1], 3), np.float32), rows[1]], 0)


def presets_strip() -> np.ndarray:
    return strip([meshes_of(load(n)) for n in ("broadleaf", "conifer", "birch", "bush", "colonized")], size=300,
                 own_frame=True)


def variants(base: str, changes: list[dict], **kw) -> np.ndarray:
    doc = load(base)
    return strip([meshes_of(with_params(doc, **c)) for c in changes], **kw)


BOUGH_CONE = {"curve": [[0, 0.9], [1, 0.1]], "domain": "along_parent"}
BOUGH_EVEN = 0.5
BOUGH_UP = {"curve": [[0, 0.12], [1, 0.8]], "domain": "along_parent"}

STRIPS = {
    # name: builder.  Captions are in the pages (left to right).
    "trunk-lean": lambda: variants("broadleaf", [{"trunk": {"lean_angle": a}} for a in (0, 12, 25)]),
    "trunk-count": lambda: variants("broadleaf", [{"trunk": {"count": c}} for c in (1, 3, 5)]),
    "trunk-wobble": lambda: variants("broadleaf", [{"trunk": {"wobble": w}} for w in (0.0, 0.15, 0.4)]),
    "branch-angle": lambda: variants("broadleaf", [{"boughs": {"angle": a}} for a in (30, 55, 85)]),
    "branch-length-curve": lambda: variants("broadleaf", [{"boughs": {"length_of_parent": v}}
                                                          for v in (BOUGH_CONE, BOUGH_EVEN, BOUGH_UP)], view=SIDE),
    # (limit_to_parent_rest stays on: children near the tip never outgrow the trunk above them)
    "branch-gravity": lambda: variants("broadleaf", [{"boughs": {"gravity": g}} for g in (0, 20, 45)]),
    "branch-count": lambda: variants("broadleaf", [{"boughs": {"count": c}} for c in (5, 12, 24)]),
    "leaves-count": lambda: variants("broadleaf", [{"leaves": {"count": c}} for c in (4, 12, 30)]),
    "leaves-size": lambda: variants("broadleaf", [{"leaves": {"size": s}} for s in (0.18, 0.34, 0.6)]),
    "leaf-shape": lambda: strip([meshes_of(leaf_demo(**m)) for m in (
        {}, {"fold": 0.6}, {"curl": 0.7}, {"cup": 0.7}, {"twist": 0.7})], view=(0.75, 0.45, 0.5), size=280),
    "colonization-attractors": lambda: variants("colonized", [{"grow": {"attractors": a}} for a in (200, 900, 2500)]),
    # cone and profile: `center` is the base of the shape and size[1] its height (ellipsoid: centre and radii)
    "colonization-volume": lambda: variants("colonized", [
        {"crown": {"shape": "ellipsoid"}},
        {"crown": {"shape": "cone", "center": [0, 3.6, 0], "size": [3.4, 5.6, 3.4]}},
        {"crown": {"shape": "profile", "center": [0, 3.6, 0], "size": [3.4, 5.6, 3.4],
                   "profile": [[0, 0.5], [0.3, 1.0], [0.6, 0.35], [1, 0.8]]}}]),
    "radius-exponent": lambda: variants("broadleaf", [{"radius": {"exponent": e}} for e in (2.0, 2.3, 3.0)],
                                        view=SIDE),
    "age": ages_strip,
    "variants": growth_classes,
    "lods": lods_strip,
    "presets": presets_strip,
    "textured": lambda: strip([meshes_of(load("broadleaf")), meshes_of(load("broadleaf_textured"))], size=420),
}


def main(argv: list[str]) -> int:
    names = argv or list(STRIPS)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        img = STRIPS[name]()
        path = OUT / f"{name}.png"
        imageio.write_png(path, img)
        print(f"wrote {path.relative_to(ROOT)} {img.shape[1]}x{img.shape[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
