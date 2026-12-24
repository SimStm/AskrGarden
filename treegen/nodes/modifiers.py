"""Skeleton modifiers: bend, prune, radius rule (pipe model), wobble.

``radius_rule`` rebuilds radii with the pipe model (Shinozaki, Yoda, Hozumi & Kira, "A quantitative analysis of plant
form - the pipe model theory", 1964): at every point, radius^e = tip^e + sum of radius^e of the children that start
above it. The exponent is 2 in da Vinci's rule; 2-3 is used in practice (no single measured value).
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .. import params as P
from .. import rng as R
from ..skeleton import UP, Skeleton, Stem, any_perpendicular, cross3, normalize, rotate, smooth_noise, transport_frames
from ..spine import KINDS, Force, bent
from .base import H, NodeSpec, Param, Port, register
from .generators import SELECT_OPTIONS, _grow_line, _skel, _taper

DIRECTIONS = ("gravity", "up", "sun", "custom")


def _dir(p) -> np.ndarray:
    return {"gravity": -UP, "up": UP, "sun": normalize(np.array([0.3, 1.0, 0.2])),
            "custom": normalize(np.asarray(p.get("custom_direction", [0, 1, 0]), float))}[p["direction"]]


def eval_bend(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    target = _dir(p)
    stems = list(skel.stems)
    for i in skel.select(p["select"]):
        s = stems[i]
        if s.drawn:
            continue
        pts = s.points
        seg = np.diff(pts, axis=0)
        lens = np.linalg.norm(seg, axis=1)
        t = s.t_of_points()
        out = [pts[0]]
        for k in range(len(seg)):
            d = normalize(seg[k])
            strength = np.radians(P.along_stem_array(p["strength"], np.array([t[k + 1]]))[0])
            axis = np.cross(d, target)
            sn = np.linalg.norm(axis)
            if sn > 1e-6 and strength != 0:
                ang = np.arccos(np.clip(np.dot(d, target), -1, 1))
                a = float(np.clip(strength * t[k + 1], -ang, ang))
                d = normalize(rotate(d, axis / sn, a))
            out.append(out[-1] + d * lens[k])
        stems[i] = replace(s, points=np.array(out))
    return {"skeleton": Skeleton(tuple(stems)).reattach(skel)}


register(NodeSpec(
    type="bend", category="modifiers",
    label=H("Bend", "Curvar"),
    help=H("Bends the selected stems toward a direction, more toward their tips.",
           "Curva os caules escolhidos em direção a uma direção, mais nas pontas."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems to bend.", "Caules a curvar."))],
    outputs=[Port("skeleton", "skeleton", help=H("Bent stems.", "Caules curvados."))],
    params=[
        Param("direction", "enum", "gravity", options=DIRECTIONS, label=H("Toward", "Em direção a"),
              help=H("gravity (down), up, sun (up and slightly sideways) or a custom vector.",
                     "gravity (para baixo), up (para cima), sun (para cima e um pouco de lado) ou um vetor próprio.")),
        Param("custom_direction", "vec3", [1.0, 0.0, 0.0], label=H("Custom direction", "Direção própria"),
              help=H("Used when Toward is custom.", "Usado quando a direção é custom.")),
        Param("strength", "float", 20.0, min=-180, max=180, varying=True, label=H("Strength", "Força"),
              help=H("Bend angle at the tip, degrees; a curve along the stem shapes it.",
                     "Ângulo de curvatura na ponta, em graus; uma curva ao longo do caule dá a forma.")),
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Stems", "Caules"),
              help=H("Which stems bend.", "Quais caules curvam.")),
    ],
    evaluate=eval_bend,
))


def eval_force(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    axis = np.asarray(p["direction"], float)
    if np.linalg.norm(axis) < 1e-9:
        ctx.warn("the direction has no length; up is used")
        axis = UP.copy()
    stems = list(skel.stems)
    groups: dict[int, list] = {}
    for i in skel.select(p["select"]):
        if (not p["source_node"] or stems[i].node == p["source_node"]) and len(stems[i].points) > 1 \
                and not stems[i].drawn:
            groups.setdefault(len(stems[i].points), []).append(i)
    for size, ids in groups.items():
        t = np.arange(size - 1) / (size - 1)
        pull = np.stack([P.along_stem_array(p["strength"], t, stems[i].parent_t) for i in ids]) / (size - 1)
        force = Force(p["kind"], pull, np.asarray(p["position"], float), normalize(axis))
        for i, pts in zip(ids, bent(np.stack([stems[i].points for i in ids]), [force])):
            stems[i] = replace(stems[i], points=pts)
    return {"skeleton": Skeleton(tuple(stems)).reattach(skel)}


register(NodeSpec(
    type="force", category="modifiers",
    label=H("Force", "Força"),
    help=H("Something outside the tree that pulls on the selected stems as they grow, step by step. Chain several for a "
           "more complex shape.",
           "Algo fora da árvore que puxa os caules escolhidos enquanto crescem, passo a passo. Encadeie vários para uma "
           "forma mais complexa."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems to pull on.", "Caules a puxar."))],
    outputs=[Port("skeleton", "skeleton", help=H("The stems after the pull.", "Os caules depois da força."))],
    params=[
        Param("kind", "enum", "direction", options=KINDS, label=H("Kind", "Tipo"),
              help=H("direction = along the arrow; magnet = to a point; planar = flat, square to the arrow; gnarl = round "
                     "the arrow; curl = rolls each stem over its own top face.",
                     "direction = ao longo da seta; magnet = até um ponto; planar = achata, perpendicular à seta; gnarl = "
                     "em volta da seta; curl = enrola cada caule sobre a própria face de cima.")),
        Param("strength", "float", 1.0, min=-20, max=20, varying=True, label=H("Strength", "Força"),
              help=H("Pull over the whole stem; 1 is a clear bend, negative pushes away. A curve along the stem or the "
                     "parent shapes it.",
                     "Puxão no caule inteiro; 1 já curva bem, negativo empurra. Uma curva ao longo do caule ou do pai dá "
                     "a forma.")),
        Param("direction", "vec3", [0.0, 1.0, 0.0], label=H("Direction", "Direção"),
              help=H("The arrow used by direction, planar and gnarl.", "A seta usada por direction, planar e gnarl.")),
        Param("position", "vec3", [0.0, 5.0, 0.0], label=H("Position", "Posição"),
              help=H("The point used by magnet, meters.", "O ponto usado por magnet, em metros.")),
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Stems", "Caules"),
              help=H("Which stems are pulled; what grows on them moves along.",
                     "Quais caules são puxados; o que cresce neles acompanha.")),
        Param("source_node", "string", "", label=H("Source node", "Nó de origem"),
              help=H("Only stems made by this node id; empty = any.", "Só caules criados por este nó; vazio = qualquer um.")),
    ],
    evaluate=eval_force,
))


def eval_prune(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    vol = inputs.get("keep_inside")
    selected = set(skel.select(p["select"]))
    rng = R.stream(ctx.seed)
    apart = skel.numbers >= 1 << 30  # drawn by hand, with what grows on it: never left to chance
    rolls = np.ones(len(skel.stems))
    rolls[~apart] = rng.random(int((~apart).sum()))
    drop = np.zeros(len(skel.stems), bool)
    for i, s in enumerate(skel.stems):
        if s.parent >= 0 and drop[s.parent]:
            drop[i] = True
            continue
        if i not in selected:
            continue
        if s.level > p["max_level"]:
            drop[i] = True
        elif s.radii[0] < p["min_radius"]:
            drop[i] = True
        elif s.level > 0 and rolls[i] < p["knockout"]:
            drop[i] = True
        elif vol is not None and s.level > 0:
            inside = vol.contains(s.points).mean()
            if inside < p["inside_fraction"]:
                drop[i] = True
    new_index = np.cumsum(~drop) - 1
    stems = []
    for i, s in enumerate(skel.stems):
        if drop[i]:
            continue
        stems.append(replace(s, parent=int(new_index[s.parent]) if s.parent >= 0 else -1))
    return {"skeleton": Skeleton(tuple(stems))}


register(NodeSpec(
    type="prune", category="modifiers",
    label=H("Prune", "Podar"),
    help=H("Removes stems (and everything growing on them) by level, thinness, chance or a volume.",
           "Remove caules (e tudo que cresce neles) por nível, espessura, sorte ou volume."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems to prune.", "Caules a podar.")),
            Port("keep_inside", "volume", optional=True,
                 help=H("Optional: stems mostly outside it are removed.",
                        "Opcional: caules quase todos fora dele são removidos."))],
    outputs=[Port("skeleton", "skeleton", help=H("What is left.", "O que sobrou."))],
    params=[
        Param("select", "enum", "all", options=SELECT_OPTIONS, label=H("Stems", "Caules"),
              help=H("Which stems may be removed.", "Quais caules podem ser removidos.")),
        Param("min_radius", "float", 0.0, min=0, max=1, label=H("Min radius", "Raio mínimo"),
              help=H("Remove stems thinner than this at the base, meters.",
                     "Remove caules mais finos que isso na base, em metros.")),
        Param("max_level", "int", 10, min=0, max=10, label=H("Max level", "Nível máximo"),
              help=H("Remove stems deeper than this level (0 = trunk).",
                     "Remove caules mais profundos que esse nível (0 = tronco).")),
        Param("knockout", "float", 0.0, min=0, max=1, label=H("Knock out", "Remover ao acaso"),
              help=H("Fraction of stems removed at random.", "Fração de caules removidos ao acaso.")),
        Param("inside_fraction", "float", 0.5, min=0, max=1, label=H("Inside fraction", "Fração dentro"),
              help=H("With a volume: keep a stem when at least this fraction of its points is inside.",
                     "Com volume: mantém o caule quando pelo menos essa fração dos pontos está dentro.")),
    ],
    evaluate=eval_prune,
))


def pipe_radii(skel: Skeleton, exponent: float, min_tip: float, keep_tips: bool = True) -> Skeleton:
    kids = skel.children()
    stems = list(skel.stems)
    for i in range(len(stems) - 1, -1, -1):
        s = stems[i]
        t = s.t_of_points()
        tip = max(min_tip, float(s.radii[-1]) / s.gain) if keep_tips else min_tip
        acc = np.full(len(t), tip ** exponent)
        for c in kids[i]:
            cs = stems[c]
            acc += np.where(t <= cs.parent_t + 1e-9, cs.radii[0] ** exponent, 0.0)
        stems[i] = replace(s, radii=acc ** (1.0 / exponent))
    return Skeleton(tuple(replace(s, radii=s.radii * s.gain) if s.gain != 1.0 else s for s in stems))


def eval_radius_rule(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    out = skel if p["method"] == "keep" else pipe_radii(skel, float(p["exponent"]), float(p["min_tip_radius"]))
    stems = []
    for s in out.stems:
        t = s.t_of_points()
        r = s.radii * P.along_stem_array(p["taper"], t)
        if s.parent < 0 and p["flare"] > 0:
            h = s.points[:, 1] - s.points[0, 1]
            r = r * (1 + p["flare"] * np.clip(1 - h / max(p["flare_height"], 1e-3), 0, 1) ** 2)
        stems.append(replace(s, radii=r * p["scale"]))
    return {"skeleton": Skeleton(tuple(stems))}


register(NodeSpec(
    type="radius_rule", category="modifiers",
    label=H("Radius rule", "Regra do raio"),
    help=H("Rebuilds every radius from the tips down with the pipe model, so parents are as thick as their children need.",
           "Recalcula todos os raios das pontas para a base com o modelo de tubos, para o pai ter a grossura que os filhos pedem."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems.", "Caules."))],
    outputs=[Port("skeleton", "skeleton", help=H("Stems with new radii.", "Caules com raios novos."))],
    params=[
        Param("method", "enum", "pipe", options=("pipe", "keep"), label=H("Method", "Método"),
              help=H("pipe = thickness from the children; keep = the thickness each generator gave.",
                     "pipe = grossura pelos filhos; keep = a grossura que cada gerador deu.")),
        Param("exponent", "float", 2.3, min=1.5, max=3.5, label=H("Exponent", "Expoente"),
              help=H("2 = da Vinci's rule; 2-3 in practice. Higher makes parents thinner.",
                     "2 = regra de da Vinci; 2-3 na prática. Maior deixa os pais mais finos.")),
        Param("min_tip_radius", "float", 0.004, min=0.0005, max=0.2, label=H("Min tip radius", "Raio mínimo da ponta"),
              help=H("Smallest radius at any tip, meters.", "Menor raio em qualquer ponta, em metros.")),
        Param("taper", "float", 1.0, min=0.05, max=4, varying=True, label=H("Taper", "Afinamento"),
              help=H("Multiplier along each stem (use a curve over along_stem).",
                     "Multiplicador ao longo de cada caule (use uma curva em along_stem).")),
        Param("flare", "float", 0.0, min=0, max=4, label=H("Root flare", "Alargamento da raiz"),
              help=H("Extra radius at the base of trunk stems.", "Raio extra na base dos troncos.")),
        Param("flare_height", "float", 0.6, min=0.01, max=10, label=H("Flare height", "Altura do alargamento"),
              help=H("Height over which the flare fades, meters.", "Altura em que o alargamento some, em metros.")),
        Param("scale", "float", 1.0, min=0.05, max=10, label=H("Scale", "Escala"),
              help=H("Multiplies every radius at the end.", "Multiplica todos os raios no fim.")),
    ],
    evaluate=eval_radius_rule,
))


def eval_wobble(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    stems = list(skel.stems)
    for i in skel.select(p["select"]):
        s = stems[i]
        if s.drawn:
            continue
        srng = R.stream(ctx.seed, int(skel.numbers[i]))
        T, N, B = transport_frames(s.points)
        t = s.t_of_points()
        L = s.length
        a = p["amount"] * L * np.sin(np.pi * np.clip(t, 0, 1) * 0.5)  # 0 at the base so children stay attached
        off = (smooth_noise(srng, t, p["frequency"] * L)[:, None] * N + smooth_noise(srng, t, p["frequency"] * L)[:, None] * B)
        stems[i] = replace(s, points=s.points + off * a[:, None])
    return {"skeleton": Skeleton(tuple(stems)).reattach(skel)}


register(NodeSpec(
    type="wobble", category="modifiers",
    label=H("Wobble", "Ondular"),
    help=H("Adds smooth random waves along the selected stems.", "Adiciona ondas suaves e aleatórias aos caules escolhidos."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems.", "Caules."))],
    outputs=[Port("skeleton", "skeleton", help=H("Wobbled stems.", "Caules ondulados."))],
    params=[
        Param("amount", "float", 0.03, min=0, max=0.5, label=H("Amount", "Quantidade"),
              help=H("Sideways offset as a fraction of stem length.", "Deslocamento lateral como fração do comprimento.")),
        Param("frequency", "float", 0.5, min=0, max=10, label=H("Frequency", "Frequência"),
              help=H("Waves per meter.", "Ondas por metro.")),
        Param("select", "enum", "all", options=SELECT_OPTIONS, label=H("Stems", "Caules"),
              help=H("Which stems wobble.", "Quais caules ondulam.")),
    ],
    evaluate=eval_wobble,
))


# ---- age (growth) --------------------------------------------------------------------------------------------------

def aged(skel: Skeleton, age: float, height_first: float, thickness: float, crown_rises: float) -> Skeleton:
    """The same tree earlier in its life. A stem gets its length in ``height_first`` of the life it has left when it is born, and
    each stretch of it thickens from the moment it is made: the newest wood, at the tip, is the thinnest. With
    ``crown_rises`` 0 a branch waits for its parent to reach the place where it starts and stays there; with 1 it is there
    from the start and climbs with the parent. Stems keep their number, so what is random about them stays too."""
    if age >= 1 or not skel.stems:
        return skel
    stays = 1 - crown_rises
    stems, born, lasts, longs = [], [], [], []

    def lived(at):
        return np.clip((age - at) / np.maximum(1 - at, 1e-9), 0, 1)

    for s in skel.stems:
        up = s.parent
        b = 0.0 if up < 0 else born[up] + stays * s.parent_t * lasts[up]
        life = (1 - b) * height_first
        long = min(max(age - b, 0.0) / max(life, 1e-9), 1.0)
        born.append(b)
        lasts.append(life)
        longs.append(long)
        if long <= 0.02 or (up >= 0 and stems[up].hidden):
            stems.append(replace(s, hidden=True))
            continue
        young = _cut_stem(s, long)[0]
        t = young.t_of_points()
        radii = (np.interp(t * (long * stays + crown_rises), s.t_of_points(), s.radii)
                 * lived(b + stays * t * long * life) ** thickness)
        points, at = young.points, s.parent_t
        if up >= 0:
            at = stays * min(at / longs[up], 1.0) + crown_rises * at
            points = points + stems[up].sample(at)[0] - skel.stems[up].sample(s.parent_t)[0]
        stems.append(replace(young, points=points, radii=radii, parent_t=at))
    return Skeleton(tuple(stems))


def eval_age(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    return {"skeleton": aged(skel, float(p["age"]), float(p["height_first"]), float(p["thickness"]),
                             float(p["crown_rises"]))}


register(NodeSpec(
    type="age", category="modifiers",
    label=H("Age", "Idade"),
    help=H("The same tree when it was younger: shorter and thinner, without the branches that were not born yet. Put it after the "
           "last branches and before the leaves.",
           "A mesma árvore quando era mais nova: mais baixa e fina, sem os galhos que ainda não nasceram. Coloque depois dos "
           "últimos galhos e antes das folhas."),
    inputs=[Port("skeleton", "skeleton", help=H("The grown tree.", "A árvore adulta."))],
    outputs=[Port("skeleton", "skeleton", help=H("The tree at that age.", "A árvore nessa idade."))],
    params=[
        Param("age", "float", 0.5, min=0.02, max=1, label=H("Age", "Idade"),
              help=H("0 = just sprouted, 1 = as the other nodes made it.",
                     "0 = acabou de brotar, 1 = como os outros nodes a fizeram.")),
        Param("height_first", "float", 0.6, min=0.1, max=1, label=H("Height first", "Altura primeiro"),
              help=H("Part of its life a stem takes to get its full length; after it, only the thickness grows.",
                     "Parte da vida que um caule leva para ter o comprimento final; depois disso só engrossa.")),
        Param("thickness", "float", 1.0, min=0.2, max=3, label=H("Thickness", "Grossura"),
              help=H("How late stems thicken: above 1 a young tree is more slender.",
                     "Quão tarde os caules engrossam: acima de 1, a árvore nova é mais esguia.")),
        Param("crown_rises", "float", 0.8, min=0, max=1, label=H("Crown rises", "Copa sobe"),
              help=H("0 = branches appear where they will stay, 1 = they are there from the start and climb with the trunk.",
                     "0 = os galhos nascem onde vão ficar, 1 = existem desde o começo e sobem com o tronco.")),
    ],
    evaluate=eval_age,
))


# ---- stem fork (decurrent / co-dominant leader split) ------------------------------------------------------------


def _cut_stem(stem: Stem, at: float) -> tuple[Stem, float]:
    """Truncate ``stem`` at fractional arc length ``at``; returns the cut stem and the removed length."""
    arc = stem.arc()
    total = float(arc[-1])
    if total <= 0 or len(stem.points) < 2:
        return stem, 0.0
    cut_len = min(max(float(at) * total, 0.0), total)
    j = int(np.searchsorted(arc, cut_len, side="right") - 1)
    j = max(0, min(j, len(arc) - 2))
    span = float(arc[j + 1] - arc[j])
    f = 0.0 if span <= 0 else min(max((cut_len - float(arc[j])) / span, 0.0), 1.0)
    p_cut = stem.points[j] * (1 - f) + stem.points[j + 1] * f
    r_cut = float(stem.radii[j] * (1 - f) + stem.radii[j + 1] * f)
    pts = [stem.points[k] for k in range(j + 1)]
    rad = [float(stem.radii[k]) for k in range(j + 1)]
    if f > 1e-12 or len(pts) < 2:
        pts.append(p_cut)
        rad.append(r_cut)
    return replace(stem, points=np.array(pts), radii=np.array(rad)), total - cut_len


def eval_stem_fork(ctx, inputs, p):
    skel = _skel(inputs.get("skeleton"))
    if not skel.stems:
        ctx.warn("no stems to fork: connect a skeleton")
        return {"skeleton": skel}
    sel = skel.select(p["select"])
    if not sel:
        ctx.warn("no stems match the selection")
        return {"skeleton": skel}
    at = float(p["at"])
    truncated = list(skel.stems)
    removed: dict[int, float] = {}
    for si in sel:
        cut, rest = _cut_stem(skel.stems[si], at)
        truncated[si] = cut
        removed[si] = rest
    base = Skeleton(tuple(truncated)).reattach(skel)
    stems = list(base.stems)

    count = int(p["count"])
    exponent = float(p["radius_exponent"])
    pipe_factor = count ** (-1.0 / exponent)
    angle = np.radians(float(p["angle"]))
    twist = np.radians(float(p["twist"]))
    decay = float(p["decay"])
    segments = int(p["segments"])
    length_ratio = float(p["length_ratio"])
    tip_ratio = float(p["tip_radius_ratio"])
    wobble = float(p["wobble"])
    wobble_freq = float(p["wobble_frequency"])
    up_bend = float(p["up_bend"])
    gravity = float(p["gravity"])

    def spawn(parent_index: int, parent_stem: Stem, length: float, depth: int, stem_key: int,
              ordinal: int) -> list[tuple[int, float]]:
        pos, tan, _ = parent_stem.sample(1.0)
        base_r = float(parent_stem.radii[-1]) * pipe_factor
        nvec = any_perpendicular(tan)
        bvec = normalize(cross3(tan, nvec))
        out_children: list[tuple[int, float]] = []
        for k in range(count):
            keys = (stem_key, depth, ordinal, k)
            srng = R.stream(ctx.seed, *keys)
            roll = 2 * np.pi * k / count + depth * twist + float(srng.uniform(-1.0, 1.0)) * 0.06
            out = np.cos(roll) * nvec + np.sin(roll) * bvec
            direction = normalize(np.cos(angle) * tan + np.sin(angle) * out)
            pts = _grow_line(pos, direction, length, segments, srng, wobble, wobble_freq, up_bend, gravity)
            radii = _taper(len(pts), base_r, tip_ratio)
            stems.append(Stem(pts, radii, parent_index, parent_stem.level + 1, 1.0, R.sub_seed(ctx.seed, *keys),
                              ctx.node_id, k))
            out_children.append((len(stems) - 1, length))
        return out_children

    repeat = int(p["repeat"])
    for si in sel:
        trunc = stems[si]
        limb_len = max(0.05, removed[si] * length_ratio)
        level_parents = spawn(si, trunc, limb_len, 0, si, 0)
        for depth in range(1, repeat + 1):
            next_parents: list[tuple[int, float]] = []
            for ordinal, (pidx, plen) in enumerate(level_parents):
                cut_limb, _ = _cut_stem(stems[pidx], at)
                stems[pidx] = cut_limb
                child_len = max(0.05, plen * decay)
                next_parents.extend(spawn(pidx, cut_limb, child_len, depth, si, ordinal))
            level_parents = next_parents
    return {"skeleton": Skeleton(tuple(stems))}


register(NodeSpec(
    type="stem_fork", category="modifiers",
    label=H("Stem fork", "Bifurcação do caule"),
    help=H("Cuts the selected stems and splits each into several co-dominant limbs that start with continuous "
           "thickness (oaks, figs, acacias, mango).",
           "Corta os caules escolhidos e divide cada um em vários ramos principais de mesma força, que começam com "
           "grossura contínua (carvalhos, figueiras, acácias, mangueira)."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems to fork.", "Caules a bifurcar."))],
    outputs=[Port("skeleton", "skeleton",
                  help=H("Truncated stems plus the new limbs.", "Caules cortados mais os ramos novos."))],
    params=[
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Fork", "Bifurcar"),
              help=H("Which stems are cut and split.", "Quais caules são cortados e divididos.")),
        Param("at", "float", 0.65, min=0.05, max=0.99, label=H("Fork height", "Altura da bifurcação"),
              help=H("Where along each selected stem it forks (0 base, 1 tip).",
                     "Onde cada caule escolhido bifurca (0 base, 1 ponta).")),
        Param("count", "int", 3, min=2, max=8, label=H("Limbs", "Ramos"),
              help=H("Co-dominant limbs per fork.", "Ramos principais por bifurcação.")),
        Param("angle", "float", 32.0, min=0, max=85, label=H("Spread angle", "Ângulo de abertura"),
              help=H("Degrees each limb spreads from the parent direction.",
                     "Graus que cada ramo se abre a partir da direção do pai.")),
        Param("length_ratio", "float", 0.9, min=0.1, max=1.5, label=H("Length ratio", "Proporção do comprimento"),
              help=H("Limb length as a fraction of the removed upper part.",
                     "Comprimento do ramo como fração da parte de cima removida.")),
        Param("decay", "float", 0.75, min=0.2, max=1.0, label=H("Repeat decay", "Decaimento da repetição"),
              help=H("Length multiplier for each repeated fork level.",
                     "Multiplicador de comprimento para cada nível de bifurcação repetida.")),
        Param("repeat", "int", 0, min=0, max=3, label=H("Repeat forks", "Repetir bifurcações"),
              help=H("Extra fork levels on the new limbs.", "Níveis extras de bifurcação nos ramos novos.")),
        Param("radius_exponent", "float", 2.3, min=1.5, max=3.5, label=H("Pipe exponent", "Expoente do tubo"),
              help=H("Pipe-model exponent: each limb starts with radius = parent radius at the cut times "
                     "count^(-1/exponent), so parent^e = sum of limb^e.",
                     "Expoente do modelo de tubos: cada ramo começa com raio = raio do pai no corte vezes "
                     "count^(-1/expoente), então pai^e = soma dos ramos^e.")),
        Param("tip_radius_ratio", "float", 0.15, min=0, max=1, label=H("Tip radius", "Raio da ponta"),
              help=H("Limb tip radius as a fraction of its base radius.",
                     "Raio da ponta do ramo como fração do raio da base.")),
        Param("up_bend", "float", 12.0, min=-90, max=90, label=H("Bend up", "Curvar para cima"),
              help=H("Total bend toward the sky along each limb, degrees.",
                     "Curvatura total em direção ao céu ao longo de cada ramo, em graus.")),
        Param("gravity", "float", 8.0, min=0, max=180, label=H("Gravity", "Gravidade"),
              help=H("Total bend toward the ground along each limb, degrees.",
                     "Curvatura total em direção ao chão ao longo de cada ramo, em graus.")),
        Param("twist", "float", 30.0, min=0, max=360, label=H("Twist", "Torção"),
              help=H("Degrees the ring of limbs is rotated at each repeated fork.",
                     "Graus de rotação do anel de ramos em cada bifurcação repetida.")),
        Param("wobble", "float", 0.08, min=0, max=1, label=H("Wobble", "Ondulação"),
              help=H("How much the limbs wander sideways.", "Quanto os ramos ondulam para os lados.")),
        Param("wobble_frequency", "float", 0.8, min=0, max=10, label=H("Wobble frequency", "Frequência da ondulação"),
              help=H("Wobble waves per meter.", "Ondas de ondulação por metro.")),
        Param("segments", "int", 6, min=1, max=60, label=H("Segments", "Segmentos"),
              help=H("Points along each limb.", "Pontos ao longo de cada ramo.")),
    ],
    evaluate=eval_stem_fork,
))
