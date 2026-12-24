"""Skeleton: the shared output of every generator.

A skeleton is an ordered tuple of stems. Each stem is a polyline with a radius per point, the index of its parent
stem (-1 for stems from the ground), its level (0 = trunk), where it starts on its parent (``parent_t``, 0-1 by arc
length) and a 64-bit seed for later stages. Parents always come before their children, so one forward pass can
re-attach children after a modifier moved a parent.

Frames along stems use parallel transport (Hanson & Ma, "Parallel Transport Approach to Curve Framing", 1995), which
avoids the twisting of Frenet frames on near-straight stems.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import cached_property

import numpy as np

UP = np.array([0.0, 1.0, 0.0])


@dataclass(frozen=True)
class Stem:
    points: np.ndarray  # (n, 3) float64
    radii: np.ndarray  # (n,)
    parent: int = -1
    level: int = 0
    parent_t: float = 0.0
    seed: int = 0
    node: str = ""
    nth: int = 0  # number of the child among those its node grew on its parent
    hidden: bool = False  # removed by hand or for touching another: it and what grows on it make no mesh, and nothing else changes
    gain: float = 1.0  # thickness set by hand, kept when a modifier works the radii out again
    drawn: bool = False  # drawn by hand: modifiers leave its shape alone

    # a stem never changes, so what is measured on it is kept (read-only arrays)
    @cached_property
    def _measured(self) -> tuple[np.ndarray, np.ndarray, float]:
        d = self.points[1:] - self.points[:-1]
        seg = np.sqrt((d * d).sum(1))
        arc = np.zeros(len(self.points))
        np.cumsum(seg, out=arc[1:])
        t = arc / arc[-1] if arc[-1] > 0 else np.linspace(0, 1, len(arc))
        arc.flags.writeable = t.flags.writeable = False
        return arc, t, float(seg.sum())

    @property
    def length(self) -> float:
        return self._measured[2]

    def arc(self) -> np.ndarray:
        """Cumulative arc length per point, starting at 0 (read-only)."""
        return self._measured[0]

    def t_of_points(self) -> np.ndarray:
        """Arc length per point as a fraction of the whole, 0-1 (read-only)."""
        return self._measured[1]

    def sample(self, t: float, ts: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, float]:
        """Position, unit tangent and radius at ``t`` (0-1 by arc length). ``ts``: ``t_of_points()``, when the
        caller samples one stem many times."""
        if ts is None:
            ts = self.t_of_points()
        t = min(max(float(t), 0.0), 1.0)  # plain floats: this runs once per leaf and branch
        i = min(max(int(np.searchsorted(ts, t, side="right")) - 1, 0), len(ts) - 2)
        span = ts[i + 1] - ts[i]
        f = 0.0 if span <= 0 else (t - ts[i]) / span
        p = self.points[i] * (1 - f) + self.points[i + 1] * f
        r = float(self.radii[i] * (1 - f) + self.radii[i + 1] * f)
        d = self.points[i + 1] - self.points[i]
        n = np.linalg.norm(d)
        tan = d / n if n > 0 else UP.copy()
        return p, tan, r


@dataclass(frozen=True)
class Skeleton:
    stems: tuple = field(default_factory=tuple)

    @cached_property
    def table(self) -> "StemTable":
        """Every stem side by side, for work on many leaves or branches at once."""
        return StemTable(self.stems)

    @cached_property
    def numbers(self) -> np.ndarray:
        """The number each stem has in random streams: its index, except that drawn stems and what grows on them are
        counted apart, so drawing a branch does not change the others."""
        apart = np.zeros(len(self.stems), bool)
        for i, s in enumerate(self.stems):
            apart[i] = s.drawn or (s.parent >= 0 and apart[s.parent])
        return np.where(apart, (1 << 30) + np.cumsum(apart), np.cumsum(~apart)) - 1

    @cached_property
    def gone(self) -> np.ndarray:
        """Which stems are hidden, by themselves or with the one they grow on."""
        out = np.zeros(len(self.stems), bool)
        for i, s in enumerate(self.stems):
            out[i] = s.hidden or (s.parent >= 0 and out[s.parent])
        return out

    def visible(self) -> "Skeleton":
        """Without the hidden stems."""
        if not self.gone.any():
            return self
        index = np.cumsum(~self.gone) - 1
        return Skeleton(tuple(replace(s, parent=int(index[s.parent]) if s.parent >= 0 else -1)
                              for s, gone in zip(self.stems, self.gone) if not gone))

    def add(self, stems: list[Stem]) -> "Skeleton":
        return Skeleton(self.stems + tuple(stems))

    @property
    def max_level(self) -> int:
        """The deepest level the rules made: a branch drawn on a twig does not make every other twig an old one."""
        grown = [s.level for s, n in zip(self.stems, self.numbers) if n < 1 << 30]
        return max(grown or [s.level for s in self.stems], default=-1)

    def select(self, rule: str) -> list[int]:
        """Indices of stems chosen by a ``select`` param value."""
        if not self.stems:
            return []
        if rule == "all":
            return list(range(len(self.stems)))
        if rule == "newest_level":
            lvl = self.max_level
            return [i for i, s in enumerate(self.stems) if s.level >= lvl]
        if rule == "not_trunk":
            return [i for i, s in enumerate(self.stems) if s.level > 0]
        if rule.startswith("level_"):
            lvl = int(rule.split("_")[1])
            return [i for i, s in enumerate(self.stems) if s.level == lvl]
        if rule.startswith("up_to_level_"):
            lvl = int(rule.split("_")[3])
            return [i for i, s in enumerate(self.stems) if s.level <= lvl]
        raise ValueError(f"unknown select rule {rule!r}")

    def children(self) -> list[list[int]]:
        kids: list[list[int]] = [[] for _ in self.stems]
        for i, s in enumerate(self.stems):
            if s.parent >= 0:
                kids[s.parent].append(i)
        return kids

    def reattach(self, old: "Skeleton") -> "Skeleton":
        """Move each child so it starts where its (possibly moved) parent now is at ``parent_t``.

        ``old`` is the skeleton before the change; a child keeps its offset from its parent's axis.
        """
        stems = list(self.stems)
        for i, s in enumerate(stems):
            if s.parent < 0:
                continue
            p_old, _, _ = old.stems[s.parent].sample(s.parent_t)
            p_new, _, _ = stems[s.parent].sample(s.parent_t)
            delta = p_new - p_old
            if np.any(delta != 0):
                stems[i] = replace(s, points=s.points + delta)
        return Skeleton(tuple(stems))

    def stats(self) -> dict:
        return {"stems": len(self.stems), "levels": self.max_level + 1,
                "length_m": round(sum(s.length for s in self.stems), 3)}


def dots(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("ij,ij->i", a, b)


def units(v: np.ndarray) -> np.ndarray:
    n = np.sqrt(dots(v, v))[:, None]
    return np.where(n > 1e-12, v / np.maximum(n, 1e-12), 0.0)


class StemTable:
    """The points of many stems in one padded array ``(stems, longest, 3)``: what ``Stem.sample`` answers for one
    place, asked for thousands of them in one pass. ``stem`` below is an index per
    place."""

    CHUNK = 4096

    def __init__(self, stems: tuple):
        self.stems = stems
        self.sizes = np.array([len(s.points) for s in stems], int)
        longest = int(self.sizes.max(initial=2))
        self.points = np.zeros((len(stems), longest, 3))
        self.radii = np.zeros((len(stems), longest))
        self.t = np.full((len(stems), longest), np.inf)
        for i, s in enumerate(stems):
            n = len(s.points)
            self.points[i, :n], self.radii[i, :n], self.t[i, :n] = s.points, s.radii, s.t_of_points()

    @cached_property
    def frames(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Parallel-transport T, N, B of every point."""
        used = np.isfinite(self.t)
        out = tuple(np.zeros_like(self.points) for _ in range(3))
        for a, b in zip(out, transport_frames_many(self.points[used], self.sizes)):
            a[used] = b
        return out

    def before(self, stem: np.ndarray, t: np.ndarray) -> np.ndarray:
        """Index of the segment that holds ``t``."""
        return np.clip((self.t[stem] <= t[:, None]).sum(1) - 1, 0, self.sizes[stem] - 2)

    def sample(self, stem: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Positions, unit tangents and radii at ``t`` (0-1 by arc length)."""
        t = np.clip(t, 0.0, 1.0)
        i = self.before(stem, t)
        t0, t1 = self.t[stem, i], self.t[stem, i + 1]
        span = t1 - t0
        f = np.where(span > 0, (t - t0) / np.where(span > 0, span, 1.0), 0.0)
        a, b = self.points[stem, i], self.points[stem, i + 1]
        r = self.radii[stem, i] * (1 - f) + self.radii[stem, i + 1] * f
        d = b - a
        n = np.sqrt(dots(d, d))[:, None]
        return a * (1 - f)[:, None] + b * f[:, None], np.where(n > 0, d / np.where(n > 0, n, 1.0), UP), r

    def normals(self, stem: np.ndarray, t: np.ndarray, tangent: np.ndarray, axis: int = 1) -> np.ndarray:
        """The frame's normal (``axis`` 2: binormal) at the first point at or past ``t``, square to ``tangent``."""
        i = np.clip((self.t[stem] < t[:, None]).sum(1), 0, self.sizes[stem] - 1)
        n = self.frames[axis][stem, i]
        return units(n - tangent * dots(n, tangent)[:, None])

    @cached_property
    def places(self) -> np.ndarray:
        """Where each stem stands on its parent, on the one that carries that, and so on: ``(steps, stems)``, 0-1."""
        parent = np.array([s.parent for s in self.stems], int)
        at = np.array([s.parent_t for s in self.stems], float)
        rows, cur = [], np.arange(len(parent))
        while len(cur) and (cur >= 0).any() and len(rows) < 8:
            rows.append(np.where(cur >= 0, at[cur], 0.0))
            cur = np.where(cur >= 0, parent[cur], -1)
        return np.array(rows).reshape(len(rows), len(parent))

    def skyward(self, stem: np.ndarray, t: np.ndarray, tangent: np.ndarray) -> np.ndarray:
        """A direction square to the stem that points up at its base and is carried along without rolling: the zero
        that turns around a stem are measured from. On a vertical stem it is the frame's own normal."""
        used, own = np.unique(stem, return_inverse=True)
        T, N, B = (f[used, 0] for f in self.frames)
        up = UP - T * T[:, 1:2]
        turn = np.arctan2(dots(up, B), dots(up, N))[own]
        turn = np.where(dots(up, up)[own] > 1e-8, turn, 0.0)[:, None]
        n = self.normals(stem, t, tangent)
        return np.cos(turn) * n + np.sin(turn) * np.cross(tangent, n)

    def closest(self, stem: np.ndarray, at: np.ndarray) -> np.ndarray:
        """``t`` of the point of each stem nearest to each place."""
        out = np.empty(len(at))
        for k in range(0, len(at), self.CHUNK):
            s, p = stem[k: k + self.CHUNK], at[k: k + self.CHUNK, None]
            pts, ts = self.points[s], self.t[s]
            a, d = pts[:, :-1], pts[:, 1:] - pts[:, :-1]
            f = np.clip(((p - a) * d).sum(2) / np.maximum((d * d).sum(2), 1e-18), 0, 1)
            gap = a + d * f[:, :, None] - p
            away = np.where(np.isfinite(ts[:, 1:]), (gap * gap).sum(2), np.inf)
            row = np.arange(len(s))
            i = away.argmin(1)
            out[k: k + self.CHUNK] = ts[row, i] + (ts[row, i + 1] - ts[row, i]) * f[row, i]
        return out

    def nearest_point(self, stem: np.ndarray, at: np.ndarray) -> np.ndarray:
        """``t`` of the stem's own point (not in between) nearest to each place."""
        out = np.empty(len(at))
        for k in range(0, len(at), self.CHUNK):
            s = stem[k: k + self.CHUNK]
            d = self.points[s] - at[k: k + self.CHUNK, None]
            away = np.where(np.isfinite(self.t[s]), (d * d).sum(2), np.inf)
            out[k: k + self.CHUNK] = self.t[s, away.argmin(1)]
        return out


# ---- geometry helpers --------------------------------------------------------------------------------------------


def normalize(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.where(n > 1e-12, v / np.maximum(n, 1e-12), 0.0)


def any_perpendicular(t: np.ndarray) -> np.ndarray:
    ref = np.array([1.0, 0.0, 0.0]) if abs(t[0]) < 0.9 else np.array([0.0, 0.0, 1.0])
    return normalize(np.cross(t, ref))


def cross3(a, b) -> np.ndarray:
    """Cross product of two 3-vectors (much faster than np.cross for single vectors)."""
    a0, a1, a2 = float(a[0]), float(a[1]), float(a[2])
    b0, b1, b2 = float(b[0]), float(b[1]), float(b[2])
    return np.array([a1 * b2 - a2 * b1, a2 * b0 - a0 * b2, a0 * b1 - a1 * b0])


def unit(v) -> np.ndarray:
    n = float(np.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]))
    return np.asarray(v, float) / n if n > 1e-12 else np.zeros(3)


