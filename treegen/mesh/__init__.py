"""Mesh data: triangles with the attributes every writer understands.

Engine vertex data follows layout ``treegen_wind_v1`` (knowledge/product/engine-data.md): COLOR_0 = (flutter, phase,
branch bend, crown AO), TEXCOORD_1 = pivot (x, y), TEXCOORD_2 = (pivot z, normalized level).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from ..material import Material

WIND_LAYOUT = "treegen_wind_v1"


@dataclass
class Mesh:
    name: str
    material: Material
    positions: np.ndarray
    normals: np.ndarray
    tangents: np.ndarray  # (n, 4), w = handedness
    uv0: np.ndarray
    color0: np.ndarray  # (n, 4) wind layout
    uv1: np.ndarray
    uv2: np.ndarray
    indices: np.ndarray  # (m, 3) uint32
    kind: str = "bark"  # bark | leaves | custom
    extras: dict = field(default_factory=dict)
    cards: int = 0  # leaves in it
    copies: tuple = ()  # which cards are one shape in many places (treegen.mesh.parts)

    @property
    def vertex_count(self) -> int:
        return len(self.positions)

    @property
    def triangle_count(self) -> int:
        return len(self.indices)

    def with_name(self, name: str) -> "Mesh":
        return replace(self, name=name)


def empty(name: str, material: Material, kind: str) -> Mesh:
    z3 = np.zeros((0, 3), np.float32)
    z2 = np.zeros((0, 2), np.float32)
    z4 = np.zeros((0, 4), np.float32)
    return Mesh(name, material, z3, z3, z4, z2, z4, z2, z2, np.zeros((0, 3), np.uint32), kind)


def concat(meshes: list[Mesh], name: str | None = None) -> Mesh:
    meshes = [m for m in meshes if m.vertex_count]
    if not meshes:
        raise ValueError("nothing to concatenate")
    if len(meshes) == 1:
        return meshes[0] if name is None else meshes[0].with_name(name)
    offs = np.cumsum([0] + [m.vertex_count for m in meshes[:-1]])
    cat = lambda attr: np.concatenate([getattr(m, attr) for m in meshes]).astype(np.float32)  # noqa: E731
    return Mesh(
        name or meshes[0].name, meshes[0].material, cat("positions"), cat("normals"), cat("tangents"), cat("uv0"),
        cat("color0"), cat("uv1"), cat("uv2"),
        np.concatenate([m.indices + o for m, o in zip(meshes, offs)]).astype(np.uint32), meshes[0].kind,
        cards=sum(m.cards for m in meshes),
        copies=tuple(c.moved(int(o)) for m, o in zip(meshes, offs) for c in m.copies),
    )


def merge_by_material(meshes: list[Mesh]) -> list[Mesh]:
    """One mesh per material name, in first-seen order."""
    groups: dict[str, list[Mesh]] = {}
    for m in meshes:
        groups.setdefault(m.material.name, []).append(m)
    out = []
    for name, ms in groups.items():
        non_empty = [m for m in ms if m.vertex_count]
        if non_empty:
            out.append(concat(non_empty, name=ms[0].name))
    return out


def bounds(meshes: list[Mesh]) -> tuple[np.ndarray, np.ndarray]:
    pts = np.concatenate([m.positions for m in meshes if m.vertex_count]) if meshes else np.zeros((1, 3))
    return pts.min(axis=0), pts.max(axis=0)


def finite_check(m: Mesh) -> list[str]:
    problems = []
    for attr in ("positions", "normals", "tangents", "uv0", "color0", "uv1", "uv2"):
        if not np.all(np.isfinite(getattr(m, attr))):
            problems.append(f"{m.name}: non-finite values in {attr}")
    if m.vertex_count and m.indices.size and m.indices.max() >= m.vertex_count:
        problems.append(f"{m.name}: index out of range")
    return problems
