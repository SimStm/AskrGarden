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

    @property
    def length(self) -> float:
        return float(np.linalg.norm(np.diff(self.points, axis=0), axis=1).sum())

    def arc(self) -> np.ndarray:
        """Cumulative arc length per point, starting at 0."""
        seg = np.linalg.norm(np.diff(self.points, axis=0), axis=1)
        return np.concatenate([[0.0], np.cumsum(seg)])

    def t_of_points(self) -> np.ndarray:
        a = self.arc()
        return a / a[-1] if a[-1] > 0 else np.linspace(0, 1, len(a))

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

    def add(self, stems: list[Stem]) -> "Skeleton":
        return Skeleton(self.stems + tuple(stems))

    @property
    def max_level(self) -> int:
        return max((s.level for s in self.stems), default=-1)

    def select(self, rule: str) -> list[int]:
        """Indices of stems chosen by a ``select`` param value."""
        if not self.stems:
            return []
        if rule == "all":
            return list(range(len(self.stems)))
        if rule == "newest_level":
            lvl = self.max_level
            return [i for i, s in enumerate(self.stems) if s.level == lvl]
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
