"""The ``tree_output`` node: gathers meshes and holds LOD, wind, impostor and export settings."""

from __future__ import annotations

from .base import H, NodeSpec, Param, Port, register

# How this tree answers the wind: the exported vertex data says where each vertex bends, these say by how much and how
# fast, at wind strength 1. The preview and the engine shaders use the same numbers (knowledge/product/engine-data.md).
WIND_PROFILE = {
    "sway_deg": "wind_sway", "sway_hz": "wind_sway_speed",
    "branch_deg": "wind_branch", "branch_hz": "wind_branch_speed", "branch_independence": "wind_independence",
    "flutter_m": "wind_flutter", "flutter_hz": "wind_flutter_speed", "twist_m": "wind_twist",
}

IMPOSTOR_DEFAULT = {"enabled": False, "grid": 8, "layout": "hemi", "frame_px": 256, "normal_scale": 0.5,
                    "strips": 8, "source_lod": 0, "extra_maps": False}

# what an export can ask for in place of the node's own numbers (atlas side: 1024, 2048, 4096, 8192). Measured against the
# tree itself: at the same memory more views beat more pixels, because leaves break where far apart views are blended.
IMPOSTOR_QUALITY = {
    "light": {"grid": 8, "frame_px": 128, "normal_scale": 0.5},
    "standard": {"grid": 8, "frame_px": 256, "normal_scale": 0.5},
    "high": {"grid": 16, "frame_px": 256, "normal_scale": 0.5},
    "max": {"grid": 16, "frame_px": 512, "normal_scale": 0.5},
}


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
         "camera moves and leaves that break less; the atlas grows with it. 16 at 256 px looks better than 8 at 512 px, "
         "in the same memory. 12 has no smaller copies for the distance (mip maps), so it can shimmer.",
         "A árvore é fotografada de grid x grid direções: 8 = 64 vistas. Mais vistas = troca mais suave quando a "
         "câmera se move e folhas que quebram menos; o atlas cresce junto. 16 com 256 px fica melhor que 8 com 512 px, "
         "na mesma memória. 12 não tem cópias menores para a distância (mip maps), então pode cintilar."),
       options=(6, 8, 12, 16)),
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


