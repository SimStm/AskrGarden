"""Compose twig pictures for the species library from its own sprig pictures.

A sprig picture shows a handful of leaves, so a card that is wide enough to fill a crown shows leaves as big as plates.
This script arranges many small sprigs along a twig: four different twigs per species, in a 2 x 2 atlas, with the normal
map turned with each sprig. Same number of triangles, ten times the leaves. The palm frond piece is drawn, not photographed.

A development tool: it needs Pillow, so run it with PBRGenerator's environment::

    ../PBRGenerator/.venv/Scripts/python scripts/make_leaf_twigs.py [--only twig_oak,twig_pine]

Then run scripts/make_leaf_cutouts.py and scripts/make_library.py with the project's own environment. Deterministic.
"""

from __future__ import annotations

import argparse
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_library_textures import DEST, bleed  # noqa: E402

WORK = 1024  # drawing size of one twig
CELL = 512  # its size in the atlas
WOOD = (0.30, 0.23, 0.16)

# name -> source sprig, how many, size of a sprig (share of the twig), angles at the foot and the tip, colour grade
# (gain per channel on the picture's 0-1 values), how much the sprigs differ in light
TWIGS: dict[str, dict] = {
    "twig_oak": dict(src="leaf_broad", n=10, size=0.44, angles=(68, 30), gain=(1.02, 1.06, 0.80)),
    "twig_beech": dict(src="leaf_birch", n=11, size=0.42, angles=(62, 28), gain=(0.62, 0.80, 0.62)),
    "twig_birch": dict(src="leaf_birch", n=9, size=0.40, angles=(65, 30), gain=(0.88, 0.95, 0.75)),
    "twig_mango": dict(src="leaf_mango", n=8, size=0.50, angles=(70, 25), gain=(1.15, 1.30, 0.95)),
    "twig_kapok": dict(src="leaf_mango", n=10, size=0.42, angles=(75, 25), gain=(1.35, 1.50, 0.95)),
    "twig_fig": dict(src="leaf_fig", n=11, size=0.36, angles=(72, 30), gain=(1.12, 1.22, 0.95)),
    "twig_bush": dict(src="leaf_fig", n=13, size=0.32, angles=(66, 26), gain=(1.12, 1.30, 0.78)),
    "twig_maple_autumn": dict(src="leaf_maple_autumn", n=12, size=0.38, angles=(72, 28), gain=(1.12, 0.95, 0.70),
                              spread=0.34),
    "twig_cherry": dict(src="leaf_cherry_blossom", n=9, size=0.42, angles=(60, 25), gain=(1.12, 1.02, 0.98), wood=0.55),
    "twig_ipe": dict(src="leaf_ipe_yellow", n=7, size=0.46, angles=(70, 25), gain=(1.04, 0.98, 0.9)),
    "twig_jacaranda": dict(src="leaf_jacaranda", n=8, size=0.46, angles=(62, 25), gain=(1.05, 1.0, 1.08)),
    "twig_acacia": dict(src="leaf_acacia", n=9, size=0.44, angles=(74, 30), gain=(1.12, 1.15, 0.85)),
    "twig_olive": dict(src="leaf_olive", n=8, size=0.46, angles=(52, 22), gain=(0.98, 1.02, 0.86)),
    "twig_eucalyptus": dict(src="leaf_eucalyptus", n=7, size=0.52, angles=(62, 25), gain=(1.02, 0.98, 0.66)),
    "twig_bamboo": dict(src="leaf_bamboo", n=8, size=0.50, angles=(58, 25), gain=(0.72, 0.85, 0.42)),
    "twig_spruce": dict(src="leaf_spruce", n=13, size=0.42, angles=(62, 34), gain=(0.82, 1.18, 0.86), pairs=True),
    "twig_cypress_swamp": dict(src="leaf_spruce", n=13, size=0.40, angles=(66, 34), gain=(1.20, 1.75, 0.80), pairs=True),
    "twig_larch": dict(src="leaf_pine", n=12, size=0.32, angles=(66, 34), gain=(1.25, 1.50, 0.80)),
    "twig_pine": dict(src="leaf_pine", n=8, size=0.46, angles=(55, 24), gain=(0.92, 1.22, 0.85)),
    "twig_cedar": dict(src="leaf_pine", n=13, size=0.32, angles=(72, 34), gain=(0.85, 1.18, 0.98)),
    "twig_scale": dict(src="leaf_cypress", n=9, size=0.44, angles=(42, 18), gain=(1.02, 1.22, 0.88)),
    "twig_araucaria": dict(src="leaf_araucaria", n=9, size=0.52, angles=(48, 22), gain=(1.25, 1.75, 0.95), pairs=True),
    "twig_boxwood": dict(src="leaf_boxwood", n=8, size=0.50, angles=(58, 25), gain=(1.45, 1.75, 0.95)),
    "twig_embauba": dict(src="leaf_embauba", n=5, size=0.66, angles=(80, 40), gain=(1.25, 1.35, 0.95)),
    "strand_willow": dict(src="leaf_willow", n=0, size=0.0, angles=(0, 0), gain=(0.95, 1.12, 0.62)),
}


