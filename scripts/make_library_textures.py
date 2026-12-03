"""Build the species library textures from source images.

A development tool, not part of the treegen core: it needs Pillow and the sibling PBRGenerator repository, so run it
with PBRGenerator's own environment::

    ../PBRGenerator/.venv/Scripts/python scripts/make_library_textures.py out/texsrc

Input: ``<src>/bark_*.jpg`` (flat bark photos) and ``<src>/leaf_*.jpg`` (one sprig on a flat background of any
saturated colour). Output, under ``samples/library/textures/``:

* ``<bark>/``: a seamless PBR set made by ``pbrgen generate --kind photo`` (albedo, normal, roughness, AO, height)
  with its ``<bark>_manifest.json``;
* ``<leaf>/<leaf>_basecolor.png``: RGBA, background keyed out, the sprig cropped with its stem at the bottom centre,
  colours bled past the edge; ``<leaf>_normal.png`` made by pbrgen from the same picture.

The result is deterministic for the same sources and tool versions.
"""

from __future__ import annotations

import argparse
import colorsys
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
PBRGEN = ROOT.parent / "PBRGenerator"
DEST = ROOT / "samples" / "library" / "textures"
BARK_SIZE = 512
LEAF_SIZE = 512
BARK_KEEP = {"albedo", "normal", "roughness", "ao", "height"}
# sources whose lighting changes across the picture need a stronger seam fix than the default
BARK_EXTRA = {"bark_shrub": ("seam_mode=periodic_blend", "seam_blend_width=0.4")}


def pbrgen(src: Path, out: Path, size: int, *sets: str) -> dict:
    """Run PBRGenerator on one image and return its manifest."""
    cmd = [sys.executable, "-m", "pbrgen", "generate", str(src), "-p", "photo_rock", "-o", str(out), "--kind", "photo",
           "--size", str(size), "--profile", "standalone"]
    for s in sets:
        cmd += ["--set", s]
    done = subprocess.run(cmd, cwd=PBRGEN, capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"pbrgen failed on {src.name}: {done.stderr or done.stdout}")
    return json.loads((out / f"{src.stem}_manifest.json").read_text(encoding="utf-8"))


