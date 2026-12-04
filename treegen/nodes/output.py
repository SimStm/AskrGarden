"""The ``tree_output`` node: gathers meshes and holds LOD, wind, impostor and export settings."""

from __future__ import annotations

from .base import H, NodeSpec, Param, Port, register

IMPOSTOR_DEFAULT = {"enabled": False, "grid": 8, "layout": "hemi", "frame_px": 256, "normal_scale": 0.5,
                    "strips": 8, "source_lod": 0, "extra_maps": False}


def _f(name, kind, label, help_, **more):
    return {"name": name, "kind": kind, "label": label, "help": help_, **more}


# one labelled control per key of the impostor object (knowledge/product/impostors.md)
IMPOSTOR_FIELDS = (
    _f("enabled", "bool", H("Export the impostor", "Exportar o impostor"),
       H("Adds the impostor as the last LOD of every export (atlases, and the card in GLB/glTF). The preview can "
         "bake and show it even with this off.",
         "Inclui o impostor como último LOD em toda exportação (atlas, e o cartão em GLB/glTF). O preview consegue "
         "gerar e mostrar o impostor mesmo com isto desligado.")),
    _f("grid", "enum", H("Views per side", "Vistas por lado"),
       H("The tree is photographed from grid x grid directions: 8 = 64 views. More views = smoother change as the "
         "camera moves, but each view gets a smaller share of the atlas (or the atlas grows).",
         "A árvore é fotografada de grid x grid direções: 8 = 64 vistas. Mais vistas = troca mais suave quando a "
         "câmera se move, mas cada vista fica com menos espaço no atlas (ou o atlas cresce)."),
       options=(6, 8, 12)),
    _f("layout", "enum", H("Directions covered", "Direções cobertas"),
       H("hemi: only from the horizon up, right for anything standing on the ground (all views are useful). "
         "full: the whole sphere, also from below, for objects seen from any side (half the views point up).",
         "hemi: só do horizonte para cima, o certo para tudo que fica no chão (todas as vistas são úteis). "
         "full: a esfera inteira, também por baixo, para objetos vistos de qualquer lado (metade das vistas olha "
         "de baixo)."),
       options=("hemi", "full")),
    _f("frame_px", "enum", H("Pixels per view", "Pixels por vista"),
       H("Side of each view in the atlas. The atlas is grid x this: 8 x 256 = 2048 px. 512 is much sharper up "
         "close but takes about four times longer to bake and four times the memory.",
         "Lado de cada vista no atlas. O atlas tem grid x este valor: 8 x 256 = 2048 px. 512 fica bem mais nítido "
         "de perto, mas leva cerca de quatro vezes mais tempo para gerar e quatro vezes a memória."),
       options=(128, 256, 384, 512, 1024)),
    _f("normal_scale", "enum", H("Normal + depth size", "Tamanho do normal + profundidade"),
       H("Size of the normal and depth atlas relative to the colour atlas: 0.5 = half the side (a quarter of the "
         "memory). Lighting and parallax come from it; 1 is sharper.",
         "Tamanho do atlas de normal e profundidade em relação ao de cor: 0.5 = metade do lado (um quarto da "
         "memória). A luz e a paralaxe vêm dele; 1 fica mais nítido."),
       options=(0.25, 0.5, 1)),
    _f("strips", "enum", H("Card strips", "Faixas do cartão"),
       H("The card is cut into this many horizontal strips, each as wide as the tree at that height, so the "
         "engine draws fewer empty pixels. 8 strips = 16 triangles; 1 = a plain square of 2 triangles.",
         "O cartão é cortado nesse número de faixas horizontais, cada uma com a largura da árvore naquela altura, "
         "para a engine desenhar menos pixels vazios. 8 faixas = 16 triângulos; 1 = um quadrado simples de 2 "
         "triângulos."),
       options=(1, 2, 4, 8)),
    _f("source_lod", "int", H("LOD photographed", "LOD fotografado"),
       H("Which LOD of the tree is rendered into the views. 0 = the most detailed.",
         "Qual LOD da árvore é desenhado nas vistas. 0 = o mais detalhado."), min=0, max=8),
    _f("extra_maps", "bool", H("Mask atlas", "Atlas de máscara"),
       H("Also writes a mask atlas (R ambient occlusion, G roughness, B translucency) for engine shaders that "
         "use it.",
         "Grava também um atlas de máscara (R oclusão, G rugosidade, B translucência) para shaders de engine que "
         "usam."),
       ),
)


