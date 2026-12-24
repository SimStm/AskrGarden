"""The Explorer preview handler, called directly (never registered on this computer). Needs packaging/preview/build.cmd."""
import base64
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

from treegen import api, imageio, project

ROOT = Path(__file__).resolve().parents[1]
DLL = ROOT / "build" / "preview" / "askrgarden_preview.dll"


def test_names_agree():
    """The class id lives in three files, and the installer registers what the source implements."""
    def read(*parts):
        return ROOT.joinpath(*parts).read_text(encoding="utf-8")

    name = "B4C2F6D8-5E1A-4C37-8F0B-6D92A1E7C345"
    assert "{" + name + "}" in read("packaging", "preview", "askrgarden_preview.cpp")
    assert "{{" + name + "}" in read("packaging", "askrgarden.iss")
    assert name.lower() in read("scripts", "check_preview.py")
    assert "askrgarden_preview.dll" in read("packaging", "askrgarden.iss")
    assert "preview\\build.cmd" in read(".github", "workflows", "release.yml")
    assert "Classes\\" + project.EXT + '"' in read("packaging", "askrgarden.iss")


@pytest.mark.skipif(sys.platform != "win32" or not DLL.is_file(), reason="packaging/preview/build.cmd was not run")
def test_thumbnail(tmp_path):
    spec = importlib.util.spec_from_file_location("check_preview", ROOT / "scripts" / "check_preview.py")
    handler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(handler)
    picture = np.zeros((256, 256, 4), np.uint8)
    picture[:128, 64:192] = (200, 40, 40, 255)
    picture[128:, 64:192] = (30, 160, 60, 128)
    file = tmp_path / "oak.askrgarden"
    project.save(api.new_project("broadleaf", 'a "preview": trap'), file, imageio.encode_png(picture))
    data = file.read_bytes()
    for size, side in ((96, 96), (256, 256), (1024, 256)):  # never larger than it is
        made = handler.thumbnail(DLL, data, size)
        assert made.shape == (side, side, 4)
        assert not made[side // 2, 2].any()  # the background stays transparent
        assert np.allclose(made[side // 4, side // 2], (200, 40, 40, 255), atol=2)
        assert np.allclose(made[side * 3 // 4, side // 2], (15, 80, 30, 128), atol=2)  # premultiplied
    doc = json.loads(data)
    without = {k: v for k, v in doc.items() if k != "preview"}
    broken = {**doc, "preview": {"view": base64.b64encode(b"not a picture").decode()}}
    for bad in (json.dumps(without).encode(), json.dumps(broken).encode(), b"", b"\x00" * 50, b'{"preview": {"view": "'):
        with pytest.raises(OSError):
            handler.thumbnail(DLL, bad)
