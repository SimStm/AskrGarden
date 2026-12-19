"""Octahedral impostor bake: the last LOD, rendered from a hemi-octahedral grid of views by a numpy rasteriser.

Method: R. Brucks, "Octahedral Impostors" (Shaderbits, 2018) and the conventions summarised in
knowledge/research/impostors-kvyverse.md (grid points on cell corners, capture sphere, ortho width 2R, depth
(Z - R) / 2R, 8 strip rows with 4-bit edges, silhouette radius). Product spec: knowledge/product/impostors.md.
Nearest-seed fill: Rong & Tan, "Jump flooding in GPU with applications to Voronoi diagram and distance transform"
(I3D 2006), run here on the CPU with numpy.

Everything is deterministic: fixed view directions, fixed 2x2 supersampling, no random jitter.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import numpy as np

from . import imageio
from .material import Material, TextureRef
from .mesh import Mesh

UP = np.array([0.0, 1.0, 0.0])
ROWS = 8
STEPS = 32
SUPERSAMPLE = 2
ALPHA_EDGE = 0.3
MAX_FRAGMENTS = 6_000_000  # candidate pixels per rasteriser batch (memory bound)


# ---- grid ----------------------------------------------------------------------------------------------------------

def grid_direction(i: float, j: float, n: int, layout: str = "hemi") -> np.ndarray:
    """Direction (unit, Y up) from the tree centre to the camera of grid point (i, j); points sit on cell corners."""
    e = np.array([i, j], float) / (n - 1) * 2 - 1
    if layout == "hemi":
        p = np.array([(e[0] + e[1]) / 2, (e[0] - e[1]) / 2])
        d = np.array([p[0], 1 - abs(p[0]) - abs(p[1]), -p[1]])
    else:  # full octahedron: lower half folded onto the corners
        d = np.array([e[0], 1 - abs(e[0]) - abs(e[1]), -e[1]])
        if d[1] < 0:
            sx = 1.0 if d[0] >= 0 else -1.0
            sz = 1.0 if d[2] >= 0 else -1.0
            d[0], d[2] = (1 - abs(d[2])) * sx, (1 - abs(d[0])) * sz
    return d / np.linalg.norm(d)


def encode_direction(d: np.ndarray, n: int, layout: str = "hemi") -> np.ndarray:
    """Inverse of ``grid_direction``: continuous grid coordinates (i, j) in 0…n-1 (hemi clamps below the horizon)."""
    d = np.asarray(d, float)
    if layout == "hemi":
        d = np.array([d[0], max(d[1], 0.0), d[2]])
        q = d / max(abs(d[0]) + abs(d[1]) + abs(d[2]), 1e-12)
        p = np.array([q[0], -q[2]])
        e = np.array([p[0] + p[1], p[0] - p[1]])
    else:
        q = d / max(abs(d[0]) + abs(d[1]) + abs(d[2]), 1e-12)
        x, z = q[0], -q[2]
        if q[1] < 0:
            sx = 1.0 if x >= 0 else -1.0
            sz = 1.0 if z >= 0 else -1.0
            x, z = (1 - abs(z)) * sx, (1 - abs(x)) * sz
        e = np.array([x, z])
    return (e + 1) / 2 * (n - 1)


def frame_axes(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(right, up') of the frame camera looking along -d."""
    r = np.cross(UP, d)
    if np.linalg.norm(r) < 1e-9:  # straight down (full layout corner): any stable right axis
        r = np.array([1.0, 0.0, 0.0])
    r = r / np.linalg.norm(r)
    return r, np.cross(d, r)


# ---- textures used while baking ------------------------------------------------------------------------------------

@dataclass
class _Tex:
    img: np.ndarray  # (h, w, c) float 0-1
    repeat: bool

    def sample(self, uv: np.ndarray) -> np.ndarray:
        h, w = self.img.shape[:2]
        u, v = uv[:, 0], uv[:, 1]
        if self.repeat:
            u, v = u - np.floor(u), v - np.floor(v)
        x = np.clip((u * w).astype(np.int64), 0, w - 1)
        y = np.clip((v * h).astype(np.int64), 0, h - 1)
        return self.img[y, x]


def _load(ref: TextureRef | None, repeat: bool) -> _Tex | None:
    if ref is not None and ref.data is not None:
        return _Tex(imageio.decode_png(ref.data), repeat)
    if ref is None or not ref.abs_path.lower().endswith(".png") or not os.path.isfile(ref.abs_path):
        return None
    return _Tex(imageio.read_png(ref.abs_path), repeat)


