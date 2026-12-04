"""Meshers: bark tubes, leaf cards, imported meshes."""

from __future__ import annotations

import os

import numpy as np

from .. import rng as R
from ..material import DEFAULT_BARK, DEFAULT_LEAF
from ..mesh import cards, empty
from ..mesh.tube import tube_mesh
from ..skeleton import Skeleton
from .base import H, NodeSpec, Param, Port, register


def _trunk_radius(skel: Skeleton) -> float:
    lv0 = [float(s.radii[0]) for s in skel.stems if s.level == 0]
    return max(lv0) if lv0 else max((float(s.radii[0]) for s in skel.stems), default=0.1)


def eval_bark_mesher(ctx, inputs, p):
    skel: Skeleton = inputs["skeleton"] or Skeleton()
    mat = inputs["material"] or DEFAULT_BARK
    name = p["mesh_name"] or "bark"
    if not skel.stems:
        ctx.warn("no stems to mesh")
        return {"mesh": empty(name, mat, "bark")}
    detail = float(ctx.options.get("detail", 1.0))
    keep = None
    if detail < 1.0:
        # drop the thinnest stems first (by base radius rank); trunks always stay
        r = np.array([s.radii[0] for s in skel.stems])
        order = np.argsort(-r, kind="stable")
        n_keep = max(1, int(np.ceil(len(r) * detail ** p["lod_stem_power"])))
        keep = np.zeros(len(r), bool)
        keep[order[:n_keep]] = True
        keep |= np.array([s.level == 0 for s in skel.stems])
        # a kept stem needs its parent
        for i, s in enumerate(skel.stems):
            if keep[i] and s.parent >= 0 and not keep[s.parent]:
                keep[i] = False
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
                        detail < p["cluster_below"])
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
    ],
    evaluate=eval_leaf_mesher,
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
