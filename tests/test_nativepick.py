"""Native OS file pickers (treegen/nativepick.py): pure helpers, Windows structures, platform fallbacks.

No test opens a real modal dialog: subprocess and ctypes calls are monkeypatched, and the
ASKRGARDEN_NO_NATIVE_PICK guard is exercised on every platform."""

import ctypes
import sys
from types import SimpleNamespace

import pytest

from treegen import nativepick

WIN_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="Windows ctypes structures and DLLs")
ENV = nativepick.ENV_NO_PICK


def set_platform(monkeypatch, name):
    monkeypatch.setattr(nativepick, "sys", SimpleNamespace(platform=name))


def fake_subprocess(monkeypatch, run):
    monkeypatch.setattr(nativepick, "subprocess", SimpleNamespace(run=run))


def fake_which(monkeypatch, table):
    monkeypatch.setattr(nativepick, "shutil", SimpleNamespace(which=lambda name: table.get(name)))


def recording_run(calls, returncode=0, stdout="", stderr=""):
    def run(args, **kwargs):
        calls.append((list(args), kwargs))
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)

    return run


# --- env guard and validation -------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["1", "true", "TRUE", "yes", "on", " 1 "])
def test_env_guard_truthy(monkeypatch, value):
    monkeypatch.setenv(ENV, value)
    assert nativepick.available() is False
    for mode in ("open", "save", "folder"):
        with pytest.raises(nativepick.NativePickUnavailable):
            nativepick.pick(mode)


@pytest.mark.parametrize("value", ["", "0", "false", "no", "off"])
def test_env_guard_falsey(monkeypatch, value):
    monkeypatch.setenv(ENV, value)
    assert nativepick._env_disabled() is False


