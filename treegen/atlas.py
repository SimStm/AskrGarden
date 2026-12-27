"""Texture atlas export: every material of a built tree merged into one material with one texture set.

The meshes of each LOD are merged into one mesh and their UVs remapped into the atlas, so every writer exports the
result through its normal path. Product notes: knowledge/product/export-options.md.

Two kinds of material regions:

* **region** (leaf cards, anything whose UVs stay inside [0, 1]): the whole texture is copied to a rectangle and the
  UVs are scaled into it.
* **tiling column** (bark: ``v`` runs along the stem and ``u`` wraps around it, both far past 1): the texture gets a
  column as tall as the atlas. Vertically the tile is baked ``n_v`` times (a power of two) so the atlas itself
  repeats in V and ``v' = v / n_v`` is exact under a REPEAT sampler. Horizontally the column holds ``K = 2``
  repeats and every triangle is shifted by a whole number of repeats (``floor`` of its smallest ``u``) so its ``u``
  lands inside the column; vertices are duplicated only where a vertex is shared by triangles with different shifts
  (the ring seam). This is exact for any triangle whose ``u`` span is at most one repeat; the few that exceed it
  (tip caps) are compressed in ``u`` and counted in the atlas info.

Colour under transparent texels is dilated and every region has ``PAD`` pixels of edge padding, so bilinear taps and
the first mip levels do not bleed neighbours. Deterministic: sorted material order, no randomness.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np

from . import imageio
from .material import Material, TextureRef
from .mesh import Mesh, concat
from .textures import _channel, decoded

PAD = 4
K_REPEATS = 2
MAX_SIZE = 4096
FLAT_PX = 8
DILATE_ITERATIONS = 8
SLOTS_LINEAR_GRAY = ("height", "tint_mask")


def _pow2_ceil(n: int) -> int:
    return 1 << max(0, int(math.ceil(math.log2(max(1, n)))))


def _resize(a: np.ndarray, w: int, h: int, wrap: bool) -> np.ndarray:
    """Resample (h0, w0, c) to (h, w): block mean for big reductions, then bilinear. ``wrap``: periodic edges."""
    h0, w0 = a.shape[:2]
    if (w0, h0) == (w, h):
        return a
    fy, fx = max(1, h0 // h), max(1, w0 // w)
    if fy > 1 or fx > 1:
        ph, pw = (-h0) % fy, (-w0) % fx
        if ph or pw:
            a = np.pad(a, ((0, ph), (0, pw), (0, 0)), mode="wrap" if wrap else "edge")
        a = a.reshape(a.shape[0] // fy, fy, a.shape[1] // fx, fx, a.shape[2]).mean((1, 3))
    h1, w1 = a.shape[:2]

    def taps(n_out, n_in):
        c = (np.arange(n_out) + 0.5) * n_in / n_out - 0.5
        i0 = np.floor(c).astype(np.int64)
        f = (c - i0).astype(np.float32)
        i1 = i0 + 1
        if wrap:
            return i0 % n_in, i1 % n_in, f
        return np.clip(i0, 0, n_in - 1), np.clip(i1, 0, n_in - 1), f

    y0, y1, fy_ = taps(h, h1)
    rows = a[y0] * (1 - fy_)[:, None, None] + a[y1] * fy_[:, None, None]
    x0, x1, fx_ = taps(w, w1)
    return (rows[:, x0] * (1 - fx_)[None, :, None] + rows[:, x1] * fx_[None, :, None]).astype(np.float32)


# ---- reading the source materials ----------------------------------------------------------------------------------


@dataclasses.dataclass
class _Source:
    mat: Material
    images: dict  # slot -> (h, w, c) float32
    tiling: bool
    size: tuple  # (w, h) of the source texture, or (FLAT_PX, FLAT_PX)
    flat: bool


def _load_images(mat: Material, warnings: list) -> dict:
    out = {}
    for slot, ref in sorted(mat.textures.items()):
        img = None
        try:
            if ref.data is not None or ref.abs_path.lower().endswith(".png"):
                img = decoded(ref)
        except Exception as e:  # unreadable PNG: the plain export reports it as well
            warnings.append({"node": None, "message": f"atlas: {ref.path}: {e}"})
            continue
        if img is None:
            warnings.append({"node": None, "message": f"atlas: {ref.path} is missing or not a PNG; the {slot} map "
                                                      f"of {mat.name} is replaced by its factor"})
            continue
        out[slot] = img
    return out


def _uv_tiles(meshes: list[Mesh], name: str) -> bool:
    for m in meshes:
        if m.material.name != name or not m.vertex_count:
            continue
        if m.kind == "bark":
            return True
        uv = m.uv0
        if uv.min() < -1e-3 or uv.max() > 1 + 1e-3:
            return True
    return False


def _gray(img, ref: TextureRef) -> np.ndarray:
    g = _channel(img, ref.channel if ref.channel not in ("rgb", "rgba") else "r")
    return (1.0 - g if ref.invert else g).astype(np.float32)


def _rgb(img) -> np.ndarray:
    return (img[..., :3] if img.shape[2] >= 3 else np.repeat(img[..., :1], 3, axis=2)).astype(np.float32)


def _bake_maps(src: _Source, w: int, h: int, need: dict, wrap: bool) -> dict:
    """Every atlas channel of one material at (h, w): base (RGBA 0-1), normal, rough, metal, occ, ... all float."""
    mat = src.mat
    rs = lambda a: _resize(a, w, h, wrap)  # noqa: E731
    out = {}
    # base colour: sRGB texture x linear factor, alpha from the opacity map or the texture's own alpha
    op_ref = mat.textures.get("opacity")
    f = np.asarray(mat.base_color_factor, np.float32)
    rgb = None
    alpha = np.ones((h, w), np.float32)
    if "base_color" in src.images:
        img = rs(src.images["base_color"])
        rgb = _rgb(img)
        if mat.alpha_mode == "mask" and op_ref is None and img.shape[2] in (2, 4):
            alpha = img[..., -1].astype(np.float32)
    if mat.alpha_mode == "mask" and op_ref is not None and "opacity" in src.images:
        alpha = _gray(rs(src.images["opacity"]), op_ref)
    if rgb is None:
        rgb = np.broadcast_to(imageio.linear_to_srgb(f[:3]).astype(np.float32), (h, w, 3)).copy()
    elif not np.allclose(f[:3], 1.0):
        rgb = imageio.linear_to_srgb(imageio.srgb_to_linear(rgb) * f[:3]).astype(np.float32)
    if mat.alpha_mode == "mask":
        alpha = np.clip(alpha * float(f[3]), 0, 1)
        c = float(mat.alpha_cutoff)
        if abs(c - 0.5) > 1e-6:  # one cutoff for the merged material: re-centre this one on 0.5
            alpha = np.where(alpha < c, 0.5 * alpha / max(c, 1e-6), 0.5 + 0.5 * (alpha - c) / max(1 - c, 1e-6))
    else:
        alpha = np.ones((h, w), np.float32)
    out["base_color"] = np.concatenate([rgb, alpha[..., None]], axis=2).astype(np.float32)
    if need["normal"]:
        ref = mat.textures.get("normal")
        if ref is not None and "normal" in src.images:
            n = rs(src.images["normal"])[..., :3] * 2 - 1
            if ref.normal_convention == "directx":
                n[..., 1] = -n[..., 1]
            if abs(mat.normal_scale - 1.0) > 1e-6:
                n[..., :2] *= mat.normal_scale
            n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6)
            out["normal"] = (n * 0.5 + 0.5).astype(np.float32)
        else:
            out["normal"] = np.broadcast_to(np.array([0.5, 0.5, 1.0], np.float32), (h, w, 3)).copy()
    for slot, factor, need_key in (("roughness", mat.roughness_factor, "roughness"),
                                   ("metallic", mat.metallic_factor, "metallic")):
        if need[need_key]:
            ref = mat.textures.get(slot)
            g = _gray(rs(src.images[slot]), ref) * float(factor) if ref is not None and slot in src.images \
                else np.full((h, w), float(factor), np.float32)
            out[slot] = np.clip(g, 0, 1)[..., None]
    if need["occlusion"]:
        ref = mat.textures.get("occlusion")
        o = _gray(rs(src.images["occlusion"]), ref) if ref is not None and "occlusion" in src.images \
            else np.ones((h, w), np.float32)
        out["occlusion"] = (1.0 - float(mat.occlusion_strength) * (1.0 - o))[..., None]
    for slot in SLOTS_LINEAR_GRAY:
        if need[slot]:
            ref = mat.textures.get(slot)
            out[slot] = (_gray(rs(src.images[slot]), ref) if ref is not None and slot in src.images
                         else np.zeros((h, w), np.float32))[..., None]
    if need["emissive"]:
        out["emissive"] = _rgb(rs(src.images["emissive"])) if "emissive" in src.images \
            else np.zeros((h, w, 3), np.float32)
    if need["translucency"]:
        tf = float(mat.translucency_factor)
        t = _rgb(rs(src.images["translucency"])) if "translucency" in src.images else np.ones((h, w, 3), np.float32)
        out["translucency"] = np.clip(t * tf, 0, 1)
    return out


def _q(slot: str, arr: np.ndarray) -> np.ndarray:
    """Quantise a float 0-1 map for the atlas: 16 bit for height, 8 bit for the rest."""
    if slot == "height":
        return np.rint(np.clip(arr, 0, 1) * 65535).astype(np.uint16)
    return np.rint(np.clip(arr, 0, 1) * 255).astype(np.uint8)


_NEUTRAL = {"base_color": (0, 0, 0, 0), "normal": (0.5, 0.5, 1.0), "roughness": (1.0,), "metallic": (0.0,),
            "occlusion": (1.0,), "height": (0.0,), "tint_mask": (0.0,), "emissive": (0, 0, 0),
            "translucency": (0, 0, 0)}


# ---- layout ----------------------------------------------------------------------------------------------------------


def _layout(srcs: list[_Source], scale: float) -> dict | None:
    """Best (smallest area) power-of-two atlas for ``scale``, or None when nothing fits in MAX_SIZE."""
    tiling = [s for s in srcs if s.tiling and not s.flat]
    plain = [s for s in srcs if not (s.tiling and not s.flat)]
    best = None
    for H in [1 << k for k in range(5, 13)]:
        if H > MAX_SIZE:
            break
        cols = []
        ok = True
        for s in tiling:
            w0, h0 = s.size
            target = max(8.0, h0 * scale)
            n_v = 1
            while H // (n_v * 2) >= 8 and abs(math.log((H / (n_v * 2)) / target)) < abs(math.log((H / n_v) / target)):
                n_v *= 2
            th = H // n_v
            if th < 0.7 * target or th > 1.42 * target:
                ok = False
                break
            tw = max(8, int(round(w0 * th / h0)))
            cols.append({"mat": s.mat.name, "tw": tw, "th": th, "n_v": n_v, "w": K_REPEATS * tw + 2 * PAD})
        if not ok:
            continue
        items = []
        for s in plain:
            if s.flat:
                w, h = FLAT_PX, FLAT_PX
            else:
                w, h = max(4, int(round(s.size[0] * scale))), max(4, int(round(s.size[1] * scale)))
            items.append({"mat": s.mat.name, "w": w, "h": h, "bw": w + 2 * PAD, "bh": h + 2 * PAD})
        if any(i["bh"] > H for i in items):
            continue
        items.sort(key=lambda i: (-i["bh"], i["mat"]))
        shelves, cur, cur_h = [], [], 0
        for it in items:
            if cur and cur_h + it["bh"] > H:
                shelves.append(cur)
                cur, cur_h = [], 0
            cur.append(it)
            cur_h += it["bh"]
        if cur:
            shelves.append(cur)
        total_w = sum(c["w"] for c in cols) + sum(max(i["bw"] for i in sh) for sh in shelves)
        W = _pow2_ceil(total_w)
        if W > MAX_SIZE:
            continue
        if best is None or W * H < best["W"] * best["H"]:
            best = {"W": W, "H": H, "cols": cols, "shelves": shelves, "scale": scale}
    if best is None:
        return None
    x = 0
    for c in best["cols"]:
        c["x"] = x
        x += c["w"]
    for sh in best["shelves"]:
        y = 0
        for it in sh:
            it["x"], it["y"] = x, y
            y += it["bh"]
        x += max(i["bw"] for i in sh)
    return best


# ---- dilation ----------------------------------------------------------------------------------------------------------


def _dilate_maps(maps: dict, alpha: np.ndarray, iterations: int = DILATE_ITERATIONS) -> dict:
    """Texels with alpha 0 copy every map from the nearest (8-neighbour, repeated) texel that has coverage."""
    h, w = alpha.shape
    known = alpha > (0.5 / 255)
    if known.all() or not known.any():
        return maps
    src = np.arange(h * w, dtype=np.int64).reshape(h, w)
    shifts = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    for _ in range(iterations):
        grow = np.zeros_like(known)
        new_src = src.copy()
        for dy, dx in shifts:
            ys = slice(max(dy, 0), h + min(dy, 0))
            yd = slice(max(-dy, 0), h + min(-dy, 0))
            xs = slice(max(dx, 0), w + min(dx, 0))
            xd = slice(max(-dx, 0), w + min(-dx, 0))
            take = ~known[yd, xd] & ~grow[yd, xd] & known[ys, xs]
            view = new_src[yd, xd]
            view[take] = src[ys, xs][take]
            grow[yd, xd] |= take
        if not grow.any():
            break
        src, known = new_src, known | grow
    out = {}
    for k, v in maps.items():
        flat = v.reshape(h * w, -1)
        res = flat[src.reshape(-1)].reshape(v.shape)
        if k == "base_color":  # keep alpha as it was: only the colour bleeds
            res = res.copy()
            res[..., 3] = v[..., 3]
        out[k] = res
    return out


# ---- remapping meshes ------------------------------------------------------------------------------------------------


def _remap_region(m: Mesh, x: float, y: float, w: float, h: float, W: int, H: int) -> Mesh:
    uv = m.uv0.astype(np.float64)
    new = np.stack([(x + uv[:, 0] * w) / W, (y + uv[:, 1] * h) / H], axis=1).astype(np.float32)
    return dataclasses.replace(m, uv0=new)


def _remap_flat(m: Mesh, cx: float, cy: float) -> Mesh:
    return dataclasses.replace(m, uv0=np.tile(np.array([[cx, cy]], np.float32), (m.vertex_count, 1)))


def _remap_tiling(m: Mesh, x: float, tw: int, n_v: int, W: int) -> tuple:
    """Shift each triangle by whole repeats of ``u`` into the K-repeat column; returns (mesh, compressed triangles)."""
    tri = m.indices.astype(np.int64)
    uv = m.uv0.astype(np.float64)
    ut = uv[tri, 0]
    lo, hi = ut.min(1), ut.max(1)
    shift = np.floor(lo + 1e-7)
    frac_lo = lo - shift
    span = hi - lo
    bad = frac_lo + span > K_REPEATS - 1e-3
    rel = ut - shift[:, None]
    if bad.any():
        f = (K_REPEATS - 2e-3 - frac_lo[bad]) / np.maximum(span[bad], 1e-9)
        rel[bad] = frac_lo[bad][:, None] + (ut[bad] - lo[bad][:, None]) * f[:, None]
    ntri = len(tri)
    variant = np.where(bad, (1 << 32) + np.arange(ntri), shift.astype(np.int64) + (1 << 20))
    if m.vertex_count >= (1 << 21):
        raise ValueError("mesh too large to remap into an atlas")
    key = (tri * (1 << 41) + variant[:, None]).ravel()
    uniq, first, inv = np.unique(key, return_index=True, return_inverse=True)
    vid = tri.ravel()[first]
    u_new = rel.ravel()[first]
    v_old = uv[vid, 1]
    new_uv = np.stack([(x + PAD + u_new * tw) / W, v_old / n_v], axis=1).astype(np.float32)
    g = lambda a: a[vid]  # noqa: E731
    out = dataclasses.replace(
        m, positions=g(m.positions), normals=g(m.normals), tangents=g(m.tangents), uv0=new_uv, color0=g(m.color0),
        uv1=g(m.uv1), uv2=g(m.uv2), indices=inv.reshape(ntri, 3).astype(np.uint32),
        copies=())
    return out, int(bad.sum())


# ---- public entry ------------------------------------------------------------------------------------------------------


def build_atlas(result) -> tuple:
    """``(new TreeResult, info dict, warnings)``; ``info`` is None (and the result unchanged) when no atlas is possible."""
    warnings: list[dict] = []
    all_meshes = [m for lod in result.lods for m in list(lod.meshes) + list(lod.shadow or []) if m.vertex_count]
    names = sorted({m.material.name for m in all_meshes})
    if not names:
        return result, None, [{"node": None, "message": "atlas: the tree has no geometry; nothing to merge"}]
    mats = {}
    for m in all_meshes:
        mats.setdefault(m.material.name, m.material)
    srcs: list[_Source] = []
    for n in names:
        mat = mats[n]
        images = _load_images(mat, warnings)
        if images:
            sizes = [images["base_color"].shape[:2]] if "base_color" in images else [next(iter(images.values())).shape[:2]]
            h, w = sizes[0]
            flat = False
        else:
            w = h = FLAT_PX
            flat = True
        tiling = (not flat) and _uv_tiles(all_meshes, n)
        srcs.append(_Source(mat, images, tiling, (w, h), flat))

    def any_tex(slot):
        return any(slot in s.images for s in srcs)

    rough_vals = {round(float(s.mat.roughness_factor), 6) for s in srcs}
    metal_vals = {round(float(s.mat.metallic_factor), 6) for s in srcs}
    trans_vals = {round(float(s.mat.translucency_factor), 6) for s in srcs}
    need = {
        "normal": any_tex("normal"),
        "roughness": any_tex("roughness") or len(rough_vals) > 1,
        "metallic": any_tex("metallic") or len(metal_vals) > 1,
        "occlusion": any_tex("occlusion"),
        "height": any_tex("height"), "tint_mask": any_tex("tint_mask"), "emissive": any_tex("emissive"),
        "translucency": any_tex("translucency") or (len(trans_vals) > 1 and max(trans_vals) > 0),
    }
    lay = None
    for scale in (1.0, 0.75, 0.5, 0.375, 0.25, 0.1875, 0.125, 0.0625):
        lay = _layout(srcs, scale)
        if lay is not None:
            break
    if lay is not None and lay["scale"] == 1.0:
        # a few percent of resolution is worth it when it halves a power-of-two atlas that is just over a boundary
        for scale in (0.98, 0.96, 0.94, 0.92, 0.9):
            alt = _layout(srcs, scale)
            if alt is not None and alt["W"] * alt["H"] * 2 <= lay["W"] * lay["H"]:
                lay = alt
                break
    if lay is None:
        return result, None, warnings + [{"node": None, "message": "atlas: the textures cannot be packed into "
                                          f"{MAX_SIZE}x{MAX_SIZE}; exported with separate materials instead"}]
    W, H, scale = lay["W"], lay["H"], lay["scale"]
    if scale < 0.9:
        warnings.append({"node": None, "message": f"atlas: textures downscaled to {int(scale * 100)}% to fit "
                                                  f"{W}x{H} (maximum {MAX_SIZE})"})
    atlas_img = {}
    for slot in ("base_color", "normal", "roughness", "metallic", "occlusion", "height", "tint_mask", "emissive",
                 "translucency"):
        key = {"roughness": "roughness", "metallic": "metallic"}.get(slot, slot)
        if slot == "base_color" or need.get(key, False):
            neutral = np.array(_NEUTRAL[slot], np.float32)
            atlas_img[slot] = np.broadcast_to(_q(slot, neutral), (H, W, len(neutral))).copy()
    by_name = {s.mat.name: s for s in srcs}
    regions: dict = {}
    placement: dict = {}
    tiling_info: dict = {}
    for c in lay["cols"]:
        s = by_name[c["mat"]]
        maps = _bake_maps(s, c["tw"], c["th"], need, wrap=True)
        xs = (np.arange(c["w"]) - PAD) % c["tw"]
        ys = np.arange(H) % c["th"]
        for slot, arr in maps.items():
            atlas_img[slot][:, c["x"]:c["x"] + c["w"]] = _q(slot, arr)[ys][:, xs]
        regions[c["mat"]] = [(c["x"] + PAD) / W, 0.0, (c["x"] + PAD + K_REPEATS * c["tw"]) / W, 1.0]
        placement[c["mat"]] = ("tiling", c)
        tiling_info[c["mat"]] = {"column": "full height; the atlas repeats in V", "u_repeats_in_column": K_REPEATS,
                                 "tile_px": [c["tw"], c["th"]], "v_repeats_per_atlas": c["n_v"],
                                 "uv_rule": "u' = (x + pad + frac * tile_w) / W, v' = v / v_repeats"}
    for sh in lay["shelves"]:
        for it in sh:
            s = by_name[it["mat"]]
            maps = _bake_maps(s, it["w"], it["h"], need, wrap=False)
            if not s.flat and s.mat.alpha_mode == "mask":
                maps = _dilate_maps(maps, maps["base_color"][..., 3])
            for slot, arr in maps.items():
                padded = np.pad(_q(slot, arr), ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge")
                atlas_img[slot][it["y"]:it["y"] + it["bh"], it["x"]:it["x"] + it["bw"]] = padded
            x0, y0 = it["x"] + PAD, it["y"] + PAD
            regions[it["mat"]] = [x0 / W, y0 / H, (x0 + it["w"]) / W, (y0 + it["h"]) / H]
            placement[it["mat"]] = ("flat" if s.flat else "region", it)

    # ---- the merged material ---------------------------------------------------------------------------------
    stem = result.name
    atlas_name = f"{stem}_atlas"
    files = {}
    textures = {}
    for slot, arr in atlas_img.items():
        data = imageio.encode_png(arr, 16 if slot == "height" else 8)  # arr is already integer typed
        fname = f"{stem}_Atlas_{slot}.png"
        files[fname] = data
        cs = "srgb" if slot in ("base_color", "emissive", "translucency") else "linear"
        extra = {"normal_convention": "opengl"} if slot == "normal" else {}
        textures[slot] = TextureRef(slot, fname, "mem:" + fname, cs, "rgba" if slot == "base_color" else "rgb",
                                    data=data, **extra)
    masks = [s.mat for s in srcs if s.mat.alpha_mode == "mask"]
    merged = Material(
        atlas_name, textures=textures,
        base_color_factor=(1.0, 1.0, 1.0, 1.0),
        roughness_factor=1.0 if need["roughness"] else float(next(iter(rough_vals))),
        metallic_factor=1.0 if need["metallic"] else float(next(iter(metal_vals))),
        normal_scale=1.0, occlusion_strength=1.0,
        alpha_mode="mask" if masks else "opaque", alpha_cutoff=0.5,
        double_sided=any(s.mat.double_sided for s in srcs),
        tile_size_m=1.0,
        translucency_factor=1.0 if need["translucency"] else (float(next(iter(trans_vals))) if trans_vals else 0.0),
        wrap="repeat")
    # ---- remap and merge the meshes ----------------------------------------------------------------------------
    compressed = 0

    def remap(m: Mesh) -> Mesh:
        nonlocal compressed
        kind, p = placement[m.material.name]
        if kind == "tiling":
            out, bad = _remap_tiling(m, p["x"], p["tw"], p["n_v"], W)
            compressed += bad
            return out
        if kind == "flat":
            return _remap_flat(m, (p["x"] + p["bw"] / 2) / W, (p["y"] + p["bh"] / 2) / H)
        return _remap_region(m, p["x"] + PAD, p["y"] + PAD, p["w"], p["h"], W, H)

    def merge(meshes: list[Mesh], name: str) -> list[Mesh]:
        parts = [dataclasses.replace(remap(m), material=merged) for m in meshes if m.vertex_count]
        if not parts:
            return []
        out = concat(parts, name=name)
        return [dataclasses.replace(out, material=merged, kind="atlas", name=name)]

    lods = []
    for lod in result.lods:
        mm = merge(list(lod.meshes), f"{stem}_LOD{lod.index}_{atlas_name}")
        sh = merge(list(lod.shadow or []), f"{stem}_LOD{lod.index}_Shadow_{atlas_name}")
        lods.append(dataclasses.replace(lod, meshes=mm, shadow=sh))
        for m in mm:
            if m.vertex_count > 65535:
                warnings.append({"node": None, "message": f"{m.name}: {m.vertex_count} vertices (over 65,535: some "
                                                          "engines need 32-bit indices)"})
    meta = dict(result.metadata)
    old = {d["index"]: d for d in meta.get("lods", [])}
    meta["lods"] = [{**old.get(l.index, {"index": l.index, "detail": l.detail, "screen_size": l.screen_size}),
                     "triangles": l.triangles, "vertices": l.vertices, "meshes": [m.name for m in l.meshes],
                     **({"shadow_meshes": [m.name for m in l.shadow]} if l.shadow else {})} for l in lods]
    stats = dict(result.stats)
    if "lods" in stats:
        stats["lods"] = [{"index": l.index, "triangles": l.triangles, "vertices": l.vertices} for l in lods]
    info = {
        "material": atlas_name,
        "size": [W, H],
        "regions": {k: [round(float(x), 6) for x in v] for k, v in sorted(regions.items())},
        "wrap": "repeat",
        "padding_px": PAD,
        "maps": sorted(files),
        "tiling": tiling_info,
        "scale": scale,
        "bark_triangles_uv_compressed": compressed,
        "double_sided": merged.double_sided,
        "alpha_mode": merged.alpha_mode,
        "uv_convention": "v down as in glTF; row 0 of every map is v = 0",
        "note": "tiling materials (bark) occupy a full-height column; keep the sampler on repeat",
    }
    meta["atlas"] = info
    new = dataclasses.replace(result, lods=lods, materials={atlas_name: merged}, metadata=meta, stats=stats)
    return new, info, warnings
