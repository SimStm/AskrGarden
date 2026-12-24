"""How a stem grows from its start: a line of equal steps, each turned by what pulls on it. Deterministic, no drawing of
numbers here. """

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

UP = np.array([0.0, 1.0, 0.0])


def _cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """``np.cross`` of rows of three, without its set-up: most calls here are for a single stem."""
    ax, ay, az, bx, by, bz = a[..., 0], a[..., 1], a[..., 2], b[..., 0], b[..., 1], b[..., 2]
    x = ay * bz - az * by
    out = np.empty(np.shape(x) + (3,))
    out[..., 0], out[..., 1], out[..., 2] = x, az * bx - ax * bz, ax * by - ay * bx
    return out


def spin(v: np.ndarray, axis: np.ndarray, angle) -> np.ndarray:
    """``v`` turned about ``axis`` by ``angle`` radians, row by row."""
    a = np.asarray(angle, float)[..., None]
    return (v * np.cos(a) + _cross(axis, v) * np.sin(a)
            + axis * (v * axis).sum(-1, keepdims=True) * (1 - np.cos(a)))


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


@dataclass
class Force:
    """What bends stems from outside, step by step. ``pull``: how much per stem and step, ``(n, steps)``.
    ``direction`` pulls along ``axis``; ``magnet`` to ``position``; ``planar`` into the plane square to ``axis``;
    ``gnarl`` around ``axis``; ``curl`` around the top face each stem starts with."""

    kind: str
    pull: np.ndarray
    position: np.ndarray = field(default_factory=lambda: np.zeros(3))
    axis: np.ndarray = field(default_factory=lambda: UP.copy())

    def at(self, points: np.ndarray, d: np.ndarray, top: np.ndarray) -> np.ndarray:
        if self.kind == "direction":
            return np.broadcast_to(self.axis, d.shape)
        if self.kind == "magnet":
            return _unit(self.position - points)
        if self.kind == "planar":
            return _unit(d - self.axis * (d @ self.axis)[:, None])
        return _unit(_cross(self.axis if self.kind == "gnarl" else top, d))


KINDS = ("direction", "magnet", "planar", "gnarl", "curl")


@dataclass
class Bends:
    """What bends stems from inside, step by step, in degrees unless said otherwise: ``(n, steps)`` each.
    ``wander``: ``(n, steps, 2)``, turns to the side and up; the second adds up until both together reach ``hold``.
    ``zigzag`` turns up, ``twist`` turns the frame (side and up) about the stem, ``roll`` ``(n,)`` does so once at the
    start. ``side`` ``(3,)``: the side of a stem that starts straight up, +X without it."""

    wander: np.ndarray | None = None
    hold: np.ndarray | None = None
    zigzag: np.ndarray | None = None
    twist: np.ndarray | None = None
    roll: np.ndarray | None = None
    side: np.ndarray | None = None


def level_side(d: np.ndarray, vertical=None) -> np.ndarray:
    """The level direction square to each ``d``; ``vertical``, or +X, for a vertical one."""
    side = _cross(UP, d)
    flat = np.linalg.norm(side, axis=-1) < 1e-4
    side[flat] = (1.0, 0.0, 0.0) if vertical is None else vertical
    return _unit(side)


