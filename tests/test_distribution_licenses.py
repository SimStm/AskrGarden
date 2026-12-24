"""Check the notices delivered with the frozen applications and standalone integrations."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_desktop_notices():
    spec = (ROOT / "packaging" / "askrgarden.spec").read_text(encoding="utf-8")
    for name in ("LICENSE", "SOURCE.md", "THIRD_PARTY_NOTICES.txt"):
        assert f'(os.path.join(ROOT, "{name}"), ".")' in spec
    assert "Version 3, 29 June 2007" in (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "https://github.com/SimStm/AskrGarden/releases" in (ROOT / "SOURCE.md").read_text(encoding="utf-8")


def test_notices_of_the_python_packages():
    text = (ROOT / "THIRD_PARTY_NOTICES.txt").read_text(encoding="utf-8")
    for name in ("wgpu", "wgpu-native", "cffi", "pycparser"):
        assert f"\n{name} " in text


def test_integrations_include_the_mit_notice():
    engine = ROOT / "engine"
    notice = (engine / "LICENSE.md").read_text(encoding="utf-8")
    assert notice.startswith("MIT License")
    for folder in ("unity", "godot/addons/askrgarden", "unreal"):
        assert (engine / folder / "LICENSE.md").read_text(encoding="utf-8") == notice
