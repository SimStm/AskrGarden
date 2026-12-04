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


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _unfilter(raw: bytes, height: int, stride: int, bpp: int) -> np.ndarray:
    out = np.zeros((height, stride), dtype=np.uint8)
    prev_np = np.zeros(stride, dtype=np.uint8)
    prev = bytearray(stride)
    pos = 0
    for y in range(height):
        ftype = raw[pos]
        if ftype in (0, 2):
            line = np.frombuffer(raw, dtype=np.uint8, count=stride, offset=pos + 1)
            cur_np = line.copy() if ftype == 0 else (line + prev_np).astype(np.uint8)
            out[y] = cur_np
            prev_np = cur_np
            prev = None
            pos += stride + 1
            continue
        if prev is None:
            prev = bytearray(prev_np.tobytes())
        cur = bytearray(raw[pos + 1:pos + 1 + stride])
        pos += stride + 1
        if ftype == 1:
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                if i >= bpp:
                    a, c = cur[i - bpp], prev[i - bpp]
                else:
                    a = c = 0
                b = prev[i]
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (cur[i] + pred) & 0xFF
        else:
            raise ImageError(f"bad PNG filter {ftype}")
        cur_np = np.frombuffer(bytes(cur), dtype=np.uint8)
        out[y] = cur_np
        prev_np = cur_np
        prev = cur
    return out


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


def encode_png(img: np.ndarray, bits: int = 8) -> bytes:
    """Encode a float (0-1) or integer array (h, w[, c]) to PNG bytes. Filter: Up (2) on every row."""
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
    return SIGNATURE + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 6)) + _chunk(b"IEND", b"")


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
