"""Shared fixtures: point the tools at a temporary workspace."""
from __future__ import annotations

import pytest

from agent_studio import config


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    files = tmp_path / "files"
    media = files / "media"
    media.mkdir(parents=True)
    monkeypatch.setattr(config, "WORKSPACE_DIR", tmp_path)
    monkeypatch.setattr(config, "FILES_DIR", files)
    monkeypatch.setattr(config, "MEDIA_DIR", media)
    monkeypatch.setattr(config, "MEMORY_FILE", tmp_path / "memory.json")
    monkeypatch.setattr(config, "RUNTIME_KEYS", {})
    return tmp_path