def load(name: str) -> tuple[np.ndarray, np.ndarray]:
    folder = DEST / name
    rgba = np.asarray(Image.open(folder / f"{name}_basecolor.png").convert("RGBA"), np.float32) / 255
    normal = np.asarray(Image.open(folder / f"{name}_normal.png").convert("RGB"), np.float32) / 255 * 2 - 1
    return rgba, normal


class Canvas:
    """A twig being drawn: colour, coverage and normal, twice as wide as needed so nothing is cut."""

    def __init__(self) -> None:
        self.w, self.h = WORK * 2, int(WORK * 1.6)
        self.rgb = np.zeros((self.h, self.w, 3), np.float32)
        self.a = np.zeros((self.h, self.w), np.float32)
        self.n = np.zeros((self.h, self.w, 3), np.float32)
        self.n[..., 2] = 1

    def over(self, rgb, a, n, x0: int, y0: int) -> None:
        h, w = a.shape
        x1, y1 = max(x0, 0), max(y0, 0)
        x2, y2 = min(x0 + w, self.w), min(y0 + h, self.h)
        if x2 <= x1 or y2 <= y1:
            return
        cut = (slice(y1 - y0, y2 - y0), slice(x1 - x0, x2 - x0))
        to = (slice(y1, y2), slice(x1, x2))
        k = a[cut][..., None]
        # what lies under a leaf is in its shade
        self.rgb[to] *= 1 - 0.30 * np.minimum(k * 1.0, 1) * (1 - k)
        self.rgb[to] = self.rgb[to] * (1 - k) + rgb[cut] * k
        self.n[to] = self.n[to] * (1 - k) + n[cut] * k
        self.a[to] = np.maximum(self.a[to], a[cut])


