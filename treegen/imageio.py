"""Minimal PNG reader and writer (stdlib zlib + numpy).

Reads 8/16-bit gray, gray+alpha, RGB, RGBA and palette PNGs (no interlacing). Writes 8- or 16-bit gray, RGB or
RGBA with deterministic bytes (fixed compression level, no time chunk). RGB under zero alpha is kept as is, so colour
dilated into transparent texels survives (knowledge/product/impostors.md).
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np

SIGNATURE = b"\x89PNG\r\n\x1a\n"


class ImageError(Exception):
    pass


def _unfilter(raw: bytes, height: int, stride: int, bpp: int) -> np.ndarray:
    """Undo the PNG row filters. ``Average`` and ``Paeth`` rows go through ``_unfilter_diagonals``."""
    if len(raw) < height * (stride + 1):
        raise ImageError("PNG data is truncated")
    lines = np.frombuffer(raw, dtype=np.uint8, count=height * (stride + 1)).reshape(height, stride + 1)
    kinds, lines = lines[:, 0], lines[:, 1:]
    if height and kinds.max() > 4:
        raise ImageError(f"bad PNG filter {kinds[kinds > 4][0]}")
    if (kinds > 2).any():
        return _unfilter_diagonals(lines, kinds, bpp)
    out = lines.copy()
    for y in np.flatnonzero(kinds).tolist():
        if kinds[y] == 1:
            px = out[y].reshape(-1, bpp)
            np.cumsum(px, axis=0, dtype=np.uint8, out=px)
        elif y:
            out[y] += out[y - 1]
    return out


def _unfilter_diagonals(lines: np.ndarray, kinds: np.ndarray, bpp: int) -> np.ndarray:
    """All row filters, one anti-diagonal at a time.

    A pixel needs its left, upper and upper-left neighbours. These sit on the two previous anti-diagonals
    (x + y = d - 1 and d - 2), so every pixel of one anti-diagonal can be computed at once. The last diagonals are kept
    by row number + 1: slot 0 and the slots not reached yet stay 0, which is what the format asks for at the borders.
    """
    h, stride = lines.shape
    w = stride // bpp
    src = np.zeros((h, w + 1, bpp), np.uint8)  # one spare column, so the step along a diagonal is never 0
    src[:, :w] = lines.reshape(h, w, bpp)
    flat = src.reshape(-1, bpp)
    only = {k: (kinds == k).astype(np.int16)[:, None] for k in (1, 2, 3, 4) if (kinds == k).any()}
    one, two, new = (np.zeros((h + 1, bpp), np.int16) for _ in range(3))
    for d in range(w + h - 1):
        lo, hi = max(0, d - w + 1), min(h, d + 1)
        cells = flat[lo * w + d:(hi - 1) * w + d + 1:w]
        left, up, corner = one[lo + 1:hi + 1], one[lo:hi], two[lo:hi]
        guess = np.zeros((hi - lo, bpp), np.int16)
        for k, rows in only.items():
            if k == 1:
                value = left
            elif k == 2:
                value = up
            elif k == 3:
                value = (left + up) >> 1
            else:
                da, db = up - corner, left - corner
                dc = np.abs(da + db)
                da, db = np.abs(da), np.abs(db)
                value = np.where((da <= db) & (da <= dc), left, np.where(db <= dc, up, corner))
            guess += value * rows[lo:hi]
        guess += cells
        guess &= 0xFF
        cells[:] = guess
        new[lo + 1:hi + 1] = guess
        one, two, new = new, one, two
    return src[:, :w].reshape(h, stride)


def read_png(path: str | Path) -> np.ndarray:
    """Return a float32 array (h, w, c) in 0-1, c in {1, 2, 3, 4}; row 0 is the top of the image."""
    return decode_png(Path(path).read_bytes(), str(path))


def decode_png(data: bytes, path: str = "<memory>") -> np.ndarray:
    """``read_png`` for PNG bytes already in memory."""
    if not data.startswith(SIGNATURE):
        raise ImageError(f"{path}: not a PNG file")
    pos = 8
    idat = []
    palette = trns = None
    width = height = depth = ctype = interlace = None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"PLTE":
            palette = np.frombuffer(body, dtype=np.uint8).reshape(-1, 3)
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IEND":
            break
    if interlace:
        raise ImageError(f"{path}: interlaced PNG is not supported; re-save it without interlacing")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    bits = depth
    bpp = max(1, channels * bits // 8)
    stride = (width * channels * bits + 7) // 8
    raw = zlib.decompress(b"".join(idat))
    rows = _unfilter(raw, height, stride, bpp)
    if bits == 16:
        arr = rows.view(">u2").reshape(height, width, channels).astype(np.float32) / 65535.0
    elif bits == 8:
        arr = rows.reshape(height, width, channels).astype(np.float32) / 255.0
    else:
        unpacked = np.unpackbits(rows, axis=1).reshape(height, -1)
        vals = unpacked[:, : width * bits].reshape(height, width, bits)
        weights = 2 ** np.arange(bits - 1, -1, -1)
        idx = (vals * weights).sum(axis=2)
        arr = (idx[..., None].astype(np.float32) / (2 ** bits - 1)) if ctype != 3 else idx[..., None]
        if ctype == 3:
            arr = arr.astype(np.int64)
    if ctype == 3:
        index = (arr[..., 0] if arr.ndim == 3 else arr).astype(np.int64)
        if bits == 8:
            index = rows.reshape(height, width).astype(np.int64)
        rgb = palette[index].astype(np.float32) / 255.0
        if trns is not None:
            alpha_tab = np.full(len(palette), 255, np.uint8)
            alpha_tab[: len(trns)] = np.frombuffer(trns, np.uint8)
            return np.concatenate([rgb, (alpha_tab[index] / 255.0)[..., None].astype(np.float32)], axis=2)
        return rgb
    return arr


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)


def encode_png(img: np.ndarray, bits: int = 8, level: int = 6) -> bytes:
    """Encode a float (0-1) or integer array (h, w[, c]) to PNG bytes. Filter: Up (2) on every row.

    ``level`` is the zlib level: files keep 6, the editor preview uses 1 (same pixels, larger, much faster).
    """
    a = np.asarray(img)
    if a.ndim == 2:
        a = a[..., None]
    h, w, c = a.shape
    ctype = {1: 0, 2: 4, 3: 2, 4: 6}[c]
    if a.dtype.kind == "f":
        scale = 65535 if bits == 16 else 255
        a = np.clip(np.rint(np.clip(np.nan_to_num(a), 0, 1) * scale), 0, scale)
    if bits == 16:
        rows = a.astype(">u2").reshape(h, w * c).view(np.uint8).reshape(h, w * c * 2)
    else:
        rows = a.astype(np.uint8).reshape(h, w * c)
    up = rows.astype(np.int16)
    up[1:] = (rows[1:].astype(np.int16) - rows[:-1].astype(np.int16)) & 0xFF
    filt = np.full((h, 1), 2, dtype=np.uint8)
    filt[0, 0] = 0
    raw = np.concatenate([filt, up.astype(np.uint8)], axis=1).tobytes()
    ihdr = struct.pack(">IIBBBBB", w, h, bits, ctype, 0, 0, 0)
    return SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, level)) + _chunk(b"IEND", b"")


def write_png(path: str | Path, img: np.ndarray, bits: int = 8) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(encode_png(img, bits))


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def dilate(rgb: np.ndarray, solid: np.ndarray, iterations: int = 16) -> np.ndarray:
    """Push colours of solid texels into empty neighbours (4-neighbour, no wrap), so mips do not bleed dark."""
    rgb = rgb.astype(np.float32).copy()
    solid = solid.copy()
    h, w = solid.shape
    for _ in range(iterations):
        if solid.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros((h, w), np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ys = slice(max(dy, 0), h + min(dy, 0))
            yd = slice(max(-dy, 0), h + min(-dy, 0))
            xs = slice(max(dx, 0), w + min(dx, 0))
            xd = slice(max(-dx, 0), w + min(-dx, 0))
            acc[yd, xd] += rgb[ys, xs] * solid[ys, xs, None]
            cnt[yd, xd] += solid[ys, xs]
        grow = ~solid & (cnt > 0)
        if not grow.any():
            break
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        solid = solid | grow
    return rgb
