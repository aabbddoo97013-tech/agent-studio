"""Password gate for public hosting + secrets-aware get_key."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from agent_studio import config

APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_get_key_reads_env_first(monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {})
    monkeypatch.setenv("DEEPSEEK_API_KEY", " from-env ")
    assert config.get_key("DEEPSEEK_API_KEY") == "from-env"
    assert config.get_key("NOPE_XYZ") is None


def test_app_is_open_without_app_password(monkeypatch):
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert at.tabs and not at.exception


def test_app_gate_unlocks_with_the_right_password(monkeypatch):
    monkeypatch.setattr(config, "RUNTIME_KEYS", {})
    monkeypatch.setenv("APP_PASSWORD", "siri-123")
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.tabs and at.text_input and "password protected" in " ".join(x.value for x in list(at.markdown) + list(at.text))
    at.button[0].click().run()  # wrong (empty) password
    assert not at.tabs and any("Wrong password" in e.value for e in at.error)
    at.text_input[0].set_value("siri-123").run()
    at.button[0].click().run()
    assert at.tabs and at.session_state["app_unlocked"] is True and not at.exception
