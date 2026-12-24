"""Write the species library: samples/library/<category>/<species_id>.askrgarden, one per species.

Each project binds the texture families under samples/library/textures/ (made by scripts/make_library_textures.py):
bark -> textures/<bark>/<bark>_manifest.json, leaves -> textures/<leaf>/<leaf>_basecolor.png and _normal.png.
Paths are relative to the project file ("../textures/..."). Missing textures do not stop the writing; the build
warns about them.

Run: .venv\\Scripts\\python scripts\\make_library.py
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import sample_pictures  # noqa: E402
from treegen import project, species  # noqa: E402

LIBRARY = os.path.join(ROOT, "samples", "library")


def main() -> None:
    for sid, spec in species.SPECIES.items():
        doc = species.species_document(sid, textures_dir="../textures")
        rel = f"{spec['category']}/{sid}.askrgarden"
        project.save(doc, os.path.join(LIBRARY, rel))
        print("wrote samples/library/" + rel)
    sample_pictures.main()


if __name__ == "__main__":
    main()
