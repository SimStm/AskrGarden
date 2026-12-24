"""Native operating-system file and folder pickers for the local editor server.

The editor server runs on the user's own machine (127.0.0.1); the native dialogs give the browser editor the
system's own open / save / choose-folder window. Standard library only, no third-party packages and no tkinter
(packaged builds may lack it):

* Windows: ctypes against comdlg32 (GetOpenFileNameW / GetSaveFileNameW) for files and shell32
  (SHBrowseForFolderW) for folders, with PIDLs released through CoTaskMemFree.
* macOS: osascript (choose file / choose file name / choose folder).
* Linux: zenity --file-selection, else kdialog; requires DISPLAY or WAYLAND_DISPLAY.

Returned paths use forward slashes (``C:/Users/...``) to match the editor's pickPath convention, with Windows
drive letters kept intact. In save mode the first extension of ``ext`` is appended when missing.

Tests must never open a real dialog: ``ASKRGARDEN_NO_NATIVE_PICK=1`` (or true/yes/on) makes ``available()``
False and makes ``pick()`` raise ``NativePickUnavailable``. The guard is checked first on every platform.
"""

from __future__ import annotations

import ctypes
import ntpath
import os
import shutil
import subprocess
import sys
import types

__all__ = ["NativePickUnavailable", "available", "pick", "ensure_ext"]

ENV_NO_PICK = "ASKRGARDEN_NO_NATIVE_PICK"
MODES = ("open", "save", "folder")
FILE_BUF_LEN = 32768

# Windows common dialog flags (WinUser.h / CommDlg.h)
OFN_OVERWRITEPROMPT = 0x00000002
OFN_HIDEREADONLY = 0x00000004
OFN_NOCHANGEDIR = 0x00000008
OFN_PATHMUSTEXIST = 0x00000800
OFN_FILEMUSTEXIST = 0x00001000
OFN_EXPLORER = 0x00080000

# CommDlgExtendedError codes that mean "no usable dialog on this desktop"
CDERR_INITIALIZATION = 0x0002
CDERR_DIALOGFAILURE = 0xFFFF

# shell32 browse-for-folder flags
BIF_RETURNONLYFSDIRS = 0x0001
BIF_EDITBOX = 0x0010
BIF_NEWDIALOGSTYLE = 0x0040
BIF_USENEWUI = BIF_NEWDIALOGSTYLE | BIF_EDITBOX


class NativePickUnavailable(RuntimeError):
    """The current OS or desktop cannot show a native dialog (no display, missing helper, env guard set)."""


def _env_disabled() -> bool:
    return os.environ.get(ENV_NO_PICK, "").strip().lower() in {"1", "true", "yes", "on"}


def _has_display() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _check_mode(mode: str) -> None:
    if mode not in MODES:
        raise ValueError(f"unknown pick mode {mode!r}: expected one of {', '.join(MODES)}")


def _ext_list(ext: str | None) -> list[str]:
    """Split a comma-separated extension list (``".spm,.stt"``) into normalized dotted, deduplicated items."""
    out: list[str] = []
    seen: set[str] = set()
    for part in (ext or "").split(","):
        item = part.strip()
        if not item:
            continue
        if not item.startswith("."):
            item = "." + item
        key = item.lower()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


_KNOWN_LABELS = {
    ".askrgarden": "AskrGarden",
    ".treegen.json": "AskrGarden",
    ".treegenz": "AskrGarden",
    ".spm": "SpeedTree",
    ".stt": "SpeedTree",
}


def _filter_label(exts: list[str]) -> str:
    labels = {_KNOWN_LABELS.get(e.lower()) for e in exts}
    if len(labels) == 1:
        label = next(iter(labels))
        if label:
            return label
    return ", ".join(e.lstrip(".").upper() for e in exts)


def ensure_ext(path: str, ext: str) -> str:
    """Append the first extension from ``ext`` to ``path`` when it has none of them (case-insensitive)."""
    exts = _ext_list(ext)
    if not path or not exts:
        return path
    if path.lower().endswith(tuple(e.lower() for e in exts)):
        return path
    return path + exts[0]


