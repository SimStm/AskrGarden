"""Ask the Explorer preview handler for a project's thumbnail, without registering it on this computer (Windows).

    python scripts/check_preview.py build/preview/askrgarden_preview.dll "oak.askrgarden" thumbnail.png [--size 256]

Loads the DLL directly and makes the calls Explorer makes: class factory, IInitializeWithStream, IThumbnailProvider.
"""
import argparse
import ctypes
import sys
import uuid
from ctypes import wintypes
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

CLASS = "b4c2f6d8-5e1a-4c37-8f0b-6d92a1e7c345"
FACTORY = "00000001-0000-0000-c000-000000000046"
WITH_STREAM = "b824b49d-22ac-4161-ac8a-9916e8fa3f7f"
PROVIDER = "e357fccd-a995-4576-b01f-234630154e96"


def guid(text):
    return (ctypes.c_byte*16).from_buffer_copy(uuid.UUID(text).bytes_le)


def method(pointer, index, *types):
    """The ``index``-th method of a COM object."""
    table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    call = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(table[index])
    return lambda *args: call(pointer, *args)


def check(result, what):
    if result < 0:
        raise OSError(f"{what}: 0x{result & 0xffffffff:08x}")


class Bitmap(ctypes.Structure):
    _fields_ = [("type", ctypes.c_long), ("width", ctypes.c_long), ("height", ctypes.c_long), ("stride", ctypes.c_long),
                ("planes", ctypes.c_ushort), ("bits", ctypes.c_ushort), ("data", ctypes.c_void_p)]


def thumbnail(dll, document: bytes, size=256):
    """The picture, (height, width, 4) RGBA uint8 with premultiplied alpha. Raises OSError with the handler's answer
    when it has none."""
    out = ctypes.POINTER(ctypes.c_void_p)
    ctypes.windll.ole32.CoInitialize(None)
    library = ctypes.WinDLL(str(Path(dll).resolve()))
    shell, gdi = ctypes.windll.shlwapi, ctypes.windll.gdi32
    shell.SHCreateMemStream.restype = ctypes.c_void_p
    shell.SHCreateMemStream.argtypes = [ctypes.c_char_p, ctypes.c_uint]
    gdi.GetObjectW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    gdi.DeleteObject.argtypes = [ctypes.c_void_p]
    factory, opener, provider = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    stream = ctypes.c_void_p(shell.SHCreateMemStream(document, len(document)))
    release = lambda p: method(p, 2)() if p else None  # noqa: E731
    try:
        check(library.DllGetClassObject(guid(CLASS), guid(FACTORY), ctypes.byref(factory)), "DllGetClassObject")
        check(method(factory, 3, ctypes.c_void_p, ctypes.c_void_p, out)(None, ctypes.addressof(guid(WITH_STREAM)),
                                                                       ctypes.byref(opener)), "CreateInstance")
        check(method(opener, 3, ctypes.c_void_p, wintypes.DWORD)(stream, 0), "Initialize")
        check(method(opener, 0, ctypes.c_void_p, out)(ctypes.addressof(guid(PROVIDER)), ctypes.byref(provider)), "QueryInterface")
        bitmap, alpha = ctypes.c_void_p(), ctypes.c_int()
        check(method(provider, 3, ctypes.c_uint, out, ctypes.POINTER(ctypes.c_int))(size, ctypes.byref(bitmap),
                                                                                  ctypes.byref(alpha)), "GetThumbnail")
        info = Bitmap()
        gdi.GetObjectW(bitmap, ctypes.sizeof(info), ctypes.byref(info))
        raw = ctypes.string_at(info.data, info.stride*info.height)
        gdi.DeleteObject(bitmap)
        rows = np.frombuffer(raw, np.uint8).reshape(info.height, info.stride)[:, : info.width*4]
        return rows.reshape(info.height, info.width, 4)[:, :, [2, 1, 0, 3]].copy()
    finally:
        for p in (provider, opener, factory, stream):
            release(p)
        if library.DllCanUnloadNow() != 0:
            raise OSError("the handler still holds objects")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("dll")
    parser.add_argument("project")
    parser.add_argument("output")
    parser.add_argument("--size", type=int, default=256)
    args = parser.parse_args()
    picture = thumbnail(args.dll, Path(args.project).read_bytes(), args.size)
    sys.path.insert(0, str(ROOT))
    from treegen import imageio

    colour, alpha = picture[:, :, :3].astype(float), picture[:, :, 3:].astype(float)
    straight = np.where(alpha > 0, colour*255/np.maximum(alpha, 1), 0).clip(0, 255)
    Path(args.output).write_bytes(imageio.encode_png(np.concatenate([straight, alpha], axis=2).round().astype(np.uint8)))
    print(f"{picture.shape[1]} x {picture.shape[0]} -> {args.output}")


if __name__ == "__main__":
    sys.exit(main())