def wind_profile(params: dict) -> dict:
    """The wind numbers of a ``tree_output`` node, as written into ``extras.treegen.wind.profile`` and ``_export.json``."""
    return {k: round(float(params[name]), 6) for k, name in WIND_PROFILE.items()}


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
        Param("season", "enum", "none", options=("none", "spring", "summer", "autumn", "winter"),
              label=H("Season", "Estação"),
              help=H("Season the tree is built and exported in. Each leaf material says how it looks in it.",
                     "Estação em que a árvore é gerada e exportada. Cada material de folha diz como fica nela.")),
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
        Param("leaf_instances", "bool", False, group="engine", label=H("Leaves as instances", "Folhas como instâncias"),
              help=H("GLB, glTF and USD files keep each leaf shape once, with the list of places where it is drawn, instead of "
                     "every leaf as triangles. For leaves with many triangles, in engines that draw instances. The program "
                     "that opens the file must know the extension EXT_mesh_gpu_instancing (glTF) or PointInstancer (USD).",
                     "Os arquivos GLB, glTF e USD guardam cada forma de folha uma vez, com a lista de lugares onde ela "
                     "aparece, em vez de todas as folhas em triângulos. Para folhas com muitos triângulos, em engines que "
                     "desenham instâncias. O programa que abre o arquivo precisa conhecer a extensão "
                     "EXT_mesh_gpu_instancing (glTF) ou o PointInstancer (USD).")),
        Param("shadow_proxy", "bool", False, group="engine", label=H("Shadow proxies", "Malhas de sombra"),
              help=H("Also write a cheaper shadow-casting mesh per LOD.", "Grava também uma malha de sombra mais barata por LOD.")),
        Param("collision", "bool", True, group="engine", label=H("Collision capsules", "Cápsulas de colisão"),
              help=H("Write trunk and bough capsules into the export metadata.",
                     "Grava cápsulas do tronco e dos galhos principais nos metadados de exportação.")),
        Param("collision_saved", "list", [], group="engine", label=H("Saved capsules", "Cápsulas salvas"),
              help=H("Capsules written instead of the measured ones, one row each: x, y, z of both ends and the radius, "
                     "in meters. An imported file fills it. Empty = measured from the trunk and boughs.",
                     "Cápsulas gravadas no lugar das medidas, uma linha cada: x, y, z das duas pontas e o raio, em "
                     "metros. Um arquivo importado preenche. Vazio = medidas do tronco e dos galhos.")),
        Param("bones", "bool", False, group="bones", label=H("Export bones", "Exportar ossos"),
              help=H("Also export a skeleton and the weight of each vertex (GLB, glTF and FBX), for engines that move "
                     "the tree with physics or animation. The wind shader does not need it.",
                     "Exporta também um esqueleto e o peso de cada vértice (GLB, glTF e FBX), para engines que movem a "
                     "árvore com física ou animação. O shader de vento não precisa disto.")),
        Param("bone_levels", "int", 1, min=0, max=4, group="bones", label=H("Down to level", "Até o nível"),
              help=H("Deepest level of branches with bones of their own: 0 = only the trunk. The rest follows the place it "
                     "grows on.",
                     "Último nível de galhos com ossos próprios: 0 = só o tronco. O resto acompanha o lugar onde nasce.")),
        Param("bones_per_stem", "int", 3, min=1, max=12, group="bones", label=H("Bones per branch", "Ossos por galho"),
              help=H("Bones on the longest stem; shorter ones get fewer.",
                     "Ossos no caule mais comprido; os mais curtos recebem menos.")),
        Param("bones_max", "int", 64, min=2, max=256, group="bones", label=H("At most", "No máximo"),
              help=H("Bones in the whole tree; the biggest branches get theirs first.",
                     "Ossos na árvore inteira; os galhos maiores recebem primeiro.")),
        Param("wind_sway", "float", 3.0, min=0, max=30, group="wind", label=H("Whole tree: distance", "Árvore inteira: distância"),
              help=H("How far the top of the tree leans in a full wind, in degrees.",
                     "Quanto o topo da árvore se inclina no vento máximo, em graus.")),
        Param("wind_sway_speed", "float", 0.25, min=0.02, max=3, group="wind",
              label=H("Whole tree: frequency", "Árvore inteira: frequência"),
              help=H("Swings of the whole tree per second. Tall trees swing slowly, small plants fast.",
                     "Balanços da árvore inteira por segundo. Árvores altas balançam devagar, plantas pequenas depressa.")),
        Param("wind_branch", "float", 12.0, min=0, max=60, group="wind", label=H("Branches: distance", "Galhos: distância"),
              help=H("How far the tip of a branch bends about its base in a full wind, in degrees.",
                     "Quanto a ponta de um galho dobra em torno da base no vento máximo, em graus.")),
        Param("wind_branch_speed", "float", 0.6, min=0.02, max=5, group="wind",
              label=H("Branches: frequency", "Galhos: frequência"),
              help=H("Swings of a branch per second; thinner levels go a little faster.",
                     "Balanços de um galho por segundo; níveis mais finos vão um pouco mais rápido.")),
        Param("wind_independence", "float", 0.35, min=0, max=1, group="wind",
              label=H("Branches: independence", "Galhos: independência"),
              help=H("0 = every branch bends straight along the wind; 1 = each one goes its own way.",
                     "0 = todos os galhos dobram na direção do vento; 1 = cada um vai para um lado.")),
        Param("wind_flutter", "float", 0.03, min=0, max=0.3, group="wind", label=H("Leaves: tremble", "Folhas: tremor"),
              help=H("How far leaf edges move up and down in a full wind, in metres.",
                     "Quanto a borda das folhas sobe e desce no vento máximo, em metros.")),
        Param("wind_flutter_speed", "float", 2.5, min=0.1, max=12, group="wind",
              label=H("Leaves: frequency", "Folhas: frequência"),
              help=H("Leaf movements per second.", "Movimentos das folhas por segundo.")),
        Param("wind_twist", "float", 0.0, min=0, max=0.3, group="wind", label=H("Leaves: swing", "Folhas: giro"),
              help=H("How far leaf edges swing sideways, within the plane of the leaf, in metres.",
                     "Quanto a borda das folhas balança para os lados, no próprio plano da folha, em metros.")),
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
