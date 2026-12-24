# Leaf cutouts in the samples and the library

**Why:** cutouts existed, but every tree that ships with the app still drew whole rectangles, mostly empty.

- `scripts/make_leaf_cutouts.py` traces the 23 leaf pictures and writes `treegen/leaf_outlines.py`; `species.py` and
  `scripts/make_samples.py` put them in the leaf material.
- Below a quarter of the detail, an outline that needs more than two triangles goes back to the rectangle.
- Measured over the 41 projects: 21 to 73 % less leaf area to fill. English oak: 34 % less, 57,374 to 72,146 triangles in LOD0; the
  last LOD stays as it was. Frame time was not measured.

Rules: [leaf-cutouts](../../../product/leaf-cutouts.md).
