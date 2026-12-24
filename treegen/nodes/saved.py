"""Saved placements: stems and leaves that stand where another program (or a person) put them.

A generator with ``placement = "saved"`` reads its ``saved`` param instead of drawing positions. Each row is a flat
list of numbers, meters and +Y up: ``[parent, x, y, z, x, y, z, ...]``. ``parent`` counts the stems grown by
``source_node`` (every stem of the input when it is empty), in the order they were grown. The first point is where the
stem or leaf is attached; a stem may have more points, which its curve passes through; a leaf may end with the side of
the stem it leaves from, in degrees. ``saved_draws`` may keep the numbers that program drew, one per row, so every part
gets its own size and angle as well. Everything else (length,
radius, angle, size) still comes from the node's other params, so the tree stays editable.
"""

from __future__ import annotations

import numpy as np

from .. import params as P

from ..skeleton import Skeleton

SAVED_HELP = {
    "en": "Attachment points kept from an imported file, used when placement is saved: parent, then x, y, z in meters.",
    "pt": "Pontos de encaixe guardados de um arquivo importado, usados quando a disposição é saved: pai, depois x, y, z "
          "em metros.",
}

DRAWS_HELP = {
    "en": "Numbers drawn by the program the file came from, used when placement is saved: the name of a param, then one "
          "number in 0-1 per saved row, in place of this node's own draws.",
    "pt": "Números sorteados pelo programa de onde veio o arquivo, usados quando a disposição é saved: o nome de um "
          "parâmetro, depois um número de 0 a 1 por linha salva, no lugar dos sorteios do próprio nó.",
}
NOT_PARAMS = ("left", "tip")  # columns that say something else about a row: how much of a stem is left, whether it
#                               goes on from the tip of its parent (1)


class SavedDraws:
    """The ``saved_draws`` param: ``[[name, number per saved row, ...], ...]``. ``rows``: the saved row of each part."""

    def __init__(self, ctx, p, rows) -> None:
        self.p, self.rows, self.columns = p, np.asarray(rows, int), {}
        bad = 0
        for column in p["saved_draws"] or []:
            try:
                v = np.asarray(column[1:], np.float64)
                ok = isinstance(column[0], str) and v.ndim == 1 and np.isfinite(v).all()
            except (TypeError, ValueError, IndexError, KeyError):
                ok = False
            if ok and len(self.rows) and len(v) > self.rows.max():
                self.columns[column[0]] = v[self.rows]
            elif len(self.rows):
                bad += 1
        if bad:
            ctx.warn(f"{bad} rows of saved draws were skipped (a name and one number per saved position expected)")

    def column(self, name: str, default: float) -> np.ndarray:
        return self.columns.get(name, np.full(len(self.rows), default))

    def has(self, name: str) -> bool:
        return name in self.columns

    def sample(self, name: str, own, **where) -> np.ndarray:
        """``sample_many`` of the param ``name``, with the saved numbers instead of ``own`` where there are any."""
        return P.sample_many(self.p[name], self.columns.get(name, own), **where)


def _usable(ctx, rows, stems: list[int], paths: bool) -> list[tuple[int, int, np.ndarray]]:
    """``(row number, skeleton stem index, points (n, 3))`` per usable row; bad rows are counted in one warning."""
    out, bad = [], 0
    for i, row in enumerate(rows or []):
        try:
            v = np.asarray(row, np.float64)
        except (TypeError, ValueError):
            v = np.zeros(0)
        ok = v.ndim == 1 and len(v) >= 4 and (len(v) - 1) % 3 == 0 and np.isfinite(v).all()
        k = int(v[0]) if ok else -1
        if not ok or not 0 <= k < max(1, len(stems)):
            bad += 1
            continue
        pts = v[1:].reshape(-1, 3)
        out.append((i, stems[k] if stems else -1, pts if paths else pts[:1]))
    if bad:
        ctx.warn(f"{bad} saved positions were skipped (wrong shape or missing parent)")
    return out


def read_rows(ctx, rows, stems: list[int]) -> list[tuple[int, int, np.ndarray]]:
    """``(row number, skeleton stem index, points (n, 3))`` per usable row."""
    return _usable(ctx, rows, stems, paths=True)


