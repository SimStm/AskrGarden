"""Skeleton generators: trunk, branches, space colonization, volume shapes.

``branches`` follows the level-by-level idea of Weber & Penn, "Creation and Rendering of Realistic Trees" (SIGGRAPH
1995): each level of stems grows on the stems of the level before, with placement, angle and length rules that may
vary along the parent. ``space_colonization`` implements Runions, Lane & Prusinkiewicz, "Modeling Trees with a Space
Colonization Algorithm" (Eurographics NPH 2007); its radii follow the pipe model (Shinozaki et al. 1964) with a
user exponent.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from .. import params as P
from .. import rng as R
from ..skeleton import UP, Skeleton, Stem, cross3, normalize, rotate, smooth_noise, transport_frames, unit
from .base import H, NodeSpec, Param, Port, register

GOLDEN_ANGLE = np.pi * (3 - np.sqrt(5))  # 137.5 degrees
SELECT_OPTIONS = ("newest_level", "all", "not_trunk", "level_0", "level_1", "level_2", "level_3", "level_4")
PLACEMENTS = ("spiral", "alternate", "opposite", "whorled", "random")


def _skel(x) -> Skeleton:
    return x if isinstance(x, Skeleton) else Skeleton()


# ---- trunk -------------------------------------------------------------------------------------------------------


def _grow_line(start: np.ndarray, direction: np.ndarray, length: float, segments: int, rng: np.random.Generator,
               wobble: float, wobble_freq: float, up_bend: float = 0.0, gravity: float = 0.0) -> np.ndarray:
    """Points of a stem grown from ``start``: bends toward up/down and smooth wobble, segment length kept."""
    segments = max(1, int(segments))
    step = length / segments
    d = normalize(direction)
    side = normalize(np.cross(d, UP)) if abs(d[1]) < 0.999 else np.array([1.0, 0.0, 0.0])
    side2 = np.cross(d, side)
    t = np.linspace(0, 1, segments + 1)
    n1 = smooth_noise(rng, t, wobble_freq * max(length, 0.01))
    n2 = smooth_noise(rng, t, wobble_freq * max(length, 0.01))
    pts = [np.asarray(start, dtype=float)]
    bend_step = np.radians(up_bend - gravity) / segments
    for k in range(segments):
        if bend_step != 0:
            axis = cross3(d, UP)
            s = float(np.sqrt(axis @ axis))
            if s > 1e-6:
                angle_to_up = np.arccos(np.clip(d[1], -1, 1))
                a = bend_step
                if a > 0:
                    a = min(a, angle_to_up)
                else:
                    a = max(a, -(np.pi - angle_to_up))
                d = unit(rotate(d, axis / s, a))
        wob = d + wobble * (n1[k + 1] * side + n2[k + 1] * side2)
        pts.append(pts[-1] + unit(wob) * step)
    return np.array(pts)


def _taper(n: int, base_r: float, tip_ratio: float, t: np.ndarray | None = None) -> np.ndarray:
    t = np.linspace(0, 1, n) if t is None else t
    return base_r * (1 - t * (1 - tip_ratio))


def eval_trunk(ctx, inputs, p):
    rng = R.stream(ctx.seed)
    count = int(p["count"])
    stems: list[Stem] = []
    for i in range(count):
        srng = R.stream(ctx.seed, i)
        length = max(0.05, P.sample(p["length"], srng))
        base_r = max(0.002, P.sample(p["base_radius"], srng))
        lean = np.radians(P.sample(p["lean_angle"], srng))
        heading = np.radians(p["lean_direction"]) + (2 * np.pi * i / count if count > 1 else 0.0)
        if count > 1:
            lean += np.radians(p["spread_angle"])
        direction = np.array([np.sin(lean) * np.cos(heading), np.cos(lean), np.sin(lean) * np.sin(heading)])
        offset = np.array([np.cos(heading), 0, np.sin(heading)]) * (p["spread"] if count > 1 else 0.0)
        pts = _grow_line(offset, direction, length, p["segments"], srng, p["wobble"], p["wobble_frequency"])
        t = np.linspace(0, 1, len(pts))
        radii = _taper(len(pts), base_r, p["tip_radius_ratio"], t)
        h = pts[:, 1] - pts[0, 1]
        fh = max(p["flare_height"], 1e-3)
        radii = radii * (1 + p["flare"] * np.clip(1 - h / fh, 0, 1) ** 2)
        stems.append(Stem(pts, radii, -1, 0, 0.0, R.sub_seed(ctx.seed, i), ctx.node_id))
    del rng
    return {"skeleton": Skeleton(tuple(stems))}


register(NodeSpec(
    type="trunk", category="generators",
    label=H("Trunk", "Tronco"),
    help=H("Grows the stems that come out of the ground (one trunk or several).",
           "Cria os caules que saem do chão (um tronco ou vários)."),
    inputs=[],
    outputs=[Port("skeleton", "skeleton", help=H("The trunk stems.", "Os caules do tronco."))],
    params=[
        Param("count", "int", 1, min=1, max=12, label=H("Stems", "Caules"),
              help=H("How many stems grow from the ground.", "Quantos caules saem do chão.")),
        Param("length", "float", 8.0, min=0.1, max=80, varying=True, label=H("Height", "Altura"),
              help=H("Length of each trunk stem in meters.", "Comprimento de cada caule em metros.")),
        Param("base_radius", "float", 0.25, min=0.005, max=4, varying=True, label=H("Base radius", "Raio da base"),
              help=H("Radius at the ground, in meters.", "Raio junto ao chão, em metros.")),
        Param("tip_radius_ratio", "float", 0.15, min=0.0, max=1, label=H("Tip radius", "Raio da ponta"),
              help=H("Radius at the top as a fraction of the base radius.",
                     "Raio no topo como fração do raio da base.")),
        Param("segments", "int", 16, min=2, max=200, label=H("Segments", "Segmentos"),
              help=H("Points along the stem; more follow curves better.",
                     "Pontos ao longo do caule; mais pontos seguem melhor as curvas.")),
        Param("lean_angle", "float", 0.0, min=0, max=80, varying=True, label=H("Lean", "Inclinação"),
              help=H("Lean from vertical, in degrees.", "Inclinação em relação à vertical, em graus.")),
        Param("lean_direction", "float", 0.0, min=-360, max=360, label=H("Lean direction", "Direção da inclinação"),
              help=H("Compass direction of the lean, in degrees.", "Direção da inclinação na bússola, em graus.")),
        Param("wobble", "float", 0.08, min=0, max=1, label=H("Wobble", "Ondulação"),
              help=H("How much the stem wanders sideways.", "Quanto o caule ondula para os lados.")),
        Param("wobble_frequency", "float", 0.25, min=0, max=5, label=H("Wobble frequency", "Frequência da ondulação"),
              help=H("Wobble waves per meter.", "Ondas de ondulação por metro.")),
        Param("flare", "float", 0.6, min=0, max=4, label=H("Root flare", "Alargamento da raiz"),
              help=H("Extra radius at the very base (0.6 = 60% wider).",
                     "Raio extra bem na base (0,6 = 60% mais largo).")),
        Param("flare_height", "float", 0.6, min=0.01, max=10, label=H("Flare height", "Altura do alargamento"),
              help=H("Height in meters over which the flare fades out.",
                     "Altura em metros em que o alargamento some.")),
        Param("spread", "float", 0.3, min=0, max=10, group="multi-stem", label=H("Spread", "Afastamento"),
              help=H("With several stems: distance of each base from the centre, meters.",
                     "Com vários caules: distância de cada base até o centro, em metros.")),
        Param("spread_angle", "float", 12.0, min=0, max=80, group="multi-stem",
              label=H("Spread angle", "Ângulo de abertura"),
              help=H("With several stems: extra outward lean, degrees.",
                     "Com vários caules: inclinação extra para fora, em graus.")),
    ],
    evaluate=eval_trunk,
))


# ---- branches ----------------------------------------------------------------------------------------------------


def _positions(placement: str, n: int, start: float, end: float, per_whorl: int, rng: np.random.Generator,
               ld_offset: float) -> tuple[np.ndarray, np.ndarray]:
    """(t along parent, roll angle) for n children."""
    if n <= 0:
        return np.zeros(0), np.zeros(0)
    if placement == "random":
        # golden-ratio low-discrepancy sequence: changing n keeps the earlier children in place
        t = (ld_offset + np.arange(n) * 0.6180339887498949) % 1.0
        roll = rng.uniform(0, 2 * np.pi, n)
        return start + (end - start) * t, roll
    if placement in ("opposite", "whorled"):
        k = 2 if placement == "opposite" else max(2, per_whorl)
        groups = int(np.ceil(n / k))
        ts, rolls = [], []
        for g in range(groups):
            tg = start + (end - start) * (g + 0.5) / groups
            base_roll = g * (np.pi / k) + (np.pi / 2 if placement == "opposite" and g % 2 else 0.0)
            for j in range(k):
                if len(ts) < n:
                    ts.append(tg)
                    rolls.append(base_roll + 2 * np.pi * j / k)
        return np.array(ts), np.array(rolls)
    i = np.arange(n)
    t = start + (end - start) * (i + 0.5) / n
    roll = i * (GOLDEN_ANGLE if placement == "spiral" else np.pi)
    return t, roll


def eval_branches(ctx, inputs, p):
    skel = _skel(inputs["parent"])
    rng = R.stream(ctx.seed)
    ld_offset = float(rng.random())
    parents = skel.select(p["select"])
    max_level = skel.max_level
    new: list[Stem] = []
    child_index = 0
    for pi in parents:
        ps = skel.stems[pi]
        prng = R.stream(ctx.seed, pi)
        plen = ps.length
        level_norm = (ps.level + 1) / max(1, max_level + 1)
        if p["density"] > 0:
            n = int(round(p["density"] * plen * (p["range_end"] - p["range_start"])))
        else:
            n = int(round(P.sample(p["count"], prng, level=level_norm)))
        ts, rolls = _positions(p["placement"], n, p["range_start"], p["range_end"], p["per_whorl"], prng, ld_offset)
        T, N, B = transport_frames(ps.points)
        pt_t = ps.t_of_points()
        for k, (t, roll) in enumerate(zip(ts, rolls)):
            crng = R.stream(ctx.seed, pi, k)
            seed = R.sub_seed(ctx.seed, pi, k)
            t = float(np.clip(t + crng.uniform(-1, 1) * p["position_jitter"] / max(n, 1), 0, 1))
            roll = roll + np.radians(crng.uniform(-1, 1) * p["roll_jitter"])
            pos, tan, pr = ps.sample(t, pt_t)
            i = min(max(int(np.searchsorted(pt_t, t)), 0), len(pt_t) - 1)
            nrm = unit(N[i] - tan * float(N[i] @ tan))
            bin_ = cross3(tan, nrm)
            out = np.cos(roll) * nrm + np.sin(roll) * bin_
            angle = np.radians(P.sample(p["angle"], crng, along_parent=t, level=level_norm))
            direction = normalize(np.cos(angle) * tan + np.sin(angle) * out)
            remaining = plen * (1 - t)
            length = P.sample(p["length"], crng, along_parent=t, level=level_norm) \
                + P.sample(p["length_of_parent"], crng, along_parent=t, level=level_norm) * plen
            if p["limit_to_parent_rest"]:
                length = min(length, max(remaining, 0.05 * plen) * 1.5)
            if length <= 0.01:
                continue
            base_r = min(p["radius_ratio"] * pr, pr * 0.95)
            if base_r < p["min_radius"]:
                continue
            pts = _grow_line(pos, direction, length, p["segments"], crng, p["wobble"], p["wobble_frequency"],
                             P.sample(p["up_bend"], crng, along_parent=t), P.sample(p["gravity"], crng, along_parent=t))
            radii = _taper(len(pts), base_r, p["tip_radius_ratio"])
            new.append(Stem(pts, radii, pi, ps.level + 1, t, seed, ctx.node_id))
            child_index += 1
    # forks at the tips of the new stems (a short pair continuing the stem)
    if p["split_tip"] > 0 and new:
        frng = R.stream(ctx.seed, 1_000_003)
        first = len(skel.stems)
        forks: list[Stem] = []
        for j, s in enumerate(new):
            if frng.random() >= p["split_tip"]:
                continue
            pos, tan, r = s.sample(1.0)
            side = normalize(np.cross(tan, UP)) if abs(tan[1]) < 0.99 else np.array([1.0, 0, 0])
            for sgn in (-1, 1):
                d = normalize(rotate(tan, side, sgn * np.radians(28)))
                pts = _grow_line(pos, d, s.length * 0.35, max(2, p["segments"] // 2), R.stream(ctx.seed, 7, j, sgn + 1),
                                 p["wobble"], p["wobble_frequency"])
                forks.append(Stem(pts, _taper(len(pts), max(r, 1e-3) * 0.9, p["tip_radius_ratio"]), first + j,
                                  s.level + 1, 1.0, R.sub_seed(ctx.seed, 7, j, sgn + 1), ctx.node_id))
        new += forks
    return {"skeleton": skel.add(new)}


register(NodeSpec(
    type="branches", category="generators",
    label=H("Branches", "Galhos"),
    help=H("Grows child stems on the selected stems: placement, angle, length and radius may vary along the parent.",
           "Cria caules filhos nos caules escolhidos: posição, ângulo, comprimento e raio podem variar ao longo do pai."),
    inputs=[Port("parent", "skeleton", help=H("Stems to grow on.", "Caules onde os galhos nascem."))],
    outputs=[Port("skeleton", "skeleton", help=H("Input plus the new stems.", "A entrada mais os caules novos."))],
    params=[
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Grow on", "Nascer em"),
              help=H("Which stems receive children (default: the newest level).",
                     "Quais caules recebem filhos (padrão: o nível mais novo).")),
        Param("placement", "enum", "spiral", options=PLACEMENTS, label=H("Placement", "Disposição"),
              help=H("spiral = golden angle; alternate; opposite pairs; whorled rings; random.",
                     "spiral = ângulo áureo; alternate = alternado; opposite = pares; whorled = anéis; random = aleatório.")),
        Param("count", "float", 12, min=0, max=500, varying=True, label=H("Count", "Quantidade"),
              help=H("Children per parent stem (used when density is 0).",
                     "Filhos por caule pai (usado quando a densidade é 0).")),
        Param("density", "float", 0.0, min=0, max=200, label=H("Density", "Densidade"),
              help=H("Children per meter of parent; overrides count when above 0.",
                     "Filhos por metro do pai; substitui a quantidade quando maior que 0.")),
        Param("per_whorl", "int", 3, min=2, max=12, label=H("Per whorl", "Por anel"),
              help=H("Children per ring when placement is whorled.", "Filhos por anel quando a disposição é whorled.")),
        Param("range_start", "float", 0.3, min=0, max=1, label=H("Start", "Início"),
              help=H("Where children start on the parent (0 base, 1 tip).",
                     "Onde os filhos começam no pai (0 base, 1 ponta).")),
        Param("range_end", "float", 0.95, min=0, max=1, label=H("End", "Fim"),
              help=H("Where children end on the parent.", "Onde os filhos terminam no pai.")),
        Param("position_jitter", "float", 0.3, min=0, max=1, label=H("Position jitter", "Variação da posição"),
              help=H("Random shift of each child along the parent.", "Deslocamento aleatório de cada filho ao longo do pai.")),
        Param("angle", "float", 50.0, min=0, max=180, varying=True, label=H("Angle", "Ângulo"),
              help=H("Angle between child and parent, degrees.", "Ângulo entre filho e pai, em graus.")),
        Param("roll_jitter", "float", 15.0, min=0, max=180, label=H("Roll jitter", "Variação do giro"),
              help=H("Random turn around the parent, degrees.", "Giro aleatório em volta do pai, em graus.")),
        Param("length", "float", 0.0, min=0, max=60, varying=True, label=H("Length", "Comprimento"),
              help=H("Absolute part of the child length, meters.", "Parte absoluta do comprimento do filho, em metros.")),
        Param("length_of_parent", "float", 0.4, min=0, max=3, varying=True,
              label=H("Length of parent", "Comprimento do pai"),
              help=H("Part of the child length as a fraction of the parent length.",
                     "Parte do comprimento do filho como fração do comprimento do pai.")),
        Param("limit_to_parent_rest", "bool", True, label=H("Shorter near tip", "Menor perto da ponta"),
              help=H("Limit children near the parent tip to the parent length left above them.",
                     "Limita os filhos perto da ponta ao comprimento do pai que sobra acima deles.")),
        Param("radius_ratio", "float", 0.55, min=0.01, max=1, label=H("Radius ratio", "Proporção do raio"),
              help=H("Child base radius as a fraction of the parent radius where it starts.",
                     "Raio da base do filho como fração do raio do pai onde ele nasce.")),
        Param("tip_radius_ratio", "float", 0.15, min=0, max=1, label=H("Tip radius", "Raio da ponta"),
              help=H("Child tip radius as a fraction of its base radius.",
                     "Raio da ponta do filho como fração do raio da base.")),
        Param("up_bend", "float", 15.0, min=-180, max=180, varying=True, label=H("Bend up", "Curvar para cima"),
              help=H("Total bend toward the sky along the child, degrees.",
                     "Curvatura total em direção ao céu ao longo do filho, em graus.")),
        Param("gravity", "float", 10.0, min=0, max=180, varying=True, label=H("Gravity", "Gravidade"),
              help=H("Total bend toward the ground along the child, degrees.",
                     "Curvatura total em direção ao chão ao longo do filho, em graus.")),
        Param("wobble", "float", 0.12, min=0, max=1, label=H("Wobble", "Ondulação"),
              help=H("How much children wander sideways.", "Quanto os filhos ondulam para os lados.")),
        Param("wobble_frequency", "float", 0.8, min=0, max=10, label=H("Wobble frequency", "Frequência da ondulação"),
              help=H("Wobble waves per meter.", "Ondas de ondulação por metro.")),
        Param("segments", "int", 8, min=1, max=100, label=H("Segments", "Segmentos"),
              help=H("Points along each child.", "Pontos ao longo de cada filho.")),
        Param("min_radius", "float", 0.0, min=0, max=1, label=H("Min radius", "Raio mínimo"),
              help=H("Children thinner than this at their base are not grown.",
                     "Filhos mais finos que isso na base não são criados.")),
        Param("split_tip", "float", 0.0, min=0, max=1, label=H("Fork tips", "Bifurcar pontas"),
              help=H("Chance that a child forks into two short stems at its tip.",
                     "Chance de um filho se bifurcar em dois caules curtos na ponta.")),
    ],
    evaluate=eval_branches,
))


# ---- volumes -----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Volume:
    shape: str
    size: tuple  # radii (ellipsoid), half sizes (box), (radius, height, radius) for cone/cylinder
    center: tuple
    profile: tuple = ()  # (h, radius fraction) pairs, for shape "profile"

    def contains(self, pts: np.ndarray) -> np.ndarray:
        c = np.asarray(self.center, float)
        s = np.maximum(np.asarray(self.size, float), 1e-9)
        q = (pts - c) / s
        if self.shape == "ellipsoid":
            return (q ** 2).sum(axis=1) <= 1.0
        if self.shape == "box":
            return np.all(np.abs(q) <= 1.0, axis=1)
        h = (pts[:, 1] - c[1]) / s[1]  # 0 at base, 1 at top for cone/cylinder/profile
        rr = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2)
        inside_h = (h >= 0) & (h <= 1)
        if self.shape == "cylinder":
            return inside_h & (rr <= 1)
        if self.shape == "cone":
            return inside_h & (rr <= 1 - h)
        prof = np.array(self.profile or ((0, 1.0), (1, 1.0)), float)
        order = np.argsort(prof[:, 0])
        lim = np.interp(h, prof[order, 0], prof[order, 1])
        return inside_h & (rr <= lim)

    def bounds(self) -> tuple[np.ndarray, np.ndarray]:
        c = np.asarray(self.center, float)
        s = np.asarray(self.size, float)
        if self.shape in ("ellipsoid", "box"):
            return c - s, c + s
        return c - np.array([s[0], 0, s[2]]), c + s

    def sample(self, n: int, rng: np.random.Generator) -> np.ndarray:
        lo, hi = self.bounds()
        out: list[np.ndarray] = []
        got = 0
        for _ in range(64):
            cand = lo + (hi - lo) * rng.random((max(n * 2, 64), 3))
            cand = cand[self.contains(cand)]
            out.append(cand)
            got += len(cand)
            if got >= n:
                break
        pts = np.concatenate(out)[:n] if out else np.zeros((0, 3))
        return pts


def eval_volume(ctx, inputs, p):
    prof = tuple(tuple(map(float, pt)) for pt in p["profile"])
    return {"volume": Volume(p["shape"], tuple(map(float, p["size"])), tuple(map(float, p["center"])), prof)}


register(NodeSpec(
    type="volume_shape", category="generators",
    label=H("Volume", "Volume"),
    help=H("A closed shape used by space colonization (where branches may grow) and by prune.",
           "Uma forma fechada usada pela colonização do espaço (onde galhos podem crescer) e pela poda."),
    inputs=[],
    outputs=[Port("volume", "volume", help=H("The shape.", "A forma."))],
    params=[
        Param("shape", "enum", "ellipsoid", options=("ellipsoid", "cone", "cylinder", "box", "profile"),
              label=H("Shape", "Forma"),
              help=H("ellipsoid, cone, cylinder, box, or profile (radius by height).",
                     "elipsoide, cone, cilindro, caixa, ou perfil (raio por altura).")),
        Param("size", "vec3", [3.0, 3.0, 3.0], label=H("Size", "Tamanho"),
              help=H("Radii (ellipsoid), half sizes (box), or radius, height, radius (cone, cylinder, profile).",
                     "Raios (elipsoide), meias medidas (caixa), ou raio, altura, raio (cone, cilindro, perfil).")),
        Param("center", "vec3", [0.0, 7.0, 0.0], label=H("Centre", "Centro"),
              help=H("Centre (ellipsoid, box) or base centre (cone, cylinder, profile), meters.",
                     "Centro (elipsoide, caixa) ou centro da base (cone, cilindro, perfil), em metros.")),
        Param("profile", "list", [[0, 0.3], [0.4, 1.0], [1, 0.1]], label=H("Profile", "Perfil"),
              help=H("For shape profile: [height 0-1, radius 0-1] points.",
                     "Para a forma perfil: pontos [altura 0-1, raio 0-1].")),
    ],
    evaluate=eval_volume,
))


# ---- space colonization ------------------------------------------------------------------------------------------


def eval_space_colonization(ctx, inputs, p):
    skel = _skel(inputs["skeleton"])
    vol: Volume | None = inputs["volume"]
    rng = R.stream(ctx.seed)
    D = float(p["step"])
    di, dk = p["influence_radius"] * D, p["kill_radius"] * D
    attractors = vol.sample(int(p["attractors"]), rng) if vol is not None else np.zeros((0, 3))
    if len(attractors) == 0:
        ctx.warn("no attractors: connect a volume with room inside")
        return {"skeleton": skel}
    roots = skel.select(p["start_from"])
    if not roots:
        ctx.warn("no stems to start from")
        return {"skeleton": skel}
    # tree nodes: position, parent node, root stem, t on the root stem (for nodes attached to an existing stem)
    pos: list[np.ndarray] = []
    parent: list[int] = []
    root_of: list[tuple[int, float]] = []
    for si in roots:
        s = skel.stems[si]
        ts = s.t_of_points()
        start_i = int(np.searchsorted(ts, p["start_at"]))
        for k in range(start_i, len(s.points)):
            pos.append(s.points[k])
            parent.append(-1)
            root_of.append((si, float(ts[k])))
    first_new = len(pos)
    P_ = np.array(pos)
    alive = np.ones(len(attractors), bool)
    # nearest node per attractor (incremental)
    d_all = np.linalg.norm(attractors[:, None, :] - P_[None, :, :], axis=2)
    near_i = d_all.argmin(axis=1)
    near_d = d_all.min(axis=1)
    bias = normalize(np.asarray(p["bias"], float)) * p["bias_strength"]
    for _ in range(int(p["max_iterations"])):
        alive &= near_d > dk
        act = alive & (near_d < di)
        if not act.any():
            break
        idx = np.nonzero(act)[0]
        dirs = normalize(attractors[idx] - P_[near_i[idx]])
        sums = np.zeros((len(P_), 3))
        np.add.at(sums, near_i[idx], dirs)
        growing = np.nonzero(np.linalg.norm(sums, axis=1) > 0)[0]
        if len(growing) == 0:
            break
        new_pts = []
        for g in growing:
            d = normalize(sums[g] + bias)
            if np.linalg.norm(d) < 0.5:
                d = normalize(sums[g])
            new_pts.append(P_[g] + D * d)
            parent.append(int(g))
            root_of.append((-1, 0.0))
        new_pts = np.array(new_pts)
        P_ = np.vstack([P_, new_pts])
        d_new = np.linalg.norm(attractors[:, None, :] - new_pts[None, :, :], axis=2)
        better = d_new.min(axis=1) < near_d
        near_i = np.where(better, len(P_) - len(new_pts) + d_new.argmin(axis=1), near_i)
        near_d = np.minimum(near_d, d_new.min(axis=1))
    if len(P_) == first_new:
        ctx.warn("nothing grew: the volume may be too far from the start stems (raise influence radius)")
        return {"skeleton": skel}

    # children lists of new nodes; pipe-model radii from tips to roots
    n = len(P_)
    kids: list[list[int]] = [[] for _ in range(n)]
    for i in range(first_new, n):
        kids[parent[i]].append(i)
    e = float(p["grow_radius_by"])
    tip_r = float(p["tip_radius"])
    rad = np.zeros(n)
    count = np.zeros(n, int)
    for i in range(n - 1, first_new - 1, -1):
        rad[i] = (tip_r ** e + sum(rad[c] ** e for c in kids[i])) ** (1 / e) if kids[i] else tip_r
        count[i] = 1 + sum(count[c] for c in kids[i])

    # chains: from each new node whose parent is an existing stem point or a branching point
    stems: list[Stem] = []
    base_index = len(skel.stems)
    chain_starts: list[tuple[int, int, float, int]] = []  # (first node, parent stem index, parent t, level)
    for i in range(first_new, n):
        pnode = parent[i]
        if pnode < first_new:
            si, t = root_of[pnode]
            chain_starts.append((i, si, t, skel.stems[si].level + 1))
    # process in order; side branches discovered while walking get appended
    q = list(chain_starts)
    while q:
        start, pstem, pt, level = q.pop(0)
        chain = [parent[start], start]
        cur = start
        while kids[cur]:
            ordered = sorted(kids[cur], key=lambda c: -count[c])
            for side in ordered[1:]:
                q.append((side, -2 - len(stems), len(chain) - 1, level + 1))  # resolved below
            cur = ordered[0]
            chain.append(cur)
        pts = P_[chain]
        radii = rad[chain].copy()
        radii[0] = radii[1]
        if pstem <= -2:  # parent is the chain of an earlier stem from this node; t = index fraction
            parent_stem = base_index + (-2 - pstem)
            parent_pts = stems[-2 - pstem].points
            arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(parent_pts, axis=0), axis=1))])
            t = float(arc[min(int(pt), len(arc) - 1)] / max(arc[-1], 1e-9))
        else:
            parent_stem, t = pstem, pt
        stems.append(Stem(pts, radii, parent_stem, level, t, R.sub_seed(ctx.seed, len(stems)), ctx.node_id))
    return {"skeleton": skel.add(stems)}


register(NodeSpec(
    type="space_colonization", category="generators",
    label=H("Space colonization", "Colonização do espaço"),
    help=H("Grows branches toward points scattered in a volume, competing for space (Runions et al. 2007).",
           "Faz galhos crescerem em direção a pontos espalhados num volume, disputando espaço (Runions et al. 2007)."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems to start from.", "Caules de onde partir.")),
            Port("volume", "volume", help=H("Where the crown may grow.", "Onde a copa pode crescer."))],
    outputs=[Port("skeleton", "skeleton", help=H("Input plus the grown branches.", "A entrada mais os galhos crescidos."))],
    params=[
        Param("attractors", "int", 800, min=10, max=20000, label=H("Attractors", "Atratores"),
              help=H("Points scattered in the volume; more gives denser crowns.",
                     "Pontos espalhados no volume; mais pontos dão copas mais densas.")),
        Param("step", "float", 0.3, min=0.02, max=5, label=H("Step", "Passo"),
              help=H("Length of each new segment (D), meters.", "Comprimento de cada segmento novo (D), em metros.")),
        Param("influence_radius", "float", 6.0, min=1, max=50, label=H("Influence radius", "Raio de influência"),
              help=H("How far an attractor pulls, in multiples of the step.",
                     "Até onde um atrator puxa, em múltiplos do passo.")),
        Param("kill_radius", "float", 1.5, min=0.5, max=20, label=H("Kill radius", "Raio de remoção"),
              help=H("An attractor this close to a branch is used up, in multiples of the step.",
                     "Um atrator tão perto de um galho é consumido, em múltiplos do passo.")),
        Param("bias", "vec3", [0.0, 1.0, 0.0], label=H("Bias direction", "Direção preferida"),
              help=H("Direction added to every growth step.", "Direção somada a cada passo de crescimento.")),
        Param("bias_strength", "float", 0.2, min=0, max=5, label=H("Bias strength", "Força da direção"),
              help=H("Weight of the bias direction.", "Peso da direção preferida.")),
        Param("max_iterations", "int", 200, min=1, max=5000, label=H("Max iterations", "Iterações máximas"),
              help=H("Upper limit of growth steps.", "Limite de passos de crescimento.")),
        Param("start_from", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Start from", "Partir de"),
              help=H("Stems whose points may sprout branches.", "Caules cujos pontos podem brotar galhos.")),
        Param("start_at", "float", 0.5, min=0, max=1, label=H("Start at", "Começar em"),
              help=H("Only points above this fraction of each start stem may sprout.",
                     "Só pontos acima dessa fração de cada caule de partida podem brotar.")),
        Param("grow_radius_by", "float", 2.3, min=1.5, max=3.5, label=H("Pipe exponent", "Expoente do tubo"),
              help=H("Pipe model exponent: parent radius^e = sum of child radius^e (2 to 3).",
                     "Expoente do modelo de tubos: raio do pai^e = soma dos raios dos filhos^e (2 a 3).")),
        Param("tip_radius", "float", 0.008, min=0.0005, max=0.2, label=H("Tip radius", "Raio da ponta"),
              help=H("Radius of the finest twigs, meters.", "Raio dos galhos mais finos, em metros.")),
    ],
    evaluate=eval_space_colonization,
))


# ---- L-systems (turtle graph grammar) ----------------------------------------------------------------------------

LSYSTEM_GRAMMARS = ("binary_tree", "fern", "bush", "custom")
LSYSTEM_BUILTINS = {
    "binary_tree": {"axiom": "F", "rules": "F=FF+[+F-F-F]-[-F+F+F]", "angle": 25.0},
    "fern": {"axiom": "X", "rules": "F=FF\nX=F+[[X]-X]-F[-FX]+X", "angle": 25.0},
    "bush": {"axiom": "F", "rules": "F=FF-[-F+F+F]+[+F-F-F]", "angle": 22.5},
}
MAX_LSYSTEM_CHARS = 400_000


def _parse_lsystem_rules(text: str) -> dict[str, str]:
    rules: dict[str, str] = {}
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        for piece in line.split(";"):
            piece = piece.strip()
            if not piece or "=" not in piece:
                continue
            sym, rep = piece.split("=", 1)
            sym = sym.strip()
            if sym:
                rules[sym] = rep.strip()  # later rule for the same symbol wins
    return rules


def _expand_lsystem(axiom: str, rules: dict[str, str], iterations: int) -> tuple[str, bool]:
    """Parallel rewriting; returns (expanded string, stopped_early)."""
    cur = axiom
    stopped = False
    for _ in range(max(0, int(iterations))):
        pieces: list[str] = []
        total = 0
        for ch in cur:
            rep = rules.get(ch, ch)
            total += len(rep)
            if total > MAX_LSYSTEM_CHARS:
                stopped = True
                break
            pieces.append(rep)
        if stopped:
            break
        cur = "".join(pieces)
    return cur, stopped


def _turtle_yaw(h, u, l, ang):
    return normalize(rotate(h, u, ang)), u, normalize(rotate(l, u, ang))


def _turtle_pitch(h, u, l, ang):
    return normalize(rotate(h, l, ang)), normalize(rotate(u, l, ang)), l


def _turtle_roll(h, u, l, ang):
    return h, normalize(rotate(u, h, ang)), normalize(rotate(l, h, ang))


def _lsystem_bend_wobble(pts: np.ndarray, up_bend: float, wobble: float, wobble_freq: float,
                         rng: np.random.Generator) -> np.ndarray:
    """Bend an existing turtle polyline toward +Y and add sideways wobble, keeping segment lengths."""
    nseg = len(pts) - 1
    if nseg < 1:
        return pts
    seg = np.diff(pts, axis=0)
    lens = np.linalg.norm(seg, axis=1)
    d = normalize(seg[0]) if lens[0] > 0 else UP.copy()
    if float(np.linalg.norm(d)) < 0.5:
        d = UP.copy()
    side = normalize(np.cross(d, UP)) if abs(d[1]) < 0.999 else np.array([1.0, 0.0, 0.0])
    if float(np.linalg.norm(side)) < 0.5:
        side = np.array([1.0, 0.0, 0.0])
    side2 = np.cross(d, side)
    t = np.linspace(0.0, 1.0, nseg + 1)
    total = float(lens.sum())
    freq = wobble_freq * max(total, 0.01)
    if wobble != 0:
        n1 = smooth_noise(rng, t, freq)
        n2 = smooth_noise(rng, t, freq)
    else:
        n1 = np.zeros(nseg + 1)
        n2 = np.zeros(nseg + 1)
    bend_step = np.radians(up_bend) / nseg
    out = [pts[0]]
    for k in range(nseg):
        if bend_step != 0:
            axis = cross3(d, UP)
            s = float(np.sqrt(axis @ axis))
            if s > 1e-6:
                angle_to_up = np.arccos(np.clip(d[1], -1.0, 1.0))
                a = min(bend_step, angle_to_up) if bend_step > 0 else max(bend_step, -(np.pi - angle_to_up))
                d = unit(rotate(d, axis / s, a))
        wob = d + wobble * (n1[k + 1] * side + n2[k + 1] * side2)
        dd = unit(wob)
        if float(np.sqrt(dd @ dd)) < 0.5:
            dd = d
        out.append(out[-1] + dd * lens[k])
    return np.array(out)


def eval_lsystem(ctx, inputs, p):
    grammar = p["grammar"]
    if grammar == "custom":
        axiom = p["axiom"] or ""
        rules_text = p["rules"] or ""
    else:
        builtin = LSYSTEM_BUILTINS.get(grammar, LSYSTEM_BUILTINS["binary_tree"])
        axiom = builtin["axiom"]
        rules_text = builtin["rules"]
    rules = _parse_lsystem_rules(rules_text)
    expanded, stopped = _expand_lsystem(axiom, rules, int(p["iterations"]))
    if stopped:
        ctx.warn(f"L-system expansion stopped early: over {MAX_LSYSTEM_CHARS} characters")
    if "F" not in expanded and "G" not in expanded:
        ctx.warn("the expanded L-system has no F to draw")
        return {"skeleton": Skeleton()}

    length = float(p["length"])
    decay = float(p["length_decay"])
    angle = np.radians(float(p["angle"]))
    jitter = float(p["angle_jitter"])
    jrng = R.stream(ctx.seed, 300_001)

    pos = np.zeros(3)
    h = np.array([0.0, 1.0, 0.0])
    u = np.array([0.0, 0.0, 1.0])
    l = cross3(u, h)
    records: list[dict] = [{"parent": -1, "attach": 0, "level": 0, "points": [pos.copy()]}]
    active = 0
    stack: list[tuple] = []
    for ch in expanded:
        if ch in ("F", "G"):
            rec = records[active]
            step = length * (decay ** rec["level"])
            pos = pos + h * step
            rec["points"].append(pos.copy())
        elif ch == "f":
            step = length * (decay ** records[active]["level"])
            pos = pos + h * step
        elif ch == "+" or ch == "-":
            delta = angle + (float(jrng.uniform(-jitter, jitter)) if jitter > 0 else 0.0)
            h, u, l = _turtle_yaw(h, u, l, delta if ch == "+" else -delta)
        elif ch == "&":
            h, u, l = _turtle_pitch(h, u, l, angle)
        elif ch == "^":
            h, u, l = _turtle_pitch(h, u, l, -angle)
        elif ch == "/":
            h, u, l = _turtle_roll(h, u, l, angle)
        elif ch == "\\":
            h, u, l = _turtle_roll(h, u, l, -angle)
        elif ch == "|":
            h, u, l = _turtle_yaw(h, u, l, np.pi)
        elif ch == "[":
            stack.append((pos.copy(), h.copy(), u.copy(), l.copy(), active))
            prec = records[active]
            attach = len(prec["points"]) - 1
            child = {"parent": active, "attach": attach, "level": prec["level"] + 1,
                     "points": [prec["points"][attach].copy()]}
            records.append(child)
            active = len(records) - 1
        elif ch == "]":
            if stack:
                pos, h, u, l, active = stack.pop()
        # any other symbol is a non-drawing variable: ignored

    kept = [len(rec["points"]) >= 2 for rec in records]
    stems: list[Stem] = []
    remap: dict[int, int] = {}
    base_r = float(p["base_radius"])
    radius_scale = float(p["radius_scale"])
    tip_ratio = float(p["tip_radius_ratio"])
    for rid, rec in enumerate(records):
        if not kept[rid]:
            continue
        parent = rec["parent"]
        attach = rec["attach"]
        while parent >= 0 and not kept[parent]:
            attach = records[parent]["attach"]
            parent = records[parent]["parent"]
        parent_index = remap[parent] if parent >= 0 else -1
        pts = np.array(rec["points"], float)
        arc = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        total = float(arc[-1])
        t = arc / total if total > 0 else np.linspace(0.0, 1.0, len(pts))
        level = int(rec["level"])
        base = base_r * (radius_scale ** level)
        radii = _taper(len(pts), base, tip_ratio, t)
        if parent_index >= 0:
            parent_pts = stems[parent_index].points
            parc = stems[parent_index].arc()
            ptot = float(parc[-1])
            ai = min(max(int(attach), 0), len(parent_pts) - 1)
            parent_t = float(parc[ai] / ptot) if ptot > 0 else 0.0
        else:
            parent_t = 0.0
        index = len(stems)
        stems.append(Stem(pts, radii, parent_index, level, parent_t, R.sub_seed(ctx.seed, index), ctx.node_id))
        remap[rid] = index

    skel = Skeleton(tuple(stems))
    up_bend = float(p["up_bend"])
    wobble = float(p["wobble"])
    if up_bend != 0 or wobble != 0:
        modified = []
        wobble_freq = float(p["wobble_frequency"])
        for idx, s in enumerate(stems):
            srng = R.stream(ctx.seed, 700_001, idx)
            pts = _lsystem_bend_wobble(s.points, up_bend, wobble, wobble_freq, srng)
            modified.append(replace(s, points=pts))
        skel = Skeleton(tuple(modified)).reattach(skel)
    return {"skeleton": skel}


register(NodeSpec(
    type="lsystem", category="generators",
    label=H("L-system", "Sistema-L"),
    help=H("Grows a branching plant from a Lindenmayer system (L-system) turtle: ferns, bushes and branching trees. "
           "Symbols: F/G draw a step, f moves without drawing, + - turn, & ^ pitch, / \\ roll, | turns around, "
           "[ ] start and end a branch; other letters are ignored. Based on Prusinkiewicz & Lindenmayer, "
           "The Algorithmic Beauty of Plants (1990).",
           "Cresce uma planta ramificada a partir de um sistema de Lindenmayer (L-system) com tartaruga: "
           "samambaias, arbustos e árvores ramificadas. Símbolos: F/G desenham um passo, f anda sem desenhar, "
           "+ - giram, & ^ inclinam, / \\ rolam, | vira 180°, [ ] iniciam e terminam um ramo; outras letras são "
           "ignoradas. Baseado em Prusinkiewicz & Lindenmayer, The Algorithmic Beauty of Plants (1990)."),
    inputs=[],
    outputs=[Port("skeleton", "skeleton",
                  help=H("The stems drawn by the turtle.", "Os caules desenhados pela tartaruga."))],
    params=[
        Param("grammar", "enum", "binary_tree", options=LSYSTEM_GRAMMARS, label=H("Grammar", "Gramática"),
              help=H("Built-in grammar (binary_tree, fern, bush) or custom (uses axiom and rules).",
                     "Gramática pronta (binary_tree, fern, bush) ou custom (usa axioma e regras).")),
        Param("axiom", "string", "F", label=H("Axiom", "Axioma"),
              help=H("Starting string, used when grammar is custom.",
                     "Texto inicial, usado quando a gramática é custom.")),
        Param("rules", "string", "F=FF+[+F-F-F]-[-F+F+F]", label=H("Rules", "Regras"),
              help=H("Used when grammar is custom: SYMBOL=REPLACEMENT rules separated by newlines or semicolons; "
                     "a later rule for the same symbol wins.",
                     "Usado quando a gramática é custom: regras SÍMBOLO=SUBSTITUIÇÃO separadas por quebras de linha "
                     "ou ponto e vírgula; uma regra posterior para o mesmo símbolo vence.")),
        Param("iterations", "int", 3, min=1, max=7, label=H("Iterations", "Iterações"),
              help=H("Rewriting steps (applies to built-in and custom grammars).",
                     "Passos de reescrita (vale para gramáticas prontas e custom).")),
        Param("angle", "float", 25.0, min=5, max=90, label=H("Angle", "Ângulo"),
              help=H("Turn angle in degrees for + - & ^ / \\(applies to built-in and custom grammars).",
                     "Ângulo de giro em graus para + - & ^ / \\(vale para gramáticas prontas e custom).")),
        Param("length", "float", 0.5, min=0.01, max=5, label=H("Step length", "Comprimento do passo"),
              help=H("Length of one F step at depth 0, meters.", "Comprimento de um passo F na profundidade 0, em metros.")),
        Param("length_decay", "float", 0.85, min=0.3, max=1.0, label=H("Length decay", "Decaimento do comprimento"),
              help=H("Step length multiplier per bracket depth: length * length_decay^depth.",
                     "Multiplicador do comprimento por profundidade de colchete: comprimento * decaimento^profundidade.")),
        Param("base_radius", "float", 0.03, min=0.001, max=1, label=H("Base radius", "Raio da base"),
              help=H("Base radius of level-0 stems, meters.", "Raio da base dos caules de nível 0, em metros.")),
        Param("radius_scale", "float", 0.65, min=0.2, max=1.0, label=H("Radius scale", "Escala do raio"),
              help=H("Base radius of a stem at level L is base_radius * radius_scale^L (fraction of the previous "
                     "level's base radius).",
                     "O raio da base de um caule de nível L é base_radius * radius_scale^L (fração do raio da base "
                     "do nível anterior).")),
        Param("tip_radius_ratio", "float", 0.15, min=0, max=1, label=H("Tip radius", "Raio da ponta"),
              help=H("Radius at the tip as a fraction of the stem's base.", "Raio na ponta como fração da base do caule.")),
        Param("angle_jitter", "float", 0.0, min=0, max=45, label=H("Angle jitter", "Variação do ângulo"),
              help=H("Random extra turn degrees per + -, seeded; 0 = pure L-system.",
                     "Graus extras aleatórios de giro por + -, com semente; 0 = L-system puro.")),
        Param("up_bend", "float", 0.0, min=-60, max=60, label=H("Bend up", "Curvar para cima"),
              help=H("Total bend toward the sky along each stem, degrees; 0 = raw turtle.",
                     "Curvatura total em direção ao céu ao longo de cada caule, em graus; 0 = tartaruga crua.")),
        Param("wobble", "float", 0.0, min=0, max=1, label=H("Wobble", "Ondulação"),
              help=H("How much the stems wander sideways.", "Quanto os caules ondulam para os lados.")),
        Param("wobble_frequency", "float", 0.8, min=0, max=10, label=H("Wobble frequency", "Frequência da ondulação"),
              help=H("Wobble waves per meter.", "Ondas de ondulação por metro.")),
    ],
    evaluate=eval_lsystem,
))