def _carry(v: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """``v`` ``(n, k, 3)`` turned the way that takes direction ``a`` to ``b`` ``(n, 3)`` in the shortest way."""
    hinge = _cross(a, b)[:, None]
    c = (a * b).sum(1)[:, None, None]
    return (v * c + _cross(hinge, v) + hinge * (v * hinge).sum(2, keepdims=True) / np.maximum(1.0 + c, 1e-9))


def grown(start: np.ndarray, first: np.ndarray, length: np.ndarray, parent: np.ndarray, out: np.ndarray, *,
          hang: np.ndarray, follow: np.ndarray, curl: np.ndarray, forces=(), bends: Bends | None = None
          ) -> tuple[np.ndarray, np.ndarray]:
    """Points ``(n, steps + 1, 3)`` of ``n`` stems, and the side and up of each step ``(n, steps, 2, 3)``. ``first``:
    their first direction; ``parent`` and ``out``: the direction of the parent there and the one away from it. Per step
    ``(n, steps)``: ``hang`` pulls to the ground (negative lifts), ``follow`` turns by that part of the way to ``parent``
    and ``curl`` ``(n, steps, 3)`` turns by radians about the parent's side, the parent and ``out``. ``bends`` come first,
    ``forces`` act one after the other before ``hang``."""
    n, steps = hang.shape
    d, side = _unit(first), _cross(parent, out)
    points, frames = np.empty((n, steps + 1, 3)), np.empty((n, steps, 2, 3))
    points[:, 0] = start
    each = (length / steps)[:, None]
    bends = bends or Bends()
    level = level_side(d, bends.side)
    own = np.stack([level, _cross(d, level)], 1)
    top = own[:, 1]

    def about(axis, degrees):
        """Turn the frame (and the stem) about one of its own axes."""
        a = np.radians(degrees)
        return spin(d, axis, a), np.stack([spin(own[:, k], axis, a) for k in (0, 1)], 1)

    if bends.roll is not None:
        d, own = about(d, bends.roll)
    owed = np.zeros(n)
    for i in range(steps):
        if bends.twist is not None and bends.twist[:, i].any():
            d, own = about(d, bends.twist[:, i])
        if bends.wander is not None:
            owed += bends.wander[:, i, 1]
            go = np.abs(bends.wander[:, i, 0]) + np.abs(owed) >= bends.hold[:, i]
            d, own = about(own[:, 0], np.where(go, -owed, 0.0))
            d, own = about(own[:, 1], np.where(go, bends.wander[:, i, 0], 0.0))
            owed[go] = 0.0
        if bends.zigzag is not None and bends.zigzag[:, i].any():
            d, own = about(own[:, 0], -bends.zigzag[:, i])
        before = d
        for k, axis in enumerate((side, parent, out)):
            if curl[:, i, k].any():
                d = spin(d, axis, curl[:, i, k])
        if follow[:, i].any():
            hinge = _cross(d, parent)
            s = np.linalg.norm(hinge, axis=1)
            angle = np.arctan2(s, (d * parent).sum(1))
            d = np.where((s > 1e-9)[:, None], spin(d, hinge / np.maximum(s, 1e-12)[:, None], follow[:, i] * angle), d)
        for f in forces:
            if f.pull[:, i].any():
                d = _unit(d + f.at(points[:, i], d, top) * f.pull[:, i:i + 1])
        if hang[:, i].any():
            d = _unit(d - UP * hang[:, i:i + 1])
        if d is not before:
            own = _carry(own, before, d)
        frames[:, i] = own
        points[:, i + 1] = points[:, i] + d * each
    return points, frames


def carried(v: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """``v`` turned the shortest way that takes direction ``a`` to ``b``."""
    return _carry(v[None, None], a[None], b[None])[0, 0]


def heading(points: np.ndarray, at: float) -> np.ndarray:
    """Direction of a line of points at the point number ``at``: each step has its own in its middle, straight between."""
    legs = _unit(np.diff(points, axis=0))
    k = np.arange(len(legs)) + 0.5
    return _unit(np.array([np.interp(at, k, legs[:, i]) for i in range(3)]))


def facing(points: np.ndarray, grew: np.ndarray, frames: np.ndarray, at: float) -> np.ndarray:
    """The side of a finished stem that counts as 0 for what grows on it, at the point number ``at``. It is the one that
    faces up where the stem starts, and from there goes along with the frame of the stem as it ``grew``."""
    legs, first = _unit(np.diff(grew, axis=0)), _unit(points[1] - points[0])
    zero = UP - first * first[1]
    if np.linalg.norm(zero) < 1e-4:
        zero = frames[0, 1]
    zero = _unit(zero)
    own = carried(frames[0, 1], legs[0], first)
    turn = np.arctan2(_cross(own, zero) @ first, own @ zero)
    k, now = min(int(at), len(legs) - 1), heading(points, at)
    return spin(carried(frames[k, 1], legs[k], now), now, turn)


def shaken(points: np.ndarray, frames: np.ndarray, shift: np.ndarray, smooth: np.ndarray) -> np.ndarray:
    """Finished stems moved off their line by ``shift`` ``(n, steps + 1, 2)``, meters to the side and up of the step that
    ends in each point. ``smooth`` ``(n,)``: 0 follows the shift, towards 1 it lags behind."""
    own = np.concatenate([frames[:, :1], frames], 1)
    move = (own * shift[..., None]).sum(2)
    keep = (1.0 - np.sqrt(np.clip(smooth, 0.0, 1.0)))[:, None]
    at, out = np.zeros((len(points), 3)), points.copy()
    for i in range(points.shape[1]):
        at = at + keep * (move[:, i] - at)
        out[:, i] += at
    return out


def cornered(points: np.ndarray, corners: list[int], amount: np.ndarray) -> np.ndarray:
    """A stem ``(steps + 1, 3)`` drawn towards the straight lines between its points ``corners`` (first and last
    included). ``amount``: per point, 0 keeps the curve and 1 is on the line; each line takes that of its first step."""
    k = np.arange(len(points))
    line = np.stack([np.interp(k, corners, points[corners, i]) for i in range(3)], 1)
    piece = np.clip(np.searchsorted(corners, k, side="left") - 1, 0, len(corners) - 2)
    pull = amount[np.minimum(np.array(corners)[piece] + 1, len(points) - 1)]
    return points + (line - points) * pull[:, None]


def bent(points: np.ndarray, forces) -> np.ndarray:
    """Finished stems ``(n, steps + 1, 3)`` with ``forces`` added: each stem keeps its own turns and the length of its
    steps, and every step also turns by what pulls on it there."""
    legs = np.diff(points, axis=1)
    size = np.linalg.norm(legs, axis=2)
    legs = legs / np.maximum(size, 1e-12)[..., None]
    out = np.empty_like(points)
    out[:, 0] = points[:, 0]
    flat = legs[:, 0] * [1.0, 0.0, 1.0]
    level = np.linalg.norm(flat, axis=1) > 1e-6
    flat[~level] = (1.0, 0.0, 0.0)
    top = _unit(_cross(legs[:, 0], _cross(UP, flat)))
    turn = np.broadcast_to(np.eye(3), (len(points), 3, 3)).copy()
    for i in range(legs.shape[1]):
        before = np.einsum("nij,nj->ni", turn, legs[:, i])
        d = before
        for f in forces:
            if f.pull[:, i].any():
                d = _unit(d + f.at(out[:, i], d, top) * f.pull[:, i:i + 1])
        if d is not before:
            hinge = _cross(before, d)
            s = np.linalg.norm(hinge, axis=1)
            axis = hinge / np.maximum(s, 1e-12)[:, None]
            angle = np.arctan2(s, (before * d).sum(1))
            turn = np.stack([spin(turn[:, :, k], axis, angle) for k in range(3)], 2)
        out[:, i + 1] = out[:, i] + d * size[:, i:i + 1]
    return out
