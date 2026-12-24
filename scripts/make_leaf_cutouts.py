"""Write treegen/leaf_outlines.py: the cutout of each leaf picture of the library and of the textured sample.

Run it after a leaf picture changes, then scripts/make_library.py and scripts/make_samples.py. Rules:
knowledge/product/leaf-cutouts.md.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from treegen import cutout  # noqa: E402
from treegen.nodes import materials  # noqa: E402
from treegen.nodes.base import EvalContext  # noqa: E402
from treegen.species import SPECIES, TWIG_ATLAS, TWIGS  # noqa: E402

FEW = 0.55  # four corners are enough when they leave this much of the card or less


def outlines(path: Path, atlas: list) -> list:
    params = {**materials.DEFAULTS, "alpha_mode": "mask", "alpha_cutoff": 0.5, "atlas": atlas, "cutouts": [],
              "base_color": {"path": path.name, "color_space": "srgb", "channel": "rgba"}}
    ctx = EvalContext(node_id="leaf_mat", seed=0, base_dir=str(path.parent), warnings=[], options={})
    mat = materials.eval_pbr_material(ctx, {}, params)["material"]
    rows = []
    for region in mat.atlas:
        mask = cutout.shape_of(mat, region)
        shape = cutout.trace(mask, 4)
        if abs(cutout.area(shape)) > FEW:
            shape = cutout.trace(mask, 6)
        rows.append([[round(float(x), 3), round(float(y), 3)] for x, y in shape])
    return rows


def main() -> None:
    from make_samples import LEAF_ATLAS

    found = {"leaf_atlas": outlines(ROOT / "samples/textures/leaves/leaf_atlas_BaseColor.png", LEAF_ATLAS)}
    for leaf in sorted({s["leaf"] for s in SPECIES.values() if s["leaf"]}):
        found[leaf] = outlines(ROOT / f"samples/library/textures/{leaf}/{leaf}_basecolor.png", TWIG_ATLAS if leaf.startswith(TWIGS) else [[0.0, 0.0, 1.0, 1.0]])
    text = '"""Cutouts of the leaf pictures that ship with the app. Written by scripts/make_leaf_cutouts.py."""\n\nOUTLINES = {\n'
    for name, rows in found.items():
        text += f'    "{name}": [\n' + "".join(f"        {row},\n" for row in rows) + "    ],\n"
    (ROOT / "treegen/leaf_outlines.py").write_text(text + "}\n", encoding="utf-8", newline="\n")
    print(f"{len(found)} pictures")


if __name__ == "__main__":
    main()
