"""The ``pbr_material`` node."""

from __future__ import annotations

import os

from .. import cutout, seasons
from ..material import Material, read_manifest, texture_ref
from .base import H, NodeSpec, Param, Port, register

TEX_HELP = {
    "base_color": H("Albedo (sRGB); its alpha cuts leaves out.", "Cor base (sRGB); o alpha recorta as folhas."),
    "opacity": H("Coverage when the alpha is not in the base colour (white = solid).",
                 "Cobertura quando o alpha não está na cor base (branco = sólido)."),
    "normal": H("Tangent-space normal map; set its convention (opengl or directx).",
                "Mapa de normal em espaço tangente; informe a convenção (opengl ou directx)."),
    "roughness": H("Roughness, 1 = rough (a smoothness map with invert: true).",
                   "Rugosidade, 1 = áspero (um mapa de smoothness com invert: true)."),
    "metallic": H("Metallic, almost always empty for trees.", "Metálico, quase sempre vazio em árvores."),
    "occlusion": H("Ambient occlusion, white = open.", "Oclusão de ambiente, branco = aberto."),
    "height": H("Height, white = high (16-bit kept).", "Altura, branco = alto (16 bits mantidos)."),
    "translucency": H("Light through the leaf (colour x amount).", "Luz que atravessa a folha (cor x quantidade)."),
    "tint_mask": H("Where per-instance tint applies (white = full).", "Onde a variação de cor por instância age (branco = total)."),
    "emissive": H("Emitted light (sRGB), rarely used.", "Luz emitida (sRGB), raramente usada."),
}


TEX_LABEL = {
    "base_color": ("Color map", "Mapa de cor"), "opacity": ("Opacity map", "Mapa de opacidade"),
    "normal": ("Normal map", "Mapa normal"), "roughness": ("Roughness map", "Mapa de rugosidade"),
    "metallic": ("Metallic map", "Mapa metálico"), "occlusion": ("Occlusion map", "Mapa de oclusão"),
    "height": ("Height map", "Mapa de altura"), "translucency": ("Translucency map", "Mapa de translucidez"),
    "tint_mask": ("Tint mask", "Máscara de cor"), "emissive": ("Emission map", "Mapa de emissão"),
}


def eval_pbr_material(ctx, inputs, p):
    base = ctx.base_dir
    textures = {}
    extras = {}
    manifest_rel = p.get("pbrgen_manifest") or None
    if manifest_rel:
        mpath = os.path.normpath(os.path.join(base, manifest_rel))
        if os.path.isfile(mpath):
            slots, extras, notes = read_manifest(mpath, base)
            for slot, value in slots.items():
                ref = texture_ref(slot, value, base)
                if ref:
                    textures[slot] = ref
            for n in notes:
                ctx.warn(n)
        else:
            ctx.warn(f"PBRGenerator manifest not found: {manifest_rel}")
    for slot in TEX_HELP:
        ref = texture_ref(slot, p.get(slot), base)
        if ref:
            textures[slot] = ref  # explicit slots win over the manifest
    for slot, ref in textures.items():
        if not os.path.isfile(ref.abs_path):
            ctx.warn(f"texture for {slot} not found: {ref.path}")
        low = os.path.basename(ref.path).lower()
        if slot == "normal" and ref.normal_convention == "opengl" and ("_dx" in low or "_n_dx" in low):
            ctx.warn(f"{ref.path} looks like a DirectX normal map (name hint); set normal_convention to directx if so")
    atlas = tuple(tuple(map(float, r)) for r in (p["atlas"] or [[0, 0, 1, 1]]))
    cutouts = tuple(cutout.read(row) for row in p["cutouts"][:len(atlas)])
    for i, (row, cut) in enumerate(zip(p["cutouts"], cutouts)):
        if cut is None and isinstance(row, dict) and row.get("outline"):
            ctx.warn(f"the cutout of region {i} crosses itself or has no area; that region uses a plain card")
    m = Material(
        name=p["name"] or ctx.node_id,
        textures=textures,
        base_color_factor=tuple(map(float, p["base_color_factor"])),
        roughness_factor=float(p["roughness_factor"]),
        metallic_factor=float(p["metallic_factor"]),
        normal_scale=float(p["normal_scale"]),
        occlusion_strength=float(p["occlusion_strength"]),
        alpha_mode=p["alpha_mode"],
        alpha_cutoff=float(p["alpha_cutoff"]),
        double_sided=bool(p["double_sided"]),
        tile_size_m=float(extras.get("tile_size_m", p["tile_size_m"])) if p["tile_size_from_manifest"] else float(p["tile_size_m"]),
        atlas=atlas,
        cutouts=cutouts if any(cutouts) else (),
        translucency_factor=float(p["translucency_factor"]),
        source_manifest=manifest_rel,
    )
    return {"material": seasons.dress(m, p["seasons"], ctx.options.get("season") or "", base, ctx.warn)}


