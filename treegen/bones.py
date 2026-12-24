"""Bones: a small skeleton for engines that move trees with physics or animation instead of the wind shader.

The thick stems get a chain of bones each; every vertex follows the bone nearest to it along the stem it belongs to, and
what grows on a stem without bones follows the place it grows on. The stem of a vertex comes from its wind pivot, which
is the first point of its stem in every LOD. Product notes: knowledge/product/bones.md.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .skeleton import UP, Skeleton, any_perpendicular, normalize

ROOT = "root"


@dataclass(frozen=True)
class Bones:
    names: list[str]
    parent: np.ndarray  # (n,) int, -1 for the root
    head: np.ndarray  # (n, 3)
    tail: np.ndarray
    radius: np.ndarray
    level: np.ndarray
    first: np.ndarray  # per stem: its first bone, -1 without bones
    count: np.ndarray  # per stem: how many
    skeleton: Skeleton

    def __len__(self) -> int:
        return len(self.names)

    def world(self) -> np.ndarray:
        """``(n, 4, 4)``: each bone at its head, +Y toward its tail."""
        out = np.tile(np.eye(4), (len(self), 1, 1))
        for i in range(len(self)):
            y = normalize(self.tail[i] - self.head[i])
            x = np.array([1.0, 0.0, 0.0]) if y[1] > 0.99999 else normalize(np.cross(any_perpendicular(y), y))
            out[i, :3, 0], out[i, :3, 1], out[i, :3, 2], out[i, :3, 3] = x, y, np.cross(x, y), self.head[i]
        return out

    def local(self) -> np.ndarray:
        world = self.world()
        return np.array([w if p < 0 else np.linalg.inv(world[p]) @ w for w, p in zip(world, self.parent)])

    def weights(self, mesh) -> tuple[np.ndarray, np.ndarray]:
        """``(joints (v, 4) uint16, weights (v, 4) float32)`` of a mesh; two bones per vertex at most."""
        n = mesh.vertex_count
        stem = stems_of(mesh, self.skeleton)
        t = np.zeros(n)
        parent = np.array([s.parent for s in self.skeleton.stems], int)
        at = np.array([s.parent_t for s in self.skeleton.stems], float)
        own = np.nonzero((stem >= 0) & (self.count[stem] > 0))[0]
        t[own] = self.skeleton.table.closest(stem[own], np.asarray(mesh.positions, float)[own])
        while True:  # climb to the stem that has bones: the vertex moves with the place its branch grows on
            up = np.nonzero((stem >= 0) & (self.count[stem] == 0))[0]
            if not len(up):
                break
            t[up], stem[up] = at[stem[up]], parent[stem[up]]
        joints, weights = np.zeros((n, 4), np.uint16), np.zeros((n, 4), np.float32)
        weights[:, 0] = 1.0
        on = np.nonzero(stem >= 0)[0]
        if len(on):
            k, first = self.count[stem[on]], self.first[stem[on]]
            along = np.clip(t[on], 0, 1) * k
            j = np.minimum(along.astype(int), k - 1)
            f = along - j - 0.5  # half a bone from its middle to its ends, where two bones share the vertex
            other = np.where(f < 0, np.where(j > 0, first + j - 1, self.parent[first]), first + np.minimum(j + 1, k - 1))
            other = np.where(other < 0, first + j, other)
            share = np.where(other == first + j, 0.0, np.minimum(np.abs(f), 0.5))
            share = np.where(share < 0.01, 0.0, share)  # engines drop such weights and may not give them to the other
            joints[on, 0], joints[on, 1] = first + j, np.where(share > 0, other, 0)
            weights[on, 0], weights[on, 1] = 1 - share, share
        return joints, weights

    def metadata(self) -> list[dict]:
        """One row per bone, parents first."""
        p = lambda v: [round(float(x), 4) for x in v]  # noqa: E731
        return [{"name": n, "parent": int(a), "head": p(h), "tail": p(t), "radius": round(float(r), 4), "level": int(lv)}
                for n, a, h, t, r, lv in zip(self.names, self.parent, self.head, self.tail, self.radius, self.level)]


def stems_of(mesh, skel: Skeleton) -> np.ndarray:
    """The stem each vertex belongs to, by its pivot; stems that start at the same point are told apart by the nearest
    axis. -1 = none (a mesh of the project's own)."""
    out = np.full(mesh.vertex_count, -1)
    if not skel.stems or not mesh.vertex_count:
        return out
    base = np.array([s.points[0] for s in skel.stems]).astype(np.float32)
    pivot = np.c_[mesh.uv1, mesh.uv2[:, 0]].astype(np.float32)
    both, group = np.unique(np.concatenate([base, pivot]), axis=0, return_inverse=True)
    group = group.ravel()
    stem_group, group = group[:len(base)], group[len(base):]
    order = np.argsort(stem_group, kind="stable")
    many = np.bincount(stem_group, minlength=len(both))
    start = np.r_[0, np.cumsum(many)[:-1]]
    one = many[group] == 1
    out[one] = order[start[group[one]]]
    twins = np.nonzero(many[group] > 1)[0]
    if len(twins):
        at = np.asarray(mesh.positions, float)[twins]
        best = np.full(len(twins), np.inf)
        for k in range(int(many.max())):
            some = np.nonzero(many[group[twins]] > k)[0]
            stem = order[start[group[twins[some]]] + k]
            axis = skel.table.sample(stem, skel.table.closest(stem, at[some]))[0]
            d = ((axis - at[some]) ** 2).sum(1)
            win = d < best[some]
            best[some[win]], out[twins[some[win]]] = d[win], stem[win]
    return out


def make(skel: Skeleton, levels: int = 1, per_stem: int = 3, most: int = 64) -> Bones:
    """Bones for the stems down to level ``levels``: up to ``per_stem`` on the longest, fewer on shorter ones, and no
    more than ``most`` in all, the biggest branches first."""
    stems = skel.stems
    first, count = np.full(len(stems), -1), np.zeros(len(stems), int)
    thick = max((float(s.radii[0]) for s in stems), default=0.1)
    names, parent, head, tail, radius, level = [ROOT], [-1], [np.zeros(3)], [UP * max(thick, 0.01)], [thick], [0]
    longest = max((s.length for s in stems), default=1.0) or 1.0
    size = [float(s.radii[0]) * s.length for s in stems]
    kids = skel.children()
    waiting = [i for i, s in enumerate(stems) if s.parent < 0]
    while waiting:
        i = min(waiting, key=lambda w: (stems[w].level > 0, -size[w], w))
        waiting.remove(i)
        s = stems[i]
        k = min(max(int(np.ceil(per_stem * np.sqrt(s.length / longest) - 1e-9)), 1), per_stem)
        if s.length <= 0 or len(names) + k > most:
            continue
        first[i], count[i] = len(names), k
        up = 0 if s.parent < 0 else int(first[s.parent] + min(int(s.parent_t * count[s.parent]), count[s.parent] - 1))
        ends = [s.sample(j / k) for j in range(k + 1)]
        for j in range(k):
            names.append(f"{s.node or 'stem'}_{i}_{j}")
            parent.append(up if j == 0 else len(names) - 2)
            head.append(ends[j][0])
            tail.append(ends[j + 1][0])
            radius.append(ends[j][2])
            level.append(s.level)
        if s.level < levels:
            waiting += kids[i]
    return Bones(names, np.array(parent), np.array(head), np.array(tail), np.array(radius), np.array(level), first, count,
                 skel)


def quaternion(m: np.ndarray) -> list[float]:
    """Unit quaternion ``[x, y, z, w]`` of a rotation matrix."""
    k = np.array([
        [m[0, 0] - m[1, 1] - m[2, 2], 0, 0, 0],
        [m[0, 1] + m[1, 0], m[1, 1] - m[0, 0] - m[2, 2], 0, 0],
        [m[0, 2] + m[2, 0], m[1, 2] + m[2, 1], m[2, 2] - m[0, 0] - m[1, 1], 0],
        [m[2, 1] - m[1, 2], m[0, 2] - m[2, 0], m[1, 0] - m[0, 1], m[0, 0] + m[1, 1] + m[2, 2]]]) / 3.0
    q = np.linalg.eigh(k)[1][:, -1]
    q = q if q[3] >= 0 else -q
    return [round(float(v), 7) for v in q]


def euler_xyz(m: np.ndarray) -> list[float]:
    """Degrees around X, then Y, then Z (the default rotation order of FBX)."""
    y = np.arcsin(np.clip(-m[2, 0], -1, 1))
    if abs(m[2, 0]) < 0.9999999:
        x, z = np.arctan2(m[2, 1], m[2, 2]), np.arctan2(m[1, 0], m[0, 0])
    else:
        x, z = np.arctan2(-m[1, 2], m[1, 1]), 0.0
    return [float(v) for v in np.degrees([x, y, z])]
