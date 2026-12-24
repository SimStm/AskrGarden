"""Meshers: bark tubes, leaf cards, imported meshes."""

from __future__ import annotations

import os

import numpy as np

from .. import params as P
from .. import rng as R
from ..material import DEFAULT_BARK, DEFAULT_LEAF
from ..mesh import Mesh, cards, empty
from ..mesh.tube import Relief, Weld, stem_phase, stem_wind, tube_mesh
from ..skeleton import Skeleton, dots, units
from .base import H, NodeSpec, Param, Port, register
from .generators import SELECT_OPTIONS
from .saved import read_rows, source_stems


def _trunk_radius(skel: Skeleton) -> float:
    lv0 = [float(s.radii[0]) for s in skel.stems if s.level == 0]
    return max(lv0) if lv0 else max((float(s.radii[0]) for s in skel.stems), default=0.1)


def _parse_levels(ctx, text: str) -> set[int]:
    wanted: set[int] = set()
    bad: list[str] = []
    for token in text.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            wanted.add(int(token))
        except ValueError:
            bad.append(token)
    if bad:
        ctx.warn("levels: ignoring invalid values " + ", ".join(repr(b) for b in bad))
    return wanted


def _relief(p) -> Relief | None:
    lumps, foot = p["trunk_relief"], float(p["root_flare"])
    flat = not isinstance(lumps, dict) and not lumps
    if flat and foot <= 0:
        return None
    return Relief(None if flat else lambda t: np.maximum(P.along_stem_array(lumps, t), 0.0), p["trunk_relief_lumps"],
                  foot, p["root_flare_height"], lambda x: (1.0 - x) ** 2.2, p["root_flare_pinch"], p["root_flare_ridges"])


