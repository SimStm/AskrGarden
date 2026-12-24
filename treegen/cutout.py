"""Leaf cutouts: the flat mesh a leaf card is made of, drawn over one region of the material's texture.

A rectangle around a leaf is mostly empty, and the graphics card pays for every empty pixel. A cutout is an outline that
hugs the picture, points inside it (a fold needs points on the midrib) and the line from the base of the leaf to its tip,
which lays the picture along the direction the leaf grows in. One per atlas region, in the material's ``cutouts``::

    {"outline": [[x, y], ...], "inner": [[x, y], ...], "base": [x, y], "tip": [x, y]}

x goes across the region and y up from its bottom edge, both 0-1. Product notes: knowledge/product/leaf-cutouts.md.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

BASE, TIP = (0.5, 0.0), (0.5, 1.0)
MAX_POINTS = 128
GRID = 160  # the picture is looked at this small to find its outline
SAME = 1e-6


@dataclass(frozen=True)
class Cutout:
    points: np.ndarray  # (n, 2) the outline, then the points inside
    triangles: np.ndarray  # (m, 3) counter-clockwise
    edge: int  # points of the outline
    base: tuple = BASE
    tip: tuple = TIP

    def aligned(self, aspect: float) -> np.ndarray:
        """Points with the base at the origin and the tip at (0, 1); ``aspect``: width of the region over its height."""
        k = np.array([aspect, 1.0])
        p, axis = (self.points - self.base) * k, (np.asarray(self.tip, float) - self.base) * k
        size = float(np.hypot(*axis))
        c, s = axis[1] / size, axis[0] / size
        return np.stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c], 1) / size

    def outline_only(self) -> "Cutout":
        if self.edge == len(self.points):
            return self
        points, triangles = triangulate(self.points[:self.edge], np.zeros((0, 2)))
        return Cutout(points, triangles, self.edge, self.base, self.tip)


def _cross(a, b, c) -> float:
    return float((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))


def area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def _crosses(a, b, c, d) -> bool:
    return (_cross(a, b, c) > 0) != (_cross(a, b, d) > 0) and (_cross(c, d, a) > 0) != (_cross(c, d, b) > 0)


def is_simple(p: np.ndarray) -> bool:
    """No edge of the outline crosses another."""
    n = len(p)
    return not any(_crosses(p[i], p[(i + 1) % n], p[j], p[(j + 1) % n])
                   for i in range(n) for j in range(i + 2, n) if (j + 1) % n != i)


def _ears(p: np.ndarray) -> list | None:
    left, out = list(range(len(p))), []
    while len(left) > 3:
        best = None
        for k in range(len(left)):
            a, b, c = left[k - 1], left[k], left[(k + 1) % len(left)]
            turn = _cross(p[a], p[b], p[c])
            if turn <= SAME:
                continue
            if any(min(_cross(p[a], p[b], p[q]), _cross(p[b], p[c], p[q]), _cross(p[c], p[a], p[q])) >= 0
                   for q in left if q not in (a, b, c)):
                continue
            longest = max(np.sum((p[a] - p[b]) ** 2), np.sum((p[b] - p[c]) ** 2), np.sum((p[c] - p[a]) ** 2))
            if best is None or turn / longest > best[0]:
                best = (turn / longest, k, (a, b, c))
        if best is None:  # what is left has no area
            return out or None
        out.append(best[2])
        del left[best[1]]
    if _cross(*(p[i] for i in left)) > SAME:
        out.append(tuple(left))
    return out or None


def _put_inside(p: np.ndarray, tris: list, q: int) -> list:
    """Triangles with the point ``q`` added; it is left out when it is outside or on top of another."""
    at = p[q]
    hit = [t for t in tris if min(_cross(p[a], p[b], at) for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))) >= -SAME]
    if not hit or min(float(np.sum((p[i] - at) ** 2)) for t in hit for i in t) < 1e-8:
        return tris
    out = [t for t in tris if t not in hit]
    for t in hit:
        out += [(a, b, q) for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])) if _cross(p[a], p[b], at) > SAME]
    return out


def _flipped(p: np.ndarray, tris: list, edge: int) -> list:
    """Edges turned until no triangle can be fatter (Delaunay), the outline kept."""
    for _ in range(4 * len(p) ** 2):
        side = {}
        for t in tris:
            for k in range(3):
                side[(t[k], t[(k + 1) % 3])] = t
        for (a, b), t in side.items():
            other = side.get((b, a))
            if other is None or a > b:
                continue
            c, d = next(i for i in t if i not in (a, b)), next(i for i in other if i not in (a, b))
            if _cross(p[c], p[a], p[d]) <= SAME or _cross(p[d], p[b], p[c]) <= SAME:
                continue
            m = np.array([[*(p[i] - p[d]), float(np.sum((p[i] - p[d]) ** 2))] for i in (a, b, c)])
            if np.linalg.det(m) > 1e-12:
                tris = [x for x in tris if x not in (t, other)] + [(c, a, d), (d, b, c)]
                break
        else:
            return tris
    return tris


def triangulate(outline: np.ndarray, inner: np.ndarray) -> tuple:
    """``(points, triangles)`` of an outline with points inside, or ``(points, None)`` when it crosses itself."""
    outline = np.asarray(outline, float).reshape(-1, 2)
    if len(outline) >= 3 and area(outline) < 0:
        outline = outline[::-1]
    points = np.concatenate([outline, np.asarray(inner, float).reshape(-1, 2)])
    if len(outline) < 3 or area(outline) < 1e-5 or not is_simple(outline):
        return points, None
    tris = _ears(outline)
    for q in range(len(outline), len(points)):
        tris = tris and _put_inside(points, tris, q)
    if not tris:
        return points, None
    tris = np.array(sorted(tuple(np.roll(t, -int(np.argmin(t)))) for t in _flipped(points, tris, len(outline))), int)
    used = np.zeros(len(points), bool)
    used[tris.ravel()] = True
    used[:len(outline)] = True
    return points[used], (np.cumsum(used) - 1)[tris]


def _pairs(value, default=None) -> np.ndarray | None:
    try:
        a = np.asarray(default if value is None else value, float).reshape(-1, 2)
    except (TypeError, ValueError):
        return None
    return np.clip(a, 0.0, 1.0) if len(a) <= MAX_POINTS and np.all(np.isfinite(a)) else None


def read(row) -> Cutout | None:
    """The cutout of one row of the material's ``cutouts``; ``None`` when there is none, or it makes no mesh."""
    if not isinstance(row, dict) or not row.get("outline"):
        return None
    outline, inner = _pairs(row["outline"]), _pairs(row.get("inner"), [])
    base, tip = _pairs(row.get("base"), BASE), _pairs(row.get("tip"), TIP)
    if outline is None or inner is None or base is None or tip is None or len(base) != 1 or len(tip) != 1:
        return None
    points, triangles = triangulate(outline, inner)
    if triangles is None or float(np.sum((base[0] - tip[0]) ** 2)) < 1e-4:
        return None
    return Cutout(points, triangles, len(outline), tuple(base[0]), tuple(tip[0]))