def sprig(rgba, normal, size: float, degrees: float, light: float, hue: float, lean) -> tuple:
    """A sprig scaled and turned counterclockwise about the middle of its picture, with its normals turned along."""
    px = max(int(size), 8)
    pic = Image.fromarray((np.dstack([rgba[..., :3], rgba[..., 3]]) * 255 + 0.5).astype(np.uint8), "RGBA")
    pic = pic.resize((px, px), Image.LANCZOS).rotate(degrees, Image.BICUBIC, expand=True)
    nrm = Image.fromarray(((normal * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8), "RGB")
    nrm = nrm.resize((px, px), Image.LANCZOS).rotate(degrees, Image.BICUBIC, expand=True)
    p = np.asarray(pic, np.float32) / 255
    n = np.asarray(nrm, np.float32) / 255 * 2 - 1
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    n = np.dstack([c * n[..., 0] - s * n[..., 1] + lean[0], s * n[..., 0] + c * n[..., 1] + lean[1], n[..., 2]])
    rgb = p[..., :3] * light * np.array([1 + hue, 1.0, 1 - hue], np.float32)
    return rgb, p[..., 3], n


def wood(canvas: Canvas, pts: np.ndarray, r0: float, r1: float, colour) -> None:
    """A tapering stem along ``pts`` (pixels), lit as a round one by its normals."""
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        steps = max(int(np.hypot(*(b - a)) / 2), 1)
        for t in np.linspace(0, 1, steps, endpoint=False):
            x, y = a + (b - a) * t
            r = r0 + (r1 - r0) * (i + t) / (len(pts) - 1)
            k = int(np.ceil(r)) + 1
            yy, xx = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
            d = np.hypot(xx, yy)
            alpha = np.clip(r - d + 0.5, 0, 1)
            side = np.clip(xx / max(r, 1), -1, 1)
            n = np.dstack([side * 0.8, np.zeros_like(side), np.sqrt(np.clip(1 - (side * 0.8) ** 2, 0, 1))])
            rgb = np.broadcast_to(np.array(colour, np.float32), (*alpha.shape, 3)) * (1 - 0.25 * side)[..., None]
            canvas.over(rgb, alpha, n, int(round(x)) - k, int(round(y)) - k)


def twig(cfg: dict, rng: np.random.Generator) -> Canvas:
    rgba, normal = load(cfg["src"])
    rgba = rgba.copy()
    rgba[..., :3] = np.clip(rgba[..., :3] * np.array(cfg["gain"], np.float32), 0, 1)
    canvas = Canvas()
    foot = np.array([canvas.w / 2, canvas.h - 30.0])
    n, size = cfg["n"], cfg["size"] * WORK
    turn, bend = rng.uniform(-5, 5), rng.uniform(-14, 14)
    pts, p = [foot], foot
    length = WORK * 0.74
    for i in range(16):
        ang = np.radians(turn + bend * i / 15)
        p = p + np.array([np.sin(ang), -np.cos(ang)]) * length / 16
        pts.append(p)
    pts = np.array(pts)
    tone = cfg.get("wood", 1.0)
    colour = tuple(c * tone for c in WOOD)
    places = []
    for i in range(n - 1):
        k = i // 2 if cfg.get("pairs") else i
        total = (n - 1) / 2 if cfg.get("pairs") else n - 1
        t = 0.16 + 0.80 * min((k + rng.uniform(-0.25, 0.25)) / total, 1)
        side = 1 if i % 2 else -1
        angle = side * (cfg["angles"][0] + (cfg["angles"][1] - cfg["angles"][0]) * t + rng.uniform(-9, 9))
        places.append((t, angle, 1.0 - 0.28 * max(t - 0.55, 0) / 0.45 + rng.uniform(-0.12, 0.12)))
    places.append((1.0, rng.uniform(-8, 8), 1.0))
    order = rng.permutation(len(places))
    half = len(order) // 2
    spread = cfg.get("spread", 0.2)
    for step, j in enumerate(order):
        if step == half:  # the stem runs through the middle of the leaves
            wood(canvas, pts, 0.011 * WORK, 0.004 * WORK, colour)
        t, angle, scale = places[j]
        s = min(max(t, 0), 1) * 16
        k = min(int(s), 15)
        at = pts[k] + (pts[k + 1] - pts[k]) * (s - k)
        depth = step / max(len(order) - 1, 1)
        light = 0.74 + 0.30 * depth + rng.uniform(-spread, spread) * 0.45
        lean = rng.uniform(-0.38, 0.38, 2)
        rgb, a, nn = sprig(rgba, normal, size * scale, -angle, light, rng.uniform(-spread, spread) * 0.35, lean)
        # the foot of the sprig (bottom centre of its picture) goes on the stem
        up = np.array([np.sin(np.radians(angle)), -np.cos(np.radians(angle))])
        mid = at + up * size * scale / 2
        canvas.over(rgb, a, nn, int(round(mid[0] - a.shape[1] / 2)), int(round(mid[1] - a.shape[0] / 2)))
    return canvas


def leaflet(length: float, width: float, colour, rng) -> tuple:
    """One long pointed leaf standing on the bottom centre of a square picture."""
    px = int(length)
    yy, xx = np.mgrid[0:px, 0:px].astype(np.float32)
    t = 1 - yy / px  # 0 foot, 1 tip
    half = width / 2 * np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 0.55), 0, 1) ** 0.8 + 0.3
    x = xx - px / 2
    a = np.clip(half - np.abs(x) + 0.5, 0, 1) * (t > 0)
    side = np.clip(x / np.maximum(half, 1), -1, 1)
    vein = np.clip(1.6 - np.abs(x), 0, 1) * 0.18
    shade = 0.80 + 0.25 * t + vein + 0.05 * np.sin(x * 1.7 + rng.uniform(0, 6))
    shade = shade * np.where(side < 0, 0.90, 1.05)
    rgb = np.clip(np.array(colour, np.float32) * shade[..., None], 0, 1)
    n = np.dstack([np.sign(side) * -0.34, np.zeros_like(side), np.full_like(side, 0.94)])
    return np.dstack([rgb, a]), n


def willow(cfg: dict, rng: np.random.Generator) -> Canvas:
    """A hanging strand: a thin whip with slender leaves all along it."""
    canvas = Canvas()
    foot = np.array([canvas.w / 2, canvas.h - 30.0])
    bend = rng.uniform(-7, 7)
    pts, p = [foot], foot
    for i in range(20):
        ang = np.radians(bend * np.sin(i / 19 * np.pi * 1.5))
        p = p + np.array([np.sin(ang), -np.cos(ang)]) * WORK * 0.90 / 20
        pts.append(p)
    pts = np.array(pts)
    wood(canvas, pts, 0.005 * WORK, 0.002 * WORK, (0.42, 0.40, 0.16))
    count = 46
    for i in range(count):
        t = (i + rng.uniform(-0.3, 0.3)) / count
        s = min(max(t, 0), 0.999) * 20
        at = pts[int(s)] + (pts[int(s) + 1] - pts[int(s)]) * (s - int(s))
        angle = (1 if i % 2 else -1) * rng.uniform(14, 40)
        size = WORK * rng.uniform(0.13, 0.19)
        g = rng.uniform(0.8, 1.15)
        pic, nn = leaflet(size, size * 0.13, (0.40 * g, 0.52 * g, 0.18 * g), rng)
        rgb, a, nn = sprig(pic, nn, size, -angle, 1.0, rng.uniform(-0.06, 0.06), rng.uniform(-0.3, 0.3, 2))
        up = np.array([np.sin(np.radians(angle)), -np.cos(np.radians(angle))])
        mid = at + up * size / 2
        canvas.over(rgb, a, nn, int(round(mid[0] - a.shape[1] / 2)), int(round(mid[1] - a.shape[0] / 2)))
    return canvas