def eval_bark_mesher(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    mat = inputs["material"] or DEFAULT_BARK
    name = p["mesh_name"] or "bark"
    if not skel.stems:
        ctx.warn("no stems to mesh")
        return {"mesh": empty(name, mat, "bark")}
    detail = float(ctx.options.get("detail", 1.0))
    keep = None
    levels_text = str(p.get("levels", "") or "").strip()
    if levels_text:
        wanted = _parse_levels(ctx, levels_text)
        keep = np.array([s.level in wanted for s in skel.stems], bool)
        if not keep.any():
            ctx.warn("levels filter matches no stems")
            return {"mesh": empty(name, mat, "bark")}
    sources = {x.strip() for x in str(p.get("source_nodes", "") or "").split(",") if x.strip()}
    if sources:
        made = np.array([s.node in sources for s in skel.stems], bool)
        keep = made if keep is None else (keep & made)
        if not keep.any():
            ctx.warn("source nodes filter matches no stems")
            return {"mesh": empty(name, mat, "bark")}
    if detail < 1.0:
        # drop the thinnest stems first (by base radius rank); trunks always stay
        r = np.array([s.radii[0] for s in skel.stems])
        order = np.argsort(-r, kind="stable")
        n_keep = max(1, int(np.ceil(len(r) * detail ** p["lod_stem_power"])))
        lod_keep = np.zeros(len(r), bool)
        lod_keep[order[:n_keep]] = True
        lod_keep |= np.array([s.level == 0 for s in skel.stems])
        # a kept stem needs its parent
        for i, s in enumerate(skel.stems):
            if lod_keep[i] and s.parent >= 0 and not lod_keep[s.parent]:
                lod_keep[i] = False
        keep = lod_keep if keep is None else (keep & lod_keep)
    m = tube_mesh(skel, mat, name, p["radial_segments_min"], p["radial_segments_max"], p["length_resolution"],
                  int(p["uv_tiles_around"]), p["uv_offset_jitter"], p["caps"], R.sub_seed(ctx.seed, 1), detail, keep, _relief(p),
                  p["radial_falloff"], Weld(p["weld"], p["weld_above"]) if p["weld"] > 0 else None)
    return {"mesh": m}


register(NodeSpec(
    type="bark_mesher", category="meshers", lod_aware=True,
    label=H("Bark mesher", "Malha da casca"),
    help=H("Turns stems into bark tubes with tiling UVs (whole tiles around, true length along).",
           "Transforma caules em tubos de casca com UV repetida (ladrilhos inteiros em volta, comprimento real ao longo)."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems to mesh.", "Caules a transformar em malha.")),
            Port("material", "material", optional=True, help=H("Bark material.", "Material da casca."))],
    outputs=[Port("mesh", "mesh", help=H("Bark mesh.", "Malha da casca."))],
    params=[
        Param("mesh_name", "string", "bark", label=H("Mesh name", "Nome da malha"),
              help=H("Name of the mesh in exported files.", "Nome da malha nos arquivos exportados.")),
        Param("radial_segments_min", "int", 4, min=3, max=64, label=H("Sides (thin)", "Lados (fino)"),
              help=H("Sides around the thinnest stems.", "Lados em volta dos caules mais finos.")),
        Param("radial_segments_max", "int", 12, min=3, max=64, label=H("Sides (thick)", "Lados (grosso)"),
              help=H("Sides around the trunk.", "Lados em volta do tronco.")),
        Param("radial_falloff", "float", 0.5, min=0.1, max=3, label=H("Sides falloff", "Queda dos lados"),
              help=H("How fast thinner stems lose sides: 0.5 = slowly; 1 = in step with their radius.",
                     "Com que rapidez caules mais finos perdem lados: 0.5 = devagar; 1 = junto com o raio.")),
        Param("length_resolution", "float", 3.0, min=0.2, max=50, label=H("Rings per meter", "Anéis por metro"),
              help=H("Rings along each stem per meter (original points are always kept).",
                     "Anéis ao longo de cada caule por metro (os pontos originais sempre ficam).")),
        Param("uv_tiles_around", "int", 0, min=0, max=32, label=H("Tiles around", "Ladrilhos em volta"),
              help=H("Texture tiles around each stem; 0 = automatic from the radius and the material tile size.",
                     "Ladrilhos da textura em volta de cada caule; 0 = automático pelo raio e pelo ladrilho do material.")),
        Param("uv_offset_jitter", "float", 1.0, min=0, max=1, label=H("UV jitter", "Variação de UV"),
              help=H("Random UV offset per stem to hide repeats.", "Deslocamento aleatório de UV por caule para esconder repetições.")),
        Param("caps", "bool", True, label=H("Close tips", "Fechar pontas"),
              help=H("Close the tip of each tube.", "Fecha a ponta de cada tubo.")),
        Param("levels", "string", "", label=H("Levels", "Níveis"),
              help=H("Skeleton levels to mesh, comma separated (0,1,2); empty = all.",
                     "Níveis do esqueleto para gerar malha, separados por vírgula (0,1,2); vazio = todos.")),
        Param("source_nodes", "string", "", label=H("Source nodes", "Nós de origem"),
              help=H("Only mesh stems made by these node ids, comma separated; empty = all.",
                     "Só gera malha dos caules criados por estes nós, separados por vírgula; vazio = todos.")),
        Param("lod_stem_power", "float", 1.0, min=0.2, max=4, group="lod", label=H("LOD stem drop", "Corte de caules no LOD"),
              help=H("Lower LODs keep detail^power of the stems, thickest first.",
                     "LODs menores mantêm detalhe^potência dos caules, os mais grossos primeiro.")),
        Param("trunk_relief", "float", 0.0, min=0, max=3, varying=True, group="shape",
              label=H("Trunk relief", "Relevo do tronco"),
              help=H("Lumps on the trunk, as a share of its radius; a curve sets where along the trunk.",
                     "Saliências no tronco, como parte do raio; uma curva define onde ao longo do tronco.")),
        Param("trunk_relief_lumps", "float", 3.0, min=1, max=16, group="shape",
              label=H("Relief lumps", "Saliências em volta"),
              help=H("How many lumps go around the trunk.", "Quantas saliências dão a volta no tronco.")),
        Param("root_flare", "float", 0.0, min=0, max=12, group="shape", label=H("Root flare", "Alargamento da raiz"),
              help=H("How much wider the trunk gets at the ground, as a share of its radius.",
                     "Quanto o tronco alarga no chão, como parte do raio.")),
        Param("root_flare_height", "float", 0.25, min=0, max=1, group="shape",
              label=H("Flare height", "Altura do alargamento"),
              help=H("Part of the trunk where the flare fades out.", "Parte do tronco em que o alargamento some.")),
        Param("root_flare_pinch", "float", 0.5, min=0, max=1, group="shape",
              label=H("Flare pinch", "Aperto do alargamento"),
              help=H("0 = wide all around; 1 = only narrow ridges stand out.",
                     "0 = largo em toda a volta; 1 = só cristas estreitas aparecem.")),
        Param("root_flare_ridges", "float", 3.0, min=1, max=16, group="shape",
              label=H("Flare ridges", "Cristas do alargamento"),
              help=H("How many ridges go around the foot of the trunk.",
                     "Quantas cristas dão a volta no pé do tronco.")),
        Param("weld", "float", 0.0, min=0, max=2, group="shape", label=H("Branch weld", "Emenda dos galhos"),
              help=H("Opens the foot of each branch onto the bark it leaves from, this many branch radii past it; 0 = off.",
                     "Abre o pé de cada galho sobre a casca de onde ele sai, este tanto de raios do galho além dele; 0 = desligado.")),
        Param("weld_above", "float", 0.1, min=0, max=1, group="shape", label=H("Weld above", "Emendar acima de"),
              help=H("Branches thinner than this share of the trunk are not welded.",
                     "Galhos mais finos que esta parte do tronco não são emendados.")),
    ],
    evaluate=eval_bark_mesher,
))


def _lod_leaves(foliage, detail: float, seed: int, cluster_below: float):
    """Fewer, larger leaves for a lower LOD (leaf area kept), or card clusters below ``cluster_below``."""
    from .foliage import Foliage

    n = foliage.count
    if detail >= 1.0 or n == 0:
        return foliage
    keys = R.stream(seed, 99).random(n)
    if detail >= cluster_below:
        idx = np.nonzero(keys < detail)[0]
        if len(idx) == 0:
            idx = np.array([int(keys.argmin())])
        f = foliage.subset(idx)
        scale = np.sqrt(n / len(idx))
        return Foliage(f.positions, f.xaxis, f.yaxis, f.zaxis, f.sizes * scale, f.variants, f.stems, f.phases,
                       f.skeleton, f.bend)
    # clusters: leaves grouped on a grid; one bigger card per cell, area kept
    lo, hi = foliage.positions.min(0), foliage.positions.max(0)
    cells = max(2, int(round(6 * detail / max(cluster_below, 1e-3))) + 2)
    size = np.maximum((hi - lo) / cells, 1e-3)
    key = np.floor((foliage.positions - lo) / size).astype(int)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    groups = np.unique(inv)
    rows = []
    for g in groups:
        members = np.nonzero(inv == g)[0]
        first = members[0]
        area = float((foliage.sizes[members] ** 2).sum())
        rows.append((foliage.positions[members].mean(0), first, np.sqrt(area) * 0.8))
    idx = np.array([r[1] for r in rows])
    f = foliage.subset(idx)
    return Foliage(np.array([r[0] for r in rows]), f.xaxis, f.yaxis, f.zaxis, np.array([r[2] for r in rows]),
                   f.variants, f.stems, f.phases, f.skeleton, f.bend)


def eval_leaf_mesher(ctx, inputs, p):
    foliage = inputs["foliage"].visible() if inputs["foliage"] is not None else None
    mat = inputs["material"] or DEFAULT_LEAF
    name = p["mesh_name"] or "leaves"
    if foliage is None or foliage.count == 0:
        return {"mesh": empty(name, mat, "leaves")}
    if mat.keep < 1.0:  # fallen leaves: the same ones in every LOD
        foliage = foliage.subset(np.nonzero(R.stream(ctx.seed, 73).random(foliage.count) < mat.keep)[0])
        if foliage.count == 0:
            return {"mesh": empty(name, mat, "leaves")}
    detail = float(ctx.options.get("detail", 1.0))
    f = _lod_leaves(foliage, detail, ctx.seed, p["cluster_below"])
    card = p["card"]
    if card == "custom" and inputs.get("custom_card") is None:
        ctx.warn("card is custom but no mesh is connected to custom_card; using quads")
        card = "quad"
    if detail < p["cluster_below"] and card == "cross":
        card = "quad"
    shape = cards.LeafShape(int(p["subdiv_x"]), int(p["subdiv_y"]), float(p["fold"]), float(p["curl"]),
                            float(p["cup"]), float(p["twist"]), float(p["shape_jitter"]))
    rand = None
    if shape.jitter > 0 and card != "custom":
        rand = R.stream(ctx.seed, 71).random((f.count, 4)) * 2.0 - 1.0  # per-leaf fold, curl, cup, twist
    m = cards.card_mesh(f, mat, name, card, p["pivot"], p["normals"], p["crown_amount"],
                        _trunk_radius(foliage.skeleton), inputs.get("custom_card"), shape, rand, detail,
                        detail < p["cluster_below"], bend_along_stem=bool(p.get("bend_along_stem", False)))
    return {"mesh": m}


register(NodeSpec(
    type="leaf_mesher", category="meshers", lod_aware=True,
    label=H("Leaf mesher", "Malha das folhas"),
    help=H("Turns leaf placements into cards (quads, crossed quads or your own card mesh).",
           "Transforma as posições de folha em cartões (quads, quads cruzados ou um cartão próprio)."),
    inputs=[Port("foliage", "foliage", help=H("Leaf placements.", "Posições das folhas.")),
            Port("material", "material", optional=True, help=H("Leaf material.", "Material das folhas.")),
            Port("custom_card", "mesh", optional=True,
                 help=H("Optional card mesh: x across, y up from the base, z normal; height 1.",
                        "Cartão opcional: x de lado, y para cima a partir da base, z normal; altura 1."))],
    outputs=[Port("mesh", "mesh", help=H("Leaf mesh.", "Malha das folhas."))],
    params=[
        Param("mesh_name", "string", "leaves", label=H("Mesh name", "Nome da malha"),
              help=H("Name of the mesh in exported files.", "Nome da malha nos arquivos exportados.")),
        Param("card", "enum", "quad", options=("quad", "cross", "custom"), label=H("Card", "Cartão"),
              help=H("quad = one plane; cross = two crossed planes; custom = the connected mesh.",
                     "quad = um plano; cross = dois planos cruzados; custom = a malha conectada.")),
        Param("pivot", "enum", "base", options=("base", "center"), label=H("Pivot", "Pivô"),
              help=H("Where the card attaches: its base or its centre.", "Onde o cartão se prende: na base ou no centro.")),
        Param("normals", "enum", "crown", options=("flat", "crown"), label=H("Normals", "Normais"),
              help=H("flat = card normal; crown = blended toward the crown's outside for soft shading.",
                     "flat = normal do cartão; crown = misturada para fora da copa para sombreamento suave.")),
        Param("crown_amount", "float", 0.6, min=0, max=1, label=H("Crown blend", "Mistura da copa"),
              help=H("How much crown normals replace card normals.", "Quanto as normais da copa substituem as do cartão.")),
        Param("subdiv_x", "int", 1, min=1, max=8, label=H("Columns", "Colunas"),
              help=H("Quads across each card (quad and cross cards; custom meshes are left as they are). Raised to 2 "
                     "when fold is set and to 4 when cup is set.",
                     "Quads na largura de cada cartão (cartões quad e cross; malhas custom ficam como são). Sobe "
                     "para 2 se houver dobra e para 4 se houver concavidade.")),
        Param("subdiv_y", "int", 1, min=1, max=8, label=H("Rows", "Linhas"),
              help=H("Quads along each card's length. Raised to at least 3 when curl, twist or shape variation is set.",
                     "Quads no comprimento de cada cartão. Sobe para pelo menos 3 se houver curvatura, torção ou "
                     "variação de forma.")),
        Param("fold", "float", 0.0, min=-1, max=1, label=H("Fold", "Dobra"),
              help=H("V-fold along the midrib: the sides lift toward the card normal (about 60 degrees per side at 1; "
                     "negative folds the other way). Needs 2 columns; a single column is raised to 2.",
                     "Dobra em V ao longo da nervura central: as laterais sobem para a normal do cartão (cerca de 60 "
                     "graus por lado em 1; negativo dobra ao contrário). Precisa de 2 colunas; 1 coluna vira 2.")),
        Param("curl", "float", 0.0, min=-1, max=1, label=H("Curl", "Curvatura"),
              help=H("Bends the card along its length as an arc, tip toward the normal (up to 90 degrees at 1). "
                     "Rows are raised to at least 3.",
                     "Curva o cartão no comprimento como um arco, ponta para a normal (até 90 graus em 1). As linhas "
                     "sobem para pelo menos 3.")),
        Param("cup", "float", 0.0, min=-1, max=1, label=H("Cup", "Concavidade"),
              help=H("Bends the card across its width as a smooth arc (a rounder fold, up to 120 degrees in total). "
                     "Columns are raised to at least 4.",
                     "Curva o cartão na largura como um arco suave (uma dobra mais redonda, até 120 graus no total). "
                     "As colunas sobem para pelo menos 4.")),
        Param("twist", "float", 0.0, min=-1, max=1, label=H("Twist", "Torção"),
              help=H("Twists the card around its midrib from base to tip (up to 90 degrees at the tip). Rows are "
                     "raised to at least 3.",
                     "Torce o cartão em volta da nervura central da base à ponta (até 90 graus na ponta). As linhas "
                     "sobem para pelo menos 3.")),
        Param("shape_jitter", "float", 0.0, min=0, max=1, label=H("Shape variation", "Variação de forma"),
              help=H("Random per-leaf variation of fold, curl, cup and twist (seeded, so builds are repeatable). "
                     "Lower LODs use fewer subdivisions and clusters stay flat.",
                     "Variação aleatória por folha de dobra, curvatura, concavidade e torção (com semente, então a "
                     "malha é repetível). LODs menores usam menos subdivisões e os agrupamentos ficam planos.")),
        Param("cluster_below", "float", 0.15, min=0, max=1, group="lod", label=H("Clusters below", "Agrupar abaixo de"),
              help=H("LODs with detail below this merge leaves into few large cards.",
                     "LODs com detalhe abaixo disso juntam as folhas em poucos cartões grandes.")),
        Param("bend_along_stem", "bool", False, label=H("Bend along stem", "Curvar ao longo do caule"),
              help=H("Bend custom cards along the stem each grows on, from base to tip (like a palm frond).",
                     "Curva cartões personalizados ao longo do caule em que crescem, da base à ponta "
                     "(como uma fronde de palmeira).")),
    ],
    evaluate=eval_leaf_mesher,
))


# ---- cap / knots (dome geometry on stems) ------------------------------------------------------------------------


def _domes(name: str, mat, seed_uv, radius, height, segments: int, slope: float, lip_height: float, lip_thickness: float,
           origin, ua, va, ax, wind, rings: int = 4, bottom: bool = True) -> Mesh:
    """One dome per row, as one mesh: rim at ``origin``, apex at ``height`` along ``ax`` (``ua, va, ax`` right-handed).

    ``slope`` (0-1) flattens the profile toward a cone; a collar of ``lip_height * radius`` extends below the rim,
    widened by ``lip_thickness * radius``. ``rings``: bands from rim to apex. A flat disk closes the ``bottom``. ``wind``: flutter, phase, bend, pivot (3)
    and level per dome. ``seed_uv``: texture offset per dome.
    """
    m = len(radius)
    tile_h = max(float(mat.tile_size_m), 1e-3)
    tiles = np.maximum(1, np.rint(2.0 * np.pi * radius / tile_h))
    r = np.maximum(radius, 1e-5)
    seg = max(3, int(segments))
    nr = seg + 1
    theta = np.linspace(0.0, 2.0 * np.pi, nr)
    ct, st = np.cos(theta), np.sin(theta)
    slope = float(np.clip(slope, 0.0, 1.0))
    h = np.maximum(height, 0.0) * (1.0 - 0.5 * slope)
    v = np.arange(1, max(1, int(rings))) / max(1, int(rings))
    phi = v * np.pi / 2.0
    rads = [r] + [r * max(k, 0.0) for k in np.cos(phi) * (1.0 - slope) + (1.0 - v) * slope]
    zs = [np.zeros(m)] + [h * k for k in np.sin(phi)]
    if lip_height > 0:
        rads.insert(0, r * (1.0 + max(float(lip_thickness), 0.0)))
        zs.insert(0, -float(lip_height) * r)
    rads, zs = np.stack(rads, 1), np.stack(zs, 1)  # (m, rows)
    rows = rads.shape[1]
    # axisymmetric normals from the meridional profile tangent (dr, dz): outward normal = (dz, -dr)
    if rows > 1:
        dr, dz = np.gradient(rads, axis=1), np.gradient(zs, axis=1)
    else:  # only the rim: straight to the apex
        dr, dz = -rads, h[:, None] - zs
    ln = np.sqrt(dr * dr + dz * dz)
    nr_ = np.where(ln > 1e-12, dz / np.maximum(ln, 1e-12), 1.0)
    nz_ = np.where(ln > 1e-12, -dr / np.maximum(ln, 1e-12), 0.0)
    nv = rows * nr + 2  # the rings, the apex, the centre of the bottom
    local = np.zeros((3, m, nv, 3))  # position, normal, tangent
    body = slice(0, rows * nr)

    def ring(across: np.ndarray, along: np.ndarray):
        return np.stack([(across[:, :, None] * ct).reshape(m, -1), (across[:, :, None] * st).reshape(m, -1),
                         np.repeat(along, nr, axis=1)], 2)

    local[0, :, body] = ring(rads, zs)
    local[1, :, body] = ring(nr_, nz_)
    local[2, :, body] = np.tile(np.stack([-st, ct, np.zeros(nr)], 1), (rows, 1))
    local[0, :, -2, 2], local[0, :, -1, 2] = h, zs[:, 0]
    local[1, :, -2, 2], local[1, :, -1, 2] = 1.0, -1.0
    local[2, :, -2:, 0] = 1.0
    uv = np.empty((m, nv, 2))
    uv[:, body, 0] = np.tile(theta / (2.0 * np.pi), rows)[None] * tiles[:, None]
    uv[:, -2:, 0] = 0.5 * tiles[:, None]
    uv[:, :, 1] = -(local[0, :, :, 2] / tile_h)
    uv += np.asarray(seed_uv)[:, None]
    pos, nrm, tan = (a[..., 0:1] * ua[:, None] + a[..., 1:2] * va[:, None] + a[..., 2:3] * ax[:, None] for a in local)
    pos = pos + np.asarray(origin)[:, None]
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-12)
    tan = tan - nrm * (tan * nrm).sum(2, keepdims=True)
    lt = np.linalg.norm(tan, axis=2, keepdims=True)
    tan = np.where(lt > 1e-8, tan / np.maximum(lt, 1e-12), ua[:, None])
    a = (np.arange(rows - 1)[:, None] * nr + np.arange(seg)[None, :]).ravel()
    top, low = (rows - 1) * nr + np.arange(seg), np.arange(seg)
    tris = np.concatenate([
        np.stack([a, a + 1, a + nr], 1), np.stack([a + 1, a + nr + 1, a + nr], 1),
        np.stack([top, top + 1, np.full(seg, nv - 2)], 1), np.stack([np.full(seg, nv - 1), low + 1, low], 1)[:seg * bottom]])
    flutter, phase, bend, pivot, level_n = wind

    def flat(x, k: int) -> np.ndarray:
        return np.ascontiguousarray(x, np.float32).reshape(-1, k)

    def each(*columns) -> np.ndarray:
        return np.repeat(np.stack([np.broadcast_to(c, (m,)) for c in columns], 1), nv, axis=0).astype(np.float32)

    return Mesh(name, mat, flat(pos, 3), flat(nrm, 3), np.c_[flat(tan, 3), np.ones(m * nv, np.float32)], flat(uv, 2),
                each(flutter, phase, bend, 1.0), each(pivot[:, 0], pivot[:, 1]), each(pivot[:, 2], level_n),
                (tris[None] + (np.arange(m) * nv)[:, None, None]).reshape(-1, 3).astype(np.uint32), "bark")


