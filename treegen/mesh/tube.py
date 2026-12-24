"""Bark tubes from stems: rings on parallel-transport frames, integer UV tiles around, length-true V.

Bark mapping rules: knowledge/product/textures-and-materials.md ("Bark mapping").
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .. import rng as R
from ..skeleton import Skeleton, transport_frames_many
from . import Mesh, empty


def _rings(stems: list, max_seg: float, keep_every: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points and radii of every ring, stem after stem, with no segment longer than ``max_seg`` (the stem's own points
    are kept), then one ring in ``keep_every`` plus the last one; and how many rings each stem has."""
    sizes = np.array([len(s.points) for s in stems])
    pts, rad = np.concatenate([s.points for s in stems]), np.concatenate([s.radii for s in stems])
    head = np.zeros(len(pts), bool)
    head[np.cumsum(sizes) - sizes] = True
    before = np.maximum(np.arange(len(pts)) - 1, 0)
    d = pts - pts[before]
    n = np.where(head, 1, np.maximum(1, np.ceil(np.sqrt((d * d).sum(1)) / max(max_seg, 1e-4)))).astype(int)
    seg = np.repeat(np.arange(len(pts)), n)
    nth = np.arange(len(seg)) - np.repeat(np.cumsum(n) - n, n) + 1
    f = nth / n[seg]
    out = pts[before[seg]] * (1 - f)[:, None] + pts[seg] * f[:, None]
    thick = rad[before[seg]] * (1 - f) + rad[seg] * f
    owner = np.repeat(np.arange(len(stems)), sizes)
    sizes = np.bincount(owner, weights=n, minlength=len(stems)).astype(int)
    if keep_every > 1:
        first = np.repeat(np.cumsum(sizes) - sizes, sizes)
        count = np.repeat(sizes, sizes)
        k = np.arange(len(out)) - first
        keep = (k % keep_every == 0) | (k == count - 1) | (count <= 2)
        out, thick = out[keep], thick[keep]
        sizes = np.bincount(np.repeat(np.arange(len(stems)), sizes)[keep], minlength=len(stems))
    return out, thick, sizes


def _slope(y: np.ndarray, x: np.ndarray, first: np.ndarray, last: np.ndarray) -> np.ndarray:
    """dy/dx per point (second order inside a stem, one-sided at its ends)."""
    i = np.arange(len(x))
    a, b = np.maximum(i - 1, first), np.minimum(i + 1, last)
    hs, hd = np.maximum(x - x[a], 1e-12), np.maximum(x[b] - x, 1e-12)
    left, right = (y - y[a]) / hs, (y[b] - y) / hd
    return np.where(i == first, right, np.where(i == last, left, (left * hd + right * hs) / (hs + hd)))


def stem_wind(level: np.ndarray, base_r: np.ndarray, t: np.ndarray, trunk_r: float, max_level: int) -> tuple:
    """Flutter, bend weight and normalized level at ``t`` along stems of a level and base radius."""
    level_n = level / max(1, max_level)
    thin = np.clip(1.0 - base_r / max(trunk_r, 1e-6), 0.0, 1.0)
    return np.clip(level_n * t * 0.35, 0, 1), np.where(level > 0, (t ** 2) * thin, 0.0), level_n


def stem_phase(stems) -> np.ndarray:
    return np.array([(s.seed % 10007) / 10007.0 for s in stems])


def _rooted(skel: Skeleton, stem):
    """The stem with its first point moved into its parent when it starts on the bark, so that no gap shows there."""
    if stem.parent < 0:
        return stem
    axis, _, thick = skel.stems[stem.parent].sample(stem.parent_t)
    to = axis - stem.points[0]
    if float(to @ to) < (0.25 * thick) ** 2:
        return stem
    points = stem.points.copy()
    points[0] += 0.7 * to
    return replace(stem, points=points)


