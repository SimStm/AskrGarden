"""Meshers: bark tubes, leaf cards, imported meshes."""

from __future__ import annotations

import os

import numpy as np

from .. import rng as R
from ..material import DEFAULT_BARK, DEFAULT_LEAF
from ..mesh import Mesh, cards, empty
from ..mesh.tube import stem_wind, tube_mesh
from ..skeleton import Skeleton, any_perpendicular, transport_frames
from .base import H, NodeSpec, Param, Port, register
from .generators import SELECT_OPTIONS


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
                  int(p["uv_tiles_around"]), p["uv_offset_jitter"], p["caps"], R.sub_seed(ctx.seed, 1), detail, keep)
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
        Param("lod_stem_power", "float", 1.0, min=0.2, max=4, group="lod", label=H("LOD stem drop", "Corte de caules no LOD"),
              help=H("Lower LODs keep detail^power of the stems, thickest first.",
                     "LODs menores mantêm detalhe^potência dos caules, os mais grossos primeiro.")),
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
                       f.skeleton)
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
                   f.variants, f.stems, f.phases, f.skeleton)


def eval_leaf_mesher(ctx, inputs, p):
    foliage = inputs["foliage"]
    mat = inputs["material"] or DEFAULT_LEAF
    name = p["mesh_name"] or "leaves"
    if foliage is None or foliage.count == 0:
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
              help=H("Bend custom cards along the stem each grows on, from base to tip (like a SpeedTree frond).",
                     "Curva cartões personalizados ao longo do caule em que crescem, da base à ponta "
                     "(como uma fronde do SpeedTree).")),
    ],
    evaluate=eval_leaf_mesher,
))


# ---- cap / knots (dome geometry on stems) ------------------------------------------------------------------------


def _dome_local(radius: float, height: float, segments: int, slope: float, lip_height: float, lip_thickness: float,
                tiles: int, tile_h: float):
    """A dome in local coords (x, y radial; z along the axis): rim at z = 0, apex at +height.

    Returns ``(positions, normals, tangents, uv, triangles)`` with outward winding. ``slope`` (0-1) flattens the
    profile toward a cone; a collar of ``lip_height * radius`` extends below the rim, widened by
    ``lip_thickness * radius``. A flat disk closes the bottom.
    """
    r = max(float(radius), 1e-5)
    seg = max(3, int(segments))
    nr = seg + 1
    theta = np.linspace(0.0, 2.0 * np.pi, nr)
    ct, st = np.cos(theta), np.sin(theta)
    slope = float(np.clip(slope, 0.0, 1.0))
    rows: list[tuple[float, float]] = []
    if lip_height > 0:
        rows.append((r * (1.0 + max(float(lip_thickness), 0.0)), -float(lip_height) * r))
    rows.append((r, 0.0))
    n_rings = 4
    h_eff = max(float(height), 0.0) * (1.0 - 0.5 * slope)
    for i in range(1, n_rings):
        v = i / n_rings
        phi = v * np.pi / 2.0
        rho = np.cos(phi) * (1.0 - slope) + (1.0 - v) * slope
        rows.append((r * max(rho, 0.0), h_eff * np.sin(phi)))
    nrow = len(rows)
    rads = np.array([rad for rad, _ in rows], float)
    zs = np.array([z for _, z in rows], float)
    # axisymmetric normals from the meridional profile tangent (dr, dz): outward normal = (dz, -dr)
    dra = np.gradient(rads)
    dza = np.gradient(zs)
    ln = np.sqrt(dra * dra + dza * dza)
    nr_ = np.where(ln > 1e-12, dza / np.maximum(ln, 1e-12), 1.0)
    nz_ = np.where(ln > 1e-12, -dra / np.maximum(ln, 1e-12), 0.0)
    P, N, TG, UV = [], [], [], []
    for k, (rad, z) in enumerate(rows):
        P.append(np.stack([rad * ct, rad * st, np.full(nr, z)], axis=1))
        N.append(np.stack([ct * nr_[k], st * nr_[k], np.full(nr, nz_[k])], axis=1))
        TG.append(np.stack([-st, ct, np.zeros(nr)], axis=1))
        UV.append(np.stack([(theta / (2.0 * np.pi)) * tiles, np.full(nr, -(z / tile_h))], axis=1))
    apex = nrow * nr
    P.append(np.array([[0.0, 0.0, h_eff]]))
    N.append(np.array([[0.0, 0.0, 1.0]]))
    TG.append(np.array([[1.0, 0.0, 0.0]]))
    UV.append(np.array([[0.5 * tiles, -(h_eff / tile_h)]]))
    z_bottom = float(zs[0])
    bottom = apex + 1
    P.append(np.array([[0.0, 0.0, z_bottom]]))
    N.append(np.array([[0.0, 0.0, -1.0]]))
    TG.append(np.array([[1.0, 0.0, 0.0]]))
    UV.append(np.array([[0.5 * tiles, -(z_bottom / tile_h)]]))
    P = np.concatenate(P, axis=0)
    N = np.concatenate(N, axis=0)
    TG = np.concatenate(TG, axis=0)
    UV = np.concatenate(UV, axis=0)
    i = np.arange(nrow - 1)[:, None] * nr
    j = np.arange(seg)[None, :]
    a = (i + j).ravel()
    b = a + 1
    c = a + nr
    d = c + 1
    quads = np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])
    top = (nrow - 1) * nr + np.arange(seg)
    apex_tris = np.stack([top, top + 1, np.full(seg, apex)], axis=1)
    ring0 = np.arange(seg)
    bottom_tris = np.stack([np.full(seg, bottom), ring0 + 1, ring0], axis=1)
    tris = np.concatenate([quads, apex_tris, bottom_tris]).astype(np.int64)
    return P, N, TG, UV, tris