def _stem_rows(skel: Skeleton, ids: np.ndarray, t: np.ndarray) -> tuple:
    """Wind data at ``t`` of the stems ``ids``, for ``_domes``."""
    stems = [skel.stems[i] for i in ids]
    flutter, bend, level_n = stem_wind(np.array([s.level for s in stems]), np.array([float(s.radii[0]) for s in stems]), t,
                                       _trunk_radius(skel), skel.max_level)
    return flutter, stem_phase(stems), bend, np.array([s.points[0] for s in stems]), level_n


def eval_cap(ctx, inputs, p):
    skel: Skeleton = inputs.get("skeleton") or Skeleton()
    mat = inputs.get("material") or DEFAULT_BARK
    if not skel.stems:
        ctx.warn("no stems to cap")
        return {"mesh": empty("cap", mat, "bark")}
    sel = source_stems(skel, skel.select(p["select"]), str(p["source_node"] or ""))
    if p["saved"]:
        sel = [sel[k] for k in p["saved"] if isinstance(k, int) and 0 <= k < len(sel)]
    if not sel:
        ctx.warn("no stems selected for the cap")
        return {"mesh": empty("cap", mat, "bark")}
    ids = np.array([i for i in sel if len(skel.stems[i].points) > 1 and not skel.gone[i]], int)
    if not len(ids):
        ctx.warn("no stems to cap")
        return {"mesh": empty("cap", mat, "bark")}
    table = skel.table
    end = table.sizes[ids] - 1
    r = table.radii[ids, end]
    radius = np.maximum(np.where(r <= 1e-6, table.radii[ids, 0], r) * float(p["size"]), 1e-4)
    T, N, B = (f[ids, end] for f in table.frames)
    u = R.doubles(ctx.seed, skel.numbers[ids][:, None], 3)  # roll, then the texture offset
    c, s = np.cos(u[:, 0] * 2.0 * np.pi)[:, None], np.sin(u[:, 0] * 2.0 * np.pi)[:, None]
    return {"mesh": _domes("cap", mat, u[:, 1:], radius, radius * float(p["height"]), p["segments"], p["slope"],
                           p["lip_height"], p["lip_thickness"], table.points[ids, end], c * N + s * B, -s * N + c * B, T,
                           _stem_rows(skel, ids, np.ones(len(ids))), p["rings"], p["bottom"])}


