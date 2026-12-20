"""Texture preparation for each export target: copy, channel extraction, packing, normal convention.

The exporter holds files in memory (name -> bytes), so the same code serves the editor preview (embedded in a GLB)
and file exports. Rules: knowledge/product/textures-and-materials.md ("How each format receives the maps").
"""

from __future__ import annotations

import os
from collections import OrderedDict
from pathlib import Path

import numpy as np

from . import imageio
from .material import Material, TextureRef

_DECODED: dict[tuple, np.ndarray] = {}
_ENCODED: OrderedDict[tuple, bytes] = OrderedDict()  # encoded PNG bytes, shared across exports (editor previews)
_ENCODED_MAX = 12


def _encode_cached(img: np.ndarray, bits: int = 8) -> bytes:
    """``imageio.encode_png`` with a small LRU of the last encoded images (same pixels -> same bytes)."""
    a = np.ascontiguousarray(img)
    key = (a.shape, str(a.dtype), bits, hash(a.tobytes()))
    data = _ENCODED.get(key)
    if data is not None:
        _ENCODED.move_to_end(key)
        return data
    data = imageio.encode_png(img, bits)
    _ENCODED[key] = data
    while len(_ENCODED) > _ENCODED_MAX:
        _ENCODED.popitem(last=False)
    return data


def _decode(path: str) -> np.ndarray | None:
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (path, st.st_mtime_ns, st.st_size)
    if key not in _DECODED:
        if not path.lower().endswith(".png"):
            return None
        if len(_DECODED) > 32:
            _DECODED.clear()
        _DECODED[key] = imageio.read_png(path)
    return _DECODED[key]


def _decode_ref(ref: TextureRef) -> np.ndarray | None:
    """Pixels of a texture ref: its in-memory bytes (made by the build) or the PNG file."""
    if ref.data is not None:
        key = ("mem", ref.abs_path, len(ref.data), hash(ref.data))
        if key not in _DECODED:
            if len(_DECODED) > 32:
                _DECODED.clear()
            _DECODED[key] = imageio.decode_png(ref.data)
        return _DECODED[key]
    return _decode(ref.abs_path)


def _channel(img: np.ndarray, ch: str) -> np.ndarray:
    c = img.shape[2]
    if ch in ("rgb", "rgba"):
        return img[..., 0]  # a grey map stored as RGB: every channel holds the same value
    idx = "rgba".index(ch)
    if c == 1:
        return img[..., 0]
    if c == 2:
        return img[..., 0] if idx < 3 else img[..., 1]
    if idx >= c:
        return np.ones(img.shape[:2], np.float32)
    return img[..., idx]


def _safe(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)


