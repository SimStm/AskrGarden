"""Leaf cards from foliage: quads, crossed quads or a custom card mesh, with crown normals and wind data.

Crown normals blend each card normal toward the gradient of an ellipsoid fitted to the foliage, so the canopy shades
as one volume (knowledge/research/realtime-rendering.md).
"""

from __future__ import annotations

import numpy as np

from . import Mesh, empty


def crown_ellipsoid(positions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if len(positions) == 0:
        return np.zeros(3), np.ones(3)
    lo, hi = positions.min(axis=0), positions.max(axis=0)
    c = (lo + hi) / 2
    r = np.maximum((hi - lo) / 2, 0.05)
    return c, r


def leaf_wind(foliage, trunk_r: float) -> tuple:
    """Per-leaf bend weight, pivot and normalized level, from the stem each leaf grows on."""
    skel = foliage.skeleton
    max_level = max(1, skel.max_level)
    bend = np.zeros(foliage.count)
    pivot = np.zeros((foliage.count, 3))
    level = np.zeros(foliage.count)
    for k, si in enumerate(foliage.stems):
        s = skel.stems[si]
        thin = float(np.clip(1.0 - s.radii[0] / max(trunk_r, 1e-6), 0, 1))
        # where the leaf sits on its stem (nearest point)
        d = np.linalg.norm(s.points - foliage.positions[k], axis=1)
        t = float(s.t_of_points()[int(d.argmin())])
        bend[k] = 0.0 if s.level == 0 else t * t * thin
        pivot[k] = s.points[0]
        level[k] = s.level / max_level
    return bend, pivot, level


def card_mesh(foliage, material, name: str, card: str, pivot_mode: str, normals: str, crown_amount: float,
              trunk_r: float, custom=None) -> Mesh:
    n = foliage.count
    if n == 0:
        return empty(name, material, "leaves")
    atlas = np.asarray(material.atlas, float)
    reg = atlas[np.clip(foliage.variants, 0, len(atlas) - 1)]  # (n, 4) u0 v0 u1 v1
    aspect = np.maximum(reg[:, 2] - reg[:, 0], 1e-3) / np.maximum(reg[:, 3] - reg[:, 1], 1e-3)
    h = foliage.sizes
    w = h * aspect
    X, Y, Z = foliage.xaxis, foliage.yaxis, foliage.zaxis
    y0 = np.zeros(n) if pivot_mode == "base" else -h / 2
    bend, pivot, level = leaf_wind(foliage, trunk_r)

    if card == "custom" and custom is not None and custom.vertex_count:
        cp = custom.positions.astype(float)
        span = max(float(cp[:, 1].max() - cp[:, 1].min()), 1e-6)
        local = cp / span  # unit height
        nv = len(local)
        pos = (foliage.positions[:, None, :]
               + local[None, :, 0:1] * (h[:, None, None] * X[:, None, :])
               + (local[None, :, 1:2] + (y0 / np.maximum(h, 1e-9))[:, None, None]) * (h[:, None, None] * Y[:, None, :])
               + local[None, :, 2:3] * (h[:, None, None] * Z[:, None, :]))
        ln = custom.normals.astype(float)
        nrm = ln[None, :, 0:1] * X[:, None, :] + ln[None, :, 1:2] * Y[:, None, :] + ln[None, :, 2:3] * Z[:, None, :]
        uv = np.broadcast_to(custom.uv0[None], (n, nv, 2)).copy()
        lt = custom.tangents[:, :3].astype(float)
        tan = lt[None, :, 0:1] * X[:, None, :] + lt[None, :, 1:2] * Y[:, None, :] + lt[None, :, 2:3] * Z[:, None, :]
        flut = np.broadcast_to(np.clip((local[:, 1] - local[:, 1].min()), 0, 1)[None], (n, nv))
        tris = custom.indices[None, :, :] + (np.arange(n) * nv)[:, None, None]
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

    if normals == "crown" and crown_amount > 0:
        c, r = crown_ellipsoid(foliage.positions)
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
    col[..., 2] = bend[:, None]
    col[..., 3] = 1.0
    u1 = np.broadcast_to(pivot[:, None, :2], (n, nv, 2))
    u2 = np.stack(np.broadcast_arrays(pivot[:, None, 2], level[:, None]), axis=2)
    u2 = np.broadcast_to(u2, (n, nv, 2))
    f = lambda a, k: np.ascontiguousarray(a, dtype=np.float32).reshape(-1, k)  # noqa: E731
    tg = np.concatenate([f(tan, 3), np.ones((n * nv, 1), np.float32)], axis=1)
    return Mesh(name, material, f(pos, 3), f(nrm, 3), tg, f(uv, 2), f(col, 4), f(u1, 2), f(u2, 2),
                tris.reshape(-1, 3).astype(np.uint32), "leaves")