register(NodeSpec(
    type="cap", category="meshers",
    label=H("Cap", "Topo"),
    help=H("Closes and flares the tips of the selected stems with a small dome (optional collar below the rim).",
           "Fecha e alarga as pontas dos caules escolhidos com uma pequena cúpula (colar opcional abaixo da borda)."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems whose tips get a cap.", "Caules cujas pontas recebem um topo.")),
            Port("material", "material", optional=True, help=H("Bark material.", "Material da casca."))],
    outputs=[Port("mesh", "mesh", help=H("Cap mesh.", "Malha dos topos."))],
    params=[
        Param("select", "enum", "level_0", options=SELECT_OPTIONS, label=H("Stems", "Caules"),
              help=H("Which stems get a cap.", "Quais caules recebem um topo.")),
        Param("size", "float", 1.0, min=0.05, max=5, label=H("Size", "Tamanho"),
              help=H("Cap radius as a multiplier of the stem tip radius (base radius if the tip is a point).",
                     "Raio do topo como múltiplo do raio da ponta do caule (raio da base se a ponta for um ponto).")),
        Param("height", "float", 0.8, min=0.0, max=4, label=H("Height", "Altura"),
              help=H("Dome height as a multiplier of the cap radius.",
                     "Altura da cúpula como múltiplo do raio do topo.")),
        Param("lip_height", "float", 0.0, min=0, max=2, label=H("Lip height", "Altura do lábio"),
              help=H("Collar height below the rim, as a multiplier of the cap radius (0 = none).",
                     "Altura do colar abaixo da borda, como múltiplo do raio do topo (0 = nenhum).")),
        Param("lip_thickness", "float", 0.0, min=0, max=2, label=H("Lip thickness", "Espessura do lábio"),
              help=H("Collar widening as a fraction of the cap radius.",
                     "Alargamento do colar como fração do raio do topo.")),
        Param("slope", "float", 0.0, min=0, max=1, label=H("Slope", "Achatamento"),
              help=H("Flattens the dome: 0 = hemisphere-like, 1 = flatter cone-like.",
                     "Achata a cúpula: 0 = como uma semiesfera, 1 = mais chata, como um cone.")),
        Param("segments", "int", 8, min=3, max=24, label=H("Sides", "Lados"),
              help=H("Sides around each cap.", "Lados em volta de cada topo.")),
        Param("rings", "int", 4, min=1, max=8, label=H("Rings", "Anéis"),
              help=H("Bands from the rim to the top; 1 = a plain cone.", "Faixas da borda ao topo; 1 = um cone simples.")),
        Param("bottom", "bool", True, label=H("Closed bottom", "Fundo fechado"),
              help=H("Closes the underside. Turn it off on stem ends, where nobody sees it.",
                     "Fecha a parte de baixo. Desligue na ponta de caules, onde ninguém a vê.")),
        Param("source_node", "string", "", label=H("Source node", "Nó de origem"),
              help=H("Only cap stems grown by this node id; empty = any.",
                     "Só tampa caules crescidos por este nó; vazio = qualquer um.")),
        Param("saved", "list", [], group="advanced", label=H("Only these stems", "Só estes caules"),
              help=H("Which of the chosen stems get a cap, counted from 0; empty = all of them.",
                     "Quais dos caules escolhidos recebem um topo, contados de 0; vazio = todos.")),
    ],
    evaluate=eval_cap,
))


