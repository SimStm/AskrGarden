"""Seasons: how the leaves of a material look, and how many are left, in spring, summer, autumn and winter.

The ``season`` of the tree output says which one is built; each material describes its own in ``seasons``::

    {"autumn": {"color": [r, g, b], "amount": 0.8, "keep": 0.7, "base_color": {"path": ...}}, "winter": {"keep": 0}}

``color`` (linear) repaints the picture and keeps its light and dark; ``base_color`` is another picture instead (and so
are ``opacity``, ``normal`` and ``translucency``, for the other maps); ``keep`` is the part of the leaves left. What is not said stays as the material is. Product notes: knowledge/product/seasons.md.
"""

from __future__ import annotations

import os
from dataclasses import replace

import numpy as np

from . import imageio
from .material import Material, TextureRef, texture_ref

SEASONS = ("spring", "summer", "autumn", "winter")
PICTURES = ("base_color", "opacity", "normal", "translucency")
KEYS = ("color", "amount", "keep", *PICTURES)
# A temperate tree: fresh green in spring, orange and thinner in autumn, bare in winter.
TEMPERATE = {"spring": {"color": [0.2, 0.42, 0.05], "amount": 0.6},
             "autumn": {"color": [0.55, 0.16, 0.015], "amount": 0.85, "keep": 0.75}, "winter": {"keep": 0}}


def temperate(autumn=None, **rows) -> dict:
    """``TEMPERATE`` with another autumn colour and whole rows of its own (None takes one out)."""
    out = {**TEMPERATE, **({"autumn": {**TEMPERATE["autumn"], "color": autumn}} if autumn else {}), **rows}
    return {k: out[k] for k in SEASONS if out.get(k)}


LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def look(seasons, season: str) -> dict:
    row = (seasons or {}).get(season) if isinstance(seasons, dict) and season in SEASONS else None
    return row if isinstance(row, dict) else {}


def _number(row: dict, key: str, default: float) -> float:
    v = row.get(key, default)
    return min(max(float(v), 0.0), 1.0) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _colour(row: dict) -> np.ndarray | None:
    c = row.get("color")
    if not isinstance(c, (list, tuple)) or len(c) < 3 or not all(isinstance(v, (int, float)) for v in c[:3]):
        return None
    return np.clip(np.array(c[:3], np.float32), 0, 1)


def repaint(img: np.ndarray, colour: np.ndarray, amount: float) -> np.ndarray:
    """An sRGB picture in another colour: every pixel keeps how light it is against the rest of what is solid."""
    rgb = imageio.srgb_to_linear(img[..., :3] if img.shape[2] >= 3 else np.repeat(img[..., :1], 3, axis=2))
    light = rgb @ LUMA
    solid = img[..., -1] > 0.5 if img.shape[2] in (2, 4) else np.ones(light.shape, bool)
    mean = float(light[solid].mean()) if solid.any() else float(light.mean())
    new = colour * (light / max(mean, 1e-4))[..., None]
    new = new / np.maximum(new.max(axis=2, keepdims=True), 1.0)  # the brightest spots keep the hue
    out = img.copy() if img.shape[2] >= 3 else np.concatenate([np.repeat(img[..., :1], 3, axis=2), img[..., 1:]], axis=2)
    out[..., :3] = imageio.linear_to_srgb(rgb + (new - rgb) * amount)
    return out


def _painted(ref: TextureRef, season: str, colour: np.ndarray, amount: float) -> TextureRef | None:
    from .textures import _ENCODED, _map_key, decoded

    key = _map_key("season", ref, tuple(float(c) for c in colour), amount)
    data = _ENCODED.get(key) if key else None
    if data is None:
        img = decoded(ref)
        if img is None:
            return None
        data = imageio.encode_png(repaint(img, colour, amount), 8, 4)
        if key:
            _ENCODED.put(key, data, len(data))
    stem = os.path.splitext(ref.path)[0]
    return replace(ref, path=f"{stem}_{season}.png", abs_path=f"{ref.abs_path}#{season}", data=data)


def dress(mat: Material, seasons, season: str, base_dir: str, warn) -> Material:
    """``mat`` as it is in ``season``."""
    row = look(seasons, season)
    if not row:
        return mat
    keep = _number(row, "keep", 1.0)
    textures = dict(mat.textures)
    for slot in PICTURES:
        own = texture_ref(slot, row.get(slot), base_dir)
        if own is not None and os.path.isfile(own.abs_path):
            textures[slot] = own
        elif own is not None:
            warn(f"{season} texture not found: {own.path}")
    colour, amount = _colour(row), _number(row, "amount", 0.8)
    factor = mat.base_color_factor
    if colour is not None and amount > 0 and keep > 0:
        painted = False
        for slot in ("base_color", "translucency"):
            ref = textures.get(slot)
            made = _painted(ref, season, colour, amount) if ref is not None else None
            if made is not None:
                textures[slot] = made
                painted = painted or slot == "base_color"
            elif ref is not None:
                warn(f"{ref.path}: only a PNG can be repainted for {season}")
        if not painted and "base_color" not in textures:
            f = np.array(factor[:3])
            factor = tuple(float(v) for v in f + (colour - f) * amount) + tuple(factor[3:])
    return replace(mat, textures=textures, base_color_factor=factor, keep=keep)