def frond(rng: np.random.Generator) -> Canvas:
    """A piece of a palm frond: the midrib and leaflets on both sides, pointing forward. Pieces follow each other."""
    canvas = Canvas()
    x0, y0 = canvas.w / 2, canvas.h - 30.0
    pts = np.array([[x0, y0 - WORK * 0.95 * i / 10] for i in range(11)])
    rows = 30
    for i in range(rows):
        t = i / rows
        for side in (-1, 1):
            size = WORK * 0.52 * rng.uniform(0.92, 1.05)
            angle = side * (58 + rng.uniform(-5, 5))
            g = rng.uniform(0.82, 1.12)
            pic, nn = leaflet(size, WORK * 0.030, (0.27 * g, 0.42 * g, 0.12 * g), rng)
            rgb, a, nn = sprig(pic, nn, size, -angle, 1.0, rng.uniform(-0.05, 0.08), rng.uniform(-0.2, 0.2, 2))
            up = np.array([np.sin(np.radians(angle)), -np.cos(np.radians(angle))])
            at = np.array([x0, y0 - WORK * 0.95 * t]) + up * size / 2
            canvas.over(rgb, a, nn, int(round(at[0] - a.shape[1] / 2)), int(round(at[1] - a.shape[0] / 2)))
    wood(canvas, pts, 0.011 * WORK, 0.011 * WORK, (0.46, 0.50, 0.22))
    return canvas


def cell(canvas: Canvas, fit: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """The drawing cropped to a square with its foot at the bottom centre: RGBA and normal at the atlas size."""
    ys, xs = np.nonzero(canvas.a > 0.4)
    cx, foot = canvas.w / 2, canvas.h - 30
    half = max(cx - xs.min(), xs.max() - cx)
    side = int(max(foot - ys.min(), 2 * half) * 1.03) if fit else int(WORK * 0.95)
    x0, y0 = int(cx - side / 2), foot - side
    box = (slice(max(y0, 0), foot), slice(x0, x0 + side))
    pad = side - (foot - max(y0, 0))
    grow = lambda im: np.pad(im[box], ((pad, 0), (0, 0)) + ((0, 0),) * (im.ndim - 2))  # noqa: E731
    a, rgb, n = grow(canvas.a), grow(canvas.rgb), grow(canvas.n)
    small = lambda im: np.dstack([np.asarray(Image.fromarray(im[..., c].astype(np.float32)).resize(  # noqa: E731
        (CELL, CELL), Image.LANCZOS)) for c in range(im.shape[2])])
    rgb, a = small(bleed(rgb, a, 24)), small(a[..., None])[..., 0]
    n = small(n)
    n[..., 2] = np.maximum(n[..., 2], 0.15)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    # a clear rim, so mip levels of one twig do not show its neighbour
    a[:, :4] = a[:, -4:] = 0
    if fit:
        a[:4] = 0
    return np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)]), n


def make(name: str) -> str:
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    rows = []
    if name == "frond_palm":
        cells = [cell(frond(rng), fit=False) for _ in range(4)]
    else:
        draw = willow if name == "strand_willow" else twig
        cells = [cell(draw(TWIGS[name], rng)) for _ in range(4)]
    for part in (0, 1):
        top = np.concatenate([cells[0][part], cells[1][part]], 1)
        rows.append(np.concatenate([top, np.concatenate([cells[2][part], cells[3][part]], 1)], 0))
    out = DEST / name
    out.mkdir(parents=True, exist_ok=True)
    colour = bleed(rows[0][..., :3], rows[0][..., 3], 32)
    Image.fromarray((np.dstack([colour, rows[0][..., 3]]) * 255 + 0.5).astype(np.uint8), "RGBA").save(
        out / f"{name}_basecolor.png", optimize=True)
    flat = np.where(rows[0][..., 3:4] > 0.05, rows[1], np.array([0, 0, 1], np.float32))
    Image.fromarray(((flat * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8), "RGB").save(out / f"{name}_normal.png", optimize=True)
    return name


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", default="", help="comma separated names")
    only = {n for n in ap.parse_args().only.split(",") if n}
    names = [n for n in [*TWIGS, "frond_palm"] if not only or n in only]
    with ProcessPoolExecutor(max_workers=6) as pool:
        for name in pool.map(make, names):
            print(name, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