def eval_knots(ctx, inputs, p):
    skel: Skeleton = inputs.get("skeleton") or Skeleton()
    mat = inputs.get("material") or DEFAULT_BARK
    name = "knots"
    if not skel.stems:
        ctx.warn("no stems to bulge with knots")
        return {"mesh": empty(name, mat, "bark")}
    sel = source_stems(skel, skel.select(p["select"]), str(p["source_node"] or ""))
    count = int(p["count"])
    if not sel or count <= 0:
        ctx.warn("no knots were placed (check select and count)")
        return {"mesh": empty(name, mat, "bark")}
    start = float(p["range_start"])
    end = float(p["range_end"])
    if end < start:
        start, end = end, start
    ids = np.array([i for i in sel if len(skel.stems[i].points) > 1 and not skel.gone[i]], int)
    if not len(ids):
        ctx.warn("no knots were placed (check select and count)")
        return {"mesh": empty(name, mat, "bark")}
    table = skel.table
    places = read_rows(ctx, p["saved"], sel) if p["saved"] else []
    places = [(i, at[0]) for _, i, at in places if len(skel.stems[i].points) > 1 and not skel.gone[i]]
    if places:
        ids, at = np.array([i for i, _ in places]), np.stack([a for _, a in places])
        steps = np.linspace(0.0, 1.0, 201)
        near = [np.linalg.norm(table.sample(np.full(201, i), steps)[0] - a, axis=1).argmin() for i, a in places]
        t = steps[near]
    else:
        u = R.doubles(ctx.seed, skel.numbers[ids][:, None], 2 * count)  # places along the stem, then places around it
        ids = np.repeat(ids, count)
        t = np.clip(start + (end - start) * u[:, :count].ravel(), 0.0, 1.0)
        theta = (u[:, count:].ravel() * 2.0 * np.pi)[:, None]
    pos, tan, r = table.sample(ids, t)
    n = table.frames[1][ids, np.clip((table.t[ids] <= t[:, None]).sum(1) - 1, 0, table.sizes[ids] - 1)]
    n = units(n - tan * dots(n, tan)[:, None])
    if places:
        away = at - pos - tan * dots(at - pos, tan)[:, None]
        out = np.where(np.linalg.norm(away, axis=1, keepdims=True) > 1e-6, units(away), n)
    else:
        out = np.cos(theta) * n + np.sin(theta) * np.cross(tan, n)
    radius = np.maximum(r * float(p["size"]), 1e-4)
    return {"mesh": _domes(name, mat, np.zeros((len(ids), 2)), radius, radius * float(p["height"]), p["segments"], 0.0, 0.0,
                           0.0, pos + out * r[:, None], tan, np.cross(out, tan), out, _stem_rows(skel, ids, t))}


