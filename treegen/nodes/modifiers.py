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
from ..skeleton import UP, Skeleton, normalize, rotate, smooth_noise, transport_frames
from .base import H, NodeSpec, Param, Port, register
from .generators import SELECT_OPTIONS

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


def eval_prune(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    vol = inputs.get("keep_inside")
    selected = set(skel.select(p["select"]))
    rng = R.stream(ctx.seed)
    rolls = rng.random(len(skel.stems))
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
        tip = max(min_tip, float(s.radii[-1])) if keep_tips else min_tip
        acc = np.full(len(t), tip ** exponent)
        for c in kids[i]:
            cs = stems[c]
            acc += np.where(t <= cs.parent_t + 1e-9, cs.radii[0] ** exponent, 0.0)
        stems[i] = replace(s, radii=acc ** (1.0 / exponent))
    return Skeleton(tuple(stems))


def eval_radius_rule(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    out = pipe_radii(skel, float(p["exponent"]), float(p["min_tip_radius"]))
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
        srng = R.stream(ctx.seed, i)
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
