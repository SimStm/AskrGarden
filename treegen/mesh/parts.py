"""Leaves as parts: one shape and the places it is drawn at, for formats that can say so (GLB, glTF, USD).

``find`` runs where the cards are made and only notes which cards of a mesh are the same shape moved, turned and
scaled; the mesh keeps every vertex, so everything else in the program works as always. ``split`` takes the notes at
export time and gives back what is not repeated, the shapes, and one row per copy with the wind data its vertices
had. Product notes: knowledge/product/leaf-instances.md.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from . import Mesh


@dataclass(frozen=True)
class Copies:
    """``starts`` (n,): first vertex of each copy in the mesh. The shape is ``size`` 1 at the origin, with its own normals:
    those of the mesh lean towards the crown and are different in every copy."""

    starts: np.ndarray
    at: np.ndarray  # (n, 3)
    frame: np.ndarray  # (n, 3, 3), rows = where x, y and z of the shape point
    size: np.ndarray  # (n,)
    positions: np.ndarray  # (v, 3)
    normals: np.ndarray
    tangents: np.ndarray

    def moved(self, by: int) -> "Copies":
        return replace(self, starts=self.starts + by)


@dataclass(frozen=True)
class Part:
    shape: Mesh
    at: np.ndarray
    turn: np.ndarray  # (n, 4) quaternions x, y, z, w
    size: np.ndarray
    wind: np.ndarray  # (n, 4): phase, bend, occlusion, level
    pivot: np.ndarray  # (n, 3): where the stem it grows on starts

    @property
    def count(self) -> int:
        return len(self.at)


def find(foliage, same: np.ndarray, pos: np.ndarray, nrm: np.ndarray, tan: np.ndarray) -> tuple[Copies, ...]:
    """``pos``, ``nrm``, ``tan``: (n, v, 3), with the cards' own normals. ``same`` (n,): cards of equal number share a shape."""
    frame = np.stack([foliage.xaxis, foliage.yaxis, foliage.zaxis], 1).astype(float)
    n, v = pos.shape[:2]
    out = []
    for k in np.unique(same):
        who = np.nonzero(same == k)[0]
        if len(who) < 2 or foliage.sizes[who[0]] <= 0:
            continue
        a = who[0]
        back = frame[a].T
        out.append(Copies(who * v, foliage.positions[who], frame[who], np.asarray(foliage.sizes, float)[who],
                          (pos[a] - foliage.positions[a]) @ back / foliage.sizes[a], nrm[a] @ back, tan[a] @ back))
    return tuple(out)


def quaternions(m: np.ndarray) -> np.ndarray:
    """(n, 4) x, y, z, w of (n, 3, 3) rotations whose columns are the axes."""
    d = np.einsum("nii->ni", m)
    t = d.sum(1)
    sq = np.stack([1 + 2 * d[:, 0] - t, 1 + 2 * d[:, 1] - t, 1 + 2 * d[:, 2] - t, 1 + t], 1)  # 4 q_i^2
    off = lambda i, j: (m[:, j, i] - m[:, i, j], m[:, j, i] + m[:, i, j])  # noqa: E731
    (wz, xy), (yw, xz), (wx, yz) = off(0, 1), off(0, 2), off(1, 2)
    wy = -yw
    rows = np.stack([np.stack([sq[:, 0], xy, xz, wx], 1), np.stack([xy, sq[:, 1], yz, wy], 1),
                     np.stack([xz, yz, sq[:, 2], wz], 1), np.stack([wx, wy, wz, sq[:, 3]], 1)], 1)
    q = rows[np.arange(len(m)), sq.argmax(1)]  # the row of the biggest one is the most exact
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    return np.where(q[:, 3:] < 0, -q, q)


def split(m: Mesh) -> tuple[Mesh | None, list[Part]]:
    """What of the mesh is not repeated (None: nothing) and its parts."""
    if not m.copies:
        return m, []
    parts, free = [], np.ones(m.vertex_count, bool)
    for i, c in enumerate(m.copies):
        v = len(c.positions)
        every = c.starts[:, None] + np.arange(v)
        free[every] = False
        first = int(c.starts[0])
        tri = m.indices[(m.indices[:, 0] >= first) & (m.indices[:, 0] < first + v)] - first
        own = slice(first, first + v)
        color = np.c_[m.color0[own, 0], np.zeros((v, 2)), np.ones(v)].astype(np.float32)
        zero = np.zeros((v, 2), np.float32)
        shape = Mesh(f"{m.name}_part{i}", m.material, c.positions.astype(np.float32), c.normals.astype(np.float32),
                     np.c_[c.tangents, np.ones(v)].astype(np.float32), m.uv0[own], color, zero, zero, tri.astype(np.uint32),
                     m.kind, cards=1)
        at = c.starts
        wind = np.c_[m.color0[at, 1], m.color0[every, 2].max(1), m.color0[every, 3].mean(1), m.uv2[at, 1]]
        parts.append(Part(shape, c.at.astype(np.float32), quaternions(np.swapaxes(c.frame, 1, 2)).astype(np.float32),
                          c.size.astype(np.float32), wind.astype(np.float32),
                          np.c_[m.uv1[at], m.uv2[at, 0]].astype(np.float32)))
    if not free.any():
        return None, parts
    new = np.cumsum(free) - 1
    pick = {k: getattr(m, k)[free] for k in ("positions", "normals", "tangents", "uv0", "color0", "uv1", "uv2")}
    return replace(m, **pick, indices=new[m.indices[free[m.indices[:, 0]]]].astype(np.uint32), copies=()), parts


def listing(result) -> list[dict]:
    """What is written as parts, for ``<name>_export.json``."""
    rows = []
    for lod in result.lods:
        for m in lod.meshes:
            rows += [{"lod": lod.index, "part": p.shape.name, "material": m.material.name, "copies": p.count,
                      "triangles": p.shape.triangle_count} for p in split(m)[1]]
    return rows
