"""How a card stands and how it bends: the frame a leaf starts from, the turns applied to it, and its curved surface.

Frames are ``(n, 3, 3)`` arrays whose columns are x (across the card), y (base to tip) and z (card normal). A leaf on a
stem starts square to it: y points away from the stem, x lies along it. ``side`` (+1 or -1) says which face of the card
is up, and mirrors the turns, so the two sides of a twig match.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

import numpy as np

from .skeleton import UP, dots, units

TURNS = ("to_sky", "sky_fold", "angle", "face", "to_stem", "level", "pitch", "yaw", "spin")


def spun(axis: np.ndarray, angle: np.ndarray) -> np.ndarray:
    """Rotation matrices around unit ``axis`` (n, 3) by ``angle`` (n,) radians."""
    x, y, z = axis.T
    k = np.zeros((len(axis), 3, 3))
    k[:, 0, 1], k[:, 0, 2], k[:, 1, 0], k[:, 1, 2], k[:, 2, 0], k[:, 2, 1] = -z, y, z, -x, -y, x
    return np.eye(3) + np.sin(angle)[:, None, None] * k + (1 - np.cos(angle))[:, None, None] * (k @ k)


def around(frame: np.ndarray, axis: int, degrees: np.ndarray) -> np.ndarray:
    """``frame`` turned around one of its own axes."""
    a = np.radians(degrees)
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    i, j = (axis + 1) % 3, (axis + 2) % 3
    out = frame.copy()
    out[:, :, i] = frame[:, :, i] * c + frame[:, :, j] * s
    out[:, :, j] = frame[:, :, j] * c - frame[:, :, i] * s
    return out


def toward(frame: np.ndarray, target: np.ndarray, part: np.ndarray) -> np.ndarray:
    """``frame`` turned by the shortest way so its normal covers ``part`` of the angle to ``target``."""
    z = frame[:, :, 2]
    target = np.broadcast_to(target, z.shape)
    axis = np.cross(z, target)
    s = np.sqrt(dots(axis, axis))
    turned = s > 1e-9
    axis = np.where(turned[:, None], axis / np.maximum(s, 1e-12)[:, None], frame[:, :, 0])
    return spun(axis, np.arctan2(s, dots(z, target)) * part) @ frame


def beside_up(tangent: np.ndarray) -> np.ndarray:
    """World up made square to each tangent; zero for a vertical one."""
    return units(UP - tangent * tangent[:, 1:2])


def on_stem(tangent: np.ndarray, out: np.ndarray, side: np.ndarray) -> np.ndarray:
    x = tangent * side[:, None]
    return np.stack([x, out, np.cross(x, out)], 2)


def on_card(direction: np.ndarray, normal: np.ndarray, side: np.ndarray) -> np.ndarray:
    z = normal * side[:, None]
    return np.stack([np.cross(direction, z), direction, z], 2)


def turned(frame: np.ndarray, tangent: np.ndarray, side: np.ndarray, turns: dict) -> np.ndarray:
    """``frame`` after every turn, in the order of ``TURNS``. ``turns`` holds one number per leaf: degrees for angle
    (to the stem), face, pitch, yaw and spin; a part of the way (-1 to 1) for the others."""
    def v(name):
        x = turns.get(name)
        return None if x is None or not np.any(x) else np.asarray(x, float)

    f = frame
    if (k := v("to_sky")) is not None:
        f = toward(f, UP, k)
    if (k := v("sky_fold")) is not None:
        lean = np.degrees(np.arccos(np.clip(dots(f[:, :, 1], beside_up(tangent)), -1, 1)))
        f = around(f, 0, k * lean)
    a = np.asarray(turns.get("angle", 90.0), float) + np.zeros(len(f))
    if np.any(a != 90.0):
        f = around(f, 2, (a - 90.0) * side)
    if (k := v("face")) is not None:
        f = around(f, 1, k * side)
    if (k := v("to_stem")) is not None:
        f = toward(f, tangent, k)
    if (k := v("level")) is not None:
        y = f[:, :, 1]
        up = UP - y * y[:, 1:2]
        flat = dots(up, up) > 1e-12
        f = toward(f, np.where(flat[:, None], units(up), f[:, :, 2]), k)
    if (k := v("pitch")) is not None:
        f = around(f, 0, k)
    if (k := v("yaw")) is not None:
        f = around(f, 2, -k * side)
    if (k := v("spin")) is not None:
        f = around(f, 1, k * side)
    return f


def _arc(u: np.ndarray, k: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    k = np.where(np.abs(k) < 1e-9, 1e-9, k)
    return np.sin(k * u) / k, 2 * np.sin(k * u / 2) ** 2 / k


def bent(p: np.ndarray, bend: np.ndarray) -> np.ndarray:
    """Points of flat cards ``(..., 3)`` after scale, fold, curl and twist. ``bend`` (fold, curl, twist, width,
    length) broadcasts against them. Fold and curl are arcs across and along the card: 1 is a full circle per card
    height; the curl starts an eighth of its turn back. Twist is in quarter turns at the tip."""
    fold, curl, twist, wide, long = (bend[..., i] for i in range(5))
    x, y, z = p[..., 0] * wide, p[..., 1] * long, p[..., 2]
    k = 2 * np.pi * fold
    a, h = _arc(x, k)
    x, z = a - z * np.sin(k * x), h + z * np.cos(k * x)
    k = 2 * np.pi * curl
    along = y
    a, h = _arc(y, k)
    y, z = a - z * np.sin(k * along), h + z * np.cos(k * along)
    c, s = np.cos(-k / 8), np.sin(-k / 8)
    y, z = y * c - z * s, y * s + z * c
    t = np.pi / 2 * twist * along
    c, s = np.cos(t), np.sin(t)
    return np.stack(np.broadcast_arrays(x * c + z * s, y, z * c - x * s), -1)


def bent_surface(p: np.ndarray, normal: np.ndarray, tangent: np.ndarray, bend: np.ndarray) -> tuple:
    """``bent`` points with the normals and tangents of the curved surface, all ``(n, v, 3)``; ``bend`` is (n, 5) and
    the flat card ``(v, 3)`` or ``(n, v, 3)``."""
    b = bend[:, None, :]
    if p.ndim == 2:
        p, normal, tangent = p[None], normal[None], tangent[None]
    other = np.cross(normal, tangent)
    e = 1e-4
    at = bent(p, b)
    dt = bent(p + e * tangent, b) - bent(p - e * tangent, b)
    do = bent(p + e * other, b) - bent(p - e * other, b)
    n = np.cross(dt, do)
    size = np.linalg.norm(n, axis=2, keepdims=True)
    return (at, np.where(size > 0, n / np.maximum(size, 1e-300), normal),
            dt / np.maximum(np.linalg.norm(dt, axis=2, keepdims=True), 1e-300))


@dataclass(frozen=True)
class Blade:
    """How fronds bend: one row per frond. ``along`` holds fold (degrees), roll (degrees) and width (factor) at even
    places from base to tip; ``across`` holds the turn (radians) and the pull to the ground of each step from the middle
    of the frond to its edge."""

    along: np.ndarray  # (n, places, 3)
    across: np.ndarray  # (n, steps, 2)
    cover: np.ndarray  # (n, 2) part of the stem covered
    half: np.ndarray  # (n,) reach of the steps, in card heights; 0 = as wide as the card
    mirror: np.ndarray  # (n,) 1 or -1: which way x runs

    def subset(self, idx) -> "Blade":
        return Blade(*(getattr(self, f.name)[idx] for f in fields(self)))


def flat_blade(n: int) -> Blade:
    return Blade(np.tile([0.0, 0.0, 1.0], (n, 2, 1)), np.zeros((n, 1, 2)), np.tile([0.0, 1.0], (n, 1)), np.zeros(n),
                 np.ones(n))


def joined(a: Blade, b: Blade) -> Blade | None:
    """Two sets of fronds as one; None when their steps differ."""
    if a.across.shape[1] != b.across.shape[1]:
        return None
    return Blade(*(np.concatenate([getattr(a, f.name), getattr(b, f.name)]) for f in fields(Blade)))


def _between(table: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Rows of ``table`` (n, places, k) read at ``at`` (n, v) in 0-1."""
    last = table.shape[1] - 1
    x = np.clip(at, 0.0, 1.0) * last
    i = np.minimum(x.astype(int), max(last - 1, 0))
    f = (x - i)[:, :, None]
    row = np.arange(len(table))[:, None]
    return table[row, i] * (1 - f) + table[row, np.minimum(i + 1, last)] * f