# ---- finding the outline ---------------------------------------------------------------------------------------------


def shape_of(material, region) -> np.ndarray | None:
    """What the material shows of one region: a small mask, row 0 on top. ``None`` when it has no cut-out picture."""
    from .textures import _channel, decoded

    ref = material.textures.get("opacity") or material.textures.get("base_color")
    img = decoded(ref) if ref is not None else None
    if img is None:
        return None
    if ref.slot == "opacity":
        a = _channel(img, ref.channel)
        a = 1.0 - a if ref.invert else a
    elif img.shape[2] in (2, 4):
        a = img[..., -1]
    else:
        return None
    h, w = a.shape
    x0, x1 = sorted((float(region[0]), float(region[2])))
    y0, y1 = sorted((float(region[1]), float(region[3])))
    c0, r0 = int(np.floor(x0 * w)), int(np.floor(y0 * h))
    a = a[max(r0, 0):max(int(np.ceil(y1 * h)), r0 + 1), max(c0, 0):max(int(np.ceil(x1 * w)), c0 + 1)]
    solid = a >= min(float(material.alpha_cutoff), 0.5) * 0.6  # softer than the cut, so smaller mipmaps stay inside too
    if solid.all() or not solid.any():
        return None
    rows = np.minimum((np.arange(solid.shape[0]) * GRID) // max(solid.shape[0], GRID), GRID - 1)
    cols = np.minimum((np.arange(solid.shape[1]) * GRID) // max(solid.shape[1], GRID), GRID - 1)
    small = np.zeros((rows[-1] + 1, cols[-1] + 1), bool)
    r, c = np.nonzero(solid)
    small[rows[r], cols[c]] = True
    return small


def _corners(mask: np.ndarray, margin: float) -> np.ndarray:
    """Corners of the border pixels, pushed out by ``margin``."""
    pad = np.pad(mask, 1)
    border = mask & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    r, c = np.nonzero(border)
    h, w = mask.shape
    x = np.concatenate([c / w - margin, (c + 1) / w + margin] * 2)
    y = np.concatenate([1 - (r + 1) / h - margin, 1 - (r + 1) / h - margin, 1 - r / h + margin, 1 - r / h + margin])
    return np.unique(np.clip(np.stack([x, y], 1), 0, 1), axis=0)


def _hull(p: np.ndarray) -> np.ndarray:
    def half(points):
        out = []
        for q in points:
            while len(out) > 1 and _cross(out[-2], out[-1], q) <= 1e-12:
                out.pop()
            out.append(q)
        return out[:-1]

    return np.array(half(p) + half(p[::-1]))  # p is sorted by x, then y


def _fewer(p: np.ndarray, most: int) -> np.ndarray:
    """The outline with at most ``most`` corners that still holds everything it held, with the least area added: a corner
    that points inwards goes, or an edge between two that point outwards does and its neighbours are extended."""
    p = list(p)
    while len(p) > most:
        n = len(p)
        ways = []
        for i in range(n):
            a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
            turn = _cross(a, b, c)
            if turn <= 0:
                ways.append((-turn / 2, i, None))
                continue
            if _cross(b, c, d) <= 0:
                continue
            u, v, w = b - a, c - d, d - a
            den = u[0] * v[1] - u[1] * v[0]
            if abs(den) < 1e-12:
                continue
            k, m = (w[0] * v[1] - w[1] * v[0]) / den, -(u[0] * w[1] - u[1] * w[0]) / den
            x = a + u * k
            if k >= 1 and m >= 1 and x.min() > -1e-9 and x.max() < 1 + 1e-9:
                ways.append((abs(_cross(b, x, c)) / 2, i, np.clip(x, 0, 1)))
        for _, i, x in sorted(ways, key=lambda w: w[:2]):
            q = list(p)
            if x is None:
                del q[i]
            else:
                q[i] = x
                del q[(i + 1) % n]
            if len(q) > 2 and is_simple(np.array(q)):
                p = q
                break
        else:
            break
    return np.array(p)


def _deeper(p: np.ndarray, solid: np.ndarray, count: int) -> np.ndarray:
    """``count`` more corners, each where the outline can go furthest into the empty part without touching the picture."""
    p = list(p)
    while count > 0:
        best = None
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            d = b - a
            size = float(np.hypot(*d))
            if size < 0.03:
                continue
            d = d / size
            across = np.array([-d[1], d[0]])
            x, y = (solid - a) @ d, (solid - a) @ across
            front = y > 1e-9
            if not front.any():
                continue
            # a triangle on this edge with angles u and v touches a point when both of the point's angles are smaller:
            # for every u, the widest v that touches none
            u, v = np.arctan2(y[front], x[front]), np.arctan2(y[front], size - x[front])
            order = np.argsort(u)
            u, v = u[order][1:], np.minimum.accumulate(v[order])[:-1]
            ok = (u + v < np.pi - 1e-3) & (np.minimum(u, v) > 0.02)
            u, v = u[ok], v[ok]
            reach = size * np.sin(v) / np.sin(u + v)
            tips = a + (d * np.cos(u)[:, None] + across * np.sin(u)[:, None]) * reach[:, None]
            gain = size * reach * np.sin(u) / 2
            for k in np.argsort(-gain)[:40]:
                if best is not None and gain[k] <= best[0]:
                    break
                q = np.array(p[:i + 1] + [tips[k]] + p[i + 1:])
                if tips[k].min() >= 0 and tips[k].max() <= 1 and is_simple(q):
                    best = (gain[k], q)
                    break
        if best is None or best[0] < 0.002:
            break
        p = list(best[1])
        count -= 1
    return np.array(p)


def trace(mask: np.ndarray, vertices: int = 8, margin: float = 0.01) -> np.ndarray:
    """The outline with at most ``vertices`` corners that holds the whole picture and the least empty space."""
    vertices = int(np.clip(vertices, 4, 32))
    solid = _corners(mask, margin)
    hull = _hull(solid)
    tries = []
    for k in range(4, vertices + 1):
        start = _fewer(hull, k)
        if len(start) <= vertices:
            tries.append(_deeper(start, solid, vertices - len(start)))
    if len(hull) <= 48:  # or the other way round: every notch first, then as few corners as asked
        start = _fewer(_deeper(hull, solid, 10), vertices)
        if len(start) <= vertices:
            tries.append(start)
    if not tries:  # nothing between a rectangle and the hull: the rectangle
        (x0, y0), (x1, y1) = solid.min(axis=0), solid.max(axis=0)
        tries = [np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]])]
    return np.round(min(tries, key=area), 4)


def midrib(count: int, outline: np.ndarray, base=BASE, tip=TIP) -> np.ndarray:
    """``count`` points spread on the line from the base to the tip, inside the outline: where a leaf folds."""
    t = (np.arange(count) + 1) / (count + 1)
    return np.round(np.asarray(base, float) + t[:, None] * (np.asarray(tip, float) - base), 4)


def cover(mask: np.ndarray | None, outline: np.ndarray) -> float | None:
    """Part of the outline the picture fills, 0-1."""
    size = abs(area(np.asarray(outline, float)))
    return None if mask is None or size < 1e-9 else float(min(1.0, mask.mean() / size))