def _channel(img: np.ndarray, ch: str) -> np.ndarray:
    c = img.shape[1]
    idx = {"r": 0, "g": 1, "b": 2, "a": 3}.get(ch, 0)
    if ch in ("rgb", "rgba"):
        idx = 3 if (ch == "rgba" and c in (2, 4)) else 0
    if c == 2 and idx == 3:
        idx = 1
    return img[:, min(idx, c - 1)]


@dataclass
class _Prepared:
    mesh: Mesh
    base: _Tex | None
    alpha: _Tex | None
    alpha_channel: str
    normal: _Tex | None
    normal_flip_g: bool
    masked: bool
    cutoff: float
    factor: np.ndarray


def _prepare(m: Mesh) -> _Prepared:
    mat = m.material
    repeat = (mat.wrap == "repeat") if mat.wrap else not (mat.alpha_mode == "mask" or m.kind == "leaves")
    base_ref = mat.textures.get("base_color")
    op_ref = mat.textures.get("opacity")
    base = _load(base_ref, repeat)
    alpha, ch = None, "a"
    if mat.alpha_mode == "mask":
        if op_ref is not None:
            alpha = _load(op_ref, repeat)
            ch = op_ref.channel if op_ref.channel not in ("rgb", "rgba") else "r"
        elif base is not None and base.img.shape[2] in (2, 4):
            alpha, ch = base, "a"
    nref = mat.textures.get("normal")
    return _Prepared(m, base, alpha, ch, _load(nref, repeat), bool(nref and nref.normal_convention == "directx"),
                     mat.alpha_mode == "mask", float(mat.alpha_cutoff),
                     np.asarray(mat.base_color_factor, np.float32))


# ---- rasteriser ----------------------------------------------------------------------------------------------------

_BUCKETS = np.array([1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048,
                     3072, 4096])


