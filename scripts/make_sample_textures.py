"""Write the sample textures in samples/textures/ (deterministic, numpy only).

- bark/bark_ropes_BaseColor.png: a bark albedo tinted from the PBRGenerator height of the same set;
- leaves/leaf_atlas_BaseColor.png (+ _Normal.png): a 2 x 2 atlas of drawn leaves with cut-out alpha, colour
  dilated into the transparent area and a 1 px feathered edge (knowledge/product/textures-and-materials.md).

Run: .venv\\Scripts\\python scripts\\make_sample_textures.py
"""

from __future__ import annotations

import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from treegen import imageio  # noqa: E402

TEX = os.path.join(ROOT, "samples", "textures")


def bark_albedo() -> None:
    h = imageio.read_png(os.path.join(TEX, "bark", "bark_ropes_Height.png"))[..., 0]
    rng = np.random.default_rng(3)
    low = rng.random((16, 16))
    big = np.kron(low, np.ones((h.shape[0] // 16, h.shape[1] // 16)))
    # blur the blocks a little (box filter, wraps so the map stays tileable)
    for _ in range(3):
        big = (np.roll(big, 8, 0) + np.roll(big, -8, 0) + np.roll(big, 8, 1) + np.roll(big, -8, 1) + big) / 5
    # real bark albedo is dark: about sRGB 0.15-0.45 (linear 0.02-0.17)
    dark = np.array([0.022, 0.016, 0.011])
    light = np.array([0.20, 0.155, 0.11])
    t = (np.clip(h * 0.7 + big * 0.3, 0, 1) ** 1.6)[..., None]
    lin = dark * (1 - t) + light * t
    imageio.write_png(os.path.join(TEX, "bark", "bark_ropes_BaseColor.png"), imageio.linear_to_srgb(lin))


def leaf_atlas(size: int = 1024) -> None:
    cell = size // 2
    rgba = np.zeros((size, size, 4), np.float32)
    height = np.zeros((size, size), np.float32)
    yy, xx = np.mgrid[0:cell, 0:cell].astype(np.float32)
    rng = np.random.default_rng(11)
    shapes = [(0.36, 0.0), (0.26, 0.15), (0.42, -0.1), (0.3, 0.3)]  # half width, tip skew
    for k, (hw, skew) in enumerate(shapes):
        cy, cx = divmod(k, 2)
        # leaf axis: base at the bottom centre (v1 in glTF), tip at the top
        u = (xx + 0.5) / cell - 0.5
        v = 1.0 - (yy + 0.5) / cell  # 0 at the bottom, 1 at the top
        s = np.clip((v - 0.06) / 0.88, 0, 1)
        width = hw * np.clip(np.sin(np.pi * s), 0, None) ** 0.8 * (1 - 0.25 * s)
        centre = skew * 0.1 * np.sin(np.pi * s)
        d = np.abs(u - centre)
        inside = (d <= width) & (v > 0.06) & (v < 0.94)
        stalk = (np.abs(u) < 0.012) & (v <= 0.08) & (v > 0.0)
        alpha = np.clip((width - d) * cell * 1.0 + 0.5, 0, 1) * inside + stalk
        alpha = np.clip(alpha, 0, 1)
        vein = np.exp(-((u - centre) / 0.008) ** 2) * inside
        side = np.exp(-((np.mod((v - d * 1.2) * 14, 1) - 0.5) / 0.06) ** 2) * inside * (d < width * 0.9)
        base = np.array([0.08, 0.20, 0.035]) * (0.8 + 0.4 * rng.random())
        tip = np.array([0.16, 0.30, 0.05])
        col = base * (1 - s[..., None]) + tip * s[..., None]
        col = col * (1 - 0.35 * d[..., None] / np.maximum(width[..., None], 1e-3))
        col = col + vein[..., None] * np.array([0.10, 0.12, 0.03]) + side[..., None] * np.array([0.03, 0.04, 0.0])
        col = np.where(stalk[..., None], np.array([0.12, 0.13, 0.04]), col)
        sl = (slice(cy * cell, (cy + 1) * cell), slice(cx * cell, (cx + 1) * cell))
        rgba[sl][..., :3] = col
        rgba[sl][..., 3] = alpha
        height[sl] = (np.clip(width - d, 0, None) * 2 - vein * 0.02 - side * 0.006) * inside
    solid = rgba[..., 3] > 0.5
    rgba[..., :3] = imageio.dilate(rgba[..., :3], solid, iterations=24)
    srgb = np.concatenate([imageio.linear_to_srgb(rgba[..., :3]), rgba[..., 3:]], axis=2)
    imageio.write_png(os.path.join(TEX, "leaves", "leaf_atlas_BaseColor.png"), srgb)
    # tangent-space normal from the height (OpenGL, +Y up = toward row 0)
    gy, gx = np.gradient(height * 40.0)
    n = np.stack([-gx, gy, np.ones_like(gx)], axis=2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    imageio.write_png(os.path.join(TEX, "leaves", "leaf_atlas_Normal.png"), n * 0.5 + 0.5)


if __name__ == "__main__":
    os.makedirs(os.path.join(TEX, "leaves"), exist_ok=True)
    bark_albedo()
    leaf_atlas()
    print("wrote samples/textures")
