"""Leaf placement.

A ``Foliage`` value is a set of leaf cards: base position, an orthonormal frame (x = across the card, y = from base to
tip, z = card normal), size, atlas variant, the stem each leaf grows on and a 0-1 phase for wind. ``bend`` (fold, curl,
twist, width, length; see leafpose.bent) shapes each card, None when all are flat. ``blade`` is set on fronds: cards as
long as their stem that follow it (leafpose.bladed).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import leafpose as pose
from .. import params as P
from .. import rng as R
from .. import spacing
from ..skeleton import UP, Skeleton, any_perpendicular, dots, transport_frames, units
from .base import H, NodeSpec, Param, Port, register
from .generators import GOLDEN_ANGLE, SELECT_OPTIONS, _positions
from .saved import DRAWS_HELP, SAVED_HELP, SavedDraws, read_leaves


@dataclass(frozen=True)
class Foliage:
    positions: np.ndarray  # (n, 3)
    xaxis: np.ndarray
    yaxis: np.ndarray
    zaxis: np.ndarray
    sizes: np.ndarray  # (n,)
    variants: np.ndarray  # (n,) int
    stems: np.ndarray  # (n,) int, index in the skeleton
    phases: np.ndarray  # (n,)
    skeleton: Skeleton
    bend: np.ndarray | None = None  # (n, 5)
    blade: pose.Blade | None = None

    def visible(self) -> "Foliage":
        """Without the leaves of hidden stems."""
        gone = self.skeleton.gone[self.stems.astype(int)] if self.count else np.zeros(0, bool)
        return self.subset(np.nonzero(~gone)[0]) if gone.any() else self

    @property
    def count(self) -> int:
        return len(self.positions)

    def subset(self, idx: np.ndarray) -> "Foliage":
        return Foliage(self.positions[idx], self.xaxis[idx], self.yaxis[idx], self.zaxis[idx], self.sizes[idx],
                       self.variants[idx], self.stems[idx], self.phases[idx], self.skeleton,
                       None if self.bend is None else self.bend[idx],
                       None if self.blade is None else self.blade.subset(idx))

    def on_blade(self, who: np.ndarray, x: np.ndarray, y: np.ndarray, z: np.ndarray, half: float) -> tuple:
        """World points, normals, directions of +x and places on the stem of points ``(n, v)`` of the fronds ``who``, in
        card heights. ``half``: half the width of the card."""
        blade, stem, table = self.blade.subset(who), self.stems[who].astype(int), self.skeleton.table
        start, part = blade.cover[:, :1], blade.cover[:, 1:] - blade.cover[:, :1]
        way = start + part * y
        t = np.clip(way, 0.0, 1.0)
        each = np.repeat(stem, x.shape[1])
        middle, tangent, _ = table.sample(each, t.ravel())
        side = np.cross(tangent, table.skyward(each, t.ravel(), tangent))
        shape = x.shape + (3,)
        off, normal, across = pose.bladed(blade, x, np.broadcast_to(y, x.shape), z, half, tangent.reshape(shape),
                                          side.reshape(shape))
        size = self.sizes[who][:, None]
        past = tangent.reshape(shape) * (size * (way - t))[:, :, None]  # a card may start a little before its stem
        return middle.reshape(shape) + past + off * (size * part)[:, :, None], normal, across, t

    @property
    def shape(self) -> np.ndarray:
        """``bend`` with the flat card written out."""
        return np.tile([0.0, 0.0, 0.0, 1.0, 1.0], (self.count, 1)) if self.bend is None else self.bend


def empty_foliage(skel: Skeleton) -> Foliage:
    z = np.zeros((0, 3))
    return Foliage(z, z, z, z, np.zeros(0), np.zeros(0, int), np.zeros(0, int), np.zeros(0), skel)


def _filter_source(skel: Skeleton, sel: list[int], source_node: str) -> list[int]:
    """Keep only stems grown by ``source_node`` (all stems when it is empty)."""
    if not source_node:
        return sel
    return [i for i in sel if skel.stems[i].node == source_node]


TURNED = ("to_sky", "sky_fold", "face", "to_stem", "level", "pitch", "yaw", "spin", "sink")
SHAPED = ("fold", "curl", "twist", "card_width", "card_length")


def _anchor_rows(ctx, rows) -> np.ndarray:
    """Anchors as ``(n, 14)``: three corners of a flat piece of the card, the place and the tip of the anchor as parts
    of the first two corners, and the half of the card it belongs to (1 or -1, 1 when left out). The short form is
    ``[x, y, direction x, direction y]``."""
    out, bad = [], 0
    for row in rows or []:
        try:
            v = np.asarray(row, np.float64)
        except (TypeError, ValueError):
            v = np.zeros(0)
        if v.shape == (4,) and np.isfinite(v).all() and (v[2] or v[3]):
            d = v[2:] / np.hypot(*v[2:]) * 0.05
            v = np.array([v[0], v[1], 0, v[0] + d[0], v[1] + d[1], 0, v[0] - d[1], v[1] + d[0], 0, 1, 0, 0, 1])
        if v.shape == (13,):
            v = np.r_[v, 1.0]
        if v.shape == (14,) and np.isfinite(v).all():
            out.append(v)
        else:
            bad += 1
    if bad:
        ctx.warn(f"{bad} anchors were skipped (4, 13 or 14 numbers expected)")
    return np.array(out).reshape(-1, 14)


def _on_leaves(ctx, p, parents: Foliage) -> dict | None:
    """Children of leaves: one per parent and anchor, or the rows in ``saved``: parent and anchor, or parent and place."""
    anchors = _anchor_rows(ctx, p["anchors"])
    if not parents.count:
        return None
    if p["saved"] and all(isinstance(row, (list, tuple)) and len(row) == 4 for row in p["saved"]):
        return _loose_on_leaves(ctx, p, parents)
    if not len(anchors):
        return None
    pairs, rows = [], []
    if p["saved"]:
        for i, row in enumerate(p["saved"]):
            if isinstance(row, (list, tuple)) and len(row) == 2 and 0 <= row[0] < parents.count \
                    and 0 <= row[1] < len(anchors):
                pairs.append((int(row[0]), int(row[1])))
                rows.append(i)
        if len(pairs) < len(p["saved"]):
            ctx.warn(f"{len(p['saved']) - len(pairs)} saved positions were skipped (wrong shape or missing parent)")
    else:
        pairs = [(i, j) for i in range(parents.count) for j in range(len(anchors))]
    if not pairs:
        return None
    who, which = np.array(pairs, int).T
    a = anchors[which]
    flat = a[:, :9].reshape(-1, 3, 3)
    if parents.blade is not None:
        corners = parents.on_blade(who, flat[:, :, 0], flat[:, :, 1], flat[:, :, 2], 0.5)[0]
    else:
        frame = np.stack([parents.xaxis, parents.yaxis, parents.zaxis], 2)[who]
        corners = (np.einsum("nij,nkj->nki", frame, pose.bent(flat, parents.shape[who][:, None]))
                   * parents.sizes[who][:, None, None] + parents.positions[who][:, None])

    def at(u, v):
        return corners[:, 0] * u[:, None] + corners[:, 1] * v[:, None] + corners[:, 2] * (1 - u - v)[:, None]

    base = at(a[:, 9], a[:, 10])
    normal = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    stem = parents.stems[who].astype(int)
    places = parents.skeleton.table.places
    grown = parents.skeleton.table.closest(stem, parents.positions[who])
    return {"at": base, "y": units(at(a[:, 11], a[:, 12]) - base), "z": units(normal), "stem": stem, "key": np.array(pairs, int),
            "rows": rows, "side": np.where(a[:, 13] < 0, -1.0, 1.0),
            "t": np.clip(a[:, 1] * a[:, 9] + a[:, 4] * a[:, 10] + a[:, 7] * (1 - a[:, 9] - a[:, 10]), 0, 1),
            "above": [grown] + [row[stem] for row in places]}


def _loose_on_leaves(ctx, p, parents: Foliage) -> dict | None:
    """Children of leaves by the place where they stand. They point along the card that carries them, and each half of
    the card mirrors the other."""
    keep = [i for i, row in enumerate(p["saved"]) if 0 <= row[0] < parents.count and np.isfinite(row).all()]
    if len(keep) < len(p["saved"]):
        ctx.warn(f"{len(p['saved']) - len(keep)} saved positions were skipped (wrong shape or missing parent)")
    if not keep:
        return None
    rows = np.array([p["saved"][i] for i in keep], float)
    who, at = rows[:, 0].astype(int), rows[:, 1:]
    stem = parents.stems[who].astype(int)
    table = parents.skeleton.table
    size = np.maximum(parents.sizes[who], 1e-9)
    if parents.blade is not None:
        grown = table.closest(stem, at)
        middle, y, _ = table.sample(stem, grown)
        start, end = parents.blade.cover[who].T
        t = np.clip((grown - start) / np.maximum(end - start, 1e-9), 0, 1)
        x = np.zeros(len(who))
        _, _, across, _ = parents.on_blade(who, x[:, None], t[:, None], x[:, None], 0.5)
        x = dots(at - middle, across[:, 0]) / size
        _, normal, across, _ = parents.on_blade(who, x[:, None], t[:, None], x[:, None] * 0, 0.5)
        normal, across = normal[:, 0], across[:, 0]
        normal = normal * np.where(dots(np.cross(across, y), normal) < 0, -1.0, 1.0)[:, None]
    else:
        grown = table.closest(stem, parents.positions[who])
        off = at - parents.positions[who]
        x, t = dots(off, parents.xaxis[who]) / size, np.clip(dots(off, parents.yaxis[who]) / size, 0, 1)
        y, normal = parents.yaxis[who], parents.zaxis[who]
    return {"at": at, "y": y, "z": normal, "stem": stem, "key": np.c_[who, keep], "rows": keep, "t": t,
            "side": np.where(x < 0, -1.0, 1.0), "above": [grown] + [row[stem] for row in table.places]}


def _leaf_shape(ctx, p, key: np.ndarray, t: np.ndarray, above, drawn: SavedDraws) -> np.ndarray | None:
    """``bend`` of every leaf, None when the node leaves its cards flat."""
    if all(p[k] == (1.0 if k.startswith("card") else 0.0) for k in SHAPED):
        return None
    u = R.doubles(ctx.seed, np.c_[key, np.full(len(key), 5)], len(SHAPED))
    return np.stack([drawn.sample(k, u[:, i], along_parent=t, count=len(t), above=above)
                     for i, k in enumerate(SHAPED)], 1)


def _with_room(ctx, foliage: Foliage, p, key: np.ndarray) -> Foliage:
    """Without the leaves that touch another leaf or the bark of another branch, as the node asks."""
    if not foliage.count or not (p["spacing"] > 0 or p["clear_of_bark"]):
        return foliage
    keep = ~foliage.skeleton.gone[foliage.stems.astype(int)]  # leaves of hidden branches push nobody away
    middle = foliage.positions + foliage.yaxis * (foliage.sizes * 0.5)[:, None]
    if p["clear_of_bark"]:
        keep &= ~spacing.inside_bark(middle, foliage.sizes, foliage.stems, foliage.skeleton)
    idx = np.nonzero(keep)[0]
    if p["spacing"] > 0:
        order = R.doubles(ctx.seed, np.c_[key, np.full(len(key), 11)], 1)[idx, 0]
        idx = idx[spacing.spread_leaves(middle[idx], foliage.sizes[idx], p["spacing"], order)]
    return foliage.subset(idx)


def eval_leaves(ctx, inputs, p):
    parents: Foliage | None = inputs.get("parents")
    skel: Skeleton = inputs["skeleton"] or (parents.skeleton if parents is not None else Skeleton())
    cum = np.cumsum(_leaf_weights(p))
    tilt = np.radians(p["tilt"])
    posed = p["orientation"] == "posed"
    # where: the stem, t along it, roll around it and running number of every leaf
    who, where, rolls, order, tips = [], [], [], [], []
    at = given = born = None
    saved_rows: list = []
    if p["placement"] == "on_leaves":
        born = _on_leaves(ctx, p, parents) if parents is not None else None
        if born is None:
            ctx.warn("no leaves were placed: on_leaves needs leaves on the parents port and at least one anchor")
            return {"foliage": empty_foliage(skel)}
        skel = parents.skeleton
        stem, at, ts, above, key = born["stem"], born["at"], born["t"], born["above"], born["key"]
        m = len(stem)
        roll, given, saved_rows = np.zeros(m), np.zeros(m, bool), born["rows"]
    else:
        sel = _filter_source(skel, skel.select(p["select"]), str(p.get("source_node") or ""))
        if p["placement"] == "saved":
            saved: dict = {}
            for si, pts, turn, row in read_leaves(ctx, p["saved"], sel):
                if si >= 0:
                    saved.setdefault(si, []).append((pts, turn, row))
            for si in sorted(saved):
                n = len(saved[si])
                who.append(np.full(n, si))
                rolls.append(np.array([x[1] for x in saved[si]], float))
                order.append(np.arange(n))
                saved_rows += [x[2] for x in saved[si]]
            if who:
                at = np.concatenate([np.array([x[0] for x in saved[si]]) for si in sorted(saved)])
        else:
            for si in sel:
                srng = R.stream(ctx.seed, int(skel.numbers[si]))
                if p["density"] > 0:
                    n = int(round(p["density"] * skel.stems[si].length * (p["range_end"] - p["range_start"])))
                else:
                    n = int(round(P.sample(p["count"], srng)))
                ts, turn = _positions(p["placement"], n, p["range_start"], p["range_end"], 3, srng, float(srng.random()))
                extra = int(p["tip_cluster"])
                if extra > 0:
                    ts = np.concatenate([ts, np.full(extra, 1.0)])
                    turn = np.concatenate([turn, np.arange(extra) * GOLDEN_ANGLE + srng.random() * 6.28])
                who.append(np.full(len(ts), si))
                where.append(ts)
                rolls.append(turn)
                order.append(np.arange(len(ts)))
                tips.append(np.arange(len(ts)) >= len(ts) - extra)
        m = sum(len(w) for w in who)
        if not m:
            ctx.warn("no leaves were placed (check select and count)")
            return {"foliage": empty_foliage(skel)}
        stem, roll, nth = np.concatenate(who).astype(int), np.concatenate(rolls), np.concatenate(order)
        given = np.isfinite(roll) if at is not None else np.zeros(m, bool)
        roll = np.where(given, np.radians(np.where(given, roll, 0.0)), nth * GOLDEN_ANGLE) if at is not None else roll
        ts = np.concatenate(where) if at is None else skel.table.closest(stem, at)
        key = np.c_[skel.numbers[stem], nth]
        above = [row[stem] for row in skel.table.places]
    table = skel.table
    drawn = SavedDraws(ctx, {**p, "saved_draws": p["saved_draws"] if saved_rows else []}, saved_rows)
    # one stream per leaf, read in this order: angle, angle of a tip leaf, tilt, size, atlas variant, phase
    angled, sized = P.draws(p["angle"]), P.draws(p["size"])
    u = R.doubles(ctx.seed, key, angled + 1 + 1 + sized + 2)
    ang = drawn.sample("angle", u[:, 0], along_parent=ts, count=m, above=above)
    if at is None:
        tip = (ts >= 1.0) & np.concatenate(tips)
        ang[tip] = 10 + (60 - 10) * u[tip, angled]
        rest = np.where(tip[:, None], u[:, angled + 1:], u[:, angled: -1])
    else:
        rest = u[:, angled: -1]
    size = np.maximum(0.005, drawn.sample("size", rest[:, 1], along_parent=ts, count=m, above=above))
    var_u, phase = rest[:, 1 + sized], rest[:, 2 + sized].copy()
    turn = tilt * (2 * rest[:, 0] - 1)
    bend = _leaf_shape(ctx, p, key, ts, above, drawn)

    pos, tan, r = table.sample(stem, ts)
    if posed or born is not None:
        spare = R.doubles(ctx.seed, np.c_[key, np.full(m, 7)], len(TURNED))
        turns = {k: drawn.sample(k, spare[:, i], along_parent=ts, count=m, above=above)
                 for i, k in enumerate(TURNED)}
        if born is None:
            zero = table.skyward(stem, ts, tan)
            out = np.cos(roll)[:, None] * zero + np.sin(roll)[:, None] * np.cross(tan, zero)
            # above or below the stem there is no left and right: there the way the stem turns about the tree decides
            about = pos[:, 2] * tan[:, 0] - pos[:, 0] * tan[:, 2]
            side = np.where(np.sin(roll) > 1e-6, -1.0, np.where((np.sin(roll) < -1e-6) | (about < 0), 1.0, -1.0))
            frame, turns["angle"] = pose.on_stem(tan, out, side), ang
        else:
            # the face of the card looks away from the foot of the tree, and the halves of the carrying card mirror
            faced = np.where(dots(born["z"], at) < 0, -1.0, 1.0)
            side = born["side"] * faced
            frame = pose.on_card(born["y"], born["z"], faced)
            tan, turns["angle"] = frame[:, :, 0] * side[:, None], ang if posed else np.full(m, 90.0)
            out = born["y"]
        base = pos + out * (r * 0.9)[:, None] if at is None else at
        base = base - out * turns.pop("sink")[:, None]
        frame = pose.turned(frame, tan, side, turns)
        if tilt:
            frame = pose.around(frame, 1, np.degrees(turn))
        x, y, z = (units(frame[:, :, i]) for i in range(3))
        return {"foliage": _with_room(ctx, Foliage(base, x, y, z, size, _pick(cum, var_u), stem, phase, skel, bend), p, key)}
    nrm = table.normals(stem, ts, tan)
    out = np.cos(roll)[:, None] * nrm + np.sin(roll)[:, None] * np.cross(tan, nrm)
    if at is not None:  # a leaf saved off the axis points the way it was attached
        side = at - pos
        side = side - tan * dots(side, tan)[:, None]
        off = ~given & (np.sqrt(dots(side, side)) > 0.1 * r + 1e-6)
        out[off] = units(side[off])
    a = np.radians(ang)[:, None]
    y = units(np.cos(a) * tan + np.sin(a) * out)
    if p["orientation"] == "face_up":
        zref = np.broadcast_to(UP, y.shape)
    elif p["orientation"] == "face_out":
        zref = out
    else:  # follow_stem: the card plane holds the stem tangent and the leaf direction
        zref = np.cross(tan, out)
    z = zref - y * dots(zref, y)[:, None]
    flat = dots(z, z) < 1e-8
    if flat.any():
        z[flat] = np.cross(y[flat], nrm[flat])
    z = units(z)
    if p["orientation"] != "follow_stem":
        z[z[:, 1] < 0] *= -1
    c, sn = np.cos(turn)[:, None], np.sin(turn)[:, None]
    z = units(z * c + np.cross(y, z) * sn + y * dots(z, y)[:, None] * (1 - c))  # Rodrigues around y
    return {"foliage": _with_room(ctx, Foliage(
        pos + out * (r * 0.9)[:, None] if at is None else at, np.cross(y, z), y, z, size,
        _pick(cum, var_u), stem, phase, skel, bend), p, key)}


def _leaf_weights(p) -> np.ndarray:
    weights = np.asarray(p["atlas_variants"] or [1.0], float)
    return weights / weights.sum() if weights.sum() > 0 else np.array([1.0])


def _pose_params() -> list[Param]:
    def part(name, en, pt, help_en, help_pt):
        return Param(name, "float", 0.0, min=-2, max=2, varying=True, group="pose", label=H(en, pt), help=H(help_en, help_pt))

    def turn(name, en, pt, help_en, help_pt):
        return Param(name, "float", 0.0, min=-720, max=720, varying=True, group="pose", label=H(en, pt),
                     help=H(help_en, help_pt))

    def shape(name, default, lo, hi, en, pt, help_en, help_pt):
        return Param(name, "float", default, min=lo, max=hi, varying=True, group="shape", label=H(en, pt),
                     help=H(help_en, help_pt))

    only = " Used when facing is posed.", " Usado quando a orientação é posed."
    return [
        part("to_sky", "Turn to the sky", "Virar para o céu", "How far the card face turns to the sky before the other "
             "turns: 0 = not at all, 1 = fully." + only[0], "Quanto a face do cartão vira para o céu antes dos outros "
             "giros: 0 = nada, 1 = por completo." + only[1]),
        part("sky_fold", "Fold to the sky", "Dobrar para o céu", "Lifts each side of the stem toward the sky, like a "
             "twig folded in V." + only[0], "Levanta cada lado do caule para o céu, como um galho dobrado em V." + only[1]),
        turn("face", "Face the tip", "Encarar a ponta", "Turns the card around its own length, mirrored on the two sides "
             "of the stem, degrees." + only[0], "Gira o cartão em volta do próprio comprimento, espelhado nos dois lados "
             "do caule, em graus." + only[1]),
        part("to_stem", "Turn to the stem", "Virar para o caule", "How far the card face turns to where the stem "
             "points." + only[0], "Quanto a face do cartão vira para onde o caule aponta." + only[1]),
        part("level", "Level", "Nivelar", "Rolls the card around its own length until it lies flat to the sky: 1 = "
             "fully." + only[0], "Rola o cartão em volta do próprio comprimento até ficar plano para o céu: 1 = por "
             "completo." + only[1]),
        turn("pitch", "Pitch", "Inclinação", "Lifts the tip of the card, degrees." + only[0],
             "Levanta a ponta do cartão, em graus." + only[1]),
        turn("yaw", "Yaw", "Guinada", "Turns the card in its own plane, away from the stem tip, degrees." + only[0],
             "Gira o cartão no próprio plano, para longe da ponta do caule, em graus." + only[1]),
        turn("spin", "Spin", "Rotação", "Turns the card around its own length at the end, mirrored on the two sides, "
             "degrees." + only[0], "Gira o cartão em volta do próprio comprimento no fim, espelhado nos dois lados, em "
             "graus." + only[1]),
        Param("sink", "float", 0.0, min=-10, max=10, varying=True, group="pose", label=H("Sink", "Afundar"),
              help=H("Moves the card into the stem, meters; negative moves it out." + only[0],
                     "Move o cartão para dentro do caule, em metros; negativo move para fora." + only[1])),
        shape("fold", 0.0, -3, 3, "Fold", "Dobra", "Bends the card across its width as an arc; 1 is a full circle per "
              "card height.", "Curva o cartão na largura como um arco; 1 é um círculo completo por altura do cartão."),
        shape("curl", 0.0, -3, 3, "Curl", "Curvatura", "Bends the card along its length as an arc; 1 is a full circle.",
              "Curva o cartão no comprimento como um arco; 1 é um círculo completo."),
        shape("twist", 0.0, -8, 8, "Twist", "Torção", "Twists the card from base to tip, in quarter turns.",
              "Torce o cartão da base à ponta, em quartos de volta."),
        shape("card_width", 1.0, 0.01, 10, "Card width", "Largura do cartão", "Factor on the card's width.",
              "Fator na largura do cartão."),
        shape("card_length", 1.0, 0.01, 10, "Card length", "Comprimento do cartão", "Factor on the card's length.",
              "Fator no comprimento do cartão."),
    ]


register(NodeSpec(
    type="leaves", category="foliage",
    label=H("Leaves", "Folhas"),
    help=H("Places leaf cards on the selected stems.", "Coloca cartões de folha nos caules escolhidos."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems that carry leaves.", "Caules que levam folhas.")),
            Port("parents", "foliage", optional=True,
                 help=H("Leaves that carry these leaves, when placement is on_leaves.",
                        "Folhas que levam estas folhas, quando a disposição é on_leaves."))],
    outputs=[Port("foliage", "foliage", help=H("Leaf placements.", "Posições das folhas."))],
    params=[
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Grow on", "Nascer em"),
              help=H("Which stems carry leaves.", "Quais caules levam folhas.")),
        Param("source_node", "string", "", label=H("Source node", "Nó de origem"),
              help=H("Only use stems grown by this node id; empty = any.",
                     "Usa só caules crescidos por este nó; vazio = qualquer um.")),
        Param("placement", "enum", "random", options=("spiral", "alternate", "opposite", "whorled", "random", "saved",
                                                    "on_leaves"),
              label=H("Placement", "Disposição"),
              help=H("How leaves are spread along a stem; random uses a low-discrepancy sequence; saved = as imported; "
                     "on_leaves = on the anchors of other leaves.",
                     "Como as folhas se espalham no caule; random usa uma sequência de baixa discrepância; saved = como "
                     "no arquivo importado; on_leaves = nos encaixes de outras folhas.")),
        Param("count", "float", 10, min=0, max=500, varying=True, label=H("Count", "Quantidade"),
              help=H("Leaves per stem (used when density is 0).", "Folhas por caule (usado quando a densidade é 0).")),
        Param("density", "float", 0.0, min=0, max=500, label=H("Density", "Densidade"),
              help=H("Leaves per meter of stem; overrides count when above 0.",
                     "Folhas por metro de caule; substitui a quantidade quando maior que 0.")),
        Param("range_start", "float", 0.2, min=0, max=1, label=H("Start", "Início"),
              help=H("Where leaves start on the stem.", "Onde as folhas começam no caule.")),
        Param("range_end", "float", 1.0, min=0, max=1, label=H("End", "Fim"),
              help=H("Where leaves end on the stem.", "Onde as folhas terminam no caule.")),
        Param("size", "float", {"value": 0.35, "variance": 0.08}, min=0.005, max=10, varying=True,
              label=H("Size", "Tamanho"), help=H("Card height, meters.", "Altura do cartão, em metros.")),
        Param("angle", "float", 55.0, min=0, max=180, varying=True, label=H("Angle", "Ângulo"),
              help=H("Angle between leaf and stem, degrees.", "Ângulo entre a folha e o caule, em graus.")),
        Param("orientation", "enum", "face_up", options=("follow_stem", "face_up", "face_out", "posed"),
              label=H("Facing", "Orientação"),
              help=H("follow_stem keeps the stem in the card plane; face_up turns cards to the sky; face_out away from "
                     "the stem; posed starts square to the stem and applies the Pose values.",
                     "follow_stem mantém o caule no plano do cartão; face_up vira para o céu; face_out para fora do "
                     "caule; posed começa em esquadro com o caule e aplica os valores de Pose.")),
        Param("tilt", "float", 25.0, min=0, max=90, label=H("Tilt jitter", "Variação da inclinação"),
              help=H("Random turn of each card around its own axis, degrees.",
                     "Giro aleatório de cada cartão em torno do próprio eixo, em graus.")),
        Param("atlas_variants", "list", [1.0], label=H("Atlas variants", "Variantes do atlas"),
              help=H("Weight of each atlas region (one number per region of the leaf material).",
                     "Peso de cada região do atlas (um número por região do material da folha).")),
        Param("tip_cluster", "int", 2, min=0, max=30, label=H("Tip cluster", "Tufo na ponta"),
              help=H("Extra leaves at the tip of each stem.", "Folhas extras na ponta de cada caule.")),
        Param("spacing", "float", 0.0, min=0, max=2, label=H("Room between leaves", "Espaço entre folhas"),
              help=H("Above 0, leaves closer to each other than this part of their size are thinned out: fewer cards "
                     "inside each other, same crown. 0 keeps them all.",
                     "Acima de 0, folhas mais próximas entre si que esta parte do tamanho são retiradas: menos cartões "
                     "um dentro do outro, mesma copa. 0 mantém todas.")),
        Param("clear_of_bark", "bool", False, label=H("Keep out of the bark", "Fora da casca"),
              help=H("Leaves whose middle is inside another branch or the trunk are left out.",
                     "Folhas cujo meio fica dentro de outro galho ou do tronco ficam de fora.")),
        *_pose_params(),
        Param("anchors", "list", [], group="advanced", label=H("Anchors", "Encaixes"),
              help=H("Places on the parent leaf where these leaves grow (placement on_leaves): x, y on the card and the "
                     "direction x, y. The card is 1 high and starts at y = 0.",
                     "Lugares da folha mãe onde estas folhas nascem (disposição on_leaves): x, y no cartão e a direção "
                     "x, y. O cartão tem altura 1 e começa em y = 0.")),
        Param("saved", "list", [], group="advanced", label=H("Saved positions", "Posições salvas"), help=SAVED_HELP),
        Param("saved_draws", "list", [], group="advanced", label=H("Saved draws", "Sorteios salvos"), help=DRAWS_HELP),
    ],
    evaluate=eval_leaves,
))


# ---- fronds (paired leaflets along a rachis) ----------------------------------------------------------------------


def _same_skeleton(a: Skeleton, b: Skeleton) -> bool:
    if a is b:
        return True
    if len(a.stems) != len(b.stems):
        return False
    for x, y in zip(a.stems, b.stems):
        if x is y:
            continue
        if (x.parent != y.parent or x.level != y.level or x.parent_t != y.parent_t or x.seed != y.seed
                or x.node != y.node):
            return False
        if not (np.array_equal(x.points, y.points) and np.array_equal(x.radii, y.radii)):
            return False
    return True


def _pick(cum: np.ndarray, u: np.ndarray) -> np.ndarray:
    """Atlas variant per number in 0-1, by cumulative weight."""
    return np.clip(np.searchsorted(cum, u * cum[-1], side="right"), 0, len(cum) - 1).astype(int)


BLADED = ("fold", "roll", "width", "curl", "hang", "turn")
PLACES = 17  # samples of a frond's fold, roll and width from base to tip


def _blade(p, seed: int, stem: np.ndarray, places: np.ndarray, numbers: np.ndarray, drawn: SavedDraws) -> pose.Blade:
    n, steps = len(stem), int(p["steps"])
    u = R.doubles(seed, np.c_[numbers[stem], np.full(n, 7)], len(BLADED) + 1)
    above = [np.zeros(n)] + [row[stem] for row in places]

    def read(name, at):
        """The value at each place of ``at``: up the frond, or from its middle to its edge."""
        k = len(at)
        x = np.tile(at, n)
        own = drawn.columns.get(name, u[:, BLADED.index(name)])
        v = P.sample_many(p[name], np.repeat(own, k), along_parent=x, along_stem=x, count=n * k,
                          above=[np.repeat(row, k) for row in above])
        return v.reshape(n, k)

    up, out = np.linspace(0, 1, PLACES), np.arange(steps) / steps
    start, end = float(p["cover_start"]), float(p["cover_end"])
    return pose.Blade(np.stack([read("fold", up) * 90, read("roll", up) * 180 + read("turn", up), read("width", up)], 2),
                      np.stack([read("curl", out) * (2 * np.pi / steps), read("hang", out) / steps], 2),
                      np.tile([min(start, end), max(start, end)], (n, 1)), np.full(n, float(p["reach"])),
                      np.where(drawn.columns.get("mirror", u[:, -1]) < float(p["mirror"]), -1.0, 1.0))


def _spine_fronds(ctx, skel: Skeleton, sel: list[int], p, cum: np.ndarray, seed: int) -> tuple[dict, pose.Blade | None]:
    """One card per selected stem, as long as the stem: y = base tangent, x level at the base, z up."""
    chosen = [(i, sel[k]) for i, k in enumerate(p["saved"]) if isinstance(k, int) and 0 <= k < len(sel)] \
        if p["saved"] else list(enumerate(sel))
    chosen = [(i, si) for i, si in chosen if len(skel.stems[si].points) > 1]
    stem = np.array([si for _, si in chosen], int)
    if not len(stem):
        return {"pos": []}, None
    drawn = SavedDraws(ctx, p, [i for i, _ in chosen])
    table = skel.table
    sized = P.draws(p["size"])
    u = R.doubles(seed, skel.numbers[stem][:, None], sized + 2)
    multiplier = np.maximum(0.005, drawn.sample("size", u[:, 0], count=len(stem)))
    start = np.zeros(len(stem))
    y = table.sample(stem, start)[1]
    z = table.skyward(stem, start, y)
    length = np.array([skel.stems[si].length for si in stem])
    return {k: [v] for k, v in {"pos": table.points[stem, 0], "x": np.cross(y, z), "y": y, "z": z,
                                "size": length * multiplier, "var": _pick(cum, u[:, sized]), "stem": stem,
                                "phase": u[:, sized + 1].copy()}.items()}, _blade(p, seed, stem, table.places, skel.numbers, drawn)


def eval_fronds(ctx, inputs, p):
    skel: Skeleton = inputs.get("skeleton") or Skeleton()
    existing = inputs.get("foliage")
    sel = skel.select(p["select"]) if skel.stems else []
    sel = _filter_source(skel, sel, str(p.get("source_node") or ""))
    weights = np.asarray(p["atlas_variants"] or [1.0], float)
    if weights.size == 0:
        weights = np.array([1.0])
    weights = weights / weights.sum() if weights.sum() > 0 else np.array([1.0])
    cum = np.cumsum(weights)
    rows = {k: [] for k in ("pos", "x", "y", "z", "size", "var", "stem", "phase")}
    blade = None
    if p.get("style", "pairs") == "spine":
        rows, blade = _spine_fronds(ctx, skel, sel, p, cum, ctx.seed)
        warn_text = "no fronds were placed (check select, source node and style)"
    else:
        droop = float(p["droop"])
        angle_jitter = float(p["angle_jitter"])
        tip_leaf = bool(p["tip_leaf"])
        start = float(p["range_start"])
        end = float(p["range_end"])
        if end <= start:
            start = max(0.0, min(start, end - 0.001))
            if start >= end:
                start, end = 0.0, max(end, 0.01)
        who, where, sides, nth, tips = [], [], [], [], []
        for si in sel:
            n_pairs = max(0, int(round(P.sample(p["pairs"], R.stream(ctx.seed, int(skel.numbers[si]))))))
            n = 2 * n_pairs + int(tip_leaf)
            if not n:
                continue
            ts = np.repeat(start + (end - start) * (np.arange(n_pairs) + 0.5) / max(n_pairs, 1), 2)
            who.append(np.full(n, si))
            where.append(np.r_[ts, 1.0] if tip_leaf else ts)
            sides.append(np.r_[np.tile([-1.0, 1.0], n_pairs), 0.0] if tip_leaf else np.tile([-1.0, 1.0], n_pairs))
            nth.append(np.arange(n))
            tips.append(np.arange(n) == 2 * n_pairs)
        if who:
            stem, ts, side = np.concatenate(who), np.concatenate(where), np.concatenate(sides)
            tip, m, table = np.concatenate(tips), len(stem), skel.table
            # one stream per leaflet: angle, jitter, size, atlas variant, phase
            angled, sized = P.draws(p["angle"]), P.draws(p["size"])
            u = R.doubles(ctx.seed, np.c_[skel.numbers[stem], np.concatenate(nth)], angled + 1 + sized + 2)
            ang = P.sample_many(p["angle"], u[:, 0], along_stem=ts, along_parent=ts, count=m)
            ang = ang + angle_jitter * (2 * u[:, angled] - 1)
            size = np.maximum(0.005, P.sample_many(p["size"], u[:, angled + 1], along_stem=ts, along_parent=ts, count=m))
            pos, tan, r = table.sample(stem, ts)
            out = side[:, None] * table.normals(stem, ts, tan, axis=2)
            a = np.radians(np.clip(ang, 0.0, 180.0))[:, None]
            y = units(np.cos(a) * tan + np.sin(a) * out)
            if droop > 0:
                yd = y - UP[None, :] * (droop * 0.8)
                ny = np.sqrt(dots(yd, yd))
                y = np.where((ny > 1e-8)[:, None], yd / np.maximum(ny, 1e-12)[:, None], y)
            y[tip] = tan[tip]
            y = units(y)
            z = UP - y * y[:, 1][:, None]
            bark = table.normals(stem, ts, tan)
            for j in np.nonzero(dots(z, z) < 1e-16)[0]:  # a leaflet that points straight up or down
                alt = np.cross(y[j], tan[j])
                if alt @ alt < 1e-16:
                    alt = np.cross(y[j], bark[j])
                z[j] = alt if alt @ alt > 1e-16 else any_perpendicular(y[j])
            z = units(z)
            rows = {k: [v] for k, v in {
                "pos": pos + out * (r * 0.4)[:, None], "x": units(np.cross(y, z)), "y": y, "z": z, "size": size,
                "var": _pick(cum, u[:, -2]), "stem": stem, "phase": u[:, -1].copy()}.items()}
        warn_text = "no fronds were placed (check select, pairs and tip leaf)"
    if not rows["pos"]:
        if existing is not None and existing.count > 0:
            return {"foliage": existing}
        if not skel.stems:
            ctx.warn("no stems to grow fronds on")
        else:
            ctx.warn(warn_text)
        return {"foliage": empty_foliage(skel)}
    cat = {k: np.concatenate(v) for k, v in rows.items()}
    f_new = Foliage(cat["pos"], cat["x"], cat["y"], cat["z"], cat["size"], cat["var"].astype(int),
                    cat["stem"].astype(int), cat["phase"], skel, None, blade)
    return {"foliage": _join_foliage(existing, f_new, skel)}


def _blade_params() -> list[Param]:
    def shape(name, default, lo, hi, en, pt, help_en, help_pt, varying=True):
        return Param(name, "float", default, min=lo, max=hi, varying=varying, group="shape", label=H(en, pt),
                     help=H(help_en + " Spine style only.", help_pt + " Só no estilo spine."))

    return [
        shape("fold", 0.0, -2, 2, "Fold", "Dobra", "Lifts both halves of the frond about its stem, like a V: 1 closes "
              "them. A curve runs from base to tip.", "Levanta as duas metades da fronde em volta do caule, como um V: 1 "
              "fecha as duas. Uma curva vai da base à ponta."),
        shape("roll", 0.0, -8, 8, "Roll", "Giro", "Turns the frond around its stem, in half turns. A curve from 0 to a "
              "value twists it from base to tip.", "Gira a fronde em volta do caule, em meias voltas. Uma curva de 0 até "
              "um valor torce da base à ponta."),
        shape("turn", 0.0, -720, 720, "Turn", "Giro inteiro", "Turns the whole frond around its stem, degrees.",
              "Gira a fronde inteira em volta do caule, em graus."),
        shape("width", 1.0, 0.01, 10, "Width", "Largura", "Factor on the frond's width. A curve runs from base to tip.",
              "Fator na largura da fronde. Uma curva vai da base à ponta."),
        shape("curl", 0.0, -8, 8, "Curl", "Curvatura", "Rolls both halves up toward the top face, in turns. A curve runs "
              "from the middle to the edge.", "Enrola as duas metades para a face de cima, em voltas. Uma curva vai do "
              "meio à borda."),
        shape("hang", 0.0, -40, 40, "Hang", "Peso", "Pulls both halves to the ground as they leave the stem; negative "
              "lifts them. A curve runs from the middle to the edge.", "Puxa as duas metades para o chão conforme saem do "
              "caule; negativo levanta. Uma curva vai do meio à borda."),
        shape("cover_start", 0.0, -1, 1, "Covers from", "Cobre desde", "Where the frond starts on its stem; below 0, behind it.",
              "Onde a fronde começa no caule; abaixo de 0, antes dele.", False),
        shape("cover_end", 1.0, 0, 1, "Covers to", "Cobre até", "Where the frond ends on its stem.",
              "Onde a fronde termina no caule.", False),
        shape("mirror", 0.0, 0, 1, "Mirrored", "Espelhadas", "Share of the fronds drawn mirrored, for variety.",
              "Parte das frondes desenhadas espelhadas, para variar.", False),
        Param("steps", "int", 19, min=1, max=60, group="advanced", label=H("Steps", "Passos"),
              help=H("Straight pieces from the middle of the frond to its edge that curl and hang turn. Spine style only.",
                     "Pedaços retos do meio da fronde à borda que a curvatura e o peso viram. Só no estilo spine.")),
        Param("reach", "float", 0.0, min=0, max=10, group="advanced", label=H("Reach", "Alcance"),
              help=H("Distance from the middle over which curl and hang grow, in frond lengths; 0 = half the card's "
                     "width. Spine style only.", "Distância do meio em que a curvatura e o peso crescem, em comprimentos "
                     "da fronde; 0 = metade da largura do cartão. Só no estilo spine.")),
        Param("saved", "list", [], group="advanced", label=H("Only these stems", "Só estes caules"),
              help=H("Which of the chosen stems carry a frond, counted from 0; empty = all of them. Spine style only.",
                     "Quais dos caules escolhidos levam uma fronde, contados de 0; vazio = todos. Só no estilo spine.")),
        Param("saved_draws", "list", [], group="advanced", label=H("Saved draws", "Sorteios salvos"), help=DRAWS_HELP),
    ]


register(NodeSpec(
    type="fronds", category="foliage",
    label=H("Fronds", "Frondes"),
    help=H("Places paired leaflet cards along the selected stems (pairs) or one whole card per stem stretched and "
           "bent along it (spine), like a palm, fern or grass leaf.",
           "Coloca cartões de folíolos em pares ao longo dos caules escolhidos (pairs) ou um cartão inteiro por "
           "caule esticado e curvado ao longo dele (spine), como uma folha de palmeira, samambaia ou grama."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems that carry the fronds.", "Caules que levam as frondes.")),
            Port("foliage", "foliage", optional=True,
                 help=H("Existing leaf placements to keep and combine.",
                        "Posições de folhas existentes para manter e combinar."))],
    outputs=[Port("foliage", "foliage", help=H("Leaflet placements.", "Posições dos folíolos."))],
    params=[
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Grow on", "Nascer em"),
              help=H("Which stems carry fronds.", "Quais caules levam frondes.")),
        Param("style", "enum", "pairs", options=("pairs", "spine"), label=H("Style", "Estilo"),
              help=H("pairs = paired leaflet cards; spine = one whole card per selected stem, stretched along it "
                     "and bent with it (a palm or fern frond).",
                     "pairs = cartões de folíolos em pares; spine = um cartão inteiro por caule escolhido, "
                     "esticado ao longo dele e curvado com ele (uma fronde de palmeira ou samambaia).")),
        Param("source_node", "string", "", label=H("Source node", "Nó de origem"),
              help=H("Only use stems grown by this node id; empty = any.",
                     "Usa só caules crescidos por este nó; vazio = qualquer um.")),
        Param("pairs", "float", 12.0, min=0, max=200, varying=True, label=H("Pairs", "Pares"),
              help=H("Leaflet pairs per selected stem (0 = no leaflets); pairs style only.",
                     "Pares de folíolos por caule escolhido (0 = sem folíolos); só no estilo pairs.")),
        Param("range_start", "float", 0.08, min=0, max=0.99, label=H("Start", "Início"),
              help=H("Where the leaflets start on the stem (0 base, 1 tip).",
                     "Onde os folíolos começam no caule (0 base, 1 ponta).")),
        Param("range_end", "float", 1.0, min=0.01, max=1, label=H("End", "Fim"),
              help=H("Where the leaflets end on the stem (pairs style; spine always covers the whole stem).",
                     "Onde os folíolos terminam no caule (estilo pairs; spine sempre cobre o caule inteiro).")),
        Param("size", "float", {"value": 0.5, "variance": 0.08}, min=0.005, max=10, varying=True,
              label=H("Size", "Tamanho"),
              help=H("Pairs style: leaflet length (card height) in meters; spine style: multiplier of the stem "
                     "length (1 = the card spans the whole stem). A curve along the stem shapes the frond.",
                     "Estilo pairs: comprimento do folíolo (altura do cartão) em metros; estilo spine: múltiplo do "
                     "comprimento do caule (1 = o cartão cobre o caule inteiro). Uma curva ao longo do caule dá a "
                     "forma da fronde.")),
        Param("angle", "float", 60.0, min=0, max=120, varying=True, label=H("Angle", "Ângulo"),
              help=H("Degrees between each leaflet and the stem direction.",
                     "Graus entre cada folíolo e a direção do caule.")),
        Param("angle_jitter", "float", 8.0, min=0, max=45, label=H("Angle jitter", "Variação do ângulo"),
              help=H("Random extra degrees per leaflet.", "Graus extras aleatórios por folíolo.")),
        Param("droop", "float", 0.25, min=0, max=1, label=H("Droop", "Queda"),
              help=H("Bends each leaflet toward the ground.", "Curva cada folíolo em direção ao chão.")),
        Param("tip_leaf", "bool", False, label=H("Tip leaflet", "Folíolo na ponta"),
              help=H("Adds one leaflet card at the stem tip continuing forward.",
                     "Adiciona um folíolo na ponta do caule continuando para frente.")),
        Param("atlas_variants", "list", [1.0], label=H("Atlas variants", "Variantes do atlas"),
              help=H("Weight of each atlas region (one number per region of the leaf material).",
                     "Peso de cada região do atlas (um número por região do material da folha).")),
        *_blade_params(),
    ],
    evaluate=eval_fronds,
))


# ---- fins and decals ---------------------------------------------------------------------------------------------


def _join_foliage(existing, f_new: Foliage, skel: Skeleton) -> Foliage:
    """Concatenate new placements after existing foliage (kept when it shares the skeleton)."""
    if existing is None or existing.count == 0:
        return f_new
    skeleton = existing.skeleton if _same_skeleton(existing.skeleton, skel) else skel
    return Foliage(
        np.concatenate([existing.positions, f_new.positions], axis=0),
        np.concatenate([existing.xaxis, f_new.xaxis], axis=0),
        np.concatenate([existing.yaxis, f_new.yaxis], axis=0),
        np.concatenate([existing.zaxis, f_new.zaxis], axis=0),
        np.concatenate([existing.sizes, f_new.sizes], axis=0),
        np.concatenate([existing.variants.astype(int), f_new.variants], axis=0),
        np.concatenate([existing.stems.astype(int), f_new.stems], axis=0),
        np.concatenate([existing.phases, f_new.phases], axis=0),
        skeleton,
        None if existing.bend is None and f_new.bend is None else np.concatenate([existing.shape, f_new.shape]),
        pose.joined(existing.blade, f_new.blade) if existing.blade is not None and f_new.blade is not None else None)


def _variant_weights(p) -> np.ndarray:
    weights = np.asarray(p["atlas_variants"] or [1.0], float)
    if weights.size == 0:
        weights = np.array([1.0])
    weights = weights / weights.sum() if weights.sum() > 0 else np.array([1.0])
    return np.cumsum(weights)


def _ordered_range(p) -> tuple[float, float]:
    start, end = float(p["range_start"]), float(p["range_end"])
    if end < start:
        start, end = end, start
    return start, end


def eval_fins(ctx, inputs, p):
    skel: Skeleton = inputs.get("skeleton") or Skeleton()
    existing = inputs.get("foliage")
    sel = skel.select(p["select"]) if skel.stems else []
    cum = _variant_weights(p)
    rows = {k: [] for k in ("pos", "x", "y", "z", "size", "var", "stem", "phase")}
    count = int(p["count"])
    start, end = _ordered_range(p)
    angle = np.radians(float(p["angle"]))
    ca, sa = float(np.cos(angle)), float(np.sin(angle))
    for si in sel:
        s = skel.stems[si]
        if len(s.points) < 2 or count <= 0:
            continue
        srng = R.stream(ctx.seed, int(skel.numbers[si]))
        roll0 = float(srng.random()) * 2.0 * np.pi
        ts = np.clip(start + (end - start) * (np.arange(count) + 0.5) / count, 0.0, 1.0)
        T, N, B = transport_frames(s.points)
        pt_t = s.t_of_points()
        pos, tan, r = skel.table.sample(np.full(len(ts), si), ts)
        i = np.clip(np.searchsorted(pt_t, ts), 0, len(pt_t) - 1)
        nrm = units(N[i] - tan * dots(N[i], tan)[:, None])
        rolls = roll0 + np.arange(count) * GOLDEN_ANGLE
        out = np.cos(rolls)[:, None] * nrm + np.sin(rolls)[:, None] * np.cross(tan, nrm)
        size = np.empty(count)
        var_u = np.empty(count)
        phase = np.empty(count)
        for k in range(count):
            lrng = R.stream(ctx.seed, int(skel.numbers[si]), k)
            t = float(ts[k])
            size[k] = max(0.005, P.sample(p["size"], lrng, along_stem=t, along_parent=t))
            var_u[k] = lrng.random()
            phase[k] = lrng.random()
        y = units(tan)
        x0 = units(np.cross(y, out))
        z0 = out
        x = ca * x0 + sa * z0
        z = -sa * x0 + ca * z0
        rows["pos"].append(pos + out * (r * 0.95)[:, None])
        rows["x"].append(x)
        rows["y"].append(y)
        rows["z"].append(z)
        rows["size"].append(size)
        rows["var"].append(_pick(cum, var_u))
        rows["stem"].append(np.full(count, si))
        rows["phase"].append(phase)
    if not rows["pos"]:
        if existing is not None and existing.count > 0:
            return {"foliage": existing}
        if not skel.stems:
            ctx.warn("no stems to grow fins on")
        else:
            ctx.warn("no fins were placed (check select and count)")
        return {"foliage": empty_foliage(skel)}
    cat = {k: np.concatenate(v) for k, v in rows.items()}
    f_new = Foliage(cat["pos"], cat["x"], cat["y"], cat["z"], cat["size"], cat["var"].astype(int),
                    cat["stem"].astype(int), cat["phase"], skel)
    return {"foliage": _join_foliage(existing, f_new, skel)}


register(NodeSpec(
    type="fins", category="foliage",
    label=H("Fins", "Barbatanas"),
    help=H("Places flat fin cards along the selected stems, hugging and sticking out around them "
           "(palm trunks, frills).",
           "Coloca cartões planos em forma de barbatana ao longo dos caules escolhidos, abraçando e saindo em volta "
           "deles (troncos de palmeira, franjas)."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems that carry the fins.", "Caules que levam as barbatanas.")),
            Port("foliage", "foliage", optional=True,
                 help=H("Existing leaf placements to keep and combine.",
                        "Posições de folhas existentes para manter e combinar."))],
    outputs=[Port("foliage", "foliage", help=H("Fin placements.", "Posições das barbatanas."))],
    params=[
        Param("select", "enum", "level_0", options=SELECT_OPTIONS, label=H("Grow on", "Nascer em"),
              help=H("Which stems carry fins.", "Quais caules levam barbatanas.")),
        Param("count", "int", 12, min=1, max=500, label=H("Count", "Quantidade"),
              help=H("Fin cards per selected stem.", "Cartões de barbatana por caule escolhido.")),
        Param("range_start", "float", 0.05, min=0, max=1, label=H("Start", "Início"),
              help=H("Where the fins start on the stem (0 base, 1 tip).",
                     "Onde as barbatanas começam no caule (0 base, 1 ponta).")),
        Param("range_end", "float", 0.95, min=0, max=1, label=H("End", "Fim"),
              help=H("Where the fins end on the stem.", "Onde as barbatanas terminam no caule.")),
        Param("size", "float", 0.25, min=0.005, max=10, varying=True, label=H("Size", "Tamanho"),
              help=H("Card length (along the stem) in meters; a curve along the stem shapes it.",
                     "Comprimento do cartão (ao longo do caule) em metros; uma curva ao longo do caule dá a forma.")),
        Param("angle", "float", 45.0, min=0, max=180, label=H("Stick out angle", "Ângulo de saída"),
              help=H("Tilt of each fin out from the stem surface, degrees (0 = flat against the stem, 90 = "
                     "sticking straight out).",
                     "Inclinação de cada barbatana para fora da superfície do caule, em graus (0 = rente ao caule, "
                     "90 = saindo reto para fora).")),
        Param("atlas_variants", "list", [1.0], label=H("Atlas variants", "Variantes do atlas"),
              help=H("Weight of each atlas region (one number per region of the leaf material).",
                     "Peso de cada região do atlas (um número por região do material da folha).")),
    ],
    evaluate=eval_fins,
))


def eval_decals(ctx, inputs, p):
    skel: Skeleton = inputs.get("skeleton") or Skeleton()
    existing = inputs.get("foliage")
    sel = skel.select(p["select"]) if skel.stems else []
    cum = _variant_weights(p)
    rows = {k: [] for k in ("pos", "x", "y", "z", "size", "var", "stem", "phase")}
    count = int(p["count"])
    start, end = _ordered_range(p)
    tilt = np.radians(float(p["tilt"]))
    ca, sa = float(np.cos(tilt)), float(np.sin(tilt))
    for si in sel:
        s = skel.stems[si]
        if len(s.points) < 2 or count <= 0:
            continue
        T, N, B = transport_frames(s.points)
        pt_t = s.t_of_points()
        ts = np.empty(count)
        rolls = np.empty(count)
        size = np.empty(count)
        var_u = np.empty(count)
        phase = np.empty(count)
        for k in range(count):
            lrng = R.stream(ctx.seed, int(skel.numbers[si]), k)
            t = start + (end - start) * float(lrng.random())
            ts[k] = t
            rolls[k] = float(lrng.random()) * 2.0 * np.pi
            size[k] = max(0.005, P.sample(p["size"], lrng, along_stem=t, along_parent=t))
            var_u[k] = lrng.random()
            phase[k] = lrng.random()
        pos, tan, r = skel.table.sample(np.full(len(ts), si), ts)
        i = np.clip(np.searchsorted(pt_t, ts), 0, len(pt_t) - 1)
        nrm = units(N[i] - tan * dots(N[i], tan)[:, None])
        out = np.cos(rolls)[:, None] * nrm + np.sin(rolls)[:, None] * np.cross(tan, nrm)
        y0 = units(tan)
        z0 = out
        x0 = units(np.cross(y0, z0))
        rows["x"].append(ca * x0 + sa * y0)
        rows["y"].append(-sa * x0 + ca * y0)
        rows["z"].append(z0)
        rows["pos"].append(pos + out * r[:, None])
        rows["size"].append(size)
        rows["var"].append(_pick(cum, var_u))
        rows["stem"].append(np.full(count, si))
        rows["phase"].append(phase)
    if not rows["pos"]:
        if existing is not None and existing.count > 0:
            return {"foliage": existing}
        if not skel.stems:
            ctx.warn("no stems to grow decals on")
        else:
            ctx.warn("no decals were placed (check select and count)")
        return {"foliage": empty_foliage(skel)}
    cat = {k: np.concatenate(v) for k, v in rows.items()}
    f_new = Foliage(cat["pos"], cat["x"], cat["y"], cat["z"], cat["size"], cat["var"].astype(int),
                    cat["stem"].astype(int), cat["phase"], skel)
    return {"foliage": _join_foliage(existing, f_new, skel)}


register(NodeSpec(
    type="decals", category="foliage",
    label=H("Decals", "Decalques"),
    help=H("Places patch cards on the bark of the selected stems (moss, lichen, broken bark), tangent to the "
           "surface with their normal pointing outward.",
           "Coloca cartões de mancha na casca dos caules escolhidos (musgo, líquen, casca quebrada), tangentes à "
           "superfície e com a normal apontando para fora."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems that carry the decals.", "Caules que levam os decalques.")),
            Port("foliage", "foliage", optional=True,
                 help=H("Existing leaf placements to keep and combine.",
                        "Posições de folhas existentes para manter e combinar."))],
    outputs=[Port("foliage", "foliage", help=H("Decal placements.", "Posições dos decalques."))],
    params=[
        Param("select", "enum", "level_0", options=SELECT_OPTIONS, label=H("Grow on", "Nascer em"),
              help=H("Which stems carry decals.", "Quais caules levam decalques.")),
        Param("count", "int", 6, min=0, max=500, label=H("Count", "Quantidade"),
              help=H("Decal cards per selected stem.", "Cartões de decalque por caule escolhido.")),
        Param("range_start", "float", 0.05, min=0, max=1, label=H("Start", "Início"),
              help=H("Where the decals start on the stem (0 base, 1 tip).",
                     "Onde os decalques começam no caule (0 base, 1 ponta).")),
        Param("range_end", "float", 0.95, min=0, max=1, label=H("End", "Fim"),
              help=H("Where the decals end on the stem.", "Onde os decalques terminam no caule.")),
        Param("size", "float", 0.3, min=0.005, max=10, varying=True, label=H("Size", "Tamanho"),
              help=H("Card length in meters; a curve along the stem shapes it.",
                     "Comprimento do cartão em metros; uma curva ao longo do caule dá a forma.")),
        Param("tilt", "float", 0.0, min=-45, max=45, label=H("Tilt", "Inclinação"),
              help=H("Turns each decal card in the stem's tangent plane, degrees.",
                     "Gira cada cartão de decalque no plano tangente ao caule, em graus.")),
        Param("atlas_variants", "list", [1.0], label=H("Atlas variants", "Variantes do atlas"),
              help=H("Weight of each atlas region (one number per region of the leaf material).",
                     "Peso de cada região do atlas (um número por região do material da folha).")),
    ],
    evaluate=eval_decals,
))
