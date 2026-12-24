"""PBR materials: slots, colour spaces, normal conventions, PBRGenerator manifest import.

See knowledge/product/textures-and-materials.md. Internally every normal map is OpenGL (+Y green up); a DirectX map
is recorded as such and flipped when a format needs it.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

SLOTS = ("base_color", "opacity", "normal", "roughness", "metallic", "occlusion", "height", "translucency",
         "tint_mask", "emissive")
SRGB_SLOTS = ("base_color", "translucency", "emissive")


@dataclass
class TextureRef:
    slot: str
    path: str  # relative to the project file, forward slashes
    abs_path: str
    color_space: str = "linear"
    channel: str = "rgb"  # rgb, rgba, r, g, b, a
    normal_convention: str = "opengl"
    invert: bool = False
    data: bytes | None = None  # in-memory file made by the build (impostor atlases); exported under ``path``

    def to_json(self) -> dict:
        d = {"path": self.path, "color_space": self.color_space, "channel": self.channel}
        if self.slot == "normal":
            d["normal_convention"] = self.normal_convention
        if self.invert:
            d["invert"] = True
        return d


@dataclass
class Material:
    name: str
    textures: dict = field(default_factory=dict)  # slot -> TextureRef
    base_color_factor: tuple = (1.0, 1.0, 1.0, 1.0)
    roughness_factor: float = 1.0
    metallic_factor: float = 0.0
    normal_scale: float = 1.0
    occlusion_strength: float = 1.0
    alpha_mode: str = "opaque"  # opaque | mask
    alpha_cutoff: float = 0.5
    double_sided: bool = False
    tile_size_m: float = 1.0  # world size of one texture tile (bark)
    atlas: tuple = ((0.0, 0.0, 1.0, 1.0),)  # leaf atlas regions (u0, v0, u1, v1), v down as in glTF
    translucency_factor: float = 0.0
    source_manifest: str | None = None
    cutouts: tuple = ()  # one treegen.cutout.Cutout or None per atlas region
    keep: float = 1.0  # part of the leaves left in the season being built
    wrap: str = ""  # sampler wrap hint for writers: repeat | clamp | "" (auto: clamp for cutouts, repeat otherwise)

    def key(self) -> str:
        return self.name

    def to_json(self) -> dict:
        return {
            "name": self.name,
            "textures": {k: v.to_json() for k, v in sorted(self.textures.items())},
            "base_color_factor": list(self.base_color_factor),
            "roughness_factor": self.roughness_factor,
            "metallic_factor": self.metallic_factor,
            "normal_scale": self.normal_scale,
            "occlusion_strength": self.occlusion_strength,
            "alpha_mode": self.alpha_mode,
            "alpha_cutoff": self.alpha_cutoff,
            "double_sided": self.double_sided,
            "tile_size_m": self.tile_size_m,
            "atlas": [list(r) for r in self.atlas],
            "translucency_factor": self.translucency_factor,
            **({"pbrgen_manifest": self.source_manifest} if self.source_manifest else {}),
            **({"wrap": self.wrap} if self.wrap else {}),
        }


DEFAULT_BARK = Material("bark", base_color_factor=(0.33, 0.25, 0.18, 1.0), roughness_factor=0.9)
DEFAULT_LEAF = Material("leaves", base_color_factor=(0.22, 0.42, 0.12, 1.0), roughness_factor=0.6,
                        alpha_mode="mask", double_sided=True, translucency_factor=0.4)


# ---- PBRGenerator manifest -------------------------------------------------------------------------------------

# source names used in PBRGenerator channel descriptions -> (slot, invert)
_SOURCE_TO_SLOT = {
    "albedo": ("base_color", False), "base_color": ("base_color", False),
    "normal": ("normal", False),
    "roughness": ("roughness", False), "smoothness": ("roughness", True), "1-roughness": ("roughness", True),
    "metallic": ("metallic", False),
    "ao": ("occlusion", False), "occlusion": ("occlusion", False),
    "height": ("height", False),
}
_ROLE_TO_SLOT = {"base_color": "base_color", "albedo": "base_color", "normal": "normal", "occlusion": "occlusion",
                 "ao": "occlusion", "height": "height", "roughness": "roughness", "smoothness": "roughness",
                 "metallic": "metallic", "opacity": "opacity", "translucency": "translucency",
                 "tint_mask": "tint_mask", "emissive": "emissive"}  # the last four: texture packs (leaf sets)

# maps PBRGenerator writes that a tree material has no slot for; skipped without a warning
_KNOWN_UNUSED = {"curvature", "cavity", "edge", "id", "mask", "packed_unused"}


def read_manifest(manifest_path: str, rel_dir: str) -> tuple[dict, dict, list[str]]:
    """Slots found in a PBRGenerator ``<prefix>_manifest.json``.

    Returns ``(slots, extras, notes)``: slots maps slot -> texture param dict (paths relative to the project
    folder ``rel_dir``), extras holds e.g. ``tile_size_m``; notes lists rows that were skipped.
    """
    data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    return manifest_slots(data, os.path.dirname(os.path.abspath(manifest_path)), rel_dir)


def manifest_slots(data: dict, folder: str, rel_dir: str) -> tuple[dict, dict, list[str]]:
    """``read_manifest`` for an already parsed manifest whose files sit in ``folder``."""
    slots: dict = {}
    notes: list[str] = []
    for row in data.get("files", []):
        file_abs = os.path.join(folder, row["file"])
        rel = os.path.relpath(file_abs, rel_dir).replace("\\", "/")
        cs = "srgb" if str(row.get("color_space", "linear")).lower() == "srgb" else "linear"
        ch = row.get("channels")
        name = row.get("map")
        if isinstance(ch, dict):  # packed file: one slot per described channel
            for chan, src in ch.items():
                key = str(src).strip().lower()
                if key in _SOURCE_TO_SLOT:
                    slot, inv = _SOURCE_TO_SLOT[key]
                    slots.setdefault(slot, {"path": rel, "color_space": "linear", "channel": chan.lower(),
                                            **({"invert": True} if inv else {})})
            continue
        if name in _SOURCE_TO_SLOT:
            slot, inv = _SOURCE_TO_SLOT[name]
        elif name in _ROLE_TO_SLOT:
            slot, inv = _ROLE_TO_SLOT[name], False
        else:
            if name not in _KNOWN_UNUSED:
                notes.append(f"skipped {row.get('file')} ({name})")
            continue
        entry = {"path": rel, "color_space": cs if slot in SRGB_SLOTS else "linear"}
        channel = "rgb"
        if isinstance(ch, str) and ch.lower().startswith("gray"):
            channel = "g" if "reads g" in ch.lower() else "r"
        elif isinstance(ch, str) and ch.upper() == "RGBA" and slot == "base_color":
            channel = "rgba"
        entry["channel"] = channel
        if slot == "normal":
            entry["normal_convention"] = row.get("normal_convention", data.get("normal_convention", "opengl"))
        if inv:
            entry["invert"] = True
        slots.setdefault(slot, entry)
    extras = {}
    phys = data.get("physical_scale") or {}
    if phys.get("tile_size_m"):
        extras["tile_size_m"] = float(phys["tile_size_m"])
    return slots, extras, notes


def texture_ref(slot: str, value: dict | None, base_dir: str) -> TextureRef | None:
    if not value or not value.get("path"):
        return None
    rel = value["path"].replace("\\", "/")
    return TextureRef(
        slot=slot, path=rel, abs_path=os.path.normpath(os.path.join(base_dir, rel)),
        color_space=value.get("color_space", "srgb" if slot in SRGB_SLOTS else "linear"),
        channel=value.get("channel", "rgba" if slot == "base_color" else "rgb"),
        normal_convention=value.get("normal_convention", "opengl"),
        invert=bool(value.get("invert", False)),
    )