def _wind_attrs(s, t: float, trunk_r: float, max_level: int):
    flutter, phase, bend, pivot, level_n = stem_wind(s, np.array([t]), trunk_r, max_level)
    return float(flutter[0]), float(phase), float(bend[0]), pivot, float(level_n)


def _bake_dome(dome, origin: np.ndarray, ua: np.ndarray, va: np.ndarray, ax: np.ndarray, wind) -> tuple:
    """Place a local dome in a world frame (ua, va, ax = right-handed) and add wind vertex data."""
    pos_l, nrm_l, tan_l, uv, tris = dome
    pos = origin + pos_l[:, 0:1] * ua + pos_l[:, 1:2] * va + pos_l[:, 2:3] * ax
    nrm = nrm_l[:, 0:1] * ua + nrm_l[:, 1:2] * va + nrm_l[:, 2:3] * ax
    tan = tan_l[:, 0:1] * ua + tan_l[:, 1:2] * va + tan_l[:, 2:3] * ax
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    tan = tan - nrm * np.einsum("ij,ij->i", tan, nrm)[:, None]
    lt = np.linalg.norm(tan, axis=1, keepdims=True)
    tan = np.where(lt > 1e-8, tan / np.maximum(lt, 1e-12), np.broadcast_to(ua, tan.shape))
    flutter, phase, bend, pivot, level_n = wind
    n = len(pos)
    col = np.tile(np.array([flutter, phase, bend, 1.0]), (n, 1))
    u1 = np.tile(pivot[:2], (n, 1))
    u2 = np.tile(np.array([pivot[2], level_n]), (n, 1))
    return pos, nrm, tan, uv, col, u1, u2, tris


def _pack_mesh(name: str, mat, pieces: list) -> Mesh:
    if not pieces:
        return empty(name, mat, "bark")
    base = 0
    P, N, TG, UV, C, U1, U2, I = [], [], [], [], [], [], [], []
    for pos, nrm, tan, uv, col, u1, u2, tris in pieces:
        n = len(pos)
        P.append(pos)
        N.append(nrm)
        TG.append(np.concatenate([tan, np.ones((n, 1))], axis=1))
        UV.append(uv)
        C.append(col)
        U1.append(u1)
        U2.append(u2)
        I.append(tris + base)
        base += n
    f32 = lambda a: np.concatenate(a).astype(np.float32)  # noqa: E731
    return Mesh(name, mat, f32(P), f32(N), f32(TG), f32(UV), f32(C), f32(U1), f32(U2),
                np.concatenate(I).astype(np.uint32), "bark")


