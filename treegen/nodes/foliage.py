"""Leaf placement.

A ``Foliage`` value is a set of leaf cards: base position, an orthonormal frame (x = across the card, y = from base to
tip, z = card normal), size, atlas variant, the stem each leaf grows on and a 0-1 phase for wind.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import params as P
from .. import rng as R
from ..skeleton import UP, Skeleton, any_perpendicular, transport_frames
from .base import H, NodeSpec, Param, Port, register
from .generators import GOLDEN_ANGLE, SELECT_OPTIONS, _positions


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

    @property
    def count(self) -> int:
        return len(self.positions)

    def subset(self, idx: np.ndarray) -> "Foliage":
        return Foliage(self.positions[idx], self.xaxis[idx], self.yaxis[idx], self.zaxis[idx], self.sizes[idx],
                       self.variants[idx], self.stems[idx], self.phases[idx], self.skeleton)


def empty_foliage(skel: Skeleton) -> Foliage:
    z = np.zeros((0, 3))
    return Foliage(z, z, z, z, np.zeros(0), np.zeros(0, int), np.zeros(0, int), np.zeros(0), skel)


def _dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("ij,ij->i", a, b)


def _units(v: np.ndarray) -> np.ndarray:
    n = np.sqrt(_dot(v, v))[:, None]
    return np.where(n > 1e-12, v / np.maximum(n, 1e-12), 0.0)


def _sample_many(points: np.ndarray, radii: np.ndarray, pt_t: np.ndarray, ts: np.ndarray):
    """``Stem.sample`` for many t at once: positions, unit tangents and radii."""
    t = np.clip(ts, 0.0, 1.0)
    i = np.clip(np.searchsorted(pt_t, t, side="right") - 1, 0, len(pt_t) - 2)
    span = pt_t[i + 1] - pt_t[i]
    f = np.where(span > 0, (t - pt_t[i]) / np.where(span > 0, span, 1.0), 0.0)
    pos = points[i] * (1 - f)[:, None] + points[i + 1] * f[:, None]
    r = radii[i] * (1 - f) + radii[i + 1] * f
    d = points[i + 1] - points[i]
    n = np.sqrt(_dot(d, d))[:, None]
    tan = np.where(n > 0, d / np.where(n > 0, n, 1.0), UP)
    return pos, tan, r


def _filter_source(skel: Skeleton, sel: list[int], source_node: str) -> list[int]:
    """Keep only stems grown by ``source_node`` (all stems when it is empty)."""
    if not source_node:
        return sel
    return [i for i in sel if skel.stems[i].node == source_node]


def eval_leaves(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    sel = _filter_source(skel, skel.select(p["select"]), str(p.get("source_node") or ""))
    weights = np.asarray(p["atlas_variants"] or [1.0], float)
    weights = weights / weights.sum() if weights.sum() > 0 else np.array([1.0])
    cum = np.cumsum(weights)
    rows = {k: [] for k in ("pos", "x", "y", "z", "size", "var", "stem", "phase")}
    tilt = np.radians(p["tilt"])
    for si in sel:
        s = skel.stems[si]
        srng = R.stream(ctx.seed, si)
        L = s.length
        if p["density"] > 0:
            n = int(round(p["density"] * L * (p["range_end"] - p["range_start"])))
        else:
            n = int(round(P.sample(p["count"], srng)))
        ts, rolls = _positions(p["placement"], n, p["range_start"], p["range_end"], 3, srng, float(srng.random()))
        extra = int(p["tip_cluster"])
        if extra > 0:
            ts = np.concatenate([ts, np.full(extra, 1.0)])
            rolls = np.concatenate([rolls, np.arange(extra) * GOLDEN_ANGLE + srng.random() * 6.28])
        if len(ts) == 0:
            continue
        T, N, B = transport_frames(s.points)
        pt_t = s.t_of_points()
        ts = np.asarray(ts, float)
        rolls = np.asarray(rolls, float)
        m = len(ts)
        # random draws first, one stream per leaf and in the same order as always: angle, tip angle, tilt, size,
        # atlas variant, phase; the geometry below is then computed for the whole stem at once
        ang = np.empty(m)
        tilt_u = np.empty(m)
        size = np.empty(m)
        var_u = np.empty(m)
        phase = np.empty(m)
        for k in range(m):
            lrng = R.stream(ctx.seed, si, k)
            ang[k] = P.sample(p["angle"], lrng, along_parent=float(ts[k]))
            if ts[k] >= 1.0 and k >= m - extra:
                ang[k] = lrng.uniform(10, 60)
            tilt_u[k] = lrng.uniform(-1, 1)
            size[k] = max(0.005, P.sample(p["size"], lrng, along_parent=float(ts[k])))
            var_u[k] = lrng.random()
            phase[k] = lrng.random()
        pos, tan, r = _sample_many(s.points, s.radii, pt_t, ts)
        i = np.clip(np.searchsorted(pt_t, ts), 0, len(pt_t) - 1)
        nrm = _units(N[i] - tan * _dot(N[i], tan)[:, None])
        out = np.cos(rolls)[:, None] * nrm + np.sin(rolls)[:, None] * np.cross(tan, nrm)
        a = np.radians(ang)[:, None]
        y = _units(np.cos(a) * tan + np.sin(a) * out)
        if p["orientation"] == "face_up":
            zref = np.broadcast_to(UP, y.shape)
        elif p["orientation"] == "face_out":
            zref = out
        else:  # follow_stem: the card plane holds the stem tangent and the leaf direction
            zref = np.cross(tan, out)
        z = zref - y * _dot(zref, y)[:, None]
        flat = _dot(z, z) < 1e-8
        if flat.any():
            z[flat] = np.cross(y[flat], nrm[flat])
        z = _units(z)
        if p["orientation"] != "follow_stem":
            z[z[:, 1] < 0] *= -1
        c = np.cos(tilt * tilt_u)[:, None]
        sn = np.sin(tilt * tilt_u)[:, None]
        z = _units(z * c + np.cross(y, z) * sn + y * _dot(z, y)[:, None] * (1 - c))  # Rodrigues around y
        x = np.cross(y, z)
        rows["pos"].append(pos + out * (r * 0.9)[:, None])
        rows["x"].append(x)
        rows["y"].append(y)
        rows["z"].append(z)
        rows["size"].append(size)
        rows["var"].append(np.clip(np.searchsorted(cum, var_u * cum[-1], side="right"), 0, len(cum) - 1))
        rows["stem"].append(np.full(m, si))
        rows["phase"].append(phase)
    if not rows["pos"]:
        ctx.warn("no leaves were placed (check select and count)")
        return {"foliage": empty_foliage(skel)}
    cat = {k: np.concatenate(v) for k, v in rows.items()}
    f = Foliage(cat["pos"], cat["x"], cat["y"], cat["z"], cat["size"], cat["var"].astype(int),
                cat["stem"].astype(int), cat["phase"], skel)
    return {"foliage": f}


register(NodeSpec(
    type="leaves", category="foliage",
    label=H("Leaves", "Folhas"),
    help=H("Places leaf cards on the selected stems.", "Coloca cartões de folha nos caules escolhidos."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems that carry leaves.", "Caules que levam folhas."))],
    outputs=[Port("foliage", "foliage", help=H("Leaf placements.", "Posições das folhas."))],
    params=[
        Param("select", "enum", "newest_level", options=SELECT_OPTIONS, label=H("Grow on", "Nascer em"),
              help=H("Which stems carry leaves.", "Quais caules levam folhas.")),
        Param("source_node", "string", "", label=H("Source node", "Nó de origem"),
              help=H("Only use stems grown by this node id; empty = any.",
                     "Usa só caules crescidos por este nó; vazio = qualquer um.")),
        Param("placement", "enum", "random", options=("spiral", "alternate", "opposite", "whorled", "random"),
              label=H("Placement", "Disposição"),
              help=H("How leaves are spread along a stem; random uses a low-discrepancy sequence.",
                     "Como as folhas se espalham no caule; random usa uma sequência de baixa discrepância.")),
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
        Param("orientation", "enum", "face_up", options=("follow_stem", "face_up", "face_out"),
              label=H("Facing", "Orientação"),
              help=H("follow_stem keeps the stem in the card plane; face_up turns cards to the sky; face_out away from the stem.",
                     "follow_stem mantém o caule no plano do cartão; face_up vira para o céu; face_out para fora do caule.")),
        Param("tilt", "float", 25.0, min=0, max=90, label=H("Tilt jitter", "Variação da inclinação"),
              help=H("Random turn of each card around its own axis, degrees.",
                     "Giro aleatório de cada cartão em torno do próprio eixo, em graus.")),
        Param("atlas_variants", "list", [1.0], label=H("Atlas variants", "Variantes do atlas"),
              help=H("Weight of each atlas region (one number per region of the leaf material).",
                     "Peso de cada região do atlas (um número por região do material da folha).")),
        Param("tip_cluster", "int", 2, min=0, max=30, label=H("Tip cluster", "Tufo na ponta"),
              help=H("Extra leaves at the tip of each stem.", "Folhas extras na ponta de cada caule.")),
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


def _spine_fronds(skel: Skeleton, sel: list[int], p, cum: np.ndarray, seed: int) -> dict:
    """One card per selected stem: anchored at the base, y = base tangent, x = transported binormal, z = normal."""
    rows = {k: [] for k in ("pos", "x", "y", "z", "size", "var", "stem", "phase")}
    for si in sel:
        s = skel.stems[si]
        if len(s.points) < 2:
            continue
        srng = R.stream(seed, si)
        multiplier = max(0.005, P.sample(p["size"], srng))
        var_u = srng.random()
        phase = srng.random()
        T, N, B = transport_frames(s.points)
        yv = _units(T[0:1])[0]
        xv = B[0] - yv * float(np.dot(B[0], yv))
        nx = float(np.linalg.norm(xv))
        xv = xv / nx if nx > 1e-8 else any_perpendicular(yv)
        zv = np.cross(xv, yv)
        nz = float(np.linalg.norm(zv))
        zv = zv / nz if nz > 1e-8 else N[0]
        rows["pos"].append(s.points[0][None, :].astype(float))
        rows["x"].append(xv[None, :])
        rows["y"].append(yv[None, :])
        rows["z"].append(zv[None, :])
        rows["size"].append(np.array([s.length * multiplier]))
        rows["var"].append(np.array([int(np.clip(np.searchsorted(cum, var_u * cum[-1], side="right"), 0,
                                                 len(cum) - 1))]))
        rows["stem"].append(np.array([si]))
        rows["phase"].append(np.array([phase]))
    return rows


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
    if p.get("style", "pairs") == "spine":
        rows = _spine_fronds(skel, sel, p, cum, ctx.seed)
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
        for si in sel:
            s = skel.stems[si]
            srng = R.stream(ctx.seed, si)
            n_pairs = max(0, int(round(P.sample(p["pairs"], srng))))
            if n_pairs == 0 and not tip_leaf:
                continue
            ts_list: list[float] = []
            sides_list: list[float] = []
            if n_pairs > 0:
                for t in start + (end - start) * (np.arange(n_pairs) + 0.5) / n_pairs:
                    ts_list.extend([float(t), float(t)])
                    sides_list.extend([-1.0, 1.0])
            tip_idx = None
            if tip_leaf:
                tip_idx = len(ts_list)
                ts_list.append(1.0)
                sides_list.append(0.0)
            if not ts_list:
                continue
            ts = np.array(ts_list, float)
            sides = np.array(sides_list, float)
            m = len(ts)
            ang_deg = np.empty(m)
            jit = np.empty(m)
            size = np.empty(m)
            var_u = np.empty(m)
            phase = np.empty(m)
            for idx in range(m):
                lrng = R.stream(ctx.seed, si, idx)
                t = float(ts[idx])
                ang_deg[idx] = P.sample(p["angle"], lrng, along_stem=t, along_parent=t)
                jit[idx] = lrng.uniform(-angle_jitter, angle_jitter)
                size[idx] = max(0.005, P.sample(p["size"], lrng, along_stem=t, along_parent=t))
                var_u[idx] = lrng.random()
                phase[idx] = lrng.random()
            T, N, B = transport_frames(s.points)
            pt_t = s.t_of_points()
            pos, tan, r = _sample_many(s.points, s.radii, pt_t, ts)
            i = np.clip(np.searchsorted(pt_t, ts), 0, len(pt_t) - 1)
            bperp = _units(B[i] - tan * _dot(B[i], tan)[:, None])
            out = sides[:, None] * bperp
            a = np.radians(np.clip(ang_deg + jit, 0.0, 180.0))[:, None]
            y = _units(np.cos(a) * tan + np.sin(a) * out)
            if droop > 0:
                yd = y - UP[None, :] * (droop * 0.8)
                ny = np.sqrt(_dot(yd, yd))
                ok = ny > 1e-8
                y = np.where(ok[:, None], yd / np.maximum(ny, 1e-12)[:, None], y)
            if tip_idx is not None:
                y[tip_idx] = tan[tip_idx]
            y = _units(y)
            z = np.broadcast_to(UP, y.shape) - y * y[:, 1][:, None]
            nz = np.sqrt(_dot(z, z))
            flat = nz < 1e-8
            if flat.any():
                for j in np.nonzero(flat)[0]:
                    alt = np.cross(y[j], tan[j])
                    if np.linalg.norm(alt) < 1e-8:
                        alt = np.cross(y[j], N[i[j]])
                    if np.linalg.norm(alt) < 1e-8:
                        alt = any_perpendicular(y[j])
                    z[j] = alt
            z = _units(z)
            x = _units(np.cross(y, z))
            rows["pos"].append(pos + out * (r * 0.4)[:, None])
            rows["x"].append(x)
            rows["y"].append(y)
            rows["z"].append(z)
            rows["size"].append(size)
            rows["var"].append(np.clip(np.searchsorted(cum, var_u * cum[-1], side="right"), 0, len(cum) - 1))
            rows["stem"].append(np.full(m, si))
            rows["phase"].append(phase)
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
                    cat["stem"].astype(int), cat["phase"], skel)
    if existing is not None and existing.count > 0:
        skeleton = existing.skeleton if _same_skeleton(existing.skeleton, skel) else skel
        return {"foliage": Foliage(
            np.concatenate([existing.positions, f_new.positions], axis=0),
            np.concatenate([existing.xaxis, f_new.xaxis], axis=0),
            np.concatenate([existing.yaxis, f_new.yaxis], axis=0),
            np.concatenate([existing.zaxis, f_new.zaxis], axis=0),
            np.concatenate([existing.sizes, f_new.sizes], axis=0),
            np.concatenate([existing.variants.astype(int), f_new.variants], axis=0),
            np.concatenate([existing.stems.astype(int), f_new.stems], axis=0),
            np.concatenate([existing.phases, f_new.phases], axis=0),
            skeleton)}
    return {"foliage": f_new}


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
                     "and bent with it (a palm/fern frond or a SpeedTree frond).",
                     "pairs = cartões de folíolos em pares; spine = um cartão inteiro por caule escolhido, "
                     "esticado ao longo dele e curvado com ele (uma fronde de palmeira/samambaia ou do SpeedTree).")),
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
        skeleton)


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
        srng = R.stream(ctx.seed, si)
        roll0 = float(srng.random()) * 2.0 * np.pi
        ts = np.clip(start + (end - start) * (np.arange(count) + 0.5) / count, 0.0, 1.0)
        T, N, B = transport_frames(s.points)
        pt_t = s.t_of_points()
        pos, tan, r = _sample_many(s.points, s.radii, pt_t, ts)
        i = np.clip(np.searchsorted(pt_t, ts), 0, len(pt_t) - 1)
        nrm = _units(N[i] - tan * _dot(N[i], tan)[:, None])
        rolls = roll0 + np.arange(count) * GOLDEN_ANGLE
        out = np.cos(rolls)[:, None] * nrm + np.sin(rolls)[:, None] * np.cross(tan, nrm)
        size = np.empty(count)
        var_u = np.empty(count)
        phase = np.empty(count)
        for k in range(count):
            lrng = R.stream(ctx.seed, si, k)
            t = float(ts[k])
            size[k] = max(0.005, P.sample(p["size"], lrng, along_stem=t, along_parent=t))
            var_u[k] = lrng.random()
            phase[k] = lrng.random()
        y = _units(tan)
        x0 = _units(np.cross(y, out))
        z0 = out
        x = ca * x0 + sa * z0
        z = -sa * x0 + ca * z0
        rows["pos"].append(pos + out * (r * 0.95)[:, None])
        rows["x"].append(x)
        rows["y"].append(y)
        rows["z"].append(z)
        rows["size"].append(size)
        rows["var"].append(np.clip(np.searchsorted(cum, var_u * cum[-1], side="right"), 0, len(cum) - 1))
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
            lrng = R.stream(ctx.seed, si, k)
            t = start + (end - start) * float(lrng.random())
            ts[k] = t
            rolls[k] = float(lrng.random()) * 2.0 * np.pi
            size[k] = max(0.005, P.sample(p["size"], lrng, along_stem=t, along_parent=t))
            var_u[k] = lrng.random()
            phase[k] = lrng.random()
        pos, tan, r = _sample_many(s.points, s.radii, pt_t, ts)
        i = np.clip(np.searchsorted(pt_t, ts), 0, len(pt_t) - 1)
        nrm = _units(N[i] - tan * _dot(N[i], tan)[:, None])
        out = np.cos(rolls)[:, None] * nrm + np.sin(rolls)[:, None] * np.cross(tan, nrm)
        y0 = _units(tan)
        z0 = out
        x0 = _units(np.cross(y0, z0))
        rows["x"].append(ca * x0 + sa * y0)
        rows["y"].append(-sa * x0 + ca * y0)
        rows["z"].append(z0)
        rows["pos"].append(pos + out * r[:, None])
        rows["size"].append(size)
        rows["var"].append(np.clip(np.searchsorted(cum, var_u * cum[-1], side="right"), 0, len(cum) - 1))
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
