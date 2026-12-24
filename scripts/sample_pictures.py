"""Draw the picture kept in each sample project (``preview``) and one PNG per preset (samples/pictures/, named after the
preset and its content key), so the gallery opens at once.

Only the ones that are missing or out of date. make_samples.py and make_library.py run it; it can also run alone.

Run: .venv\\Scripts\\python scripts\\sample_pictures.py
"""

from __future__ import annotations

import glob
import os
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from treegen import api, project  # noqa: E402

PICTURES = os.path.join(ROOT, "samples", "pictures")


def draw(path: str) -> str | None:
    doc = project.load(path)
    if project.picture(path, doc):
        return None
    project.save(doc, path, api.render_thumbnail(doc, base_dir=os.path.dirname(path), size=256))
    return os.path.relpath(path, ROOT).replace("\\", "/")


def draw_preset(name: str) -> str | None:
    doc = api.new_project(name)
    path = os.path.join(PICTURES, f"{name}-{project.content_key(doc)}.png")
    if os.path.isfile(path):
        return None
    data = api.render_thumbnail(doc, base_dir=ROOT, size=256)
    for old in glob.glob(os.path.join(PICTURES, f"{name}-" + "[0-9a-f]" * 16 + ".png")):
        os.unlink(old)
    with open(path, "wb") as fh:
        fh.write(data)
    return os.path.relpath(path, ROOT).replace("\\", "/")


def main() -> None:
    os.makedirs(PICTURES, exist_ok=True)
    files = sorted(glob.glob(os.path.join(ROOT, "samples", "**", "*.askrgarden"), recursive=True))
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name in pool.map(draw, files):
            if name:
                print("drew " + name, flush=True)
        for name in pool.map(draw_preset, api.presets()):
            if name:
                print("drew " + name, flush=True)


if __name__ == "__main__":
    main()