SPEC = register(NodeSpec(
    type="pbr_material", category="materials", season_aware=True,
    label=H("PBR material", "Material PBR"),
    help=H("Textures and factors of one material (bark or leaves). Can be filled from a PBRGenerator manifest.",
           "Texturas e fatores de um material (casca ou folhas). Pode ser preenchido por um manifesto do PBRGenerator."),
    inputs=[],
    outputs=[Port("material", "material", help=H("The material.", "O material."))],
    params=[
        Param("name", "string", "", label=H("Name", "Nome"),
              help=H("Material name in the exported files (empty = node id).",
                     "Nome do material nos arquivos exportados (vazio = id do node).")),
        Param("pbrgen_manifest", "path", None, label=H("PBRGenerator manifest", "Manifesto do PBRGenerator"),
              help=H("A <prefix>_manifest.json from PBRGenerator; fills every slot with its colour space and normal convention.",
                     "Um <prefixo>_manifest.json do PBRGenerator; preenche todos os slots com espaço de cor e convenção do normal.")),
        *[Param(slot, "texture", None, group="textures", label=H(*TEX_LABEL[slot]),
                help=TEX_HELP[slot]) for slot in TEX_HELP],
        Param("base_color_factor", "list", [1.0, 1.0, 1.0, 1.0], label=H("Colour", "Cor"),
              help=H("RGBA multiplier (linear); the colour when there is no texture.",
                     "Multiplicador RGBA (linear); a cor quando não há textura.")),
        Param("roughness_factor", "float", 1.0, min=0, max=1, label=H("Roughness", "Rugosidade"),
              help=H("Roughness multiplier.", "Multiplicador da rugosidade.")),
        Param("metallic_factor", "float", 0.0, min=0, max=1, label=H("Metallic", "Metálico"),
              help=H("Metallic multiplier.", "Multiplicador do metálico.")),
        Param("normal_scale", "float", 1.0, min=0, max=4, label=H("Normal strength", "Força do normal"),
              help=H("Strength of the normal map.", "Força do mapa de normal.")),
        Param("occlusion_strength", "float", 1.0, min=0, max=1, label=H("Occlusion strength", "Força da oclusão"),
              help=H("How much the occlusion map darkens.", "Quanto o mapa de oclusão escurece.")),
        Param("alpha_mode", "enum", "opaque", options=("opaque", "mask"), label=H("Alpha", "Alpha"),
              help=H("opaque for bark; mask cuts leaves out at the cutoff.",
                     "opaque para casca; mask recorta as folhas no limite.")),
        Param("alpha_cutoff", "float", 0.5, min=0, max=1, label=H("Alpha cutoff", "Limite do alpha"),
              help=H("Alpha below this is cut away.", "Alpha abaixo disso é recortado.")),
        Param("double_sided", "bool", False, label=H("Two-sided", "Dois lados"),
              help=H("Render both faces (leaves).", "Desenha as duas faces (folhas).")),
        Param("tile_size_m", "float", 1.0, min=0.01, max=100, label=H("Tile size", "Tamanho do ladrilho"),
              help=H("World size of one texture tile in meters (bark: sets UV density).",
                     "Tamanho real de um ladrilho da textura em metros (casca: define a densidade de UV).")),
        Param("tile_size_from_manifest", "bool", True, label=H("Tile size from manifest", "Ladrilho do manifesto"),
              help=H("Use the manifest's physical tile size when it has one.",
                     "Usa o tamanho físico do ladrilho do manifesto quando houver.")),
        Param("atlas", "list", [[0.0, 0.0, 1.0, 1.0]], label=H("Atlas regions", "Regiões do atlas"),
              help=H("Leaf regions [u0, v0, u1, v1] in the texture (v down, glTF); the leaf base is at v1.",
                     "Regiões de folha [u0, v0, u1, v1] na textura (v para baixo, glTF); a base da folha fica em v1.")),
        Param("cutouts", "list", [], label=H("Leaf cutouts", "Recortes das folhas"),
              help=H("The mesh of the card of each atlas region: an outline that hugs the leaf, so less empty space is "
                     "drawn. Drawn in the Cutout and mesh panel of the materials workspace. Quad and cross cards use it.",
                     "A malha do cartão de cada região do atlas: um contorno justo na folha, para desenhar menos espaço "
                     "vazio. Desenhado no painel Recorte e malha do espaço Materiais. Vale para cartões quad e cross.")),
        Param("seasons", "object", {}, group="season", label=H("Leaves by season", "Folhas por estação"),
              help=H("How these leaves look in each season: another colour or picture, and the part of the leaves left. "
                     "The season being built is chosen in the 3D view or in the tree output.",
                     "Como estas folhas ficam em cada estação: outra cor ou imagem, e quantas folhas sobram. A estação "
                     "gerada é escolhida na vista 3D ou na saída da árvore.")),
        Param("translucency_factor", "float", 0.0, min=0, max=1, label=H("Translucency", "Translucência"),
              help=H("How much light passes through (leaves).", "Quanta luz atravessa (folhas).")),
    ],
    evaluate=eval_pbr_material,
))
DEFAULTS = {p.name: p.default for p in SPEC.params}