class TextureExporter:
    """Prepares texture files for one export. ``target``: gltf, fbx, obj, usda."""

    def __init__(self, prefix: str, target: str):
        self.prefix = _safe(prefix)
        self.target = target
        self.files: dict[str, bytes] = {}
        self.listing: list[dict] = []
        self.warnings: list[dict] = []
        self._memo: dict[tuple, str | None] = {}

    def _warn(self, msg: str) -> None:
        self.warnings.append({"node": None, "message": msg})

    def _add(self, name: str, data: bytes, mat: str, slot: str, color_space: str, extra: dict | None = None) -> str:
        self.files[name] = data
        self.listing.append({"file": name, "material": mat, "slot": slot, "color_space": color_space, **(extra or {})})
        return name

    def copy(self, mat: Material, ref: TextureRef) -> str | None:
        key = ("copy", ref.abs_path)
        if key in self._memo:
            return self._memo[key]
        if ref.data is not None:  # made in memory by the build: keep its own file name
            self._memo[key] = self._add(_safe(os.path.splitext(os.path.basename(ref.path))[0]) + ".png", ref.data,
                                        mat.name, ref.slot, ref.color_space)
            return self._memo[key]
        if not os.path.isfile(ref.abs_path):
            self._warn(f"texture not found: {ref.path}")
            self._memo[key] = None
            return None
        ext = os.path.splitext(ref.abs_path)[1].lower()
        name = f"{self.prefix}_{_safe(mat.name)}_{ref.slot}{ext}"
        self._memo[key] = self._add(name, Path(ref.abs_path).read_bytes(), mat.name, ref.slot, ref.color_space)
        return self._memo[key]

    def gray(self, mat: Material, ref: TextureRef) -> str | None:
        """A single-channel file for a slot (extracted / inverted when needed)."""
        if ref.channel in ("rgb", "rgba") and not ref.invert:
            return self.copy(mat, ref)
        key = ("gray", ref.abs_path, ref.channel, ref.invert)
        if key in self._memo:
            return self._memo[key]
        img = _decode_ref(ref)
        if img is None:
            self._warn(f"{ref.path}: only PNG can be split into channels; the file is copied as is")
            return self.copy(mat, ref)
        g = _channel(img, ref.channel)
        if ref.invert:
            g = 1.0 - g
        name = f"{self.prefix}_{_safe(mat.name)}_{ref.slot}.png"
        self._memo[key] = self._add(name, _encode_cached(g, 16 if ref.slot == "height" else 8), mat.name,
                                    ref.slot, "linear")
        return self._memo[key]

    def normal(self, mat: Material, want: str = "opengl") -> str | None:
        ref = mat.textures.get("normal")
        if ref is None:
            return None
        if ref.normal_convention == want:
            return self.copy(mat, ref)
        key = ("normal", ref.abs_path, want)
        if key in self._memo:
            return self._memo[key]
        img = _decode_ref(ref)
        if img is None:
            self._warn(f"{ref.path}: a {ref.normal_convention} normal map must be PNG to convert it to {want}")
            return self.copy(mat, ref)
        out = img[..., :3].copy()
        out[..., 1] = 1.0 - out[..., 1]
        name = f"{self.prefix}_{_safe(mat.name)}_normal.png"
        self._memo[key] = self._add(name, _encode_cached(out), mat.name, "normal", "linear",
                                    {"normal_convention": want, "converted_from": ref.normal_convention})
        return self._memo[key]

    def base_color(self, mat: Material) -> str | None:
        """Base colour, with the opacity slot moved into alpha when the material is cut out."""
        base = mat.textures.get("base_color")
        op = mat.textures.get("opacity")
        if base is None and op is None:
            return None
        if op is None or mat.alpha_mode == "opaque":
            return self.copy(mat, base) if base else None
        key = ("basealpha", base.abs_path if base else None, op.abs_path, op.channel, op.invert)
        if key in self._memo:
            return self._memo[key]
        a_img = _decode_ref(op)
        b_img = _decode_ref(base) if base else None
        if a_img is None or (base and b_img is None):
            self._warn("base colour + opacity can only be combined from PNG files; base colour copied without alpha")
            return self.copy(mat, base) if base else None
        alpha = _channel(a_img, op.channel if op.channel not in ("rgb", "rgba") else "r")
        if op.invert:
            alpha = 1 - alpha
        if b_img is None:
            rgb = np.ones(alpha.shape + (3,), np.float32)
        else:
            rgb = b_img[..., :3] if b_img.shape[2] >= 3 else np.repeat(b_img[..., :1], 3, axis=2)
        if rgb.shape[:2] != alpha.shape:
            self._warn("opacity and base colour sizes differ; alpha not combined")
            return self.copy(mat, base) if base else None
        rgba = np.concatenate([rgb, alpha[..., None]], axis=2)
        name = f"{self.prefix}_{_safe(mat.name)}_base_color.png"
        self._memo[key] = self._add(name, _encode_cached(rgba), mat.name, "base_color", "srgb",
                                    {"alpha": "opacity"})
        return self._memo[key]

    def metallic_roughness(self, mat: Material) -> str | None:
        """glTF packing: G = roughness, B = metallic (R left at 1)."""
        r, m = mat.textures.get("roughness"), mat.textures.get("metallic")
        if r is None and m is None:
            return None
        key = ("mr", r and (r.abs_path, r.channel, r.invert), m and (m.abs_path, m.channel, m.invert))
        if key in self._memo:
            return self._memo[key]
        imgs = {k: _decode_ref(v) if v else None for k, v in (("r", r), ("m", m))}
        if (r and imgs["r"] is None) or (m and imgs["m"] is None):
            self._warn("roughness/metallic can only be packed for glTF from PNG files; they are skipped")
            self._memo[key] = None
            return None
        shape = (imgs["r"] if r else imgs["m"]).shape[:2]
        rough = np.ones(shape, np.float32)
        metal = np.zeros(shape, np.float32)
        if r:
            rough = _channel(imgs["r"], r.channel if r.channel not in ("rgb", "rgba") else "r")
            rough = 1 - rough if r.invert else rough
        if m:
            mm = _channel(imgs["m"], m.channel if m.channel not in ("rgb", "rgba") else "r")
            metal = (1 - mm) if m.invert else mm
            if metal.shape != shape:
                self._warn("metallic and roughness sizes differ; metallic left out of the packed map")
                metal = np.zeros(shape, np.float32)
        packed = np.stack([np.ones(shape, np.float32), rough, metal], axis=2)
        name = f"{self.prefix}_{_safe(mat.name)}_metallic_roughness.png"
        self._memo[key] = self._add(name, _encode_cached(packed), mat.name, "metallic_roughness", "linear",
                                    {"channels": {"G": "roughness", "B": "metallic"}})
        return self._memo[key]

    def occlusion_r(self, mat: Material) -> str | None:
        ref = mat.textures.get("occlusion")
        if ref is None:
            return None
        if ref.channel in ("rgb", "r") and not ref.invert:
            return self.copy(mat, ref)
        return self.gray(mat, ref)

    def extra(self, mat: Material, slot: str) -> str | None:
        ref = mat.textures.get(slot)
        if ref is None:
            return None
        if slot in ("translucency", "emissive"):
            return self.copy(mat, ref)
        return self.gray(mat, ref)

    def write(self, out_dir: str) -> list[str]:
        written = []
        for name, data in sorted(self.files.items()):
            p = Path(out_dir) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            written.append(str(p))
        return written

    @staticmethod
    def mime(name: str) -> str:
        ext = os.path.splitext(name)[1].lower()
        return {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(
            ext, "application/octet-stream")