def test_env_guard_unset(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    assert nativepick._env_disabled() is False


def test_env_guard_checked_first(monkeypatch):
    monkeypatch.setenv(ENV, "1")

    def boom(*args, **kwargs):
        raise AssertionError("platform backend must not run while the guard is set")

    monkeypatch.setattr(nativepick, "_pick_windows", boom)
    monkeypatch.setattr(nativepick, "_pick_macos", boom)
    monkeypatch.setattr(nativepick, "_pick_linux", boom)
    set_platform(monkeypatch, "win32")
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick.pick("open")
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick.pick("not-a-mode")


@pytest.mark.parametrize("mode", ["", "OPEN", "write", "delete", None])
def test_unknown_mode_raises_value_error(monkeypatch, mode):
    monkeypatch.delenv(ENV, raising=False)
    set_platform(monkeypatch, "plan9")
    with pytest.raises(ValueError):
        nativepick.pick(mode)


def test_unknown_platform_is_unavailable(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    set_platform(monkeypatch, "plan9")
    assert nativepick.available() is False
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick.pick("open")


# --- extension and filter helpers ----------------------------------------------------------------------------------


def test_ext_list():
    assert nativepick._ext_list(".askrgarden") == [".askrgarden"]
    assert nativepick._ext_list(".spm,.stt") == [".spm", ".stt"]
    assert nativepick._ext_list(" .spm , stt , ") == [".spm", ".stt"]
    assert nativepick._ext_list("") == []
    assert nativepick._ext_list(None) == []
    assert nativepick._ext_list(".SPM,.spm,.SpM") == [".SPM"]


def test_filter_label():
    assert nativepick._filter_label([".askrgarden"]) == "AskrGarden"
    assert nativepick._filter_label([".spm", ".stt"]) == "SpeedTree"
    assert nativepick._filter_label([".json"]) == "JSON"
    assert nativepick._filter_label([".json", ".xml"]) == "JSON, XML"
    assert nativepick._filter_label([".askrgarden", ".txt"]) == "ASKRGARDEN, TXT"


def test_win_filter_strings():
    assert nativepick._win_filter(".askrgarden") == (
        "AskrGarden (*.askrgarden)\0*.askrgarden\0All files (*.*)\0*.*\0\0"
    )
    assert nativepick._win_filter(".spm,.stt") == (
        "SpeedTree (*.spm;*.stt)\0*.spm;*.stt\0All files (*.*)\0*.*\0\0"
    )
    assert nativepick._win_filter("") == "All files (*.*)\0*.*\0\0"
    assert nativepick._win_filter(".json") == "JSON (*.json)\0*.json\0All files (*.*)\0*.*\0\0"
    assert nativepick._win_filter(".spm, .stt, .spm") == nativepick._win_filter(".spm,.stt")
    assert nativepick._win_filter("askrgarden").startswith("AskrGarden (*.askrgarden)\0")
    assert nativepick._win_filter(".askrgarden").endswith("\0\0")


def test_ensure_ext():
    ext = ".askrgarden"
    assert nativepick.ensure_ext("/out/oak", ext) == "/out/oak.askrgarden"
    assert nativepick.ensure_ext("C:/out/oak", ext) == "C:/out/oak.askrgarden"
    assert nativepick.ensure_ext("C:/out/oak.askrgarden", ext) == "C:/out/oak.askrgarden"
    assert nativepick.ensure_ext("C:/out/OAK.ASKRGARDEN", ext) == "C:/out/OAK.ASKRGARDEN"
    assert nativepick.ensure_ext("C:/out/oak.treegen", ext) == "C:/out/oak.treegen.askrgarden"
    both = ".askrgarden,.treegen.json"  # a file of an older version keeps its name
    assert nativepick.ensure_ext("/out/oak.treegen.json", both) == "/out/oak.treegen.json"
    assert nativepick.ensure_ext("/out/oak", both) == "/out/oak.askrgarden"
    assert nativepick.ensure_ext("/out/oak", ".spm,.stt") == "/out/oak.spm"
    assert nativepick.ensure_ext("/out/oak", " .spm , .stt ") == "/out/oak.spm"
    assert nativepick.ensure_ext("/out/oak", "") == "/out/oak"
    assert nativepick.ensure_ext("", ext) == ""
    assert nativepick.ensure_ext("/out/oak", None) == "/out/oak"


def test_win_start_dir():
    assert nativepick._win_start_dir(None) is None
    assert nativepick._win_start_dir("") is None
    assert nativepick._win_start_dir("C:/Users/me") == "C:\\Users\\me"
    assert nativepick._win_start_dir("C:/Users/me/") == "C:\\Users\\me"
    assert nativepick._win_start_dir("C:/") == "C:\\"
    assert nativepick._win_start_dir("samples/x") == "samples\\x"


def test_win_flags():
    base = (
        nativepick.OFN_EXPLORER
        | nativepick.OFN_NOCHANGEDIR
        | nativepick.OFN_PATHMUSTEXIST
        | nativepick.OFN_HIDEREADONLY
    )
    open_flags = nativepick._win_flags("open")
    save_flags = nativepick._win_flags("save")
    assert open_flags == base | nativepick.OFN_FILEMUSTEXIST == 0x0008180C
    assert save_flags == base | nativepick.OFN_OVERWRITEPROMPT == 0x0008080E
    assert open_flags & nativepick.OFN_OVERWRITEPROMPT == 0
    assert save_flags & nativepick.OFN_FILEMUSTEXIST == 0


def test_commdlg_error_mapping():
    unavailable = nativepick._commdlg_error(nativepick.CDERR_INITIALIZATION)
    assert isinstance(unavailable, nativepick.NativePickUnavailable)
    assert "0x0002" in str(unavailable)
    assert isinstance(nativepick._commdlg_error(nativepick.CDERR_DIALOGFAILURE), nativepick.NativePickUnavailable)
    runtime = nativepick._commdlg_error(0x0001)
    assert type(runtime) is RuntimeError
    assert "0x0001" in str(runtime)
    assert type(nativepick._commdlg_error(0x3001)) is RuntimeError


def test_finalize():
    assert nativepick._finalize(None, "open", "", windows=True) is None
    assert nativepick._finalize("", "save", ".askrgarden", windows=True) is None
    assert nativepick._finalize("C:\\Users\\me\\oak", "save", ".askrgarden", windows=True) == (
        "C:/Users/me/oak.askrgarden"
    )
    assert nativepick._finalize("C:\\Users\\me\\oak.askrgarden", "save", ".askrgarden", windows=True) == (
        "C:/Users/me/oak.askrgarden"
    )
    assert nativepick._finalize("C:\\Users\\me\\a.spm", "open", ".askrgarden", windows=True) == (
        "C:/Users/me/a.spm"
    )
    assert nativepick._finalize("C:\\", "folder", ".askrgarden", windows=True) == "C:/"
    assert nativepick._finalize("\\\\server\\share\\dir", "folder", "", windows=True) == "//server/share/dir"
    assert nativepick._finalize("/Users/me/Desktop/", "folder", "", windows=False) == "/Users/me/Desktop"
    assert nativepick._finalize("/", "folder", "", windows=False) == "/"
    assert nativepick._finalize("/Users/me/oak", "save", ".askrgarden", windows=False) == (
        "/Users/me/oak.askrgarden"
    )
    assert nativepick._finalize("/tmp/a\\b", "open", "", windows=False) == "/tmp/a\\b"


# --- Windows ctypes structures and wrappers ------------------------------------------------------------------------


@WIN_ONLY
def test_windows_struct_layout():
    t = nativepick._win_structures()
    if ctypes.sizeof(ctypes.c_void_p) != 8:
        pytest.skip("64-bit layout assertions")
    assert ctypes.sizeof(t.OPENFILENAMEW) == 152
    ofn_offsets = {
        "lStructSize": 0,
        "hwndOwner": 8,
        "hInstance": 16,
        "lpstrFilter": 24,
        "lpstrCustomFilter": 32,
        "nMaxCustFilter": 40,
        "nFilterIndex": 44,
        "lpstrFile": 48,
        "nMaxFile": 56,
        "lpstrFileTitle": 64,
        "nMaxFileTitle": 72,
        "lpstrInitialDir": 80,
        "lpstrTitle": 88,
        "Flags": 96,
        "nFileOffset": 100,
        "nFileExtension": 102,
        "lpstrDefExt": 104,
        "lCustData": 112,
        "lpfnHook": 120,
        "lpTemplateName": 128,
        "pvReserved": 136,
        "dwReserved": 144,
        "FlagsEx": 148,
    }
    for name, offset in ofn_offsets.items():
        assert getattr(t.OPENFILENAMEW, name).offset == offset, name
    assert ctypes.sizeof(t.BROWSEINFOW) == 64
    browse_offsets = {
        "hwndOwner": 0,
        "pidlRoot": 8,
        "pszDisplayName": 16,
        "lpszTitle": 24,
        "ulFlags": 32,
        "lpfn": 40,
        "lParam": 48,
        "iImage": 56,
    }
    for name, offset in browse_offsets.items():
        assert getattr(t.BROWSEINFOW, name).offset == offset, name


@WIN_ONLY
def test_win_api_signatures():
    api = nativepick._win_api()
    p_ofn = ctypes.POINTER(nativepick._win_structures().OPENFILENAMEW)
    assert api.comdlg32.GetOpenFileNameW.argtypes == [p_ofn]
    assert api.comdlg32.GetSaveFileNameW.argtypes == [p_ofn]
    assert api.comdlg32.CommDlgExtendedError.argtypes == []
    assert api.shell32.SHBrowseForFolderW.restype is ctypes.c_void_p
    assert api.shell32.SHGetPathFromIDListW.argtypes == [ctypes.c_void_p, api.wintypes.LPWSTR]
    assert api.ole32.CoTaskMemFree.argtypes == [ctypes.c_void_p]
    assert api.ole32.OleInitialize.restype is ctypes.c_long
    assert api.user32.GetForegroundWindow.restype is api.wintypes.HWND
    assert api.user32.GetForegroundWindow.argtypes == []


@WIN_ONLY
def test_win_ofn_open_fields():
    t = nativepick._win_structures()
    ofn, file_buf, keep = nativepick._win_ofn(
        "open", "Open tree", "C:/Users/me", "ignored.askrgarden", ".askrgarden", owner=4321
    )
    assert ofn.lStructSize == ctypes.sizeof(t.OPENFILENAMEW)
    assert ofn.hwndOwner == 4321
    assert ofn.Flags == nativepick._win_flags("open")
    assert ofn.nFilterIndex == 1
    assert ofn.nMaxFile == nativepick.FILE_BUF_LEN == 32768
    assert len(file_buf) == 32768
    assert file_buf.value == ""  # name is a save-mode suggestion only
    assert ofn.lpstrInitialDir == "C:\\Users\\me"
    assert ofn.lpstrTitle == "Open tree"
    expected_filter = nativepick._win_filter(".askrgarden")
    assert keep[0][: len(expected_filter)] == expected_filter
    assert len(keep[0]) == len(expected_filter) + 1
    assert ofn.lpstrFilter == "AskrGarden (*.askrgarden)"
    assert keep[1] is file_buf


@WIN_ONLY
def test_win_ofn_save_fields():
    ofn, file_buf, keep = nativepick._win_ofn("save", "", None, "oak.askrgarden", ".askrgarden")
    assert ofn.Flags == nativepick._win_flags("save")
    assert file_buf.value == "oak.askrgarden"
    assert ofn.lpstrInitialDir is None
    assert ofn.lpstrTitle is None
    assert ofn.hwndOwner is None
    assert ofn.nFilterIndex == 1
    assert len(keep) == 2


@WIN_ONLY
def test_win_pick_file_cancel_and_errors(monkeypatch):
    class ComDlg:
        def __init__(self, ok, err):
            self.ok, self.err, self.used = ok, err, []

        def GetOpenFileNameW(self, ref):
            self.used.append("open")
            return self.ok

        def GetSaveFileNameW(self, ref):
            self.used.append("save")
            return self.ok

        def CommDlgExtendedError(self):
            return self.err

    def make(ok, err):
        dlgs = ComDlg(ok, err)
        api = SimpleNamespace(
            comdlg32=dlgs,
            user32=SimpleNamespace(GetForegroundWindow=lambda: 0),
        )
        return api, dlgs

    api, dlgs = make(0, 0)
    assert nativepick._win_pick_file(api, "open", "Open", None, None, "") is None
    assert nativepick._win_pick_file(api, "save", "Save", None, "oak", ".askrgarden") is None
    assert dlgs.used == ["open", "save"]

    api, _ = make(0, nativepick.CDERR_INITIALIZATION)
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick._win_pick_file(api, "open", "", None, None, "")
    api, _ = make(0, nativepick.CDERR_DIALOGFAILURE)
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick._win_pick_file(api, "save", "", None, None, "")
    api, _ = make(0, 0x0001)
    with pytest.raises(RuntimeError) as info:
        nativepick._win_pick_file(api, "open", "", None, None, "")
    assert type(info.value) is RuntimeError
    assert "0x0001" in str(info.value)


@WIN_ONLY
def test_win_pick_windows_dispatch_and_success(monkeypatch):
    class ComDlg:
        def GetOpenFileNameW(self, ref):
            return 1

        def GetSaveFileNameW(self, ref):
            return 1

        def CommDlgExtendedError(self):
            return 0

    api = SimpleNamespace(comdlg32=ComDlg(), user32=SimpleNamespace(GetForegroundWindow=lambda: 0))
    monkeypatch.setattr(nativepick, "_win_api", lambda: api)

    real_ofn = nativepick._win_ofn

    def fake_ofn(mode, title, directory, name, ext, owner=None):
        ofn, buf, keep = real_ofn(mode, title, directory, name, ext, owner)
        buf.value = "C:\\Users\\me\\tree.askrgarden"
        return ofn, buf, keep

    monkeypatch.setattr(nativepick, "_win_ofn", fake_ofn)
    assert nativepick._pick_windows("open", "Open", None, None, ".askrgarden") == "C:/Users/me/tree.askrgarden"

    monkeypatch.setattr(nativepick, "_win_ofn", real_ofn)
    assert nativepick._pick_windows("save", "Save", None, "C:\\Users\\me\\oak", ".askrgarden") == (
        "C:/Users/me/oak.askrgarden"
    )

    seen = {}

    def fake_folder(api_arg, title):
        seen["title"] = title
        return "C:\\Users\\me\\Exports"

    monkeypatch.setattr(nativepick, "_win_pick_folder", fake_folder)
    assert nativepick._pick_windows("folder", "Pick", "C:/ignored", None, ".askrgarden") == "C:/Users/me/Exports"
    assert seen["title"] == "Pick"


@WIN_ONLY
def test_win_api_load_failure_is_unavailable(monkeypatch):
    def boom():
        raise OSError("comdlg32 missing")

    monkeypatch.setattr(nativepick, "_win_api", boom)
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick._pick_windows("open", "", None, None, "")


@WIN_ONLY
def test_win_pick_folder_fake_api():
    calls = []

    def browse(ref):
        calls.append(ref._obj)
        return 987654

    def get_path(pidl, buf_ptr):
        assert pidl == 987654
        text = "C:\\Users\\me\\Export"
        address = ctypes.cast(buf_ptr, ctypes.c_void_p).value
        ctypes.memmove(address, text.encode("utf-16-le"), len(text) * 2)
        return 1

    ole_calls = []
    ole = SimpleNamespace(
        OleInitialize=lambda reserved: 0,
        OleUninitialize=lambda: ole_calls.append("uninit"),
        CoTaskMemFree=lambda pidl: ole_calls.append(("free", pidl)),
    )
    api = SimpleNamespace(
        ole32=ole,
        shell32=SimpleNamespace(SHBrowseForFolderW=browse, SHGetPathFromIDListW=get_path),
        user32=SimpleNamespace(GetForegroundWindow=lambda: 0),
    )
    assert nativepick._win_pick_folder(api, "Pick folder") == "C:\\Users\\me\\Export"
    assert calls[0].ulFlags == (
        nativepick.BIF_RETURNONLYFSDIRS | nativepick.BIF_USENEWUI
    )
    assert calls[0].lpszTitle == "Pick folder"
    assert ole_calls == [("free", 987654), "uninit"]

    # cancel: no PIDL, no CoTaskMemFree, but COM is still uninitialized
    ole_calls.clear()
    cancel_browse = lambda ref: None  # noqa: E731
    api_cancel = SimpleNamespace(
        ole32=ole,
        shell32=SimpleNamespace(SHBrowseForFolderW=cancel_browse, SHGetPathFromIDListW=get_path),
        user32=SimpleNamespace(GetForegroundWindow=lambda: 0),
    )
    assert nativepick._win_pick_folder(api_cancel, "") is None
    assert ole_calls == ["uninit"]

    # COM already initialized in another mode (RPC_E_CHANGED_MODE): old-style dialog, no OleUninitialize
    changed = ctypes.c_long(0x80010106).value
    ole_calls.clear()
    old_calls = []
    api_old = SimpleNamespace(
        ole32=SimpleNamespace(
            OleInitialize=lambda reserved: changed,
            OleUninitialize=lambda: ole_calls.append("uninit"),
            CoTaskMemFree=lambda pidl: None,
        ),
        shell32=SimpleNamespace(
            SHBrowseForFolderW=lambda ref: old_calls.append(ref._obj) or None,
            SHGetPathFromIDListW=get_path,
        ),
        user32=SimpleNamespace(GetForegroundWindow=lambda: 0),
    )
    assert nativepick._win_pick_folder(api_old, "") is None
    assert old_calls[0].ulFlags == nativepick.BIF_RETURNONLYFSDIRS
    assert ole_calls == []


@WIN_ONLY
def test_windows_available_without_dialog(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    assert nativepick.available() is True


# --- macOS osascript fallback --------------------------------------------------------------------------------------


def test_as_quote():
    assert nativepick._as_quote("plain") == '"plain"'
    assert nativepick._as_quote('He said "hi" \\ ok') == '"He said \\"hi\\" \\\\ ok"'
    assert nativepick._as_quote("a\nb\rc\td") == '"a b c d"'


def test_osascript_args():
    tail = ["-e", "return POSIX path of _f"]
    assert nativepick._osascript_args("open", "Open tree", None, None) == [
        "osascript",
        "-e",
        'set _f to choose file with prompt "Open tree"',
        *tail,
    ]
    assert nativepick._osascript_args("open", "", None, None) == ["osascript", "-e", "set _f to choose file", *tail]
    assert nativepick._osascript_args("folder", "Pick folder", "/Users/me", None) == [
        "osascript",
        "-e",
        'set _f to choose folder with prompt "Pick folder"',
        *tail,
    ]
    assert nativepick._osascript_args("save", "Save", None, None) == [
        "osascript",
        "-e",
        "set _f to choose file name with prompt \"Save\"",
        *tail,
    ]
    assert nativepick._osascript_args("save", "Save", "/Users/me", "oak.askrgarden") == [
        "osascript",
        "-e",
        'set _f to choose file name with prompt "Save" default name "oak.askrgarden" '
        'default location (POSIX file "/Users/me" as alias)',
        *tail,
    ]
    assert nativepick._osascript_args("save", "", None, "oak.askrgarden") == [
        "osascript",
        "-e",
        'set _f to choose file name default name "oak.askrgarden"',
        *tail,
    ]
    assert nativepick._osascript_args("save", "", "/Users/me", None) == [
        "osascript",
        "-e",
        'set _f to choose file name default location (POSIX file "/Users/me" as alias)',
        *tail,
    ]
    quoted = nativepick._osascript_args("open", 'Say "hi" \\ there', None, None)[2]
    assert quoted == 'set _f to choose file with prompt "Say \\"hi\\" \\\\ there"'


def test_pick_macos_missing_helper(monkeypatch):
    fake_which(monkeypatch, {})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls))
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick._pick_macos("open", "", None, None, "")
    assert calls == []


def test_pick_macos_open_success(monkeypatch):
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/Users/me/tree.askrgarden\n", ""))
    assert nativepick._pick_macos("open", "Open", None, None, ".askrgarden") == "/Users/me/tree.askrgarden"
    args, kwargs = calls[0]
    assert args == nativepick._osascript_args("open", "Open", None, None)
    assert kwargs == {"capture_output": True, "text": True}


def test_pick_macos_save_extension(monkeypatch):
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/Users/me/oak\n", ""))
    assert nativepick._pick_macos("save", "Save", None, "oak", ".askrgarden") == "/Users/me/oak.askrgarden"
    fake_subprocess(monkeypatch, recording_run([], 0, "/Users/me/oak.askrgarden\n", ""))
    assert nativepick._pick_macos("save", "Save", None, "oak", ".askrgarden") == "/Users/me/oak.askrgarden"


def test_pick_macos_cancel_and_errors(monkeypatch):
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    fake_subprocess(monkeypatch, recording_run([], 1, "", "execution error: User canceled. (-128)\n"))
    assert nativepick._pick_macos("open", "", None, None, "") is None

    fake_subprocess(monkeypatch, recording_run([], 1, "", "User cancelled\n"))
    assert nativepick._pick_macos("save", "", None, None, "") is None

    fake_subprocess(monkeypatch, recording_run([], 1, "", "execution error: boom (-1728)\n"))
    with pytest.raises(RuntimeError) as info:
        nativepick._pick_macos("open", "", None, None, "")
    assert "boom" in str(info.value)

    fake_subprocess(monkeypatch, recording_run([], 2, "", ""))
    with pytest.raises(RuntimeError) as info:
        nativepick._pick_macos("open", "", None, None, "")
    assert "exit code 2" in str(info.value)

    def missing(args, **kwargs):
        raise FileNotFoundError("osascript")

    fake_subprocess(monkeypatch, missing)
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick._pick_macos("open", "", None, None, "")


def test_pick_macos_directory_and_folder(monkeypatch, tmp_path):
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/Users/me/Desktop/\n", ""))
    assert nativepick._pick_macos("folder", "Pick", str(tmp_path), None, "") == "/Users/me/Desktop"
    assert "default location" not in " ".join(calls[0][0])

    calls.clear()
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/Users/me/oak\n", ""))
    assert nativepick._pick_macos("save", "Save", str(tmp_path), "oak", ".askrgarden") == (
        "/Users/me/oak.askrgarden"
    )
    assert f"default location (POSIX file {nativepick._as_quote(str(tmp_path))} as alias)" in calls[0][0][2]

    missing_dir = tmp_path / "does-not-exist"
    calls.clear()
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/Users/me/oak\n", ""))
    nativepick._pick_macos("save", "Save", str(missing_dir), "oak", ".askrgarden")
    assert "default location" not in calls[0][0][2]


def test_macos_available(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    set_platform(monkeypatch, "darwin")
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    assert nativepick.available() is True
    fake_which(monkeypatch, {})
    assert nativepick.available() is False
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    monkeypatch.setenv(ENV, "1")
    assert nativepick.available() is False


def test_pick_routes_to_macos(monkeypatch):
    monkeypatch.delenv(ENV, raising=False)
    set_platform(monkeypatch, "darwin")
    fake_which(monkeypatch, {"osascript": "/usr/bin/osascript"})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/Users/me/tree.askrgarden\n", ""))
    assert nativepick.pick("open", "Open") == "/Users/me/tree.askrgarden"
    assert calls[0][0] == nativepick._osascript_args("open", "Open", None, None)


# --- Linux zenity / kdialog fallback -------------------------------------------------------------------------------


def test_zenity_filter_and_args():
    assert nativepick._zenity_filter(".askrgarden") == "AskrGarden | *.askrgarden"
    assert nativepick._zenity_filter(".spm,.stt") == "SpeedTree | *.spm *.stt"
    assert nativepick._zenity_filter("") is None
    assert nativepick._zenity_args("open", "Open", "/home/u/proj", None, ".askrgarden") == [
        "zenity",
        "--file-selection",
        "--title=Open",
        "--filename=/home/u/proj/",
        "--file-filter=AskrGarden | *.askrgarden",
        "--file-filter=All files | *",
    ]
    assert nativepick._zenity_args("open", "", "/home/u/proj/", None, "") == [
        "zenity",
        "--file-selection",
        "--filename=/home/u/proj/",
    ]
    assert nativepick._zenity_args("save", "Save", "/home/u/proj", "oak.askrgarden", ".askrgarden") == [
        "zenity",
        "--file-selection",
        "--save",
        "--confirm-overwrite",
        "--title=Save",
        "--filename=/home/u/proj/oak.askrgarden",
        "--file-filter=AskrGarden | *.askrgarden",
        "--file-filter=All files | *",
    ]
    assert nativepick._zenity_args("save", "", None, "oak.askrgarden", ".askrgarden") == [
        "zenity",
        "--file-selection",
        "--save",
        "--confirm-overwrite",
        "--filename=oak.askrgarden",
        "--file-filter=AskrGarden | *.askrgarden",
        "--file-filter=All files | *",
    ]
    assert nativepick._zenity_args("folder", "Pick", "/home/u", None, ".askrgarden") == [
        "zenity",
        "--file-selection",
        "--directory",
        "--title=Pick",
        "--filename=/home/u/",
    ]
    assert nativepick._zenity_args("folder", "", None, None, "") == ["zenity", "--file-selection", "--directory"]


def test_kdialog_filter_and_args():
    assert nativepick._kdialog_filter(".askrgarden") == "AskrGarden (*.askrgarden)\nAll files (*)"
    assert nativepick._kdialog_filter(".spm,.stt") == "SpeedTree (*.spm *.stt)\nAll files (*)"
    assert nativepick._kdialog_filter("") is None
    assert nativepick._kdialog_args("open", "Open", "/home/u", None, ".askrgarden") == [
        "kdialog",
        "--title",
        "Open",
        "--getopenfilename",
        "/home/u",
        "AskrGarden (*.askrgarden)\nAll files (*)",
    ]
    assert nativepick._kdialog_args("open", "", "", None, "") == ["kdialog", "--getopenfilename", "."]
    assert nativepick._kdialog_args("save", "Save", "/home/u/", "oak.askrgarden", ".askrgarden") == [
        "kdialog",
        "--title",
        "Save",
        "--getsavefilename",
        "/home/u/oak.askrgarden",
        "AskrGarden (*.askrgarden)\nAll files (*)",
    ]
    assert nativepick._kdialog_args("save", "", None, None, "") == ["kdialog", "--getsavefilename", "."]
    assert nativepick._kdialog_args("folder", "Pick", "/home/u", None, ".askrgarden") == [
        "kdialog",
        "--title",
        "Pick",
        "--getexistingdirectory",
        "/home/u",
    ]
    assert nativepick._kdialog_args("folder", "", None, None, "") == ["kdialog", "--getexistingdirectory"]


def linux_env(monkeypatch, display=":0"):
    monkeypatch.delenv(ENV, raising=False)
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    if display:
        monkeypatch.setenv("DISPLAY", display)


def test_linux_zenity_pick_success(monkeypatch):
    set_platform(monkeypatch, "linux")
    linux_env(monkeypatch)
    fake_which(monkeypatch, {"zenity": "/usr/bin/zenity"})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/home/u/out/oak\n", ""))
    assert nativepick.pick("save", "Save", "/home/u/out", "oak", ".askrgarden") == (
        "/home/u/out/oak.askrgarden"
    )
    assert calls[0][0] == nativepick._zenity_args("save", "Save", "/home/u/out", "oak", ".askrgarden")
    assert calls[0][1] == {"capture_output": True, "text": True}

    calls.clear()
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/home/u/out/tree.askrgarden", ""))
    assert nativepick.pick("open", "Open") == "/home/u/out/tree.askrgarden"
    assert calls[0][0][:2] == ["zenity", "--file-selection"]

    calls.clear()
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/home/u/out\n", ""))
    assert nativepick.pick("folder", "Pick") == "/home/u/out"
    assert "--directory" in calls[0][0]


def test_linux_cancel_and_errors(monkeypatch):
    set_platform(monkeypatch, "linux")
    linux_env(monkeypatch)
    fake_which(monkeypatch, {"zenity": "/usr/bin/zenity"})
    fake_subprocess(monkeypatch, recording_run([], 1, "", ""))
    assert nativepick.pick("open") is None
    assert nativepick.pick("save", "", None, None, ".askrgarden") is None
    assert nativepick.pick("folder") is None

    fake_subprocess(monkeypatch, recording_run([], 255, "", "cannot open display"))
    with pytest.raises(RuntimeError) as info:
        nativepick.pick("open")
    assert "cannot open display" in str(info.value)

    fake_subprocess(monkeypatch, recording_run([], 2, "", ""))
    with pytest.raises(RuntimeError) as info:
        nativepick.pick("open")
    assert "exit code 2" in str(info.value)

    def missing(args, **kwargs):
        raise FileNotFoundError("zenity")

    fake_subprocess(monkeypatch, missing)
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick.pick("open")


def test_linux_kdialog_fallback(monkeypatch):
    set_platform(monkeypatch, "linux")
    linux_env(monkeypatch, display=None)
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    fake_which(monkeypatch, {"kdialog": "/usr/bin/kdialog"})
    calls = []
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/home/u/tree.askrgarden", ""))
    assert nativepick.available() is True
    assert nativepick.pick("open", "Open") == "/home/u/tree.askrgarden"
    assert calls[0][0] == nativepick._kdialog_args("open", "Open", None, None, "")
    calls.clear()
    fake_subprocess(monkeypatch, recording_run(calls, 1, "", ""))
    assert nativepick.pick("save", "Save") is None
    calls.clear()
    fake_subprocess(monkeypatch, recording_run(calls, 0, "/home/u\n", ""))
    assert nativepick.pick("folder", "Pick") == "/home/u"
    assert "--getexistingdirectory" in calls[0][0]


def test_linux_unavailable_cases(monkeypatch):
    set_platform(monkeypatch, "linux")
    linux_env(monkeypatch, display=None)
    fake_which(monkeypatch, {"zenity": "/usr/bin/zenity", "kdialog": "/usr/bin/kdialog"})
    assert nativepick.available() is False
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick.pick("open")

    linux_env(monkeypatch)
    fake_which(monkeypatch, {})
    assert nativepick.available() is False
    with pytest.raises(nativepick.NativePickUnavailable):
        nativepick.pick("open")

    fake_which(monkeypatch, {"zenity": "/usr/bin/zenity"})
    assert nativepick.available() is True
    monkeypatch.setenv(ENV, "1")
    assert nativepick.available() is False


# --- public dispatch -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "platform,fn_name",
    [("win32", "_pick_windows"), ("darwin", "_pick_macos"), ("linux", "_pick_linux"), ("linux2", "_pick_linux")],
)
def test_pick_dispatches_by_platform(monkeypatch, platform, fn_name):
    monkeypatch.delenv(ENV, raising=False)
    set_platform(monkeypatch, platform)
    seen = {}

    def fake(mode, title, directory, name, ext):
        seen.update(mode=mode, title=title, directory=directory, name=name, ext=ext)
        return "/chosen"

    monkeypatch.setattr(nativepick, fn_name, fake)
    assert nativepick.pick("save", "Save", "", "", None) == "/chosen"
    assert seen == {"mode": "save", "title": "Save", "directory": None, "name": None, "ext": ""}
    seen.clear()
    assert nativepick.pick("open") == "/chosen"
    assert seen == {"mode": "open", "title": "", "directory": None, "name": None, "ext": ""}
