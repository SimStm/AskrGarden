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

from treegen import presets, project  # noqa: E402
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
         base_color_factor=[1.0, 1.0, 1.0, 1.0], atlas=LEAF_ATLAS, alpha_cutoff=0.5)
    _set(doc, "leaves", atlas_variants=[1, 1, 1, 1])
    return doc


def main() -> None:
    docs = {f"{k}.treegen.json": fn() for k, fn in presets.BASE_PRESETS.items()}  # species: make_library.py
    docs["broadleaf_textured.treegen.json"] = broadleaf_textured()
    for name, doc in docs.items():
        project.save(doc, os.path.join(SAMPLES, name))
        print("wrote samples/" + name)


if __name__ == "__main__":
    main()