def rotate(v: np.ndarray, axis: np.ndarray, angle: float) -> np.ndarray:
    """Rodrigues rotation of vector(s) ``v`` around unit ``axis``."""
    v = np.asarray(v, dtype=float)
    c, s = np.cos(angle), np.sin(angle)
    if v.ndim == 1:
        return v * c + cross3(axis, v) * s + axis * float(v @ axis) * (1 - c)
    return v * c + np.cross(axis, v) * s + np.multiply.outer(v @ axis, axis) * (1 - c)


def tangents(points: np.ndarray) -> np.ndarray:
    """Unit tangent per point (central differences, one-sided at the ends)."""
    if len(points) < 2:
        return np.tile(UP, (len(points), 1))
    d = np.empty_like(points)
    d[1:-1] = points[2:] - points[:-2]
    d[0] = points[1] - points[0]
    d[-1] = points[-1] - points[-2]
    t = normalize(d)
    bad = np.linalg.norm(t, axis=1) < 0.5
    t[bad] = UP
    return t


_FRAMES: dict[bytes, tuple[np.ndarray, ...]] = {}


def transport_frames(points: np.ndarray, first_normal: np.ndarray | None = None) -> tuple[np.ndarray, ...]:
    """Parallel-transport frames (T, N, B) per point, with B = T x N.

    The same stem is framed by the branch generator, the leaves and the bark mesher, so results are cached by the
    exact point bytes (a pure function of its inputs; copies are returned so callers may change them).
    """
    pts = np.ascontiguousarray(points, dtype=float)
    key = pts.tobytes() + (b"" if first_normal is None else np.asarray(first_normal, float).tobytes())
    hit = _FRAMES.get(key)
    if hit is None:
        hit = _transport_frames(pts, first_normal)
        if len(_FRAMES) > 20000:
            _FRAMES.clear()
        _FRAMES[key] = hit
    return tuple(a.copy() for a in hit)


