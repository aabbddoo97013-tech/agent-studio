"""DeepSeek preset + installable-app (PWA) helpers."""
from __future__ import annotations

import base64
import json

from agent_studio import config
from agent_studio.pwa import build_manifest, default_provider_key, icon_b64, manifest_html, public_origin


def test_deepseek_preset_is_ready():
    preset = config.PROVIDER_PRESETS["deepseek"]
    assert preset["model"].startswith("deepseek/") and preset["requires_key"] and preset["key_env"] == "DEEPSEEK_API_KEY"
    assert "deepseek.com" in preset["key_url"] and "api.deepseek.com" in preset["api_base"]
    assert list(config.PROVIDER_PRESETS)[1] == "deepseek"  # right after the demo brain


def test_default_provider_follows_the_environment():
    presets = {"demo": {}, "deepseek": {"key_env": "DEEPSEEK_API_KEY"}, "groq": {"key_env": "GROQ_API_KEY"}}
    assert default_provider_key(presets, env={}) == "demo"
    assert default_provider_key(presets, env={"DEEPSEEK_API_KEY": "sk-x"}) == "deepseek"
    assert default_provider_key(presets, env={"GROQ_API_KEY": "gsk_x"}) == "groq"


def test_public_origin_from_headers():
    assert public_origin({"host": "user-agent-studio.hf.space"}) == "https://user-agent-studio.hf.space/"
    assert public_origin({"host": "example.com", "x-forwarded-proto": "https,http"}) == "https://example.com/"
    assert public_origin({"host": "localhost:8501"}) == "http://localhost:8501/"
    assert public_origin({}) is None and public_origin({"host": "0.0.0.0:8501"}) is None


def test_manifest_is_valid_and_absolute():
    m = build_manifest("https://user-agent-studio.hf.space/")
    assert m["display"] == "standalone" and m["start_url"].startswith("https://")
    assert {i["sizes"] for i in m["icons"]} == {"192x192", "512x512"} and all(i["src"].startswith("data:image/png;base64,") for i in m["icons"])
    for size in (192, 512):
        assert base64.b64decode(icon_b64(size))[:4] == b"\x89PNG"
    html = manifest_html("https://user-agent-studio.hf.space/")
    assert 'rel="manifest"' in html and 'name="theme-color"' in html and "apple-touch-icon" in html
    payload = html.split("base64,", 1)[1].split('"', 1)[0]
    assert json.loads(base64.b64decode(payload))["short_name"] == "Agent Studio"