def read_leaves(ctx, rows, stems: list[int]) -> list[tuple[int, np.ndarray, float, int]]:
    """``(stem, place, turn, row number)`` per usable leaf row ``[parent, x, y, z]`` or ``[parent, x, y, z, turn]``: ``turn`` is the
    side of the stem it leaves from, degrees from the side that faces up, NaN when the row does not say."""
    plain, turns = [], []
    for row in rows or []:
        five = isinstance(row, (list, tuple)) and len(row) == 5
        turns.append(float(row[4]) if five and isinstance(row[4], (int, float)) else np.nan)
        plain.append(list(row[:4]) if five else row)
    if len(rows or []) and all(isinstance(r, list) and len(r) == 4 for r in plain):
        try:
            v = np.asarray(plain, np.float64)
        except (TypeError, ValueError):
            v = None
        if v is not None and np.isfinite(v).all() and (v[:, 0] >= 0).all() and (v[:, 0] < max(1, len(stems))).all():
            who = v[:, 0].astype(int)
            return [(stems[k] if stems else -1, p, t, i) for i, (k, p, t) in enumerate(zip(who, v[:, 1:], turns))]
    return [(si, pts[0], turns[i], i) for i, si, pts in _usable(ctx, plain, stems, paths=False)]


def source_stems(skel: Skeleton, sel: list[int], source_node: str) -> list[int]:
    if not source_node:
        return sel
    return [i for i, s in enumerate(skel.stems) if s.node == source_node]


def smooth_paths(paths: list[np.ndarray], segments: int) -> list[np.ndarray | None]:
    """``segments + 1`` points, evenly spaced, on a centripetal Catmull-Rom curve through each path's points; None for
    a path that is a single place. Paths with the same number of points are worked out together."""
    out: list[np.ndarray | None] = [None] * len(paths)
    groups: dict[int, list] = {}
    for i, k in enumerate(paths):
        if len(k) > 1:
            d = k[1:] - k[:-1]
            k = k[np.r_[True, np.sqrt((d * d).sum(1)) > 1e-6]]
        if len(k) > 1:
            groups.setdefault(len(k), []).append((i, k))
    for size, members in groups.items():
        k = np.stack([m[1] for m in members])  # (g, size, 3)
        if size > 2:
            k = _curve(k)
        d = k[:, 1:] - k[:, :-1]
        arc = np.zeros(k.shape[:2])
        np.cumsum(np.sqrt((d * d).sum(2)), axis=1, out=arc[:, 1:])
        want = arc[:, -1:] * np.linspace(0, 1, max(1, int(segments)) + 1)
        j = np.clip((arc[:, None, :] <= want[:, :, None]).sum(2) - 1, 0, k.shape[1] - 2)
        row = np.arange(len(k))[:, None]
        a, b, a0, b0 = arc[row, j], arc[row, j + 1], k[row, j], k[row, j + 1]
        even = a0 + (b0 - a0) * ((want - a) / (b - a))[:, :, None]
        for (i, _), line in zip(members, even):
            out[i] = line
    return out


def _curve(k: np.ndarray) -> np.ndarray:
    """Eight points per span of a centripetal Catmull-Rom curve, for paths ``(g, size, 3)`` at once."""
    ext = np.concatenate([2 * k[:, :1] - k[:, 1:2], k, 2 * k[:, -1:] - k[:, -2:-1]], 1)
    d = ext[:, 1:] - ext[:, :-1]
    u = np.zeros(ext.shape[:2])
    np.cumsum(np.sqrt(np.sqrt((d * d).sum(2))), axis=1, out=u[:, 1:])
    p0, p1, p2, p3 = (ext[:, i: ext.shape[1] - 3 + i, None, :] for i in range(4))  # (g, spans, 1, 3)
    t0, t1, t2, t3 = (u[:, i: u.shape[1] - 3 + i, None, None] for i in range(4))
    t = t1 + (t2 - t1) * (np.arange(8) / 8)[:, None]  # (g, spans, 8, 1)
    a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
    a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
    a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
    b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
    b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
    fine = (t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2
    return np.concatenate([fine.reshape(len(k), -1, 3), k[:, -1:]], 1)
