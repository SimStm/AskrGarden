"""Things that grew too close to each other: which leaves and branches to leave out.

Leaves and branches are placed one by one without looking at the others, so some land inside each other or inside the
trunk. The nodes ask here which ones to drop. Of a pair that is too close one stays, picked by a fixed priority, so the
result does not depend on the order of the work and the same tree always comes out the same.
Product notes: knowledge/product/collision-pruning.md.
"""

from __future__ import annotations

from itertools import product

import numpy as np

from .skeleton import Skeleton

CHUNK = 2_000_000  # pairs looked at in one go
SKIP = 0.2  # part of a branch, from its base, that may touch what it grows next to


def _cells(points: np.ndarray, size: float) -> np.ndarray:
    return np.floor(points / size).astype(np.int64)


def _key(cells: np.ndarray, lo: np.ndarray, span: np.ndarray) -> np.ndarray:
    c = cells - lo
    return (c[:, 0] * span[1] + c[:, 1]) * span[2] + c[:, 2]


def near(a: np.ndarray, b: np.ndarray, reach: float):
    """Pairs ``(i, j, distance)`` of points of ``a`` and ``b`` at most ``reach`` apart, a chunk at a time."""
    if not len(a) or not len(b) or reach <= 0:
        return
    ca, cb = _cells(a, reach), _cells(b, reach)
    lo = np.minimum(ca.min(0), cb.min(0)) - 1
    span = np.maximum(ca.max(0), cb.max(0)) - lo + 2
    kb = _key(cb, lo, span)
    order = np.argsort(kb, kind="stable")
    kb = kb[order]
    for off in product((-1, 0, 1), repeat=3):
        ka = _key(ca + np.array(off), lo, span)
        first, last = np.searchsorted(kb, ka, "left"), np.searchsorted(kb, ka, "right")
        many = last - first
        some = np.nonzero(many)[0]
        cut = np.searchsorted(np.cumsum(many[some]), np.arange(CHUNK, int(many.sum()) + CHUNK, CHUNK))
        for who in np.split(some, np.unique(np.minimum(cut, len(some)))):
            if not len(who):
                continue
            n = many[who]
            i = np.repeat(who, n)
            j = order[np.repeat(first[who] - np.r_[0, np.cumsum(n)[:-1]], n) + np.arange(int(n.sum()))]
            d = a[i] - b[j]
            d = np.sqrt((d * d).sum(1))
            hit = d <= reach
            yield i[hit], j[hit], d[hit]


def keep_apart(n: int, i: np.ndarray, j: np.ndarray, priority: np.ndarray) -> np.ndarray:
    """Which of ``n`` things stay when no two of a pair ``(i, j)`` may: what going through them by priority (lowest
    first) and keeping each one that is still free would give."""
    keep, open_ = np.zeros(n, bool), np.ones(n, bool)
    rank = np.empty(n, np.int64)
    rank[np.argsort(priority, kind="stable")] = np.arange(n)
    i, j = np.where(rank[i] < rank[j], i, j), np.where(rank[i] < rank[j], j, i)  # i goes before j
    while len(i):
        waits = np.zeros(n, bool)
        waits[j] = True
        keep |= open_ & ~waits
        open_ &= waits
        gone = np.zeros(n, bool)
        gone[j[keep[i]]] = True
        open_ &= ~gone
        left = open_[i] & open_[j]
        i, j = i[left], j[left]
    return keep | open_


def spread_leaves(points: np.ndarray, sizes: np.ndarray, spacing: float, priority: np.ndarray) -> np.ndarray:
    """Which leaves stay when the middles of two may not be closer than ``spacing`` times their mean size."""
    a, b = [np.zeros(0, int)], [np.zeros(0, int)]
    for i, j, d in near(points, points, spacing * float(sizes.max(initial=0.0))):
        hit = (i < j) & (d < spacing * 0.5 * (sizes[i] + sizes[j]))
        a.append(i[hit])
        b.append(j[hit])
    return keep_apart(len(points), np.concatenate(a), np.concatenate(b), priority)


def _balls(skel: Skeleton, stems: np.ndarray, skip: float = 0.0, extra: float = 0.0, step: float = 0.0):
    """Balls along each stem that cover its bark: middles, radii and stem of each."""
    who, at = [], []
    for s in stems:
        stem = skel.stems[s]
        r = max(float(stem.radii.mean()) + extra, step, 1e-4)
        n = int(min(max(np.ceil(stem.length * (1 - skip) / r), 2), 400))
        who.append(np.full(n, s))
        at.append(np.linspace(skip, 1.0, n))
    if not who:
        return np.zeros((0, 3)), np.zeros(0), np.zeros(0, int)
    who = np.concatenate(who)
    middle, _, r = skel.table.sample(who, np.concatenate(at))
    return middle, r, who


def inside_bark(points: np.ndarray, sizes: np.ndarray, own: np.ndarray, skel: Skeleton) -> np.ndarray:
    """Which leaf points are inside a stem other than the leaf's ``own``. Twigs far thinner than a leaf do not count."""
    out = np.zeros(len(points), bool)
    if not len(points):
        return out
    thick = np.array([s.radii.max() for s in skel.stems])
    stems = np.nonzero((thick > 0.05 * float(np.median(sizes))) & ~skel.gone)[0]
    middle, r, who = _balls(skel, stems)
    size = np.floor(np.log2(np.maximum(r, 1e-6)))
    for step in np.unique(size):  # one grid per thickness: a trunk and a twig do not share one
        some = np.nonzero(size == step)[0]
        for i, j, d in near(points, middle[some], float(r[some].max())):
            j = some[j]
            out[i[(d < r[j]) & (who[j] != own[i])]] = True
    return out


def crossing_branches(skel: Skeleton, first: int, clearance: float) -> np.ndarray:
    """Which of the stems from ``first`` on run into another one: closer than ``clearance`` plus both radii. An older
    stem always wins; of two new ones, the thicker. What a branch grows from, and grew next to, does not count."""
    new = np.arange(first, len(skel.stems))
    drop = np.zeros(len(new), bool)
    if not len(new) or first == 0:
        return drop
    parent = np.array([s.parent for s in skel.stems])
    a, ra, sa = _balls(skel, new, SKIP, clearance * 0.5, clearance * 0.5)
    b, rb, sb = _balls(skel, np.nonzero(~skel.gone)[0], 0.0, clearance * 0.5, clearance * 0.5)
    pairs = [np.zeros((0, 2), int)]
    size = np.floor(np.log2(np.maximum(rb + clearance, 1e-6)))
    for step in np.unique(size):
        some = np.nonzero(size == step)[0]
        for i, j, d in near(a, b[some], float(rb[some].max()) + float(ra.max()) + clearance):
            j = some[j]
            x, y = sa[i], sb[j]
            hit = (d < ra[i] + rb[j] + clearance) & (x != y) & (parent[x] != y) & (parent[y] != x)
            pairs.append(np.unique(np.c_[x[hit], y[hit]], axis=0))
    pairs = np.unique(np.concatenate(pairs), axis=0)
    old = pairs[:, 1] < first
    drop[pairs[old, 0] - first] = True
    both = pairs[~old] - first
    both = both[~drop[both].any(1)]
    base = np.array([-skel.stems[s].radii[0] for s in new])
    return drop | ~keep_apart(len(new), both[:, 0], both[:, 1], np.where(drop, np.inf, base))