def _win_filter(ext: str) -> str:
    """Windows filter string for OPENFILENAMEW: ``Label (*.ext)\\0*.ext\\0All files (*.*)\\0*.*\\0\\0``."""
    exts = _ext_list(ext)
    parts: list[str] = []
    if exts:
        patterns = ";".join("*" + e for e in exts)
        parts.extend([f"{_filter_label(exts)} ({patterns})", patterns])
    parts.extend(["All files (*.*)", "*.*"])
    return "\0".join(parts) + "\0\0"


def _win_start_dir(directory: str | None) -> str | None:
    if not directory:
        return None
    return ntpath.normpath(directory)


def _win_flags(mode: str) -> int:
    flags = OFN_EXPLORER | OFN_NOCHANGEDIR | OFN_PATHMUSTEXIST | OFN_HIDEREADONLY
    if mode == "open":
        flags |= OFN_FILEMUSTEXIST
    elif mode == "save":
        flags |= OFN_OVERWRITEPROMPT
    return flags


def _commdlg_error(code: int) -> Exception:
    message = f"Windows common dialog failed (CommDlgExtendedError 0x{code:04X})"
    if code in (CDERR_INITIALIZATION, CDERR_DIALOGFAILURE):
        return NativePickUnavailable(message)
    return RuntimeError(message)


def _finalize(path: str | None, mode: str, ext: str, *, windows: bool) -> str | None:
    """Shape a raw dialog result: forward slashes on Windows, no trailing slash on POSIX folders, save ext."""
    if not path:
        return None
    if windows:
        path = path.replace("\\", "/")
    elif mode == "folder" and len(path) > 1:
        path = path.rstrip("/") or "/"
    if mode == "save":
        path = ensure_ext(path, ext)
    return path


_win_types_cache: types.SimpleNamespace | None = None
_win_api_cache: types.SimpleNamespace | None = None


def _win_structures() -> types.SimpleNamespace:
    """Lazily define the Windows structures (ctypes.wintypes is only importable on Windows)."""
    global _win_types_cache
    if _win_types_cache is not None:
        return _win_types_cache
    from ctypes import wintypes

    class OPENFILENAMEW(ctypes.Structure):
        _fields_ = [
            ("lStructSize", wintypes.DWORD),
            ("hwndOwner", wintypes.HWND),
            ("hInstance", wintypes.HINSTANCE),
            ("lpstrFilter", wintypes.LPCWSTR),
            ("lpstrCustomFilter", wintypes.LPWSTR),
            ("nMaxCustFilter", wintypes.DWORD),
            ("nFilterIndex", wintypes.DWORD),
            ("lpstrFile", wintypes.LPWSTR),
            ("nMaxFile", wintypes.DWORD),
            ("lpstrFileTitle", wintypes.LPWSTR),
            ("nMaxFileTitle", wintypes.DWORD),
            ("lpstrInitialDir", wintypes.LPCWSTR),
            ("lpstrTitle", wintypes.LPCWSTR),
            ("Flags", wintypes.DWORD),
            ("nFileOffset", wintypes.WORD),
            ("nFileExtension", wintypes.WORD),
            ("lpstrDefExt", wintypes.LPCWSTR),
            ("lCustData", wintypes.LPARAM),
            ("lpfnHook", ctypes.c_void_p),
            ("lpTemplateName", wintypes.LPCWSTR),
            ("pvReserved", ctypes.c_void_p),
            ("dwReserved", wintypes.DWORD),
            ("FlagsEx", wintypes.DWORD),
        ]

    class BROWSEINFOW(ctypes.Structure):
        _fields_ = [
            ("hwndOwner", wintypes.HWND),
            ("pidlRoot", ctypes.c_void_p),
            ("pszDisplayName", wintypes.LPWSTR),
            ("lpszTitle", wintypes.LPCWSTR),
            ("ulFlags", wintypes.UINT),
            ("lpfn", ctypes.c_void_p),
            ("lParam", wintypes.LPARAM),
            ("iImage", ctypes.c_int),
        ]

    _win_types_cache = types.SimpleNamespace(OPENFILENAMEW=OPENFILENAMEW, BROWSEINFOW=BROWSEINFOW, wintypes=wintypes)
    return _win_types_cache


