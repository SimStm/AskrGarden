"""The ``tree_output`` node: gathers meshes and holds LOD, wind, impostor and export settings."""

from __future__ import annotations

from .base import H, NodeSpec, Param, Port, register

IMPOSTOR_DEFAULT = {"enabled": False, "grid": 8, "layout": "hemi", "frame_px": 256, "normal_scale": 0.5,
                    "strips": 8, "source_lod": 0, "extra_maps": False}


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
              help=H("Octahedral impostor as the last LOD: enabled, grid (6/8/12), layout (hemi/full), frame_px, "
                     "normal_scale, strips, source_lod, extra_maps.",
                     "Impostor octaédrico como último LOD: enabled, grid (6/8/12), layout (hemi/full), frame_px, "
                     "normal_scale, strips, source_lod, extra_maps.")),
    ],
    evaluate=eval_tree_output,
))
