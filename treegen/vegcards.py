"""Vegetation cards: the built plant rendered as an alpha-cutout texture on 1-4 crossed vertical planes.

For grass, low plants and distant foliage in engines that want a textured plane (Unity terrain detail meshes,
Unreal foliage, Godot MultiMesh). The plant (LOD 0, textures and alpha respected) is rendered with the impostor
rasteriser from ``planes`` horizontal directions evenly spread over 180 degrees (plane ``i`` faces azimuth
``i * 180 / planes``); the frames form one horizontal strip texture, and one mesh of ``planes`` quads crossing at the
trunk axis points at them. With ``back = "render"`` the back of every plane is its own frame too (the plant seen
from the opposite side): ``2 * planes`` frames, front frames first, and each plane gets a second quad with reversed
winding and its own UVs. Product notes: knowledge/product/export-options.md.

Frame: orthographic, level camera, centred on the trunk axis, ground (lowest vertex) on the bottom edge. The same
frame size is used for every plane, so the quads are identical. Deterministic.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np

from . import imageio
from .impostor import SUPERSAMPLE, _downsample, _fill, _prepare, _render_frame, frame_axes, nearest_seed
from .material import Material, TextureRef
from .mesh import Mesh

GUTTER = 4
MARGIN = 1.02
ALPHA_CUTOFF = 0.5
DEFAULTS = {"planes": 1, "px": 512, "only": False, "back": "mirror"}
BACKS = ("mirror", "render")
NORMAL_CONVENTION = ("opengl (+Y green up), tangent space of the card plane: x = card right, y = up, "
                     "z = toward the viewer; encoded n * 0.5 + 0.5")


def normalize_options(cards: dict) -> dict:
    """Validated ``{"planes": 1-4, "px": 128-2048, "only": bool, "back": "mirror" | "render"}``; raises ``ValueError``
    on anything else."""
    unknown = set(cards) - set(DEFAULTS)
    if unknown:
        raise ValueError(f"unknown cards options {sorted(unknown)}; use planes, px, only, back")
    out = {**DEFAULTS, **cards}
    planes, px = out["planes"], out["px"]
    if isinstance(planes, bool) or not isinstance(planes, int) or not 1 <= planes <= 4:
        raise ValueError("cards.planes must be 1, 2, 3 or 4")
    if isinstance(px, bool) or not isinstance(px, int) or not 128 <= px <= 2048:
        raise ValueError("cards.px must be an integer from 128 to 2048")
    if out["back"] not in BACKS:
        raise ValueError("cards.back must be \"mirror\" or \"render\"")
    return {"planes": planes, "px": px, "only": bool(out["only"]), "back": out["back"]}


def _plane_axes(i: int, planes: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(direction to the camera = plane normal, right, up) of plane ``i``."""
    a = np.pi * i / planes
    d = np.array([np.sin(a), 0.0, np.cos(a)])
    right, up = frame_axes(d)
    return d, right, up


def render_frames(meshes: list, planes: int, px: int, back: str = "mirror") -> dict | None:
    """Render the frames (``planes``, or ``2 * planes`` with ``back == "render"``: the back frame ``planes + i`` looks
    at plane ``i`` from the opposite side); ``None`` when there is nothing to draw."""
    meshes = [m for m in meshes if m.vertex_count and m.triangle_count]
    if not meshes:
        return None
    pts = np.concatenate([m.positions for m in meshes]).astype(np.float64)
    y0, y1 = float(pts[:, 1].min()), float(pts[:, 1].max())
    radius = float(np.sqrt(pts[:, 0] ** 2 + pts[:, 2] ** 2).max())
    width = max(2 * radius * MARGIN, 1e-3)
    height = max((y1 - y0) * MARGIN, 1e-3)
    side = max(width, height)  # the square the rasteriser draws; the frame is cropped from it
    fw = px if width >= height else max(8, int(round(px * width / side)))
    fh = px if height >= width else max(8, int(round(px * height / side)))
    ss = 3 if px <= 768 else SUPERSAMPLE
    size = px * ss
    centre = np.array([0.0, y0 + side / 2, 0.0])
    depth_r = float(np.sqrt(((pts - centre) ** 2).sum(1)).max()) * 1.002 + 1e-6
    prepared = [_prepare(m) for m in meshes]
    x0 = (px - fw) // 2
    colour, alpha, normal = [], [], []
    for i in range(planes * 2 if back == "render" else planes):
        d, right, up = _plane_axes(i % planes, planes)
        if i >= planes:  # the back of plane i - planes: the camera on the other side
            d = -d
            right, up = frame_axes(d)
        c, cov, n, z = _render_frame(prepared, d, centre, side / 2, size, depth_r)
        col, a, nrm, _ = _downsample(c.reshape(size, size, 3), cov.reshape(size, size), n.reshape(size, size, 3),
                                     z.reshape(size, size), size, ss)
        ts = np.stack([nrm @ right, nrm @ up, nrm @ d], axis=-1).astype(np.float32)  # tangent space of the plane
        sl = (slice(px - fh, px), slice(x0, x0 + fw))
        colour.append(col[sl])
        alpha.append(a[sl])
        normal.append(ts[sl])
    col = np.stack(colour)
    alp = np.stack(alpha)
    nrm = np.stack(normal)
    solid = alp > 0
    seed = nearest_seed(solid, 16)
    col = _fill(col, seed, solid)
    nrm = _fill(nrm, seed, solid)
    flat = np.array([0.0, 0.0, 1.0], np.float32)
    nrm = np.where(((seed[..., 0] < 0) & ~solid)[..., None], flat, nrm)
    n_len = np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-9)
    nrm = nrm / n_len
    return {"colour": imageio.linear_to_srgb(col).astype(np.float32), "alpha": alp.astype(np.float32),
            "normal": nrm.astype(np.float32), "fw": fw, "fh": fh, "world": (fw * side / px, fh * side / px),
            "y0": y0, "radius": radius}