register(NodeSpec(
    type="knots", category="meshers",
    label=H("Knots", "Nós"),
    help=H("Adds burls and knot bumps to the selected stems.",
           "Adiciona protuberâncias e nós aos caules escolhidos."),
    inputs=[Port("skeleton", "skeleton", help=H("Stems that carry the knots.", "Caules que levam os nós.")),
            Port("material", "material", optional=True, help=H("Bark material.", "Material da casca."))],
    outputs=[Port("mesh", "mesh", help=H("Knots mesh.", "Malha dos nós."))],
    params=[
        Param("select", "enum", "level_0", options=SELECT_OPTIONS, label=H("Stems", "Caules"),
              help=H("Which stems carry knots.", "Quais caules levam nós.")),
        Param("count", "int", 4, min=0, max=64, label=H("Count", "Quantidade"),
              help=H("Knot bumps per selected stem.", "Protuberâncias por caule escolhido.")),
        Param("range_start", "float", 0.15, min=0, max=1, label=H("Start", "Início"),
              help=H("Where the knots start on the stem (0 base, 1 tip).",
                     "Onde os nós começam no caule (0 base, 1 ponta).")),
        Param("range_end", "float", 0.85, min=0, max=1, label=H("End", "Fim"),
              help=H("Where the knots end on the stem.", "Onde os nós terminam no caule.")),
        Param("size", "float", 1.0, min=0.1, max=3, label=H("Size", "Tamanho"),
              help=H("Bump radius as a multiplier of the local stem radius.",
                     "Raio da protuberância como múltiplo do raio local do caule.")),
        Param("height", "float", 0.7, min=0.1, max=3, label=H("Height", "Altura"),
              help=H("How far each bump protrudes, as a multiplier of its radius.",
                     "Quanto cada protuberância sai para fora, como múltiplo do seu raio.")),
        Param("segments", "int", 8, min=3, max=24, label=H("Sides", "Lados"),
              help=H("Sides around each bump.", "Lados em volta de cada protuberância.")),
        Param("source_node", "string", "", label=H("Source node", "Nó de origem"),
              help=H("Only stems grown by this node id carry knots; empty = any.",
                     "Só caules crescidos por este nó levam nós; vazio = qualquer um.")),
        Param("saved", "list", [], group="advanced", label=H("Saved positions", "Posições salvas"),
              help=H("Places kept from an imported file: stem, then x, y, z in meters. They replace the count and the range.",
                     "Lugares guardados de um arquivo importado: caule, depois x, y, z em metros. Substituem a quantidade e "
                     "o trecho.")),
    ],
    evaluate=eval_knots,
))


