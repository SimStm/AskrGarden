"""Shared test set-up: the Forge apps registry (treegen/interop.py) goes to a temp folder, never the user's."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _forge_apps_registry(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("FORGE_APPS_DIR", str(tmp_path_factory.getbasetemp() / "forge-apps"))