def eval_cap(ctx, inputs, p):
    skel: Skeleton = inputs.get("skeleton") or Skeleton()
    mat = inputs.get("material") or DEFAULT_BARK
    if not skel.stems:
        ctx.warn("no stems to cap")
        return {"mesh": empty("cap", mat, "bark")}
    sel = skel.select(p["select"])
    if not sel:
        ctx.warn("no stems selected for the cap")
        return {"mesh": empty("cap", mat, "bark")}
    segments = max(3, int(p["segments"]))
    slope = float(p["slope"])
    lip_height = float(p["lip_height"])
    lip_thickness = float(p["lip_thickness"])
    tile_h = max(float(mat.tile_size_m), 1e-3)
    trunk_r = _trunk_radius(skel)
    max_level = skel.max_level
    pieces = []
    for si in sel:
        s = skel.stems[si]
        if len(s.points) < 2 or len(s.radii) == 0:
            continue
        r_tip = float(s.radii[-1])
        if r_tip <= 1e-6:
            r_tip = float(s.radii[0])
        radius = max(r_tip * float(p["size"]), 1e-4)
        height = radius * float(p["height"])
        tiles = max(1, int(round(2.0 * np.pi * radius / tile_h)))
        T, N, B = transport_frames(s.points)
        srng = R.stream(ctx.seed, si)
        roll = float(srng.random()) * 2.0 * np.pi
        cr, sr = float(np.cos(roll)), float(np.sin(roll))
        ua = cr * N[-1] + sr * B[-1]
        va = -sr * N[-1] + cr * B[-1]
        pos_l, nrm_l, tan_l, uv, tris = _dome_local(radius, height, segments, slope, lip_height, lip_thickness, tiles,
                                                    tile_h)
        dome = (pos_l, nrm_l, tan_l, uv + srng.random(2), tris)
        wind = _wind_attrs(s, 1.0, trunk_r, max_level)
        pieces.append(_bake_dome(dome, s.points[-1], ua, va, T[-1], wind))
    if not pieces:
        ctx.warn("no stems to cap")
        return {"mesh": empty("cap", mat, "bark")}
    return {"mesh": _pack_mesh("cap", mat, pieces)}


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
    sel = skel.select(p["select"])
    count = int(p["count"])
    if not sel or count <= 0:
        ctx.warn("no knots were placed (check select and count)")
        return {"mesh": empty(name, mat, "bark")}
    start = float(p["range_start"])
    end = float(p["range_end"])
    if end < start:
        start, end = end, start
    size = float(p["size"])
    height = float(p["height"])
    segments = max(3, int(p["segments"]))
    tile_h = max(float(mat.tile_size_m), 1e-3)
    trunk_r = _trunk_radius(skel)
    max_level = skel.max_level
    pieces = []
    for si in sel:
        s = skel.stems[si]
        if len(s.points) < 2 or len(s.radii) == 0:
            continue
        T, N, B = transport_frames(s.points)
        pt_t = s.t_of_points()
        srng = R.stream(ctx.seed, si)
        ts = start + (end - start) * srng.random(count)
        thetas = srng.random(count) * 2.0 * np.pi
        for k in range(count):
            t = float(np.clip(ts[k], 0.0, 1.0))
            pos, tan, r_local = s.sample(t, pt_t)
            idx = min(max(int(np.searchsorted(pt_t, t, side="right")) - 1, 0), len(pt_t) - 1)
            n0 = N[idx] - tan * float(np.dot(N[idx], tan))
            ln = float(np.linalg.norm(n0))
            n0 = n0 / ln if ln > 1e-9 else any_perpendicular(tan)
            b0 = np.cross(tan, n0)
            out = np.cos(float(thetas[k])) * n0 + np.sin(float(thetas[k])) * b0
            bump_r = max(float(r_local) * size, 1e-4)
            bump_h = bump_r * height
            tiles = max(1, int(round(2.0 * np.pi * bump_r / tile_h)))
            dome = _dome_local(bump_r, bump_h, segments, 0.0, 0.0, 0.0, tiles, tile_h)
            origin = pos + out * float(r_local)
            wind = _wind_attrs(s, t, trunk_r, max_level)
            pieces.append(_bake_dome(dome, origin, tan, np.cross(out, tan), out, wind))
    if not pieces:
        ctx.warn("no knots were placed (check select and count)")
        return {"mesh": empty(name, mat, "bark")}
    return {"mesh": _pack_mesh(name, mat, pieces)}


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