def _fragments(xy: np.ndarray, dep: np.ndarray, tris: np.ndarray, size: int):
    """Covered pixel centres of every triangle: (pixel index, depth, triangle, barycentrics).

    Barycentrics and depth are linear in the pixel position, so each triangle becomes three plane equations taken
    at its bounding-box corner. Triangles are grouped by bounding-box size (rounded up to a few bucket sizes) and
    each group is evaluated as one dense (triangles, rows, columns) block: no per-pixel index gathers.
    """
    v = xy[tris].astype(np.float64)  # (t, 3, 2)
    z = dep[tris].astype(np.float64)
    a, b, d = v[:, 0], v[:, 1], v[:, 2]
    area = (b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1]) - (d[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    x0 = np.clip(np.floor(v[..., 0].min(1) - 0.5), 0, size - 1).astype(np.int64)
    x1 = np.clip(np.ceil(v[..., 0].max(1) - 0.5), 0, size - 1).astype(np.int64)
    y0 = np.clip(np.floor(v[..., 1].min(1) - 0.5), 0, size - 1).astype(np.int64)
    y1 = np.clip(np.ceil(v[..., 1].max(1) - 0.5), 0, size - 1).astype(np.int64)
    ok = (np.abs(area) > 1e-12) & (v[..., 0].max(1) >= 0) & (v[..., 0].min(1) < size) &          (v[..., 1].max(1) >= 0) & (v[..., 1].min(1) < size)
    inv = np.where(ok, 1.0 / np.where(ok, area, 1.0), 0.0)
    ox, oy = x0 + 0.5, y0 + 0.5  # first pixel centre of the box
    # b0 = w(b, d), b1 = w(d, a), each linear: value at the box origin + slope per pixel in x and y
    A0, B0 = (b[:, 1] - d[:, 1]) * inv, (d[:, 0] - b[:, 0]) * inv
    C0 = ((b[:, 0] - ox) * (d[:, 1] - oy) - (d[:, 0] - ox) * (b[:, 1] - oy)) * inv
    A1, B1 = (d[:, 1] - a[:, 1]) * inv, (a[:, 0] - d[:, 0]) * inv
    C1 = ((d[:, 0] - ox) * (a[:, 1] - oy) - (a[:, 0] - ox) * (d[:, 1] - oy)) * inv
    dz0, dz1 = z[:, 0] - z[:, 2], z[:, 1] - z[:, 2]
    bw = _BUCKETS[np.searchsorted(_BUCKETS, x1 - x0 + 1)]
    bh = _BUCKETS[np.searchsorted(_BUCKETS, y1 - y0 + 1)]
    out_pix, out_dep, out_tri, out_bar = [], [], [], []
    keys = np.where(ok, bh * 8192 + bw, -1)
    order = np.argsort(keys, kind="stable")
    sk = keys[order]
    starts = np.r_[0, np.nonzero(sk[1:] != sk[:-1])[0] + 1]
    ends = np.r_[starts[1:], len(sk)]
    f32 = np.float32
    for s0, s1 in zip(starts, ends):
        if sk[s0] < 0:
            continue
        H, W = int(sk[s0] // 8192), int(sk[s0] % 8192)
        group = order[s0:s1]
        per = max(1, MAX_FRAGMENTS // (H * W))
        for c0 in range(0, len(group), per):
            t = group[c0:c0 + per]
            gx = np.arange(W, dtype=f32)[None, None, :]
            gy = np.arange(H, dtype=f32)[None, :, None]
            col = lambda arr: arr[t].astype(f32)[:, None, None]  # noqa: E731
            bb0 = col(C0) + col(A0) * gx + col(B0) * gy
            bb1 = col(C1) + col(A1) * gx + col(B1) * gy
            bb2 = 1 - bb0 - bb1
            px = x0[t][:, None, None] + np.arange(W)[None, None, :]
            py = y0[t][:, None, None] + np.arange(H)[None, :, None]
            inside = (bb0 >= -1e-6) & (bb1 >= -1e-6) & (bb2 >= -1e-6) & (px < size) & (py < size)
            ti, yi, xi = np.nonzero(inside)
            if not len(ti):
                continue
            e0, e1 = bb0[ti, yi, xi], bb1[ti, yi, xi]
            tt = t[ti]
            out_pix.append((y0[tt] + yi) * size + x0[tt] + xi)
            out_dep.append((z[tt, 2] + e0 * dz0[tt] + e1 * dz1[tt]).astype(f32))
            out_tri.append(tt)
            out_bar.append(np.stack([e0, e1, 1 - e0 - e1], 1))
    if not out_pix:
        e = np.zeros(0)
        return e.astype(np.int64), e.astype(f32), e.astype(np.int64), np.zeros((0, 3), f32)
    return np.concatenate(out_pix), np.concatenate(out_dep), np.concatenate(out_tri), np.concatenate(out_bar)


def _render_frame(meshes: list[_Prepared], d: np.ndarray, centre: np.ndarray, radius: float, size: int,
                  depth_radius: float | None = None):
    """One frame at ``size`` px: linear colour, coverage, object-space normal and depth (0 near … 1 far).

    ``radius`` is the half width of the orthographic frame; ``depth_radius`` (default ``radius``) the half depth.
    """
    right, up = frame_axes(d)
    dr = radius if depth_radius is None else depth_radius
    pix_l, dep_l, mi_l, tri_l, bar_l = [], [], [], [], []
    for mi, pm in enumerate(meshes):
        m = pm.mesh
        if not m.triangle_count:
            continue
        local = m.positions.astype(np.float64) - centre
        xy = np.c_[(local @ right / radius * 0.5 + 0.5) * size, (0.5 - local @ up / radius * 0.5) * size]
        dep = (dr - local @ d) / (2 * dr)
        pix, dep_f, tri, bar = _fragments(xy, dep, m.indices.astype(np.int64), size)
        if pm.masked and pm.alpha is not None and len(pix):
            uv = np.einsum("ij,ijk->ik", bar, m.uv0[m.indices[tri]])
            keep = _channel(pm.alpha.sample(uv), pm.alpha_channel) >= pm.cutoff
            pix, dep_f, tri, bar = pix[keep], dep_f[keep], tri[keep], bar[keep]
        pix_l.append(pix)
        dep_l.append(dep_f)
        mi_l.append(np.full(len(pix), mi))
        tri_l.append(tri)
        bar_l.append(bar)
    color = np.zeros((size * size, 3), np.float32)
    normal = np.zeros((size * size, 3), np.float32)
    depth = np.ones(size * size, np.float32)
    cover = np.zeros(size * size, bool)
    if not pix_l or not sum(len(p) for p in pix_l):
        return color, cover, normal, depth
    pix = np.concatenate(pix_l)
    dep = np.concatenate(dep_l)
    mid = np.concatenate(mi_l)
    tri = np.concatenate(tri_l)
    bar = np.concatenate(bar_l)
    # one int64 key per fragment: pixel in the high bits, depth quantised to 24 bits below; a stable sort keeps
    # input order for equal keys, so the result is deterministic
    key = (pix.astype(np.int64) << 24) | np.clip(dep * 16777215.0, 0, 16777215).astype(np.int64)
    order = np.argsort(key, kind="stable")
    sp = pix[order]
    first = np.r_[True, sp[1:] != sp[:-1]]
    win = order[first]
    cover[pix[win]] = True
    depth[pix[win]] = dep[win]
    for mi, pm in enumerate(meshes):
        sel = win[mid[win] == mi]
        if not len(sel):
            continue
        m = pm.mesh
        corners = m.indices[tri[sel]]
        b = bar[sel].astype(np.float32)
        rgb = np.broadcast_to(pm.factor[:3], (len(sel), 3)).astype(np.float32)
        uv = np.einsum("ij,ijk->ik", b, m.uv0[corners])
        if pm.base is not None:
            tex = pm.base.sample(uv)
            tex_rgb = tex[:, :3] if tex.shape[1] >= 3 else np.repeat(tex[:, :1], 3, 1)
            rgb = imageio.srgb_to_linear(tex_rgb) * pm.factor[:3]
        n = np.einsum("ij,ijk->ik", b, m.normals[corners])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        if pm.normal is not None:
            t = np.einsum("ij,ijk->ik", b, m.tangents[corners, :3])
            t -= n * (t * n).sum(1, keepdims=True)
            t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
            bt = np.cross(n, t) * np.sign(m.tangents[corners[:, 0], 3])[:, None]
            nm = pm.normal.sample(uv)[:, :3] * 2 - 1
            if pm.normal_flip_g:
                nm[:, 1] = -nm[:, 1]
            n = t * nm[:, :1] + bt * nm[:, 1:2] + n * nm[:, 2:3]
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        facing = (n @ d) < 0
        n[facing] = -n[facing]  # two-sided cards and the far side of a leaf face the camera
        color[pix[sel]] = rgb
        normal[pix[sel]] = n
    return color, cover, normal, depth


def _downsample(color, cover, normal, depth, size: int, s: int):
    h = size // s

    def box(x):  # (size, size, ...) -> (h, h, ...) sums over s x s blocks, contiguous reductions
        return x.reshape(h, s, size, *x.shape[2:]).sum(1).reshape(h, h, s, *x.shape[2:]).sum(2)

    c = cover.astype(np.float32)
    cnt = box(c)
    alpha = cnt / (s * s)
    w = np.maximum(cnt, 1)[..., None]
    col = box(color * c[..., None]) / w
    nrm = box(normal * c[..., None])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=-1, keepdims=True), 1e-9)
    dz = np.where(cover, depth, np.float32(2)).reshape(h, s, h, s).min(3).min(1)
    dep = np.where(dz > 1.5, np.float32(1), dz)
    return col, alpha, nrm, dep


def render_view(meshes: list[Mesh], direction, size: int, ambient: float = 0.38) -> bytes:
    """One shaded picture of ``meshes`` as RGBA PNG bytes (transparent background), for thumbnails.

    Orthographic camera looking along ``-direction`` (``direction`` points from the tree to the camera), framed to
    the meshes' outline; same rasteriser, textures and alpha masks as the impostor bake, shaded with Lambert plus
    ambient from a fixed light above and beside the camera. Deterministic.
    """
    meshes = [m for m in meshes if m.vertex_count and m.triangle_count]
    if not meshes:
        return imageio.encode_png(np.zeros((size, size, 4), np.float32))
    d = np.asarray(direction, np.float64)
    d = d / np.linalg.norm(d)
    right, up = frame_axes(d)
    pts = np.concatenate([m.positions for m in meshes]).astype(np.float64)
    c0 = (pts.min(0) + pts.max(0)) / 2
    x, y = (pts - c0) @ right, (pts - c0) @ up
    half = max(float(x.max() - x.min()), float(y.max() - y.min()), 1e-3) / 2 * 1.06
    centre = c0 + right * (x.max() + x.min()) / 2 + up * (y.max() + y.min()) / 2
    depth_r = float(np.sqrt(((pts - centre) ** 2).sum(1)).max()) * 1.002 + 1e-6
    full = size * SUPERSAMPLE
    color, cover, normal, depth = _render_frame([_prepare(m) for m in meshes], d, centre, half, full, depth_r)
    light = 0.55 * d + 0.75 * UP - 0.35 * right
    light /= np.linalg.norm(light)
    shade = ambient + (1 - ambient) * np.clip(normal @ light.astype(np.float32), 0, 1)
    color = color * shade[:, None].astype(np.float32)
    col, alpha, _, _ = _downsample(color.reshape(full, full, 3), cover.reshape(full, full),
                                   normal.reshape(full, full, 3), depth.reshape(full, full), full, SUPERSAMPLE)
    rgb = np.where(alpha[..., None] > 0, imageio.linear_to_srgb(col), 0)
    return imageio.encode_png(np.concatenate([rgb, alpha[..., None]], -1).astype(np.float32))


def nearest_seed(solid: np.ndarray, reach: int = 32) -> np.ndarray:
    """Jump flooding: for every texel of (frames, h, w) the (y, x) of a nearby solid texel in the same frame.

    Steps start at ``reach`` (not the frame size): colour only has to spread a few dozen texels past the outline
    for mips and parallax; texels farther than the summed jumps (2 * reach - 1 per axis) keep -1 and get the frame's average in ``_fill``.
    """
    f, h, w = solid.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.int32)
    sy = np.where(solid, yy[None], -1).astype(np.int32)
    sx = np.where(solid, xx[None], -1).astype(np.int32)
    big = np.int32(2 ** 30)
    bd = np.where(sy >= 0, 0, big).astype(np.int32)
    step = 1 << int(np.ceil(np.log2(max(1, reach))))
    while step >= 1:
        ny, nx, nd = sy.copy(), sx.copy(), bd.copy()
        for dy in (-step, 0, step):
            for dx in (-step, 0, step):
                if dy == 0 and dx == 0:
                    continue
                ys = slice(max(dy, 0), h + min(dy, 0))
                yd = slice(max(-dy, 0), h + min(-dy, 0))
                xs = slice(max(dx, 0), w + min(dx, 0))
                xd = slice(max(-dx, 0), w + min(-dx, 0))
                cy, cx = sy[:, ys, xs], sx[:, ys, xs]
                ddy = cy - yy[yd, xd]
                ddx = cx - xx[yd, xd]
                cd = np.where(cy >= 0, ddy * ddy + ddx * ddx, big)
                better = cd < nd[:, yd, xd]
                ny[:, yd, xd] = np.where(better, cy, ny[:, yd, xd])
                nx[:, yd, xd] = np.where(better, cx, nx[:, yd, xd])
                nd[:, yd, xd] = np.where(better, cd, nd[:, yd, xd])
        sy, sx, bd = ny, nx, nd
        step //= 2
    return np.stack([sy, sx], -1)


def _fill(values: np.ndarray, seed: np.ndarray, solid: np.ndarray) -> np.ndarray:
    """Empty texels take the value of their nearest solid texel; texels out of reach take the frame's average."""
    f = np.arange(values.shape[0])[:, None, None]
    sy = np.clip(seed[..., 0], 0, None)
    sx = np.clip(seed[..., 1], 0, None)
    got = values[f, sy, sx]
    vec = values.ndim == 4
    cnt = np.maximum(solid.sum((1, 2)), 1)
    mean = (values * (solid[..., None] if vec else solid)).sum((1, 2)) / (cnt[:, None] if vec else cnt)
    far = (seed[..., 0] < 0) & solid.any((1, 2))[:, None, None]
    out = np.where(solid[..., None] if vec else solid, values, got)
    out = np.where(far[..., None] if vec else far, mean[:, None, None], out)
    return out.astype(values.dtype)


def strip_bounds(alpha: np.ndarray) -> tuple[list[int], list[int], float]:
    """Packed row bounds (two 32-bit words) and silhouette radius (fraction of the half frame) of one frame."""
    h, w = alpha.shape
    solid = alpha > ALPHA_EDGE
    words = [0, 0]
    rows = []
    for r in range(ROWS):
        band = solid[r * h // ROWS:(r + 1) * h // ROWS]
        cols = np.nonzero(band.any(0))[0]
        if len(cols) == 0:
            left, right = 15, 0
        else:
            left = int(min(15, np.floor(cols[0] / w * STEPS)))
            right = int(max(17, min(STEPS, np.ceil((cols[-1] + 1) / w * STEPS)))) - 17
        rows.append((left, right))
        words[r // 4] |= (left | (right << 4)) << (8 * (r % 4))
    ys, xs = np.nonzero(solid)
    if len(ys):
        dist = np.sqrt((xs + 0.5 - w / 2) ** 2 + (ys + 0.5 - h / 2) ** 2) / (w / 2)
        rad = float(min(1.0, np.ceil(dist.max() * 1000) / 1000))
    else:
        rad = 0.0
    return words, [list(r) for r in rows], rad


def unpack_bounds(words: list[int]) -> list[tuple[int, int]]:
    """Row bounds (left, right) in 1/32 steps from two packed words; (15, 17) is an empty row."""
    out = []
    for r in range(ROWS):
        byte = (words[r // 4] >> (8 * (r % 4))) & 0xFF
        out.append((byte & 15, (byte >> 4) + 17))
    return out


UV_NUDGE = 1 / 64  # of a strip row: see Impostor.card_mesh


def strips_image(strips: list, silhouette: list) -> np.ndarray:
    """The strip bounds as a small image a shader can sample: ``ROWS`` texels wide, one line per frame (frame 0 at
    the top). R = left edge, G = right edge (fractions of the frame width, exact multiples of 1/32), B = the frame's
    silhouette radius, A = 1. Linear data: point filter, no mip maps, no compression."""
    img = np.ones((len(strips), ROWS, 4), np.float32)
    for k, words in enumerate(strips):
        for r, (left, right) in enumerate(unpack_bounds(words)):
            img[k, r, 0] = left / STEPS
            img[k, r, 1] = right / STEPS
        img[k, :, 2] = silhouette[k]
    return img


# ---- result --------------------------------------------------------------------------------------------------------

@dataclass
class Impostor:
    name: str
    lod_index: int
    grid: int
    layout: str
    frame_px: int
    normal_px: int
    centre: np.ndarray
    radius: float
    pivot: list
    strips: list  # per frame: [word0, word1], frame k = j * grid + i
    silhouette: list
    files: dict = field(default_factory=dict)  # name -> PNG bytes
    channels: dict = field(default_factory=dict)
    card_strips: int = ROWS
    union_rows: list = field(default_factory=list)
    screen_size: float = 0.005
    bake_ms: float = 0.0
    padding_px: int = 0
    source_lod: int = 0

    @property
    def mesh_name(self) -> str:
        return f"{self.name}_LOD{self.lod_index}_Impostor"

    @property
    def fbx_mesh_name(self) -> str:
        """FBX name: Unity's FBX importer only groups models whose names END in ``_LOD<n>``, so the card cannot keep
        the ``_Impostor`` suffix there."""
        return f"{self.name}_LOD{self.lod_index}"

    def format_mesh_names(self) -> dict:
        """Name of the card model per export format (the manifest records it)."""
        return {"glb": self.mesh_name, "gltf": self.mesh_name, "fbx": self.fbx_mesh_name, "obj": self.mesh_name,
                "usda": self.mesh_name}

    def base_color_file(self) -> str:
        return f"{self.name}_Impostor_BaseColor.png"

    def material(self) -> Material:
        f = self.base_color_file()
        ref = TextureRef("base_color", f, "mem:" + f, "srgb", "rgba", data=self.files[f])
        return Material(f"{self.name}_impostor", textures={"base_color": ref}, roughness_factor=1.0,
                        alpha_mode="mask", alpha_cutoff=0.5, double_sided=True)

    def card_mesh(self, name: str | None = None) -> Mesh:
        """Static card for generic viewers: faces frame 0, strips = union of every frame's row bounds.
        ``name`` overrides the mesh name (FBX uses ``<name>_LOD<n>``).

        UV0 is the atlas cell (0, 0). Its v is nudged ``UV_NUDGE`` of a strip row towards the inside of the strip, so
        an engine shader can tell a strip's top edge from the bottom edge of the strip above from UV0 alone (the one
        attribute every format and importer keeps): row = floor(v * grid * 8), top edge when the fraction is below
        one half. The nudge is half a texel at 256 px frames."""
        d0 = grid_direction(0, 0, self.grid, self.layout)
        right, up = frame_axes(d0)
        P, UV, UV1, I = [], [], [], []
        for r, (left, rgt, v0, v1) in enumerate(self.card_rows()):
            u0, u1 = left / STEPS, rgt / STEPS  # v0, v1: card-local, 0 at the top
            base = len(P)
            nudge = UV_NUDGE / ROWS
            for u, v, vt in ((u0, v0, v0 + nudge), (u1, v0, v0 + nudge), (u1, v1, v1 - nudge), (u0, v1, v1 - nudge)):
                P.append(self.centre + (u * 2 - 1) * self.radius * right + (1 - v * 2) * self.radius * up)
                UV.append((u / self.grid, vt / self.grid))  # frame 0 = atlas cell (0, 0)
                UV1.append((u, v))
            I += [(base, base + 2, base + 1), (base, base + 3, base + 2)]
        n = len(P)
        pos = np.array(P, np.float32).reshape(-1, 3)
        idx = np.array(I, np.uint32).reshape(-1, 3)
        tri = pos[idx]
        if len(idx) and np.dot(np.cross(tri[0, 1] - tri[0, 0], tri[0, 2] - tri[0, 0]), d0) < 0:
            idx = idx[:, [0, 2, 1]]  # front face towards frame 0's camera
        uv1 = np.array(UV1, np.float32).reshape(-1, 2)
        return Mesh(name or self.mesh_name, self.material(), pos, np.tile(d0.astype(np.float32), (n, 1)),
                    np.tile(np.r_[right, 1.0].astype(np.float32), (n, 1)), np.array(UV, np.float32).reshape(-1, 2),
                    np.tile(np.array([0, 0, 0, 1], np.float32), (n, 1)), uv1, np.zeros((n, 2), np.float32), idx,
                    "impostor")

    def card_rows(self) -> list[tuple[int, int, float, float]]:
        """(left, right, v0, v1) of each card strip: ``card_strips`` groups of the 8 union rows. Every group is kept,
        an empty one as a sliver (15, 17): an engine shader re-cuts the strips per view and needs all of them."""
        per = ROWS // max(1, self.card_strips)
        out = []
        for g in range(0, ROWS, per):
            rows = self.union_rows[g:g + per]
            out.append((min(r[0] for r in rows), max(r[1] for r in rows), g / ROWS, (g + per) / ROWS))
        return out

    def metadata(self) -> dict:
        return {
            "lod": self.lod_index,
            "mesh": self.mesh_name,
            "grid": self.grid,
            "layout": self.layout,
            "frame_px": self.frame_px,
            "normal_px": self.normal_px,
            "padding_px": self.padding_px,
            "max_mip": max(0, self.padding_px.bit_length() - 1),
            "frame_order": "frame k = j * grid + i; atlas cell column i, row j from the top",
            "centre": [round(float(x), 5) for x in self.centre],
            "radius": round(float(self.radius), 5),
            "pivot": self.pivot,
            "depth": "(Z - R) / 2R from the frame camera; 0.5 = plane through the centre",
            "files": self.channels,
            "strip_rows": ROWS,
            "strip_steps": STEPS,
            "strip_bounds": self.strips,
            "strip_bounds_layout": "per frame two uint32; row r in byte r%4 of word r//4: low nibble left, high "
                                   "nibble right-17, in 1/32 of the frame width; (15, 0) = empty row",
            "silhouette_radius": self.silhouette,
            "strip_texture": {"file": f"{self.name}_Impostor_Strips.png", "width": ROWS,
                              "height": len(self.strips),
                              "layout": "texel (x = strip row from the top of the frame, y = frame k from the top "
                                        "of the image): r = left edge, g = right edge as fractions of the frame "
                                        "width, b = silhouette radius; linear, point filter, no mip maps"},
            "screen_size": self.screen_size,
            "source_lod": self.source_lod,
            "card_strips": self.card_strips,
            "card_uv": "uv0 = atlas cell (0, 0), v from the top; v is nudged 1/64 of a strip row into its strip: "
                       "row = floor(v * grid * 8), top edge when frac(v * grid * 8) < 0.5",
            "card_triangles": 2 * len(self.card_rows()),
        }

    def write(self, out_dir: str) -> list[str]:
        written = []
        for name, data in sorted(self.files.items()):
            p = os.path.join(out_dir, name)
            with open(p, "wb") as fh:
                fh.write(data)
            written.append(p)
        return written


def bake_impostor(result, cfg: dict, base_dir: str = ".", warnings: list | None = None) -> Impostor:
    """Render the impostor atlases of a built tree (``result`` from ``api.build``)."""
    import time

    t0 = time.perf_counter()
    grid = int(cfg.get("grid", 8))
    if grid % 2 or grid < 2:
        grid = max(2, grid + (grid % 2))
        if warnings is not None:
            warnings.append({"node": None, "message": f"impostor grid must be even; using {grid}"})
    layout = "full" if cfg.get("layout") == "full" else "hemi"
    frame_px = int(cfg.get("frame_px", 256))
    frame_px = max(16, frame_px - frame_px % ROWS)
    scale = float(cfg.get("normal_scale", 0.5))
    down = max(1, int(round(1 / max(scale, 1e-3))))
    while frame_px % down:
        down -= 1
    src = min(int(cfg.get("source_lod", 0)), len(result.lods) - 1)
    meshes = [m for m in result.lods[src].meshes if m.vertex_count]
    pts = np.concatenate([m.positions for m in meshes]).astype(np.float64)
    lo, hi = pts.min(0), pts.max(0)
    centre = (lo + hi) / 2
    radius = float(np.sqrt(((pts - centre) ** 2).sum(1)).max()) * 1.002
    # Expand the projection before rasterization so depth, strips and card share one radius.
    padding = frame_px // 32 if (frame_px >= 128 and frame_px & (frame_px - 1) == 0
                                 and grid & (grid - 1) == 0 and down in (1, 2)
                                 and grid * frame_px <= 8192) else 0
    radius *= frame_px / (frame_px - 2 * padding)
    prepared = [_prepare(m) for m in meshes]
    size = frame_px * SUPERSAMPLE
    nf = grid * grid
    col = np.zeros((nf, frame_px, frame_px, 3), np.float32)
    alp = np.zeros((nf, frame_px, frame_px), np.float32)
    nrm = np.zeros((nf, frame_px, frame_px, 3), np.float32)
    dep = np.ones((nf, frame_px, frame_px), np.float32)
    for j in range(grid):
        for i in range(grid):
            d = grid_direction(i, j, grid, layout)
            c, cov, n, z = _render_frame(prepared, d, centre, radius, size)
            k = j * grid + i
            col[k], alp[k], nrm[k], dep[k] = _downsample(c.reshape(size, size, 3), cov.reshape(size, size),
                                                         n.reshape(size, size, 3), z.reshape(size, size),
                                                         size, SUPERSAMPLE)
    solid = alp > 0
    seed = nearest_seed(solid)
    col = _fill(col, seed, solid)
    nrm = _fill(nrm, seed, solid)
    dep = _fill(dep, seed, solid)
    strips, sil, rows = [], [], []
    for k in range(nf):
        words, r, rad = strip_bounds(alp[k])
        strips.append(words)
        sil.append(rad)
        rows.append(r)
    union = []
    for r in range(ROWS):
        lefts = [rows[k][r][0] for k in range(nf) if rows[k][r] != [15, 0]]
        rights = [rows[k][r][1] + 17 for k in range(nf) if rows[k][r] != [15, 0]]
        union.append((min(lefts), max(rights)) if lefts else (15, 17))

    def atlas(frames: np.ndarray, px: int) -> np.ndarray:
        ch = frames.shape[-1]
        a = frames.reshape(grid, grid, px, px, ch).transpose(0, 2, 1, 3, 4)  # (j, y, i, x, c)
        return a.reshape(grid * px, grid * px, ch)

    base_rgba = np.concatenate([imageio.linear_to_srgb(col), alp[..., None]], -1)
    nd = np.concatenate([nrm * 0.5 + 0.5, dep[..., None]], -1)
    npx = frame_px // down
    if down > 1:
        nd = nd.reshape(nf, npx, down, npx, down, 4).mean((2, 4))
        nd[..., :3] = (nd[..., :3] * 2 - 1) / np.maximum(np.linalg.norm(nd[..., :3] * 2 - 1, axis=-1,
                                                                          keepdims=True), 1e-9) * 0.5 + 0.5
    name = result.name
    files = {f"{name}_Impostor_BaseColor.png": imageio.encode_png(atlas(base_rgba, frame_px)),
             f"{name}_Impostor_NormalDepth.png": imageio.encode_png(atlas(nd, npx))}
    channels = {f"{name}_Impostor_BaseColor.png": {"rgb": "base colour (sRGB)", "a": "coverage"},
                f"{name}_Impostor_NormalDepth.png": {"rgb": "object-space normal, Y up, n*0.5+0.5 (linear)",
                                                     "a": "depth"}}
    files[f"{name}_Impostor_Strips.png"] = imageio.encode_png(strips_image(strips, sil))
    channels[f"{name}_Impostor_Strips.png"] = {"r": "strip left edge", "g": "strip right edge",
                                               "b": "silhouette radius", "a": "unused (1)"}
    if cfg.get("extra_maps"):
        mask = np.zeros((nf, frame_px, frame_px, 4), np.float32)
        mask[..., 3] = 1
        mats = [m.material for m in meshes]
        mask[..., 1] = float(np.mean([m.roughness_factor for m in mats]))
        mask[..., 2] = float(max(m.translucency_factor for m in mats))
        mask[..., 0] = 1.0  # per-texel AO is not rasterised yet; full brightness keeps the map neutral
        files[f"{name}_Impostor_Mask.png"] = imageio.encode_png(atlas(mask, frame_px))
        channels[f"{name}_Impostor_Mask.png"] = {"r": "ambient occlusion", "g": "roughness", "b": "translucency",
                                                 "a": "unused (1)"}
    pivot = [round(float(centre[0]), 5), round(float(lo[1]), 5), round(float(centre[2]), 5)]
    card_strips = int(cfg.get("strips", ROWS))
    card_strips = card_strips if card_strips in (1, 2, 4, 8) else ROWS
    imp = Impostor(name, len(result.lods), grid, layout, frame_px, npx, centre, radius, pivot, strips, sil, files,
                   channels, card_strips, union, source_lod=src)
    imp.bake_ms = round((time.perf_counter() - t0) * 1000, 1)
    imp.padding_px = padding
    return imp