def eval_tree_output(ctx, inputs, p):
    meshes = [m for m in (inputs.get("meshes") or []) if m is not None]
    return {"result": {"meshes": meshes, "params": p}}


register(NodeSpec(
    type="tree_output", category="output", unique=True, lod_aware=True,
    label=H("Tree output", "Saída da árvore"),
    help=H("What gets built and exported: the meshes, the LOD chain, wind data and the impostor.",
           "O que é gerado e exportado: as malhas, a cadeia de LODs, os dados de vento e o impostor."),
    inputs=[Port("meshes", "mesh", multi=True, help=H("Meshes of the tree.", "Malhas da árvore."))],
    outputs=[],
    params=[
        Param("name", "string", "tree", label=H("Name", "Nome"),
              help=H("Base name of exported files and meshes.", "Nome base dos arquivos e malhas exportados.")),
        Param("species", "string", "", label=H("Species tag", "Espécie"),
              help=H("Free tag written into the export metadata (for scatter tools).",
                     "Etiqueta livre gravada nos metadados de exportação (para ferramentas de espalhamento).")),
        Param("lods", "list", [1.0, 0.5, 0.2], group="lod", label=H("LODs", "LODs"),
              help=H("Detail fraction of each LOD, from 1.0 (everything) down.",
                     "Fração de detalhe de cada LOD, de 1,0 (tudo) para baixo.")),
        Param("lod_screen_sizes", "list", [], group="lod", label=H("Switch sizes", "Tamanhos de troca"),
              help=H("Screen height fraction where each LOD ends (empty = suggested).",
                     "Fração da altura da tela onde cada LOD termina (vazio = sugerido).")),
        Param("wind_data", "bool", True, group="engine", label=H("Wind data", "Dados de vento"),
              help=H("Write wind data in vertex colour and UV2/UV3 (layout treegen_wind_v1).",
                     "Grava dados de vento na cor de vértice e em UV2/UV3 (layout treegen_wind_v1).")),
        Param("merge_by_material", "bool", True, group="engine", label=H("Merge by material", "Juntar por material"),
              help=H("One mesh part per material in each LOD.", "Uma parte de malha por material em cada LOD.")),
        Param("shadow_proxy", "bool", False, group="engine", label=H("Shadow proxies", "Malhas de sombra"),
              help=H("Also write a cheaper shadow-casting mesh per LOD.", "Grava também uma malha de sombra mais barata por LOD.")),
        Param("collision", "bool", True, group="engine", label=H("Collision capsules", "Cápsulas de colisão"),
              help=H("Write trunk and bough capsules into the export metadata.",
                     "Grava cápsulas do tronco e dos galhos principais nos metadados de exportação.")),
        Param("impostor", "object", dict(IMPOSTOR_DEFAULT), group="impostor", label=H("Impostor", "Impostor"),
              help=H("Octahedral impostor: the tree photographed from many directions into one atlas, drawn far "
                     "away as a single card that picks and blends the nearest views. It replaces thousands of "
                     "triangles with a few. Each field below has its own explanation.",
                     "Impostor octaédrico: a árvore fotografada de muitas direções num único atlas, desenhada de "
                     "longe como um só cartão que escolhe e mistura as vistas mais próximas. Troca milhares de "
                     "triângulos por poucos. Cada campo abaixo tem a sua explicação."),
              fields=IMPOSTOR_FIELDS),
    ],
    evaluate=eval_tree_output,
))