def eval_mesh_input(ctx, inputs, p):
    from ..io import read_mesh

    path = p["path"]
    if not path:
        ctx.warn("no file chosen")
        return {"mesh": empty("input", DEFAULT_LEAF, "custom")}
    full = os.path.normpath(os.path.join(ctx.base_dir, path))
    if not os.path.isfile(full):
        ctx.warn(f"file not found: {path}")
        return {"mesh": empty("input", DEFAULT_LEAF, "custom")}
    mat = inputs.get("material")
    m = read_mesh(full)
    m.positions = m.positions * float(p["scale"])
    if mat is not None:
        m.material = mat
    m.kind = "custom"
    m.name = p["mesh_name"] or os.path.splitext(os.path.basename(path))[0]
    return {"mesh": m}


register(NodeSpec(
    type="mesh_input", category="meshers",
    label=H("Mesh input", "Malha importada"),
    help=H("Reads a GLB, glTF, OBJ or FBX mesh: a custom leaf card, a fruit, or a reference.",
           "Lê uma malha GLB, glTF, OBJ ou FBX: um cartão de folha próprio, um fruto ou uma referência."),
    inputs=[Port("material", "material", optional=True, help=H("Material to use.", "Material a usar."))],
    outputs=[Port("mesh", "mesh", help=H("The mesh (all parts joined).", "A malha (todas as partes juntas)."))],
    params=[
        Param("path", "path", None, label=H("File", "Arquivo"),
              help=H("Mesh file relative to the project.", "Arquivo da malha relativo ao projeto.")),
        Param("scale", "float", 1.0, min=0.0001, max=1000, label=H("Scale", "Escala"),
              help=H("Multiplies positions.", "Multiplica as posições.")),
        Param("mesh_name", "string", "", label=H("Mesh name", "Nome da malha"),
              help=H("Name in exported files (empty = file name).", "Nome nos arquivos exportados (vazio = nome do arquivo).")),
    ],
    evaluate=eval_mesh_input,
))