def _win_api() -> types.SimpleNamespace:
    """Load the Windows DLLs and declare the ctypes signatures once (64-bit safe: explicit restype/argtypes)."""
    global _win_api_cache
    if _win_api_cache is not None:
        return _win_api_cache
    t = _win_structures()
    wintypes = t.wintypes
    comdlg32 = ctypes.WinDLL("comdlg32", use_last_error=True)
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    ole32 = ctypes.WinDLL("ole32", use_last_error=True)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    comdlg32.GetOpenFileNameW.argtypes = [ctypes.POINTER(t.OPENFILENAMEW)]
    comdlg32.GetOpenFileNameW.restype = wintypes.BOOL
    comdlg32.GetSaveFileNameW.argtypes = [ctypes.POINTER(t.OPENFILENAMEW)]
    comdlg32.GetSaveFileNameW.restype = wintypes.BOOL
    comdlg32.CommDlgExtendedError.argtypes = []
    comdlg32.CommDlgExtendedError.restype = wintypes.DWORD
    shell32.SHBrowseForFolderW.argtypes = [ctypes.POINTER(t.BROWSEINFOW)]
    shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
    shell32.SHGetPathFromIDListW.argtypes = [ctypes.c_void_p, wintypes.LPWSTR]
    shell32.SHGetPathFromIDListW.restype = wintypes.BOOL
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoTaskMemFree.restype = None
    ole32.OleInitialize.argtypes = [ctypes.c_void_p]
    ole32.OleInitialize.restype = ctypes.c_long
    ole32.OleUninitialize.argtypes = []
    ole32.OleUninitialize.restype = None
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    _win_api_cache = types.SimpleNamespace(
        comdlg32=comdlg32, shell32=shell32, ole32=ole32, user32=user32, wintypes=wintypes, types=t
    )
    return _win_api_cache


def _win_ofn(
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
    owner: int | None = None,
) -> tuple[object, object, list[object]]:
    """Build an OPENFILENAMEW and the wide buffers it points to; returns (structure, file buffer, keep-alive)."""
    t = _win_structures()
    wintypes = t.wintypes
    filter_text = _win_filter(ext)
    filter_buf = ctypes.create_unicode_buffer(filter_text, len(filter_text) + 1)
    file_buf = ctypes.create_unicode_buffer(FILE_BUF_LEN)
    if mode == "save" and name:
        file_buf.value = name[: FILE_BUF_LEN - 1]
    keep: list[object] = [filter_buf, file_buf]
    ofn = t.OPENFILENAMEW()
    ofn.lStructSize = ctypes.sizeof(t.OPENFILENAMEW)
    ofn.hwndOwner = owner or None
    ofn.lpstrFilter = ctypes.cast(filter_buf, wintypes.LPCWSTR)
    ofn.nFilterIndex = 1
    ofn.lpstrFile = ctypes.cast(file_buf, wintypes.LPWSTR)
    ofn.nMaxFile = FILE_BUF_LEN
    start = _win_start_dir(directory)
    if start:
        start_buf = ctypes.create_unicode_buffer(start)
        keep.append(start_buf)
        ofn.lpstrInitialDir = ctypes.cast(start_buf, wintypes.LPCWSTR)
    if title:
        title_buf = ctypes.create_unicode_buffer(title)
        keep.append(title_buf)
        ofn.lpstrTitle = ctypes.cast(title_buf, wintypes.LPCWSTR)
    ofn.Flags = _win_flags(mode)
    return ofn, file_buf, keep


def _win_pick_file(
    api: types.SimpleNamespace,
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
) -> str | None:
    try:
        owner = api.user32.GetForegroundWindow() or None
    except OSError:
        owner = None
    ofn, file_buf, _keep = _win_ofn(mode, title, directory, name, ext, owner)
    call = api.comdlg32.GetOpenFileNameW if mode == "open" else api.comdlg32.GetSaveFileNameW
    if not call(ctypes.byref(ofn)):
        code = api.comdlg32.CommDlgExtendedError()
        if code:
            raise _commdlg_error(code)
        return None
    return file_buf.value or None