@dataclass
class Relief:
    """What a trunk's bark adds to its radius: lumps all the way up and a wider foot. ``lumps``: share of the radius at
    ``t`` along the stem (a function of an array), over ``count`` lumps around. ``foot``: share added at the ground,
    gone at ``foot_height`` (0-1 of the stem) along ``foot_curve`` (a function of 0-1); ``pinch`` 0-1 narrows it to
    ridges, ``ridges`` around."""

    lumps: object = None
    count: float = 3.0
    foot: float = 0.0
    foot_height: float = 0.25
    foot_curve: object = None
    pinch: float = 0.5
    ridges: float = 3.0

    def at(self, t: np.ndarray, theta: np.ndarray, seed: int, stem: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Factor on the radius and its slope around, per vertex."""
        add, slope = np.zeros(len(t)), np.zeros(len(t))
        if self.lumps is not None:
            size = np.asarray(self.lumps(t), float)
            n, dn = _around(theta, self.count, seed, stem, 0)
            add += size * n
            slope += size * dn
        if self.foot and self.foot_height > 0:
            x = np.clip(t / self.foot_height, 0.0, 1.0)
            size = self.foot * (1.0 - x if self.foot_curve is None else np.asarray(self.foot_curve(x), float))
            size = np.where(x < 1.0, size, 0.0)
            n, dn = _around(theta, self.ridges, seed, stem, 1)
            n, dn = 0.37 + 0.4 * n, 0.4 * dn
            sharp = 1.0 + 3.9 * self.pinch ** 2
            add += size * n ** sharp
            slope += size * sharp * n ** (sharp - 1.0) * dn
        return 1.0 + add, slope


def _around(theta: np.ndarray, count: float, seed: int, stem: np.ndarray, use: int) -> tuple[np.ndarray, np.ndarray]:
    """Smooth lumps around a stem, 0 to about 0.8 with a mean near 0.4, and their slope; two sizes added."""
    value, slope = np.zeros(len(theta)), np.zeros(len(theta))
    whole = max(2, int(round(count * 2)))
    used, own = np.unique(stem, return_inverse=True)
    for k, (cells, part) in enumerate(((whole, 0.55), (whole * 2, 0.25))):
        heights = R.doubles(seed, np.c_[used, np.full(len(used), 2 * use + k)], cells)
        x = theta / (2 * np.pi) * cells
        i = np.floor(x).astype(int)
        f = x - i
        a, b = heights[own, i % cells], heights[own, (i + 1) % cells]
        value += part * (a + (b - a) * f * f * (3 - 2 * f))
        slope += part * (b - a) * 6 * f * (1 - f) * cells / (2 * np.pi)
    return value, slope


@dataclass
class Weld:
    """How stems open onto the bark they leave from. ``spread``: how far the seam reaches past the stem, in radii of the
    stem; ``above``: stems thinner than this share of the trunk are left as they are."""

    spread: float
    above: float = 0.1


WELD_BACK = 4.0  # farthest a seam reaches back along its stem, in radii of the stem


def _seams(skel: Skeleton, stems: list, weld: Weld, trunk_r: float, pts, rad, rings) -> tuple:
    """Rings of the welded stems, started where they leave their parent, behind a first ring kept for the seam; and
    ``(stem, point on the parent's axis, its direction, radius of its bark)`` per weld."""
    first = np.cumsum(rings) - rings
    out_p, out_r, count, welds = [], [], rings.copy(), []
    for k, s in enumerate(stems):
        p, r = pts[first[k]:first[k] + rings[k]], rad[first[k]:first[k] + rings[k]]
        if s.parent >= 0 and s.radii[0] >= weld.above * trunk_r and len(p) > 1 and s.parent_t < 0.999:
            axis, way, bark = skel.stems[s.parent].sample(s.parent_t)
            run = np.r_[0.0, np.cumsum(np.sqrt((np.diff(p, axis=0) ** 2).sum(1)))]
            side = p - axis
            gone = np.sqrt(np.maximum((side * side).sum(1) - (side @ way) ** 2, 0.0))
            outside = np.nonzero(gone > bark)[0]
            j = int(outside[0]) if len(outside) else 0
            if bark > 1.1 * r[0] and j > 0:
                at = run[j - 1] + (bark - gone[j - 1]) / max(gone[j] - gone[j - 1], 1e-9) * (run[j] - run[j - 1])
                step = (p[j] - p[j - 1]) / max(run[j] - run[j - 1], 1e-9)
                lean = min(abs(float(step @ way)), 0.94)
                start = at + float(r[j]) * (0.3 + lean / (1.0 - lean * lean) ** 0.5)  # the ring clears the bark all around
                if start < 0.6 * run[-1]:
                    more = run > start + 0.3 * float(r[j])
                    here = np.array([np.interp(start, run, p[:, i]) for i in range(3)])
                    ahead = p[more][0] - here
                    back = here - ahead / max(float(np.sqrt(ahead @ ahead)), 1e-9) * float(r[j]) * 0.5
                    thick = float(np.interp(start, run, r))
                    p, r = np.concatenate([[back, here], p[more]]), np.r_[thick, thick, r[more]]
                    count[k] = len(p)
                    welds.append((k, axis, way, bark))
        out_p.append(p)
        out_r.append(r)
    return np.concatenate(out_p), np.concatenate(out_r), count, welds


def _on_bark(ring: np.ndarray, out: np.ndarray, along: np.ndarray, reach: float, limit: float, axis: np.ndarray,
             way: np.ndarray, bark: float) -> tuple[np.ndarray, np.ndarray]:
    """Where the vertices of a stem's ring meet the bark of its parent, going back along the stem and ``reach`` out;
    and the bark's normals there."""
    def flat(v):
        return v - np.outer(v @ way, way) if v.ndim > 1 else v - way * (v @ way)

    side, d = flat(ring - axis), flat(along)
    a, b = max(float(d @ d), 1e-9), side @ d
    under = np.maximum(b * b - a * ((side * side).sum(1) - bark * bark), 0.0)
    spot = ring - along * np.clip((b - np.sqrt(under)) / a, 0.0, limit)[:, None]
    normal = flat(spot - axis)
    normal /= np.maximum(np.sqrt((normal * normal).sum(1)), 1e-9)[:, None]
    slide = out - normal * (out * normal).sum(1)[:, None]
    normal = flat(spot + slide * reach - axis)
    height = (spot + slide * reach - axis) @ way
    normal /= np.maximum(np.sqrt((normal * normal).sum(1)), 1e-9)[:, None]
    return axis + np.outer(height, way) + normal * bark, normal


def tube_mesh(skel: Skeleton, material, name: str, radial_min: int, radial_max: int, length_resolution: float,
              tiles_around: int, uv_jitter: float, cap_tips: bool, seed: int, detail: float = 1.0,
              keep_stems: np.ndarray | None = None, relief: Relief | None = None,
              radial_falloff: float = 0.5, weld: Weld | None = None) -> Mesh:
    if not skel.stems:
        raise ValueError("empty skeleton")
    trunks = [float(s.radii[0]) for s in skel.stems if s.level == 0]
    trunk_r = max(trunks or [float(s.radii[0]) for s in skel.stems])
    ids = np.array([i for i, s in enumerate(skel.stems)
                    if len(s.points) > 1 and not skel.gone[i] and (keep_stems is None or keep_stems[i])], int)
    if not len(ids):
        return empty(name, material, "bark")
    stems = [skel.stems[i] for i in ids]
    tile_h = max(material.tile_size_m, 1e-3)
    pts, rad, rings = _rings([_rooted(skel, s) for s in stems], 1.0 / max(length_resolution * detail, 1e-3),
                             int(round(1 / max(detail, 0.05))) if detail < 1.0 else 1)
    welds = []
    if weld is not None and weld.spread > 0 and detail >= 0.5:
        pts, rad, rings, welds = _seams(skel, stems, weld, trunk_r, pts, rad, rings)
    # per stem
    base_r = np.array([float(s.radii[0]) for s in stems])
    level = np.array([s.level for s in stems])
    pivot = np.array([s.points[0] for s in stems])
    radial = np.rint(radial_min + (radial_max - radial_min) * np.clip(base_r / max(trunk_r, 1e-6), 0, 1) ** radial_falloff)
    radial = np.maximum(3, np.rint(radial * detail ** 0.5) if detail < 1 else radial).astype(int)
    tiles = np.full(len(stems), tiles_around) if tiles_around > 0 else \
        np.maximum(1, np.rint(2 * np.pi * base_r / tile_h)).astype(int)
    off = R.doubles(seed, skel.numbers[ids][:, None], 2) * uv_jitter if uv_jitter > 0 else np.zeros((len(stems), 2))
    phase = stem_phase(stems)
    # per ring
    own = np.repeat(np.arange(len(stems)), rings)
    first = np.cumsum(rings) - rings
    end = first + rings - 1
    T, Nn, B = transport_frames_many(pts, rings)
    d = pts - pts[np.maximum(np.arange(len(pts)) - 1, 0)]
    seg = np.sqrt((d * d).sum(1))
    seg[first] = 0.0
    run = np.cumsum(seg)
    arc = run - run[first][own]
    t = arc / np.maximum(arc[end], 1e-9)[own]
    drds = _slope(rad, arc, first[own], end[own])
    flutter, bend, _ = stem_wind(level[own], base_r[own], t, trunk_r, skel.max_level)
    # per vertex: every ring closes on a repeated first vertex; a capped stem has its tip after its rings
    capped = np.zeros(len(stems), bool) if not cap_tips else rad[end] > 1e-4
    around = radial + 1
    count = rings * around + capped
    base = np.cumsum(count) - count
    ring = np.repeat(np.arange(len(pts)), around[own])
    nth = np.arange(len(ring)) - np.repeat(np.cumsum(around[own]) - around[own], around[own])
    s = own[ring]
    at = base[s] + (ring - first[s]) * around[s] + nth  # where the vertex goes
    v = -(arc / tile_h) - off[own, 1]
    theta = np.where(nth == radial[s], 2 * np.pi, nth * (2 * np.pi / radial[s]))
    out = np.cos(theta)[:, None] * Nn[ring] + np.sin(theta)[:, None] * B[ring]
    wide = rad[ring]
    nrm = out - T[ring] * drds[ring][:, None]
    if relief is not None:
        rough = np.nonzero(level[s] == 0)[0]
        more, slope = relief.at(t[ring[rough]], theta[rough], seed, ids[s[rough]])
        wide[rough] *= more
        round_ = np.cross(T[ring[rough]], out[rough])
        nrm[rough] -= round_ * (slope / more)[:, None]
    body, down = pts[ring] + out * wide[:, None], v[ring]
    start = np.cumsum(rings * around) - rings * around
    for k, axis, way, bark in welds:
        i, j = first[k], np.arange(start[k], start[k] + around[k])  # its seam: the first ring, laid on the bark
        thick = rad[i + 1]
        body[j], nrm[j] = _on_bark(body[j + around[k]], out[j], T[i + 1], weld.spread * thick, WELD_BACK * thick,
                                   axis, way, 0.97 * bark)
        gap = body[j] - body[j + around[k]]
        down[j] = down[j + around[k]] + np.sqrt((gap * gap).sum(1)) / tile_h
    nrm /= np.maximum(np.sqrt((nrm * nrm).sum(1)), 1e-9)[:, None]
    tan = np.cross(T[ring], nrm)
    tan /= np.maximum(np.sqrt((tan * tan).sum(1)), 1e-9)[:, None]
    total = int(count.sum())
    c = np.nonzero(capped)[0]
    tip, e = base[c] + count[c] - 1, end[c]

    def fill(width: int, body, cap) -> np.ndarray:
        a = np.empty((total, width), np.float32)
        a[at], a[tip] = body, cap
        return a

    whole = np.repeat(np.arange(len(stems)), count)
    # triangles, stem by stem: the two halves of every quad, then the cap
    quads = (rings - 1) * radial
    tris = 2 * quads + capped * radial
    tri0 = np.cumsum(tris) - tris
    q = np.repeat(np.arange(len(stems)), quads)
    k = np.arange(len(q)) - np.repeat(np.cumsum(quads) - quads, quads)
    a = base[q] + (k // radial[q]) * around[q] + k % radial[q]
    index = np.empty((int(tris.sum()), 3), np.uint32)
    index[tri0[q] + k] = np.stack([a, a + 1, a + around[q]], 1)
    index[tri0[q] + quads[q] + k] = np.stack([a + 1, a + around[q] + 1, a + around[q]], 1)
    q = np.repeat(c, radial[c])
    k = np.arange(len(q)) - np.repeat(np.cumsum(radial[c]) - radial[c], radial[c])
    ring0 = base[q] + (rings[q] - 1) * around[q]
    index[tri0[q] + 2 * quads[q] + k] = np.stack([ring0 + k, ring0 + k + 1, base[q] + count[q] - 1], 1)
    one, cone = np.ones(len(at)), np.ones(len(c))
    return Mesh(
        name, material,
        fill(3, body, pts[e] + T[e] * (rad[e] * 0.6)[:, None]),
        fill(3, nrm, T[e]),
        fill(4, np.c_[tan, one], np.c_[Nn[e], cone]),
        fill(2, np.c_[theta / (2 * np.pi) * tiles[s] + off[s, 0], down],
             np.c_[0.5 * tiles[c] + off[c, 0], v[e] - rad[e] / tile_h]),
        fill(4, np.c_[flutter[ring], phase[s], bend[ring], one], np.c_[flutter[e], phase[c], bend[e], cone]),
        pivot[whole, :2].astype(np.float32),
        np.c_[pivot[whole, 2], (level / max(1, skel.max_level))[whole]].astype(np.float32), index, "bark")
