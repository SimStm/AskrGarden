"""Leaf placement.

A ``Foliage`` value is a set of leaf cards: base position, an orthonormal frame (x = across the card, y = from base to
tip, z = card normal), size, atlas variant, the stem each leaf grows on and a 0-1 phase for wind.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .. import params as P
from .. import rng as R
from ..skeleton import UP, Skeleton, transport_frames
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


def eval_leaves(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    sel = skel.select(p["select"])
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
