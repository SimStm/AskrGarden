"""Runs the editor UI smoke test (scripts/ui_smoke.mjs) when node, a browser and web/dist are present."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BROWSERS = [
    os.environ.get("TREEGEN_BROWSER", ""),
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def test_ui_smoke():
    if os.environ.get("TREEGEN_SKIP_UI_SMOKE"):
        pytest.skip("TREEGEN_SKIP_UI_SMOKE is set (the release workflow: the editor is the same on every system)")
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    if not (ROOT / "web" / "dist" / "index.html").exists():
        pytest.skip("web/dist missing (npm run build in web/)")
    if not any(b and Path(b).exists() for b in BROWSERS):
        pytest.skip("no Edge or Chrome found (set TREEGEN_BROWSER)")
    proc = subprocess.run(
        [node, str(ROOT / "scripts" / "ui_smoke.mjs")], cwd=ROOT, capture_output=True, text=True, timeout=300
    )
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
    report = json.loads(lines[-1]) if lines else {}
    assert proc.returncode == 0, f"{proc.stdout[-3000:]}\n{proc.stderr[-3000:]}"
    assert report.get("ok"), report