def make_bark(src: Path) -> None:
    out = DEST / src.stem
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    manifest = pbrgen(src, out, BARK_SIZE, "curvature_enabled=false", "cavity_enabled=false", "pack_enabled=false",
                      "height_bits=8", *BARK_EXTRA.get(src.stem, ()))
    keep = [row for row in manifest["files"] if row["map"] in BARK_KEEP]
    names = {row["file"] for row in keep} | {f"{src.stem}_manifest.json"}
    for f in out.iterdir():
        if f.name not in names:
            f.unlink()
    manifest["files"] = keep
    (out / f"{src.stem}_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def hue_sat(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Hue (0..1), saturation and value of a float RGB image."""
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    safe = np.where(d > 1e-6, d, 1.0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    h = np.where(mx == r, ((g - b) / safe) % 6, np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) / 6.0
    h = np.where(d > 1e-6, h, 0.0)
    s = np.where(mx > 1e-6, d / np.where(mx > 1e-6, mx, 1.0), 0.0)
    return h, s, mx


def smooth(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def key_background(img: Image.Image) -> np.ndarray:
    """Alpha (0..1) of a sprig photographed on a flat saturated background."""
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    edge = np.concatenate([rgb[:12].reshape(-1, 3), rgb[-12:].reshape(-1, 3), rgb[:, :12].reshape(-1, 3),
                           rgb[:, -12:].reshape(-1, 3)])
    bg = np.median(edge, axis=0)
    bg_h, bg_s, _ = colorsys.rgb_to_hsv(*bg)
    h, s, v = hue_sat(rgb)
    dh = np.abs(h - bg_h)
    dh = np.minimum(dh, 1.0 - dh) * 360.0
    # background: close in hue and clearly coloured; a soft ramp on both tests
    is_bg = (1.0 - smooth(dh, 22.0, 45.0)) * smooth(s, 0.18 * max(bg_s, 0.4), 0.45 * max(bg_s, 0.4)) * smooth(v, 0.15, 0.3)
    alpha = 1.0 - is_bg
    a = Image.fromarray((alpha * 255).astype(np.uint8))
    a = a.filter(ImageFilter.MedianFilter(5))  # specks
    a = a.filter(ImageFilter.MinFilter(3))  # one pixel in: drops the fringe that still carries background colour
    a = a.filter(ImageFilter.GaussianBlur(0.7))
    return np.asarray(a, dtype=np.float32) / 255.0


def bleed(rgb: np.ndarray, alpha: np.ndarray, rounds: int = 48) -> np.ndarray:
    """Spread the colours of opaque pixels into the transparent area (no halo when the texture is filtered)."""
    known = alpha > 0.6
    out = rgb * known[..., None]
    for _ in range(rounds):
        if known.all():
            break
        acc = np.zeros_like(out)
        cnt = np.zeros(known.shape, dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            acc += np.roll(out, (dy, dx), (0, 1))
            cnt += np.roll(known, (dy, dx), (0, 1))
        new = (~known) & (cnt > 0)
        out[new] = acc[new] / cnt[new][:, None]
        known = known | new
    if not known.all():
        mean = out[known].mean(axis=0)
        out[~known] = mean
    return out


def make_leaf(src: Path) -> None:
    out = DEST / src.stem
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    img = Image.open(src).convert("RGB")
    alpha = key_background(img)
    rgb = np.asarray(img, dtype=np.float32) / 255.0
    ys, xs = np.nonzero(alpha > 0.5)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    # the stem: where the sprig touches the bottom of its bounding box
    band = alpha[max(y0, y1 - max(4, (y1 - y0) // 40)):y1, x0:x1]
    cols = np.nonzero(band.max(axis=0) > 0.5)[0]
    cx = x0 + (float(cols.mean()) if len(cols) else (x1 - x0) / 2)
    half = max(cx - x0, x1 - cx)
    side = int(np.ceil(max(y1 - y0, 2 * half) * 1.04))
    canvas_a = np.zeros((side, side), dtype=np.float32)
    canvas_rgb = np.zeros((side, side, 3), dtype=np.float32)
    ox = int(round(side / 2 - (cx - x0)))
    ox = min(max(ox, 0), side - (x1 - x0))
    oy = side - (y1 - y0)
    canvas_a[oy:, ox:ox + x1 - x0] = alpha[y0:y1, x0:x1]
    canvas_rgb[oy:, ox:ox + x1 - x0] = rgb[y0:y1, x0:x1]
    canvas_rgb = bleed(canvas_rgb, canvas_a)
    rgba = np.dstack([canvas_rgb, canvas_a])
    big = Image.fromarray((np.clip(rgba, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    small = big.resize((LEAF_SIZE, LEAF_SIZE), Image.LANCZOS)
    small.save(out / f"{src.stem}_basecolor.png", optimize=True)
    # normal map: PBRGenerator on the bled colour (no seam fix: a leaf card does not tile)
    with tempfile.TemporaryDirectory() as tmp:
        flat = Path(tmp) / f"{src.stem}.png"
        small.convert("RGB").save(flat)
        work = Path(tmp) / "out"
        pbrgen(flat, work, LEAF_SIZE, "seam_mode=none", "curvature_enabled=false", "cavity_enabled=false",
               "pack_enabled=false", "ao_enabled=false", "roughness_enabled=false", "albedo_enabled=false",
               "normal_strength=3.0", "photo_weight_micro=0.1")
        shutil.copyfile(work / f"{src.stem}_Normal.png", out / f"{src.stem}_normal.png")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("src", type=Path, help="folder with bark_*.jpg and leaf_*.jpg")
    ap.add_argument("--only", default="", help="comma separated names to (re)build")
    args = ap.parse_args()
    only = {n for n in args.only.split(",") if n}
    for src in sorted(args.src.resolve().glob("*.jpg")):
        if only and src.stem not in only:
            continue
        if src.stem.startswith("bark_"):
            make_bark(src)
        elif src.stem.startswith("leaf_"):
            make_leaf(src)
        else:
            continue
        print(src.stem, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