def _transport_frames(points: np.ndarray, first_normal: np.ndarray | None) -> tuple[np.ndarray, ...]:
    T = tangents(points)
    N = np.zeros_like(T)
    n = first_normal if first_normal is not None else any_perpendicular(T[0])
    n = normalize(n - T[0] * np.dot(n, T[0]))
    if np.linalg.norm(n) < 0.5:
        n = any_perpendicular(T[0])
    N[0] = n
    for i in range(1, len(T)):
        axis = cross3(T[i - 1], T[i])
        s = float(np.sqrt(axis @ axis))
        if s > 1e-9:
            angle = np.arctan2(s, float(T[i - 1] @ T[i]))
            n = rotate(n, axis / s, angle)
        n = unit(n - T[i] * float(n @ T[i]))
        N[i] = n
    B = np.cross(T, N)
    return T, N, B


def transport_frames_many(points: np.ndarray, sizes: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``transport_frames`` for many stems at once: their points one after the other, and how many each has."""
    n = len(points)
    first = np.cumsum(sizes) - sizes
    at = np.arange(n)
    start, last = np.repeat(first, sizes), np.repeat(first + sizes - 1, sizes)
    T = units(points[np.minimum(at + 1, last)] - points[np.maximum(at - 1, start)])
    T[dots(T, T) < 0.25] = UP
    t = T[first]
    ref = np.where((np.abs(t[:, 0]) < 0.9)[:, None], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0])
    normal = units(np.cross(t, ref))
    normal = units(normal - t * dots(normal, t)[:, None])
    N = np.empty_like(T)
    N[first] = normal
    for k in range(1, int(sizes.max(initial=0))):
        live = sizes > k
        first, sizes, normal = first[live], sizes[live], normal[live]
        before, now = T[first + k - 1], T[first + k]
        axis = np.cross(before, now)
        s = np.sqrt(dots(axis, axis))
        turned = s > 1e-9
        axis = axis / np.where(turned, s, 1.0)[:, None]
        angle = np.where(turned, np.arctan2(s, dots(before, now)), 0.0)
        c, sn = np.cos(angle)[:, None], np.sin(angle)[:, None]
        normal = normal * c + np.cross(axis, normal) * sn + axis * dots(normal, axis)[:, None] * (1 - c)
        normal = units(normal - now * dots(normal, now)[:, None])
        N[first + k] = normal
    return T, N, np.cross(T, N)


def smooth_noise(rng: np.random.Generator, t: np.ndarray, frequency: float, octaves: int = 2) -> np.ndarray:
    """Smooth 1D noise in about [-1, 1] at positions ``t`` (sum of random-phase sines)."""
    out = np.zeros_like(t, dtype=float)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        f = frequency * (2 ** o) * (0.8 + 0.4 * rng.random())
        out += amp * np.sin(2 * np.pi * (f * t + rng.random()))
        total += amp
        amp *= 0.5
    return out / max(total, 1e-9)