def _strip(frames: np.ndarray, fill_edge: bool, gutter: float | np.ndarray) -> np.ndarray:
    """(planes, h, w, c) -> (h, planes * w + (planes - 1) * GUTTER, c); the gutter repeats the left frame's last column."""
    n, h, w, c = frames.shape
    total = n * w + (n - 1) * GUTTER
    out = np.zeros((h, total, c), np.float32)
    out[:] = np.asarray(gutter, np.float32)
    for i in range(n):
        x = i * (w + GUTTER)
        out[:, x:x + w] = frames[i]
        if fill_edge and i < n - 1:
            out[:, x + w:x + w + GUTTER, :3] = frames[i][:, -1:, :3]
    return out


def card_mesh(name: str, material: Material, planes: int, info: dict, back: str = "mirror") -> Mesh:
    wf, hf = info["world"]
    y0 = info["y0"]
    P, N, TG, UV, C, I = [], [], [], [], [], []
    for i in range(planes):
        d, right, _ = _plane_axes(i, planes)
        u0, v0, u1, v1 = info["uv_frames"][i]
        base = len(P)
        for sx, top in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
            P.append(right * sx * wf / 2 + np.array([0.0, y0 + top * hf, 0.0]))
        UV += [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        n = 0.5 * d + 0.5 * np.array([0.0, 1.0, 0.0])
        n /= np.linalg.norm(n)
        N += [n] * 4
        TG += [np.r_[right, 1.0]] * 4
        phase = (i + 0.5) / planes
        for top in (0, 0, 1, 1):
            C.append([float(top), phase, float(top) ** 2, 1.0])
        I += [(base, base + 1, base + 2), (base, base + 2, base + 3)]
        if back == "render":
            # the back quad: the same corners with reversed winding, normal toward -d, the back frame's UVs. A viewer
            # behind the plane sees the world -right direction to their right, so the frame runs the other way.
            bu0, bv0, bu1, bv1 = info["uv_frames"][planes + i]
            base = len(P)
            for sx, top in ((-1, 0), (1, 0), (1, 1), (-1, 1)):
                P.append(right * sx * wf / 2 + np.array([0.0, y0 + top * hf, 0.0]))
            UV += [(bu1, bv1), (bu0, bv1), (bu0, bv0), (bu1, bv0)]
            nb = -0.5 * d + 0.5 * np.array([0.0, 1.0, 0.0])
            nb /= np.linalg.norm(nb)
            N += [nb] * 4
            TG += [np.r_[-right, 1.0]] * 4
            for top in (0, 0, 1, 1):
                C.append([float(top), phase, float(top) ** 2, 1.0])
            I += [(base, base + 2, base + 1), (base, base + 3, base + 2)]
    n = len(P)
    f32 = lambda a: np.asarray(a, np.float32)  # noqa: E731
    return Mesh(name, material, f32(P), f32(N), f32(TG), f32(UV), f32(C), np.zeros((n, 2), np.float32),
                np.zeros((n, 2), np.float32), np.asarray(I, np.uint32), "cards")


def write_cards(result, cfg: dict, fmts: list[str], out_dir: str, fbx_via: str = "native") -> tuple:
    """Write the card textures and meshes; returns ``(manifest entry, files, warnings)``."""
    from . import __version__
    from .api import Lod, TreeResult
    from .export import write_all
    from .skeleton import Skeleton

    planes, px, back = cfg["planes"], cfg["px"], cfg.get("back", "mirror")
    frames_n = planes * 2 if back == "render" else planes
    warnings: list[dict] = []
    if not result.lods:
        return None, [], [{"node": None, "message": "vegetation cards: the tree has no geometry"}]
    src = result.lods[0].meshes
    fr = render_frames(src, planes, px, back)
    if fr is None:
        return None, [], [{"node": None, "message": "vegetation cards: the tree has no geometry to render"}]
    if not (fr["alpha"] > 0).any():
        warnings.append({"node": None, "message": "vegetation cards: nothing was drawn (fully clipped alpha?)"})
    name = f"{result.name}_Card"
    fw, fh = fr["fw"], fr["fh"]
    base_img = _strip(np.concatenate([fr["colour"], fr["alpha"][..., None]], -1), True, [0, 0, 0, 0])
    norm_img = _strip(fr["normal"] * 0.5 + 0.5, False, [0.5, 0.5, 1.0])
    total = base_img.shape[1]
    uv_frames = [[round(i * (fw + GUTTER) / total, 6), 0.0, round((i * (fw + GUTTER) + fw) / total, 6), 1.0]
                 for i in range(frames_n)]
    fr["uv_frames"] = uv_frames
    base_name, norm_name = f"{name}_BaseColor.png", f"{name}_Normal.png"
    base_png, norm_png = imageio.encode_png(base_img), imageio.encode_png(norm_img)
    os.makedirs(out_dir, exist_ok=True)
    files = []
    for fname, data in ((base_name, base_png), (norm_name, norm_png)):
        p = Path(out_dir, fname)
        p.write_bytes(data)
        files.append(str(p))
    mats = [m.material for m in src if m.vertex_count]
    mat = Material(
        f"{name}", textures={
            "base_color": TextureRef("base_color", base_name, "mem:" + base_name, "srgb", "rgba", data=base_png),
            "normal": TextureRef("normal", norm_name, "mem:" + norm_name, "linear", "rgb", "opengl", data=norm_png)},
        roughness_factor=float(np.mean([m.roughness_factor for m in mats])) if mats else 1.0,
        alpha_mode="mask", alpha_cutoff=ALPHA_CUTOFF, double_sided=back != "render", wrap="clamp",
        translucency_factor=float(max((m.translucency_factor for m in mats), default=0.0)))
    mesh = card_mesh(name, mat, planes, fr, back)
    meta = {"name": name, "units": "meters", "up_axis": "+Y",
            "height_m": round(float(fr["world"][1]), 4), "width_m": round(float(fr["world"][0]), 4)}
    card_result = TreeResult(name=name, lods=[Lod(0, 1.0, [mesh], 1.0)], materials={mat.name: mat},
                             settings={**result.settings, "wind_data": True}, skeleton=Skeleton(), warnings=[],
                             stats={}, metadata=meta)
    written = write_all(card_result, fmts, out_dir, fbx_via=fbx_via, textures=True, manifest=False)
    files += [f for f in written["files"] if f not in files]
    warnings += [w for w in written["warnings"] if w not in warnings]
    meshes_written = sorted({os.path.basename(f) for f in files
                             if os.path.splitext(f)[1].lower() in (".glb", ".gltf", ".fbx", ".obj", ".usda")})
    info = {
        "planes": planes,
        "px": px,
        "generator": f"treegen {__version__}",
        "frame_px": [fw, fh],
        "frame_size_m": [round(fr["world"][0], 4), round(fr["world"][1], 4)],
        "atlas_px": [int(total), int(fh)],
        "gutter_px": GUTTER,
        "uv_frames": uv_frames,
        "azimuths_deg": [round(180.0 * i / planes, 3) for i in range(planes)],
        "plane_layout": "vertical quads crossing at the trunk axis (the origin); plane i faces azimuth "
                        "i * 180 / planes degrees from +Z toward +X; frame 0 alone is a billboard texture; "
                        "the ground is the bottom edge (y = ground_y)",
        "ground_y": round(fr["y0"], 4),
        "files": {"base_color": base_name, "normal": norm_name, "meshes": meshes_written},
        "base_color": "sRGB RGBA, straight alpha, colour dilated under the alpha edge, unlit albedo",
        "normal_convention": NORMAL_CONVENTION,
        "material": {"alpha_mode": "mask", "alpha_cutoff": ALPHA_CUTOFF, "double_sided": back != "render"},
        "vertex_normals": "plane normal blended 50% toward +Y",
        "wind": "COLOR_0 = (flutter 0 at the ground to 1 at the top, phase per plane, bend t^2, 1); pivot at the "
                "origin (layout treegen_wind_v1)",
        "backface": "the back of a plane shows the same frame mirrored (one render per plane)",
    }
    if back == "render":
        info["back"] = "render"
        info["frames"] = frames_n
        info["back_frames"] = list(range(planes, frames_n))
        info["backface"] = ("the back of plane i is its own frame, index planes + i, rendered from the opposite side; "
                            "each plane has a second quad with reversed winding and the back frame's UVs, and the "
                            "material is single-sided (back faces are culled, the front and back quads do not overlap)")
        info["back_uv_rule"] = "the back quad's corners are the front quad's with u mirrored inside the back frame"
    return info, files, warnings
