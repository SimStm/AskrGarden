"""Leaf cards from foliage: quads, crossed quads or a custom card mesh, with crown normals and wind data.

Crown normals blend each card normal toward the gradient of an ellipsoid fitted to the foliage, so the canopy shades
as one volume.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from ..leafpose import bent_surface, flat_blade
from . import Mesh, concat, empty
from .parts import find


INNER_BELOW = 0.5  # LODs with less detail than this drop the points inside a leaf cutout
CUTOUT_BELOW = 0.25  # ... and with less than this, a cutout that costs more triangles than the rectangle is not used


def crown_ellipsoid(positions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if len(positions) == 0:
        return np.zeros(3), np.ones(3)
    lo, hi = positions.min(axis=0), positions.max(axis=0)
    c = (lo + hi) / 2
    r = np.maximum((hi - lo) / 2, 0.05)
    return c, r


def leaf_wind(foliage, trunk_r: float) -> tuple:
    """Per-leaf bend weight, pivot and normalized level, from the stem each leaf grows on."""
    table, stem = foliage.skeleton.table, np.asarray(foliage.stems)
    t = table.nearest_point(stem, foliage.positions)
    levels = np.array([s.level for s in foliage.skeleton.stems])[stem]
    thin = np.clip(1.0 - table.radii[stem, 0] / max(trunk_r, 1e-6), 0, 1)
    return np.where(levels != 0, t * t * thin, 0.0), table.points[stem, 0], levels / max(1, foliage.skeleton.max_level)


@dataclass(frozen=True)
class LeafShape:
    """Leaf mesh shaping: grid subdivision plus fold, curl, cup and twist (all in -1..1, 0 = flat)."""

    subdiv_x: int = 1
    subdiv_y: int = 1
    fold: float = 0.0
    curl: float = 0.0
    cup: float = 0.0
    twist: float = 0.0
    jitter: float = 0.0

    def grid(self, detail: float = 1.0, clustered: bool = False) -> tuple[int, int]:
        """Effective (columns, rows). Shaping forces a minimum grid, and lower LODs shrink it toward 1."""
        varied = self.jitter > 0
        sx, sy = max(1, int(self.subdiv_x)), max(1, int(self.subdiv_y))
        if self.fold != 0 or varied:
            sx = max(sx, 2)
        if self.cup != 0 or varied:
            sx = max(sx, 4 if self.cup != 0 else 2)
        if self.curl != 0 or self.twist != 0 or varied:
            sy = max(sy, 3)
        if clustered:
            return 1, 1
        if detail < 1.0:
            floor_x = 2 if (sx >= 2 and (self.fold != 0 or varied)) else 1
            sx = max(floor_x, min(sx, int(round(1 + (sx - 1) * max(detail, 0.0)))))
            sy = max(1, min(sy, int(round(1 + (sy - 1) * max(detail, 0.0)))))
        return sx, sy


def _sinc(t: np.ndarray) -> np.ndarray:
    return np.sinc(t / np.pi)


def _deform(u, v, w, h, fold, curl, cup, twist):
    """Card-local surface point (across, along, normal) for grid coordinates u in -.5..5, v in 0..1.

    Order: cup (arc across the width), fold (V about the midrib), twist (about the midrib, growing toward the tip),
    curl (circular arc along the length). Arcs use sinc forms so a zero angle needs no special case.
    """
    x = u[None, :] * w[:, None]
    y = v[None, :] * h[:, None]
    th = u[None, :] * (cup * (2.0 * np.pi / 3.0))[:, None]  # cup spans up to 120 degrees across the card
    z = x * (th / 2) * _sinc(th / 2) ** 2
    x = x * _sinc(th)
    ph = (fold * (np.pi / 3.0))[:, None]  # 60 degrees per side at 1
    z = z + np.abs(x) * np.sin(ph)
    x = x * np.cos(ph)
    ps = v[None, :] * (twist * (np.pi / 2.0))[:, None]  # up to 90 degrees at the tip
    x, z = x * np.cos(ps) + z * np.sin(ps), -x * np.sin(ps) + z * np.cos(ps)
    pc = v[None, :] * (curl * (np.pi / 2.0))[:, None]  # tip tangent turns up to 90 degrees
    ya = y * _sinc(pc)
    za = y * (pc / 2) * _sinc(pc / 2) ** 2
    return np.stack([x, ya - z * np.sin(pc), za + z * np.cos(pc)], axis=2)


def _grid(sx: int, sy: int) -> tuple:
    """``(u, v, place in the region, triangles)`` of a card of ``sx`` by ``sy`` quads; u in -.5...5, v in 0..1."""
    U, V = np.meshgrid(np.linspace(-0.5, 0.5, sx + 1), np.linspace(0.0, 1.0, sy + 1))  # row = along, column = across
    u, v = U.ravel(), V.ravel()
    a = (np.arange(sx)[None, :] + (np.arange(sy) * (sx + 1))[:, None]).ravel()
    tri = np.concatenate([np.stack([a, a + 1, a + sx + 2], 1), np.stack([a, a + sx + 2, a + sx + 1], 1)])
    return u, v, np.stack([u + 0.5, v], 1), tri


def _shaped_quad(w, h, y0, reg, points: tuple, shape: LeafShape, rand):
    """One deformed card of the given points (``_grid``) in its local frame: positions, normals, tangents (n, G, 3), uv
    (n, G, 2)."""
    n = len(w)
    u, v, place, tri = points
    p = np.array([shape.fold, shape.curl, shape.cup, shape.twist], float)[None, :].repeat(n, 0)
    if shape.jitter > 0 and rand is not None:
        p = np.clip(p + shape.jitter * rand, -1.0, 1.0)
    args = (w, h, p[:, 0], p[:, 1], p[:, 2], p[:, 3])
    pos = _deform(u, v, *args)
    e = 1e-4
    du = (_deform(u + e, v, *args) - _deform(u - e, v, *args)) / (2 * e)
    dv = (_deform(u, v + e, *args) - _deform(u, v - e, *args)) / (2 * e)
    nrm = np.cross(du, dv)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-12)
    tan = du / np.maximum(np.linalg.norm(du, axis=2, keepdims=True), 1e-12)
    pos = pos.copy()
    pos[..., 1] += y0[:, None]
    uvu = reg[:, 0:1] + (reg[:, 2:3] - reg[:, 0:1]) * place[None, :, 0]
    uvv = reg[:, 3:4] + (reg[:, 1:2] - reg[:, 3:4]) * place[None, :, 1]
    flut = np.broadcast_to((0.5 + 0.5 * np.clip(v, 0, 1))[None, :], (n, len(v)))
    return pos, nrm, tan, np.stack([uvu, uvv], 2), flut, tri


def _bent_custom(foliage, cp, y_min: float, span: float, trunk_r: float):
    """World vertices of custom cards that follow the stem each grows on, from base (y = 0) to tip (y = 1). A card drawn
    about that high keeps its own y, so it may start a little before the stem; any other is stretched to fit.

    Returns ``(pos, nrm, tan, flut, bend_v)`` with per-vertex shapes ``(n, nv, 3)`` / ``(n, nv)``. Fronds bring their own
    bends; other cards lie level on their stem.
    """
    n, table = foliage.count, foliage.skeleton.table
    if foliage.blade is None:
        foliage = replace(foliage, blade=flat_blade(n))
    if -0.25 <= y_min <= 0.05 and 0.75 <= y_min + span <= 1.1:
        y_min, span = 0.0, 1.0
    x, z = cp[:, 0] / span, cp[:, 2] / span
    y = (cp[:, 1] - y_min) / span
    x, y, z = (np.broadcast_to(v, (n, len(cp))) for v in (x, y, z))
    pos, nrm, tan, t = foliage.on_blade(np.arange(n), x, y, z, max(float(np.abs(x).max()), 1e-6))
    thin = np.clip(1.0 - table.radii[foliage.stems, 0] / max(trunk_r, 1e-6), 0.0, 1.0)
    return pos, nrm, tan, 0.5 + 0.5 * np.clip(y, 0.0, 1.0), (t ** 2) * thin[:, None]


def card_mesh(foliage, material, name: str, card: str, pivot_mode: str, normals: str, crown_amount: float,
              trunk_r: float, custom=None, shape: LeafShape | None = None, shape_rand=None,
              detail: float = 1.0, clustered: bool = False, bend_along_stem: bool = False) -> Mesh:
    """The leaves as cards. Regions of the atlas with a cutout (treegen.cutout) use its mesh in place of a rectangle."""
    make = lambda f, rand, cut: _cards(f, material, name, card, pivot_mode, normals, crown_amount, trunk_r, custom, shape,  # noqa: E731
                                       rand, detail, clustered, bend_along_stem, cut, crown_ellipsoid(foliage.positions))
    if foliage.count == 0:
        return empty(name, material, "leaves")
    if not any(material.cutouts) or card == "custom" or clustered:
        return make(foliage, shape_rand, None)
    region = np.clip(foliage.variants, 0, len(material.atlas) - 1)
    parts = []
    for i in np.unique(region):
        who = np.nonzero(region == i)[0]
        cut = material.cutouts[i] if i < len(material.cutouts) else None
        if cut is not None and detail < INNER_BELOW:
            cut = cut.outline_only()
            if detail < CUTOUT_BELOW and len(cut.triangles) > 2:
                cut = None
        parts.append(make(foliage.subset(who), None if shape_rand is None else shape_rand[who], cut))
    return concat(parts, name)


def _cards(foliage, material, name: str, card: str, pivot_mode: str, normals: str, crown_amount: float, trunk_r: float,
           custom, shape: LeafShape | None, shape_rand, detail: float, clustered: bool, bend_along_stem: bool, cut,
           crown: tuple) -> Mesh:
    n = foliage.count
    atlas = np.asarray(material.atlas, float)
    reg = atlas[np.clip(foliage.variants, 0, len(atlas) - 1)]  # (n, 4) u0 v0 u1 v1
    aspect = np.maximum(reg[:, 2] - reg[:, 0], 1e-3) / np.maximum(reg[:, 3] - reg[:, 1], 1e-3)
    h = foliage.sizes
    w = h * aspect
    X, Y, Z = foliage.xaxis, foliage.yaxis, foliage.zaxis
    y0 = np.zeros(n) if pivot_mode == "base" else -h / 2
    bend, pivot, level = leaf_wind(foliage, trunk_r)
    bend_vertex = None
    rigid = foliage.bend is None and (card == "custom" or shape is None or shape.jitter <= 0)

    own = card == "custom" and custom is not None and custom.vertex_count > 0
    if own:
        cp = custom.positions.astype(float)
        y_min = float(cp[:, 1].min())
        span = max(float(cp[:, 1].max() - y_min), 1e-6)
        local = cp / span  # unit height
        nv = len(local)
        uv = np.broadcast_to(custom.uv0[None], (n, nv, 2)).copy()
        ln = custom.normals.astype(float)
        lt = custom.tangents[:, :3].astype(float)
        tris = custom.indices[None, :, :] + (np.arange(n) * nv)[:, None, None]
        skel = foliage.skeleton
        bend_ok = bool(bend_along_stem and skel is not None and len(skel.stems) > 0
                       and len(foliage.stems) == n
                       and int(np.min(foliage.stems)) >= 0 and int(np.max(foliage.stems)) < len(skel.stems))
        if bend_ok:
            pos, nrm, tan, flut, bend_vertex = _bent_custom(foliage, cp, y_min, span, trunk_r)
            rigid = False
        elif foliage.bend is not None:
            at, bn, bt = bent_surface(local, ln, lt, foliage.bend)
            at = at + np.array([0.0, 1.0, 0.0]) * (y0 / np.maximum(h, 1e-9))[:, None, None]
            frame = np.stack([X, Y, Z], 1)  # rows, so that local @ frame gives world directions
            pos = foliage.positions[:, None, :] + (at @ frame) * h[:, None, None]
            nrm, tan = bn @ frame, bt @ frame
            flut = np.broadcast_to(0.5 + 0.5 * np.clip((local[:, 1] - local[:, 1].min()), 0, 1)[None], (n, nv))
        else:
            pos = (foliage.positions[:, None, :]
                   + local[None, :, 0:1] * (h[:, None, None] * X[:, None, :])
                   + (local[None, :, 1:2] + (y0 / np.maximum(h, 1e-9))[:, None, None])
                   * (h[:, None, None] * Y[:, None, :])
                   + local[None, :, 2:3] * (h[:, None, None] * Z[:, None, :]))
            nrm = (ln[None, :, 0:1] * X[:, None, :] + ln[None, :, 1:2] * Y[:, None, :]
                   + ln[None, :, 2:3] * Z[:, None, :])
            tan = (lt[None, :, 0:1] * X[:, None, :] + lt[None, :, 1:2] * Y[:, None, :]
                   + lt[None, :, 2:3] * Z[:, None, :])
            flut = np.broadcast_to(0.5 + 0.5 * np.clip((local[:, 1] - local[:, 1].min()), 0, 1)[None], (n, nv))
    elif cut is not None or not clustered and (foliage.bend is not None or (shape is not None and shape.grid(detail) != (1, 1))):
        shape = shape or LeafShape()
        sx, sy = shape.grid(detail)
        if cut is not None:
            ratio = float(aspect[0])
            at = cut.aligned(ratio)
            points = at[:, 0] / ratio, at[:, 1], cut.points, cut.triangles
        elif foliage.bend is not None:  # a curved card needs a grid to curve
            most = max(1, round(4 * min(detail, 1.0)))
            across, along = np.abs(foliage.bend[:, 0]).max(), np.abs(foliage.bend[:, 1:3]).max()
            sx, sy = max(sx, most if across > 1e-6 else 1), max(sy, most if along > 1e-6 else 1)
        if cut is None:
            points = _grid(sx, sy)
        pos_l, nrm_l, tan_l, uv_l, fl_l = [], [], [], [], []
        for qx, qz in ([(X, Z)] if card == "quad" else [(X, Z), (Z, -X)]):
            lp, ln_, lt_, luv, lfl, tri_q = _shaped_quad(w, h, y0, reg, points, shape, shape_rand)
            if foliage.bend is not None:
                size = np.maximum(h, 1e-9)[:, None, None]
                shift = np.array([0.0, 1.0, 0.0]) * y0[:, None, None]
                lp, ln_, lt_ = bent_surface((lp - shift) / size, ln_, lt_, foliage.bend)
                lp = lp * size + shift
            pos_l.append(foliage.positions[:, None, :] + lp[..., 0:1] * qx[:, None, :] + lp[..., 1:2] * Y[:, None, :]
                         + lp[..., 2:3] * qz[:, None, :])
            nrm_l.append(ln_[..., 0:1] * qx[:, None, :] + ln_[..., 1:2] * Y[:, None, :] + ln_[..., 2:3] * qz[:, None, :])
            tan_l.append(lt_[..., 0:1] * qx[:, None, :] + lt_[..., 1:2] * Y[:, None, :] + lt_[..., 2:3] * qz[:, None, :])
            uv_l.append(luv)
            fl_l.append(lfl)
        gv = len(points[0])
        pos = np.concatenate(pos_l, axis=1)
        nrm = np.concatenate(nrm_l, axis=1)
        tan = np.concatenate(tan_l, axis=1)
        uv = np.concatenate(uv_l, axis=1)
        flut = np.concatenate(fl_l, axis=1)
        nv = pos.shape[1]
        tri = np.concatenate([tri_q + gv * q for q in range(len(pos_l))])
        tris = tri[None, :, :] + (np.arange(n) * nv)[:, None, None]
    else:
        quads = [(X, Z)] if card == "quad" else [(X, Z), (Z, -X)]
        pos_l, nrm_l, tan_l, uv_l, fl_l = [], [], [], [], []
        for qx, qz in quads:
            cx = np.array([-0.5, 0.5, 0.5, -0.5])
            cy = np.array([0.0, 0.0, 1.0, 1.0])
            p = (foliage.positions[:, None, :] + (cx[None, :, None] * w[:, None, None]) * qx[:, None, :]
                 + (cy[None, :, None] * h[:, None, None] + y0[:, None, None]) * Y[:, None, :])
            pos_l.append(p)
            nrm_l.append(np.broadcast_to(qz[:, None, :], p.shape))
            tan_l.append(np.broadcast_to(qx[:, None, :], p.shape))
            u = np.stack([reg[:, 0], reg[:, 2], reg[:, 2], reg[:, 0]], 1)
            v = np.stack([reg[:, 3], reg[:, 3], reg[:, 1], reg[:, 1]], 1)
            uv_l.append(np.stack([u, v], 2))
            fl_l.append(np.broadcast_to(np.array([0.5, 0.5, 1.0, 1.0])[None], (n, 4)))
        pos = np.concatenate(pos_l, axis=1)
        nrm = np.concatenate(nrm_l, axis=1).copy()
        tan = np.concatenate(tan_l, axis=1)
        uv = np.concatenate(uv_l, axis=1)
        flut = np.concatenate(fl_l, axis=1)
        nv = pos.shape[1]
        quad = np.array([[0, 1, 2], [0, 2, 3]])
        tris_l = [quad + 4 * q for q in range(len(quads))]
        tri = np.concatenate(tris_l)
        tris = tri[None, :, :] + (np.arange(n) * nv)[:, None, None]

    region = np.zeros(n, int) if own else np.clip(foliage.variants, 0, len(atlas) - 1)
    copies = find(foliage, region, pos, nrm, tan) if rigid else ()
    if normals == "crown" and crown_amount > 0:
        c, r = crown
        g = (pos - c) / (r ** 2)
        g /= np.maximum(np.linalg.norm(g, axis=2, keepdims=True), 1e-9)
        nrm = (1 - crown_amount) * nrm + crown_amount * g
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-9)
    # keep tangents orthogonal to the final normals
    tan = tan - nrm * np.sum(tan * nrm, axis=2, keepdims=True)
    tan = tan / np.maximum(np.linalg.norm(tan, axis=2, keepdims=True), 1e-9)

    col = np.zeros((n, nv, 4))
    col[..., 0] = flut
    col[..., 1] = foliage.phases[:, None]
    col[..., 2] = bend[:, None] if bend_vertex is None else bend_vertex
    col[..., 3] = 1.0
    u1 = np.broadcast_to(pivot[:, None, :2], (n, nv, 2))
    u2 = np.stack(np.broadcast_arrays(pivot[:, None, 2], level[:, None]), axis=2)
    u2 = np.broadcast_to(u2, (n, nv, 2))
    f = lambda a, k: np.ascontiguousarray(a, dtype=np.float32).reshape(-1, k)  # noqa: E731
    tg = np.concatenate([f(tan, 3), np.ones((n * nv, 1), np.float32)], axis=1)
    return Mesh(name, material, f(pos, 3), f(nrm, 3), tg, f(uv, 2), f(col, 4), f(u1, 2), f(u2, 2),
                tris.reshape(-1, 3).astype(np.uint32), "leaves", cards=n, copies=copies)