def _win_pick_folder(api: types.SimpleNamespace, title: str) -> str | None:
    t = _win_structures()
    wintypes = t.wintypes
    ole = api.ole32
    hr = ole.OleInitialize(None)  # BIF_NEWDIALOGSTYLE requires COM on the calling thread
    com = hr in (0, 1)  # S_OK or S_FALSE (still must uninitialize)
    try:
        flags = BIF_RETURNONLYFSDIRS | (BIF_USENEWUI if com else 0)
        display = ctypes.create_unicode_buffer(260)
        title_buf = ctypes.create_unicode_buffer(title) if title else None
        bi = t.BROWSEINFOW()
        bi.hwndOwner = api.user32.GetForegroundWindow() or None
        bi.pidlRoot = None
        bi.pszDisplayName = ctypes.cast(display, wintypes.LPWSTR)
        bi.lpszTitle = ctypes.cast(title_buf, wintypes.LPCWSTR) if title_buf is not None else None
        bi.ulFlags = flags
        bi.lpfn = None
        bi.lParam = 0
        bi.iImage = 0
        pidl = api.shell32.SHBrowseForFolderW(ctypes.byref(bi))
        if not pidl:
            return None
        try:
            path_buf = ctypes.create_unicode_buffer(FILE_BUF_LEN)
            if not api.shell32.SHGetPathFromIDListW(pidl, ctypes.cast(path_buf, wintypes.LPWSTR)):
                return None
            return path_buf.value or None
        finally:
            ole.CoTaskMemFree(pidl)
    finally:
        if com:
            ole.OleUninitialize()


def _pick_windows(
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
) -> str | None:
    try:
        api = _win_api()
    except (OSError, AttributeError, ImportError, ValueError) as exc:
        raise NativePickUnavailable(f"Windows dialog API unavailable: {exc}") from exc
    if mode == "folder":
        raw = _win_pick_folder(api, title)  # SHBrowseForFolderW has no initial-folder parameter
    else:
        raw = _win_pick_file(api, mode, title, directory, name, ext)
    return _finalize(raw, mode, ext, windows=True)


def _as_quote(value: str) -> str:
    """Quote a value as an AppleScript string literal (control characters folded to spaces)."""
    clean = value.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    return '"' + clean.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _osascript_args(mode: str, title: str, directory: str | None, name: str | None) -> list[str]:
    """Build the osascript command for open / save / folder; the caller checks that ``directory`` exists."""
    prompt = f" with prompt {_as_quote(title)}" if title else ""
    if mode == "open":
        first = f"set _f to choose file{prompt}"
    elif mode == "save":
        first = f"set _f to choose file name{prompt}"
        if name:
            first += f" default name {_as_quote(name)}"
        if directory:
            first += f" default location (POSIX file {_as_quote(directory)} as alias)"
    else:  # folder
        first = f"set _f to choose folder{prompt}"
    return ["osascript", "-e", first, "-e", "return POSIX path of _f"]


