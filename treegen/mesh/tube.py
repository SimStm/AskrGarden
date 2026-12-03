"""Bark tubes from stems: rings on parallel-transport frames, integer UV tiles around, length-true V.

Bark mapping rules: knowledge/product/textures-and-materials.md ("Bark mapping").
"""

from __future__ import annotations

import numpy as np

from .. import rng as R
from ..skeleton import Skeleton, Stem, transport_frames
from . import Mesh


def resample(stem: Stem, max_seg: float) -> tuple[np.ndarray, np.ndarray]:
    """Points and radii with no segment longer than ``max_seg`` (original points kept)."""
    pts, rad = [stem.points[0]], [stem.radii[0]]
    for i in range(1, len(stem.points)):
        a, b = stem.points[i - 1], stem.points[i]
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / max(max_seg, 1e-4))))
        for k in range(1, n + 1):
            f = k / n
            pts.append(a * (1 - f) + b * f)
            rad.append(stem.radii[i - 1] * (1 - f) + stem.radii[i] * f)
    return np.array(pts), np.array(rad)


def decimate(points: np.ndarray, radii: np.ndarray, keep_every: int) -> tuple[np.ndarray, np.ndarray]:
    if keep_every <= 1 or len(points) <= 2:
        return points, radii
    idx = list(range(0, len(points) - 1, keep_every)) + [len(points) - 1]
    return points[idx], radii[idx]


def stem_wind(stem: Stem, t: np.ndarray, trunk_r: float, max_level: int) -> tuple:
    """Per-point flutter, phase, bend weight; pivot and normalized level of a stem."""
    level_n = stem.level / max(1, max_level)
    thin = float(np.clip(1.0 - stem.radii[0] / max(trunk_r, 1e-6), 0.0, 1.0))
    bend = np.zeros_like(t) if stem.level == 0 else (t ** 2) * thin
    flutter = np.clip(level_n * t * 0.35, 0, 1) if stem.level > 0 else np.zeros_like(t)
    phase = (stem.seed % 10007) / 10007.0
    return flutter, phase, bend, stem.points[0], level_n


def tube_mesh(skel: Skeleton, material, name: str, radial_min: int, radial_max: int, length_resolution: float,
              tiles_around: int, uv_jitter: float, cap_tips: bool, seed: int, detail: float = 1.0,
              keep_stems: np.ndarray | None = None) -> Mesh:
    stems = skel.stems
    if not stems:
        raise ValueError("empty skeleton")
    trunk_r = max(float(s.radii[0]) for s in stems if s.level == 0) if any(s.level == 0 for s in stems) else \
        max(float(s.radii[0]) for s in stems)
    max_level = skel.max_level
    P, N, TG, UV, C, U1, U2, I = [], [], [], [], [], [], [], []
    base = 0
    tile_h = max(material.tile_size_m, 1e-3)
    for si, s in enumerate(stems):
        if keep_stems is not None and not keep_stems[si]:
            continue
        pts, rad = resample(s, 1.0 / max(length_resolution * detail, 1e-3))
        if detail < 1.0:
            pts, rad = decimate(pts, rad, int(round(1 / max(detail, 0.05))))
        if len(pts) < 2:
            continue
        rf = float(np.clip(s.radii[0] / max(trunk_r, 1e-6), 0, 1)) ** 0.5
        radial = int(round(radial_min + (radial_max - radial_min) * rf))
        radial = max(3, int(round(radial * (detail ** 0.5)))) if detail < 1 else max(3, radial)
        T, Nn, B = transport_frames(pts)
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        arc = np.concatenate([[0.0], np.cumsum(seg)])
        t = arc / max(arc[-1], 1e-9)
        drds = np.gradient(rad, arc) if len(arc) > 1 and arc[-1] > 0 else np.zeros_like(rad)
        tiles = tiles_around if tiles_around > 0 else max(1, int(round(2 * np.pi * float(s.radii[0]) / tile_h)))
        srng = R.stream(seed, si)
        off_u, off_v = (srng.random(2) * uv_jitter) if uv_jitter > 0 else (0.0, 0.0)
        theta = np.linspace(0, 2 * np.pi, radial + 1)
        ct, st = np.cos(theta), np.sin(theta)
        radial_dir = ct[None, :, None] * Nn[:, None, :] + st[None, :, None] * B[:, None, :]  # (n, r+1, 3)
        pos = pts[:, None, :] + radial_dir * rad[:, None, None]
        nrm = radial_dir - T[:, None, :] * drds[:, None, None]
        nrm /= np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-9)
        tan = np.cross(T[:, None, :], nrm)
        tan /= np.maximum(np.linalg.norm(tan, axis=2, keepdims=True), 1e-9)
        u = (theta / (2 * np.pi)) * tiles + off_u
        v = -(arc / tile_h) - off_v
        uv = np.stack(np.broadcast_arrays(u[None, :], v[:, None]), axis=2)
        nring, nr1 = len(pts), radial + 1
        flutter, phase, bend, pivot, level_n = stem_wind(s, t, trunk_r, max_level)
        col = np.zeros((nring, nr1, 4))
        col[..., 0] = flutter[:, None]
        col[..., 1] = phase
        col[..., 2] = bend[:, None]
        col[..., 3] = 1.0
        P.append(pos.reshape(-1, 3))
        N.append(nrm.reshape(-1, 3))
        TG.append(np.concatenate([tan.reshape(-1, 3), np.ones((nring * nr1, 1))], axis=1))
        UV.append(uv.reshape(-1, 2))
        C.append(col.reshape(-1, 4))
        U1.append(np.tile(pivot[:2], (nring * nr1, 1)))
        U2.append(np.tile([pivot[2], level_n], (nring * nr1, 1)))
        i = np.arange(nring - 1)[:, None] * nr1
        j = np.arange(radial)[None, :]
        a = (i + j).ravel()
        b = a + 1
        c = a + nr1
        d = c + 1
        tris = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)]) + base
        I.append(tris)
        base += nring * nr1
        if cap_tips and rad[-1] > 1e-4:
            tip = pts[-1] + T[-1] * rad[-1] * 0.6
            P.append(tip[None])
            N.append(T[-1][None])
            TG.append(np.concatenate([Nn[-1], [1.0]])[None])
            UV.append(np.array([[0.5 * tiles + off_u, v[-1] - rad[-1] / tile_h]]))
            C.append(np.array([[flutter[-1], phase, bend[-1], 1.0]]))
            U1.append(pivot[None, :2])
            U2.append(np.array([[pivot[2], level_n]]))
            ring0 = base - nr1
            cap = np.stack([ring0 + np.arange(radial), ring0 + np.arange(radial) + 1, np.full(radial, base)], 1)
            I.append(cap)
            base += 1
    if not P:
        from . import empty
        return empty(name, material, "bark")
    f32 = lambda xs: np.concatenate(xs).astype(np.float32)  # noqa: E731
    return Mesh(name, material, f32(P), f32(N), f32(TG), f32(UV), f32(C), f32(U1), f32(U2),
                np.concatenate(I).astype(np.uint32), "bark")
