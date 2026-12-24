"""Write the sample projects in samples/ (one per preset, plus a textured broadleaf).

The textured sample binds the PBRGenerator bark set (samples/textures/bark/bark_ropes_manifest.json) and the leaf
atlas made by scripts/make_sample_textures.py. Paths are relative to samples/.

Run: .venv\\Scripts\\python scripts\\make_samples.py
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import sample_pictures  # noqa: E402
from treegen import presets, project  # noqa: E402
from treegen import species
from treegen.nodes.base import REGISTRY  # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")

LEAF_ATLAS = [[0.0, 0.0, 0.5, 0.5], [0.5, 0.0, 1.0, 0.5], [0.0, 0.5, 0.5, 1.0], [0.5, 0.5, 1.0, 1.0]]


def _set(doc: dict, nid: str, **params) -> None:
    node = next(n for n in doc["graph"]["nodes"] if n["id"] == nid)
    node["params"] = REGISTRY[node["type"]].full_params({**node["params"], **params})


def broadleaf_textured() -> dict:
    doc = presets.broadleaf("Broadleaf textured")
    _set(doc, "bark_mat", pbrgen_manifest="textures/bark/bark_ropes_manifest.json",
         base_color={"path": "textures/bark/bark_ropes_BaseColor.png", "color_space": "srgb", "channel": "rgb"},
         base_color_factor=[1.0, 1.0, 1.0, 1.0], roughness_factor=1.0, tile_size_m=0.8,
         tile_size_from_manifest=False)
    _set(doc, "leaf_mat",
         base_color={"path": "textures/leaves/leaf_atlas_BaseColor.png", "color_space": "srgb", "channel": "rgba"},
         normal={"path": "textures/leaves/leaf_atlas_Normal.png", "normal_convention": "opengl"},
         base_color_factor=[1.0, 1.0, 1.0, 1.0], atlas=LEAF_ATLAS, alpha_cutoff=0.5,
         cutouts=species.cutouts_of("leaf_atlas", doc["graph"]["nodes"]))
    _set(doc, "leaves", atlas_variants=[1, 1, 1, 1])
    return doc


# preset -> bark family, tint, leaf picture, leaf size: the plain presets are colours only, the samples show pictures
DRESS = {
    "broadleaf": ("bark_oak", [0.95, 0.86, 0.74, 1.0], "twig_beech", 0.62),
    "colonized": ("bark_oak", [0.92, 0.82, 0.68, 1.0], "twig_oak", 0.62),
    "forked_oak": ("bark_oak", [0.92, 0.82, 0.68, 1.0], "twig_oak", 0.75),
    "birch": ("bark_birch", [1.0, 1.0, 1.0, 1.0], "twig_birch", 0.5),
    "conifer": ("bark_conifer", [1.0, 0.9, 0.8, 1.0], "twig_spruce", 0.9),
    "bush": ("bark_shrub", [1.0, 1.0, 1.0, 1.0], "twig_bush", 0.34),
}


def dress(doc: dict, bark: str, tint: list, leaf: str, size: float) -> dict:
    """``doc`` with a bark and a leaf picture of the library."""
    td = "library/textures"
    _set(doc, "bark_mat", pbrgen_manifest=f"{td}/{bark}/{bark}_manifest.json", base_color_factor=tint, roughness_factor=1.0)
    _set(doc, "leaf_mat", base_color={"path": f"{td}/{leaf}/{leaf}_basecolor.png", "color_space": "srgb", "channel": "rgba"},
         normal={"path": f"{td}/{leaf}/{leaf}_normal.png", "normal_convention": "opengl"}, alpha_mode="mask",
         base_color_factor=[1.0, 1.0, 1.0, 1.0], atlas=LEAF_ATLAS, alpha_cutoff=0.5,
         cutouts=species.cutouts_of(leaf, doc["graph"]["nodes"]))
    leaves = next(n["id"] for n in doc["graph"]["nodes"] if n["type"] == "leaves")
    _set(doc, leaves, atlas_variants=[1, 1, 1, 1], size={"value": size, "variance": round(size * 0.15, 3)})
    return doc


def fern() -> dict:
    """A shuttlecock of arching fronds: the palm graph, small and without a trunk to speak of."""
    doc = species.species_document("date_palm_small", "Fern", "library/textures")
    doc["seed"] = 31
    _set(doc, "trunk", length=0.1, base_radius=0.02, count=1, spread=0.0, spread_angle=0, flare=0.0)
    _set(doc, "fronds", count=22, range_start=0.5, length={"value": 0.75, "variance": 0.14},
         angle={"curve": [[0.5, 72], [1, 18]], "domain": "along_parent"},
         gravity={"curve": [[0.5, 75], [1, 55]], "domain": "along_parent"}, segments=12)
    _set(doc, "leaves", size={"curve": [[0, 0.2], [0.35, 0.24], [1, 0.08]], "domain": "along_parent"}, count=9, placement="opposite",
         range_start=0.12)
    _set(doc, "leaf_mat", base_color_factor=[0.8, 1.0, 0.62, 1.0])
    _set(doc, "bark_mat", base_color_factor=[0.3, 0.2, 0.12, 1.0], tile_size_m=0.2)
    _set(doc, "out", name="fern", species="fern")
    return doc


def grass_tuft() -> dict:
    """A tuft of long blades: fans of the sword-leaf picture that lean out and bend at the tips."""
    doc = presets.grass_tuft()
    _set(doc, "stems", count=9, length=0.1, spread=0.06, base_radius=0.005, lean_angle=0, wobble=0)
    node = next(n for n in doc["graph"]["nodes"] if n["id"] == "fronds")
    node["type"], node["params"] = "leaves", REGISTRY["leaves"].full_params({
        "select": "all", "count": 6, "range_start": 0.0, "size": {"value": 0.42, "variance": 0.1}, "angle": 24,
        "tilt": 20, "tip_cluster": 1})
    td = "library/textures/leaf_sword/leaf_sword"
    _set(doc, "leaf_mat", base_color={"path": f"{td}_basecolor.png", "color_space": "srgb", "channel": "rgba"},
         normal={"path": f"{td}_normal.png", "normal_convention": "opengl"}, alpha_cutoff=0.4,
         base_color_factor=[0.42, 0.66, 0.16, 1.0], cutouts=species.cutouts_of("leaf_sword", doc["graph"]["nodes"]))
    _set(doc, "foliage", subdiv_y=5, curl=0.7, fold=0.15, shape_jitter=0.4)
    return doc


def documents() -> dict[str, dict]:
    """File name -> document of every sample."""
    docs = {f"{k}.askrgarden": fn() for k, fn in presets.BASE_PRESETS.items()}  # species: make_library.py
    for name, clothes in DRESS.items():
        dress(docs[f"{name}.askrgarden"], *clothes)
    docs["fern.askrgarden"], docs["grass_tuft.askrgarden"] = fern(), grass_tuft()
    docs["broadleaf_textured.askrgarden"] = broadleaf_textured()
    return docs


def main() -> None:
    for name, doc in documents().items():
        project.save(doc, os.path.join(SAMPLES, name))
        print("wrote samples/" + name)
    sample_pictures.main()


if __name__ == "__main__":
    main()