def _pick_macos(
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
) -> str | None:
    if not shutil.which("osascript"):
        raise NativePickUnavailable("osascript not found (macOS file picker helper)")
    start = directory if directory and os.path.isdir(directory) else None
    args = _osascript_args(mode, title, start, name)
    try:
        res = subprocess.run(args, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise NativePickUnavailable("osascript not found (macOS file picker helper)") from exc
    if res.returncode != 0:
        stderr = res.stderr or ""
        if "-128" in stderr or "user cancel" in stderr.lower():
            return None
        raise RuntimeError(stderr.strip() or f"osascript failed with exit code {res.returncode}")
    raw = (res.stdout or "").rstrip("\r\n")
    return _finalize(raw or None, mode, ext, windows=False)


def _zenity_filter(ext: str) -> str | None:
    exts = _ext_list(ext)
    if not exts:
        return None
    patterns = " ".join("*" + e for e in exts)
    return f"{_filter_label(exts)} | {patterns}"


def _zenity_args(
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
) -> list[str]:
    args = ["zenity", "--file-selection"]
    if mode == "folder":
        args.append("--directory")
    elif mode == "save":
        args.extend(["--save", "--confirm-overwrite"])
    if title:
        args.append(f"--title={title}")
    start = ""
    if directory:
        start = directory if directory.endswith("/") else directory + "/"
    if mode == "save" and name:
        start += name
    if start:
        args.append(f"--filename={start}")
    if mode != "folder":
        filt = _zenity_filter(ext)
        if filt:
            args.append(f"--file-filter={filt}")
            args.append("--file-filter=All files | *")
    return args


def _kdialog_filter(ext: str) -> str | None:
    exts = _ext_list(ext)
    if not exts:
        return None
    patterns = " ".join("*" + e for e in exts)
    return f"{_filter_label(exts)} ({patterns})\nAll files (*)"


def _kdialog_args(
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
) -> list[str]:
    args = ["kdialog"]
    if title:
        args.extend(["--title", title])
    if mode == "open":
        args.append("--getopenfilename")
    elif mode == "save":
        args.append("--getsavefilename")
    else:
        args.append("--getexistingdirectory")
    if mode == "folder":
        if directory:
            args.append(directory)
        return args
    if mode == "save" and name:
        base = directory.rstrip("/") if directory else ""
        start = f"{base}/{name}" if base else name
    else:
        start = directory or "."
    args.append(start)
    filt = _kdialog_filter(ext)
    if filt:
        args.append(filt)
    return args


def _linux_backend() -> str | None:
    if shutil.which("zenity"):
        return "zenity"
    if shutil.which("kdialog"):
        return "kdialog"
    return None


def _pick_linux(
    mode: str,
    title: str,
    directory: str | None,
    name: str | None,
    ext: str,
) -> str | None:
    if not _has_display():
        raise NativePickUnavailable("no graphical display (DISPLAY / WAYLAND_DISPLAY is not set)")
    backend = _linux_backend()
    if backend is None:
        raise NativePickUnavailable("no native file dialog helper found (install zenity or kdialog)")
    if backend == "zenity":
        args = _zenity_args(mode, title, directory, name, ext)
    else:
        args = _kdialog_args(mode, title, directory, name, ext)
    try:
        res = subprocess.run(args, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise NativePickUnavailable(f"{backend} not found") from exc
    if res.returncode == 1:  # both zenity and kdialog use exit code 1 for cancel / Escape
        return None
    if res.returncode != 0:
        stderr = (res.stderr or "").strip()
        raise RuntimeError(stderr or f"{backend} failed with exit code {res.returncode}")
    raw = (res.stdout or "").rstrip("\r\n")
    return _finalize(raw or None, mode, ext, windows=False)


def available() -> bool:
    """True when this OS and desktop can show a native file or folder dialog right now."""
    if _env_disabled():
        return False
    if sys.platform == "win32":
        try:
            _win_api()
        except (OSError, AttributeError, ImportError, ValueError):
            return False
        return True
    if sys.platform == "darwin":
        return shutil.which("osascript") is not None
    if sys.platform.startswith("linux"):
        return _has_display() and _linux_backend() is not None
    return False


def pick(
    mode: str,
    title: str = "",
    dir: str | None = None,
    name: str | None = None,
    ext: str = "",
) -> str | None:
    """Show the native dialog; return the chosen path (forward slashes) or None when cancelled.

    ``mode`` is "open", "save" or "folder". ``ext`` is a comma-separated extension list; in save mode the first
    extension is appended when the returned path lacks it. Raises ValueError for an unknown mode and
    NativePickUnavailable when this host cannot show a native dialog (including when ASKRGARDEN_NO_NATIVE_PICK
    is truthy). Blocks until the person closes the dialog.
    """
    if _env_disabled():
        raise NativePickUnavailable(f"{ENV_NO_PICK} disables native dialogs")
    _check_mode(mode)
    title_text = title or ""
    directory = dir or None
    suggested = name or None
    ext_text = ext or ""
    if sys.platform == "win32":
        return _pick_windows(mode, title_text, directory, suggested, ext_text)
    if sys.platform == "darwin":
        return _pick_macos(mode, title_text, directory, suggested, ext_text)
    if sys.platform.startswith("linux"):
        return _pick_linux(mode, title_text, directory, suggested, ext_text)
    raise NativePickUnavailable(f"no native file picker on platform {sys.platform!r}")
