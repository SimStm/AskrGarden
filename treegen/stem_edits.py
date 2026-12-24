"""Changes made by hand to single stems, and stems drawn by hand (knowledge/product/hand-editing.md).

A generator keeps them in its ``edits`` param and applies them to the stems it has just grown, so everything that
grows later follows. A stem is named by its path: ``trunk:0/boughs:3`` is the child number 3 that the node ``boughs``
grew on the stem number 0 of the node ``trunk``. Rows:

- ``{"stem": path, ...}`` with any of ``hide`` (true), ``at`` (0-1 on the parent), ``turn`` and ``tilt`` (degrees around
  the parent and away from it), ``length`` and ``radius`` (factors) and ``bend`` (``[[t, dx, dy, dz], ...]``: how far the
  stem is moved at each place along it, meters);
- ``{"draw": number, "on": path or "", "at": 0-1, "points": [[x, y, z], ...], "radius": meters}``: a new stem. Points
  count from where it starts, which is on the parent or, with ``on`` empty, at ``from``.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from . import rng as R
from .skeleton import UP, Skeleton, Stem, cross3, rotate, unit

DRAWN = 1_000_000  # child numbers of drawn stems start here
CHANGES = ("hide", "at", "turn", "tilt", "length", "radius", "bend")


def paths(skel: Skeleton) -> list[str]:
    """The path of every stem, in order."""
    out: list[str] = []
    for s in skel.stems:
        own = f"{s.node}:{s.nth}"
        out.append(f"{out[s.parent]}/{own}" if s.parent >= 0 else own)
    return out


def _numbers(v, *shape) -> np.ndarray | None:
    try:
        a = np.asarray(v, np.float64)
    except (TypeError, ValueError):
        return None
    ok = a.ndim == len(shape) and all(w is None or w == n for w, n in zip(shape, a.shape)) and np.isfinite(a).all()
    return a if ok and a.size else None


def _number(row: dict, key: str, default: float, lo: float, hi: float) -> float:
    v = row.get(key, default)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v):
        return default
    return min(max(float(v), lo), hi)


def displacement(knots: np.ndarray, t: np.ndarray) -> np.ndarray:
    """A smooth move along a stem through ``knots`` (rows ``t, dx, dy, dz``): nothing at the base, held past the last."""
    k = knots[np.argsort(knots[:, 0], kind="stable")]
    k = k[(k[:, 0] > 1e-4) & (k[:, 0] <= 1.0)]
    if not len(k):
        return np.zeros((len(t), 3))
    k = k[np.r_[np.diff(k[:, 0]) > 1e-6, True]]
    at, d = np.r_[0.0, k[:, 0]], np.vstack([np.zeros(3), k[:, 1:]])
    slope = np.zeros_like(d)
    if len(at) > 2:
        slope[1:-1] = (d[2:] - d[:-2]) / (at[2:] - at[:-2])[:, None]
    if at[-1] > 0.999:
        slope[-1] = (d[-1] - d[-2]) / (at[-1] - at[-2]) * (1.5 if len(at) == 2 else 1.0)
    x = np.clip(t, 0.0, at[-1])
    i = np.clip(np.searchsorted(at, x, side="right") - 1, 0, len(at) - 2)
    span = at[i + 1] - at[i]
    f = ((x - at[i]) / span)[:, None]
    span = span[:, None]
    return ((2 * f ** 3 - 3 * f ** 2 + 1) * d[i] + (f ** 3 - 2 * f ** 2 + f) * span * slope[i]
            + (3 * f ** 2 - 2 * f ** 3) * d[i + 1] + (f ** 3 - f ** 2) * span * slope[i + 1])


def _changed(s: Stem, parent: Stem | None, row: dict) -> Stem:
    pts, at = s.points, s.parent_t
    axis = UP
    if parent is not None:
        old, axis, _ = parent.sample(at)
        if "at" in row:
            at = _number(row, "at", at, 0.0, 1.0)
            new, axis, _ = parent.sample(at)
            pts = pts + (new - old)
    start = pts[0]
    turn, tilt = (np.radians(_number(row, k, 0.0, -360.0, 360.0)) for k in ("turn", "tilt"))
    rel = pts - start
    if tilt:
        hinge = cross3(axis, rel[-1])
        hinge = unit(hinge) if float(hinge @ hinge) > 1e-12 else np.array([0.0, 0.0, -1.0])
        rel = rotate(rel, hinge, tilt)
    if turn:
        rel = rotate(rel, axis, turn)
    rel = rel * _number(row, "length", 1.0, 0.01, 20.0)
    knots = _numbers(row.get("bend"), None, 4) if row.get("bend") else None
    if knots is not None:
        rel = rel + displacement(knots, s.t_of_points())
    gain = _number(row, "radius", 1.0, 0.01, 20.0)
    return replace(s, points=start + rel, radii=s.radii * gain, gain=s.gain * gain, parent_t=at,
                   hidden=row["hide"] if isinstance(row.get("hide"), bool) else s.hidden)


def _drawn(ctx, skel: Skeleton, index: dict[str, int], row: dict, segments: int, tip_ratio: float) -> Stem | None:
    from .nodes.saved import smooth_paths

    points = _numbers(row.get("points"), None, 3)
    number = row.get("draw")
    on = row.get("on") or ""
    if points is None or isinstance(number, bool) or not isinstance(number, int) or number < 0 or (on and on not in index):
        return None
    if on:
        pi = index[on]
        at = _number(row, "at", 0.5, 0.0, 1.0)
        start, _, thick = skel.stems[pi].sample(at)
        base = min(_number(row, "radius", 0.5 * thick, 1e-4, 10.0), thick * 0.95)
        level = skel.stems[pi].level + 1
    else:
        place = _numbers(row.get("from", [0.0, 0.0, 0.0]), 3)
        pi, at, level, start = -1, 0.0, 0, np.zeros(3) if place is None else place
        base = _number(row, "radius", 0.1, 1e-4, 10.0)
    path = smooth_paths([np.vstack([np.zeros(3), points]) + start], max(2, segments))[0]
    if path is None:
        return None
    radii = base * (1 - np.linspace(0, 1, len(path)) * (1 - tip_ratio))
    return Stem(path, radii, pi, level, at, R.sub_seed(ctx.seed, DRAWN, number), ctx.node_id, DRAWN + number, drawn=True)


def apply(ctx, skel: Skeleton, first: int, rows, segments: int = 8, tip_ratio: float = 0.15) -> Skeleton:
    """``skel`` with the hand edits of the node that grew the stems from index ``first`` on."""
    if not rows:
        return skel
    lost = 0
    names = paths(skel)
    index = {n: i for i, n in enumerate(names)}
    changes: dict[str, dict] = {}
    new: list[Stem] = []
    for row in rows:
        if isinstance(row, dict) and "draw" in row:
            stem = _drawn(ctx, skel, index, row, segments, tip_ratio)
            if stem is None:
                lost += 1
            else:
                new.append(stem)
        elif isinstance(row, dict) and isinstance(row.get("stem"), str):
            changes[row["stem"]] = {**changes.get(row["stem"], {}), **row}
        else:
            lost += 1
    before = skel.add(new)
    names = paths(before)
    stems = list(before.stems)
    for i in range(first, len(stems)):
        s = stems[i]
        parent = stems[s.parent] if s.parent >= 0 else None
        if s.parent >= first:  # a fork of a stem that may have moved
            delta = parent.sample(s.parent_t)[0] - before.stems[s.parent].sample(s.parent_t)[0]
            if delta.any():
                s = replace(s, points=s.points + delta)
        row = changes.pop(names[i], None)
        stems[i] = s if row is None else _changed(s, parent, row)
    lost += len(changes)
    if lost:
        ctx.warn(f"{lost} hand edits were skipped: the branch they belong to no longer exists")
    return Skeleton(tuple(stems))