def bladed(blade: Blade, x: np.ndarray, y: np.ndarray, z: np.ndarray, half: float, tangent: np.ndarray,
           side: np.ndarray) -> tuple:
    """Points of fronds as offsets from the middle line, in card heights, with their normals and the direction of +x,
    all ``(n, v, 3)``. ``x, y, z`` are places on the flat card ``(n, v)``; ``tangent`` and ``side`` the stem's directions
    at each of them. The card first rolls and folds about the stem. From there it leaves the middle in equal steps, and
    each step turns about the carried stem direction and is then pulled down."""
    n, steps = len(x), blade.across.shape[1]
    fold, roll, wide = np.moveaxis(_between(blade.along, y), 2, 0)
    way = np.where(x * blade.mirror[:, None] < 0, -1.0, 1.0)
    shape = x.shape + (3,)

    def spin(v, axis, angle):
        c, s = np.cos(angle)[..., None], np.sin(angle)[..., None]
        return v * c + np.cross(axis, v) * s + axis * (v * axis).sum(-1, keepdims=True) * (1 - c)

    axis = tangent * way[..., None]
    d = spin(spin(side, tangent, np.radians(roll)) * way[..., None], axis, -np.radians(fold))
    reach = np.where(blade.half > 0, blade.half, half)[:, None]
    u = np.abs(x) / np.maximum(reach, 1e-9) * steps
    out = np.zeros(shape)
    for i in range(steps):
        live = u > i if i else np.ones_like(u, bool)
        if not live.any():
            break
        a, k = d[live], axis[live]
        who = np.nonzero(live)[0]
        turn, pull = blade.across[who, i, 0], blade.across[who, i, 1]
        if turn.any():
            a = spin(a, k, -turn)
        if pull.any():
            b = a - UP * pull[:, None]
            b /= np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-12)
            hinge = np.cross(a, b)
            s = np.linalg.norm(hinge, axis=1)
            k = np.where((s > 1e-9)[:, None],
                         spin(k, hinge / np.maximum(s, 1e-12)[:, None], np.arctan2(s, (a * b).sum(1))), k)
            a = b
        d[live], axis[live] = a, k
        part = np.minimum(u[live] - i, 1.0) if i < steps - 1 else u[live] - i
        out[live] += a * part[:, None]
    normal = np.cross(d, axis)
    return (out * (reach * wide / steps)[..., None] + normal * z[..., None], normal,
            d * (way * blade.mirror[:, None])[..., None])
